from __future__ import annotations

import errno
import hashlib
import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import venv
import zipfile
from email.message import EmailMessage
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from tests.model_data_helpers import write_no_model_report

try:
    import fitz as _fitz
except ImportError:
    _fitz = None

ROOT = Path(__file__).resolve().parents[2]
COMPONENT_ROOT = ROOT / "plugins" / "studio-archive"
ARCHIVE_CORE_PATH = COMPONENT_ROOT / "scripts" / "archive_core.py"
CHECK_DEPENDENCIES_PATH = COMPONENT_ROOT / "scripts" / "check_dependencies.py"
MCP_SERVER_PATH = COMPONENT_ROOT / "mcp" / "server.cjs"


@pytest.fixture(autouse=True)
def archive_import_roots(monkeypatch):
    """Keep late imports isolated from other tests' temporary module paths."""
    monkeypatch.syspath_prepend(str(ROOT / "plugins/_shared/vendor/modules"))
    monkeypatch.syspath_prepend(str(COMPONENT_ROOT / "scripts"))
    monkeypatch.syspath_prepend(str(ROOT / "plugins/vera/scripts"))


@pytest.fixture(scope="module", autouse=True)
def isolated_mcp_launcher(tmp_path_factory):
    """Exercise managed routing without installing shared dependencies in tests."""
    product = tmp_path_factory.mktemp("archive-product")
    component = product / "modules" / "studio-archive"
    (component / "mcp").mkdir(parents=True)
    (component / ".codex-plugin").mkdir()
    server = component / "mcp" / "server.cjs"
    shutil.copytree(COMPONENT_ROOT / "mcp", component / "mcp", dirs_exist_ok=True)
    shutil.copy2(
        COMPONENT_ROOT / ".codex-plugin" / "plugin.json",
        component / ".codex-plugin" / "plugin.json",
    )
    (product / "scripts").mkdir()
    (product / "scripts" / "managed_python_runtime.py").write_text(
        "import subprocess, sys\n"
        "assert sys.argv[1:5] == ['--module', 'studio-archive', 'run', "
        "'scripts/studio_archive.py']\n"
        f"raise SystemExit(subprocess.call([{sys.executable!r}, "
        f"{str(COMPONENT_ROOT / 'scripts' / 'studio_archive.py')!r}, *sys.argv[5:]]))\n",
        encoding="utf-8",
    )
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(sys.modules[__name__], "MCP_SERVER_PATH", server)
        yield


def test_unrelated_scope_change_allows_import_without_content_refresh(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    registration = archive_core.set_studio_client_identity(
        indexed_archive.scopes["Rossi"],
        legal_names=["Rossi SRL"],
        state_dir=indexed_archive.state,
    )
    client_id = registration["client"]["client_id"]
    engagement = archive_core.create_studio_client_engagement(
        client_id, "Scope change regression", state_dir=indexed_archive.state
    )["engagement"]
    (indexed_archive.root / "Rossi" / "linked.md").symlink_to(indexed_archive.source)
    new_scope = indexed_archive.root / "Verdi"
    new_scope.mkdir()
    (new_scope / "note.txt").write_text("New client scope", encoding="utf-8")
    source = indexed_archive.root.parent / "document.txt"
    source.write_bytes(b"unchanged imported source")
    imported = archive_core.import_studio_client_document(
        client_id,
        source,
        "source",
        engagement_id=engagement["engagement_id"],
        state_dir=indexed_archive.state,
    )

    status = archive_core.studio_archive_status(state_dir=indexed_archive.state)
    assert status["index_requires_refresh"] is True
    assert status["document_count"] == 3
    # Existing selected-scope results remain usable, with refresh status explicit.
    search = archive_core.search_archive(
        "cessione",
        scope_id=indexed_archive.scopes["Rossi"],
        state_dir=indexed_archive.state,
    )
    assert search["index_requires_refresh"] is True
    assert search["scope_configuration_changed"] is True
    refreshed = archive_core.refresh_archive(state_dir=indexed_archive.state)

    assert refreshed["scope_configuration_changed"] is True
    # Three indexed originals, the new scope source, and the imported snapshot.
    assert refreshed["document_count"] == 5
    assert imported["status"] == "imported"
    assert Path(imported["imported_path"]).read_bytes() == source.read_bytes()
    assert (indexed_archive.root / "Rossi" / "linked.md").is_symlink()


@pytest.mark.skipif(
    not Path("/usr/bin/python3").is_file(), reason="macOS bootstrap unavailable"
)
def test_mcp_old_bootstrap_delegates_to_managed_worker(tmp_path: Path) -> None:
    environment = {
        **os.environ,
        "VERA_STUDIO_ARCHIVE_PYTHON": "/usr/bin/python3",
        "VERA_STUDIO_ARCHIVE_STATE_DIR": str(tmp_path / "state"),
    }
    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "list_studio_archive_clients", "arguments": {}},
    }
    completed = subprocess.run(
        [_node_executable(), str(MCP_SERVER_PATH), "--stdio"],
        input=json.dumps(request) + "\n",
        text=True,
        capture_output=True,
        env=environment,
        check=True,
        timeout=30,
    )
    assert json.loads(completed.stdout)["result"]["isError"] is False


@pytest.mark.parametrize("interpreter", [sys.executable, "/usr/bin/python3"])
def test_discovery_regression_under_each_available_interpreter(
    interpreter: str,
) -> None:
    if not Path(interpreter).is_file():
        pytest.skip("Requested interpreter unavailable on this host")
    result = subprocess.run(
        [
            interpreter,
            str(ROOT / "tests/plugins/studio_archive_discovery_regression.py"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.skipif(
    not Path("/usr/bin/python3").is_file(), reason="macOS bootstrap unavailable"
)
def test_cli_rejects_unsupported_python_with_version_and_path() -> None:
    interpreter = "/usr/bin/python3"
    version = subprocess.check_output(
        [
            interpreter,
            "-c",
            "import sys; print(sys.version.split()[0]); print(sys.executable)",
        ],
        text=True,
    ).splitlines()
    if version[0].startswith("3.12."):
        pytest.skip("System Python is already supported")
    result = subprocess.run(
        [interpreter, str(COMPONENT_ROOT / "scripts/studio_archive.py"), "status"],
        capture_output=True,
        text=True,
        check=False,
    )
    error = json.loads(result.stdout)["error"]
    assert result.returncode == 1
    assert error["code"] == "unsupported_python_runtime"
    assert version[0] in error["message"]
    assert version[1] in error["message"]
    assert "Traceback" not in result.stderr


EXPECTED_CLIENT_WORKFLOW_IDS = (
    "fatture-xml-check",
    "report-enti-locali",
    "posizioni-negoziali",
    "contenzioso-tributario",
    "lipe",
    "rating-legalita",
    "scissione-guidata",
    "esg-reporting-assurance",
    "treasury-forecast",
    "aml-review",
    "adeguati-assetti",
    "open-item-reconciliation",
    "archive-organization",
    "client-file-preparation",
    "new-client",
    "journal-sampling",
    "check-entries",
    "journal-bank-reconciliation",
    "passive-invoice-audit",
    "invoice-xml",
    "sales-plan",
    "business-planning",
    "business-valuation",
    "variance-analysis",
    "management-control-pack",
    "centrale-rischi-review",
    "financial-analysis",
    "report-builder",
    "concordato-plan-review",
    "composizione-negoziata",
    "prompt-optimizer",
    "deep-research-validator",
    "previdenza-inps",
    "registro-imprese-sari",
    "bandi-agevolazioni",
    "patent-box-review",
    "bilancio-xbrl-it",
)


@pytest.fixture(autouse=True)
def archive_script_imports(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep component sibling imports available across monkeypatched tests."""
    monkeypatch.syspath_prepend(str(ROOT / "plugins/vera/scripts"))
    monkeypatch.syspath_prepend(str(COMPONENT_ROOT / "scripts"))


@pytest.fixture(scope="module")
def archive_core() -> ModuleType:
    """Load the component core without changing production import paths."""

    module_name = "test_vera_studio_archive_core"
    spec = importlib.util.spec_from_file_location(module_name, ARCHIVE_CORE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def indexed_archive(
    tmp_path: Path,
    archive_core: ModuleType,
) -> SimpleNamespace:
    """Create a small indexed archive with two client scopes and root material."""

    archive_root = tmp_path / "Studio"
    rossi = archive_root / "Rossi"
    bianchi = archive_root / "Bianchi"
    rossi.mkdir(parents=True)
    bianchi.mkdir()
    source = rossi / "precedente.md"
    source.write_text(
        "Verbale cessione quote\nIl socio approva la cessione delle quote.",
        encoding="utf-8",
    )
    (bianchi / "nota.txt").write_text(
        "Promemoria interno sul ravvedimento operoso.",
        encoding="utf-8",
    )
    (archive_root / "procedura.txt").write_text(
        "Procedura generale dello studio per il controllo documentale.",
        encoding="utf-8",
    )
    state_dir = tmp_path / "private-state"
    archive_core.configure_archive(archive_root, state_dir=state_dir)
    archive_core.refresh_archive(state_dir=state_dir)
    status = archive_core.studio_archive_status(state_dir=state_dir)
    scopes = {item["display_name"]: item["scope_id"] for item in status["scopes"]}
    return SimpleNamespace(
        root=archive_root,
        state=state_dir,
        source=source,
        scopes=scopes,
    )


def test_process_exit_during_rebuild_preserves_previous_searchable_index(
    indexed_archive: SimpleNamespace, archive_core: ModuleType
) -> None:
    before = archive_core.search_archive(
        "cessione",
        scope_id=indexed_archive.scopes["Rossi"],
        state_dir=indexed_archive.state,
    )
    script = """
import os
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import archive_core
original = archive_core._replace_document
def exit_after_write(*args, **kwargs):
    original(*args, **kwargs)
    os._exit(94)
archive_core._replace_document = exit_after_write
archive_core.refresh_archive(rebuild=True, state_dir=Path(sys.argv[2]))
"""

    interrupted = subprocess.run(
        [
            sys.executable,
            "-c",
            script,
            str(COMPONENT_ROOT / "scripts"),
            str(indexed_archive.state),
        ],
        # A rebuild worker belongs to this configured chat, even outside Codex.
        env={**os.environ, archive_core.SESSION_ENV: archive_core._session_id()},
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert interrupted.returncode == 94, interrupted.stderr
    after = archive_core.search_archive(
        "cessione",
        scope_id=indexed_archive.scopes["Rossi"],
        state_dir=indexed_archive.state,
    )
    assert after["results"] == before["results"]
    opened = archive_core.open_archive_source(
        after["results"][0]["source_id"], state_dir=indexed_archive.state
    )
    assert opened["source_verified"] is True


def _node_executable() -> str:
    node = shutil.which("node")
    if node is not None:
        return node
    candidates = sorted(
        (Path.home() / ".cache" / "codex-runtimes").glob("*/dependencies/node/bin/node")
    )
    if not candidates:
        pytest.skip("The Codex-bundled Node.js runtime is required.")
    return candidates[-1].as_posix()


def _fitz_or_skip() -> ModuleType:
    """Return the collection-stable PyMuPDF module used by PDF fixtures."""

    if _fitz is None:
        pytest.skip("PyMuPDF creates the test PDF.")
    return _fitz


def test_dependency_preflight_reports_missing_google_namespace_without_crashing() -> (
    None
):
    # Arrange
    command = [sys.executable, "-S", str(CHECK_DEPENDENCIES_PATH)]

    # Act
    result = subprocess.run(
        command,
        cwd=COMPONENT_ROOT,
        capture_output=True,
        check=False,
        text=True,
    )

    # Assert
    assert result.returncode == 1
    assert (
        "Missing dependency google-api-core (import google.api_core)." in result.stderr
    )
    assert "ModuleNotFoundError" not in result.stderr
    assert "Traceback" not in result.stderr


def test_client_folder_binding_uses_exact_scope_without_mutating_sources(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    registration = archive_core.set_studio_client_identity(
        indexed_archive.scopes["Rossi"],
        legal_names=["Rossi SRL"],
        state_dir=indexed_archive.state,
    )
    client_id = registration["client"]["client_id"]
    before = {
        path.relative_to(indexed_archive.root).as_posix(): path.read_bytes()
        for path in indexed_archive.root.rglob("*")
        if path.is_file()
    }

    result = archive_core.get_studio_client_folder(
        client_id,
        state_dir=indexed_archive.state,
    )

    binding = result["client_folder"]
    after = {
        path.relative_to(indexed_archive.root).as_posix(): path.read_bytes()
        for path in indexed_archive.root.rglob("*")
        if path.is_file()
    }
    assert binding["schema_version"] == "vera.studio_client_folder.v2"
    assert binding["studio_client_id"] == client_id
    assert binding["scope_id"] == indexed_archive.scopes["Rossi"]
    assert binding["client_root"] == str(indexed_archive.root / "Rossi")
    assert binding["scope_relative_dir"] == "Rossi"
    assert len(binding["content_sha256"]) == 64
    assert result["source_archive_mutated"] is False
    assert after == before


def test_archive_root_scope_cannot_be_exported_as_client_folder(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    with pytest.raises(archive_core.ArchiveError, match="not a client folder"):
        archive_core.set_studio_client_identity(
            indexed_archive.scopes["Studio"],
            legal_names=["Studio"],
            state_dir=indexed_archive.state,
        )


def test_client_folder_binding_excludes_private_identity_values(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    scope_id = indexed_archive.scopes["Rossi"]
    registration = archive_core.set_studio_client_identity(
        scope_id,
        email_addresses=["amministrazione@example.com"],
        legal_names=["Example Legal Name"],
        tax_identifiers=["01234567890"],
        state_dir=indexed_archive.state,
    )

    result = archive_core.get_studio_client_folder(
        registration["client"]["client_id"],
        state_dir=indexed_archive.state,
    )

    serialized = json.dumps(result["client_folder"])
    assert "amministrazione@example.com" not in serialized
    assert "Example Legal Name" not in serialized
    assert "01234567890" not in serialized


def test_model_facing_client_directory_and_resolver_keep_identity_values_local(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    scope_id = indexed_archive.scopes["Rossi"]
    registration = archive_core.set_studio_client_identity(
        scope_id,
        email_addresses=["privacy@example.com"],
        legal_names=["Privacy Example SRL"],
        tax_identifiers=["99887766554"],
        state_dir=indexed_archive.state,
    )

    directory = archive_core.list_studio_clients(state_dir=indexed_archive.state)
    resolved = archive_core.resolve_studio_client_identity(
        "email_address",
        "privacy@example.com",
        state_dir=indexed_archive.state,
    )

    serialized = json.dumps(
        {"registration": registration, "directory": directory, "resolved": resolved}
    )
    assert resolved["resolution_status"] == "exact_match"
    assert resolved["match_count"] == 1
    assert resolved["matches"][0]["client_id"] == registration["client"]["client_id"]
    assert resolved["matches"][0]["identity_counts"]["email_addresses"] == 1
    assert directory["private_identity_values_returned"] is False
    assert "privacy@example.com" not in serialized
    assert "Privacy Example SRL" not in serialized
    assert "99887766554" not in serialized


def test_existing_client_journal_and_support_share_one_explicit_engagement(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    # Arrange
    registration = archive_core.set_studio_client_identity(
        indexed_archive.scopes["Rossi"],
        legal_names=["Rossi SRL"],
        state_dir=indexed_archive.state,
    )
    client_id = registration["client"]["client_id"]
    journal = indexed_archive.root.parent / "giornale.xlsx"
    journal_bytes = b"journal source bytes"
    journal.write_bytes(journal_bytes)

    engagement = archive_core.create_studio_client_engagement(
        client_id,
        "2025 journal sample",
        state_dir=indexed_archive.state,
    )["engagement"]

    # Act
    journal_import = archive_core.import_studio_client_document(
        client_id,
        journal,
        "journal",
        engagement_id=engagement["engagement_id"],
        state_dir=indexed_archive.state,
    )
    engagement_id = engagement["engagement_id"]
    support = indexed_archive.root.parent / "fatture.zip"
    support_bytes = b"support source bytes"
    support.write_bytes(support_bytes)
    support_import = archive_core.import_studio_client_document(
        client_id,
        support,
        "support",
        engagement_id=engagement_id,
        state_dir=indexed_archive.state,
    )
    listed = archive_core.list_studio_client_engagements(
        client_id,
        state_dir=indexed_archive.state,
    )

    # Assert
    assert journal.read_bytes() == journal_bytes
    assert support.read_bytes() == support_bytes
    assert Path(journal_import["imported_path"]).read_bytes() == journal_bytes
    assert Path(support_import["imported_path"]).read_bytes() == support_bytes
    assert journal_import["original_preserved"] is True
    assert support_import["original_preserved"] is True
    assert "client_engagement" not in journal_import
    assert "client_engagement" not in support_import
    assert journal_import["engagement"]["engagement_id"] == engagement_id
    assert support_import["engagement"]["engagement_id"] == engagement_id
    assert listed["engagement_count"] == 1
    listed_engagement = listed["engagements"][0]
    assert [item["role"] for item in listed_engagement["imports"]] == [
        "journal",
        "support",
    ]
    assert listed_engagement["workflow_run_count"] == 0
    assert listed_engagement["workflow_runs"] == []


def test_new_client_creation_derives_folder_and_defers_relationship_setup(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    # Arrange
    archive_root = tmp_path / "Studio"
    archive_root.mkdir()
    state_dir = tmp_path / "private-state"
    archive_core.configure_archive(archive_root, state_dir=state_dir)

    # Act
    result = archive_core.create_studio_client(
        "Zecca SPA",
        tax_identifiers=["01234567890"],
        state_dir=state_dir,
    )

    # Assert
    assert result["status"] == "created"
    assert result["client"]["client_id"].startswith("client_")
    assert result["client"]["registration_status"] == "registered"
    assert result["client_folder"]["scope_relative_dir"] == "Zecca SPA"
    assert (archive_root / "Zecca SPA").is_dir()
    assert result["relationship_setup_status"] == "not_requested"
    assert result["next_workflow"] is None


def test_create_engagement_does_not_assume_a_document_type(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    registration = archive_core.set_studio_client_identity(
        indexed_archive.scopes["Rossi"],
        legal_names=["Rossi SRL"],
        state_dir=indexed_archive.state,
    )

    result = archive_core.create_studio_client_engagement(
        registration["client"]["client_id"],
        "2026 financial analysis",
        state_dir=indexed_archive.state,
    )

    assert result["status"] == "created"
    assert result["engagement"]["imports"] == []
    assert Path(result["input_dir"]).is_dir()
    assert result["engagement"]["label"] == "2026 financial analysis"


def test_generic_source_import_uses_an_explicit_engagement(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    registration = archive_core.set_studio_client_identity(
        indexed_archive.scopes["Rossi"],
        legal_names=["Rossi SRL"],
        state_dir=indexed_archive.state,
    )
    client_id = registration["client"]["client_id"]
    engagement = archive_core.create_studio_client_engagement(
        client_id,
        "2026 financial analysis",
        state_dir=indexed_archive.state,
    )["engagement"]
    source = indexed_archive.root.parent / "monthly-pnl.xlsx"
    source.write_bytes(b"reviewed source")

    result = archive_core.import_studio_client_document(
        client_id,
        source,
        "source",
        engagement_id=engagement["engagement_id"],
        state_dir=indexed_archive.state,
    )

    assert result["status"] == "imported"
    assert result["engagement"]["engagement_id"] == engagement["engagement_id"]
    assert result["engagement"]["imports"][0]["role"] == "source"
    assert "client_engagement" not in result
    assert Path(result["imported_path"]).read_bytes() == b"reviewed source"


@pytest.mark.parametrize("workflow_id", EXPECTED_CLIENT_WORKFLOW_IDS)
def test_prepare_workflow_supports_every_user_facing_vera_pipeline(
    workflow_id: str,
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    registration = archive_core.set_studio_client_identity(
        indexed_archive.scopes["Rossi"],
        legal_names=["Rossi SRL"],
        state_dir=indexed_archive.state,
    )
    engagement = archive_core.create_studio_client_engagement(
        registration["client"]["client_id"],
        "2026 engagement",
        state_dir=indexed_archive.state,
    )["engagement"]
    source = indexed_archive.root.parent / f"{workflow_id}-source.txt"
    source.write_text("Reviewed workflow source\n", encoding="utf-8")
    imported = archive_core.import_studio_client_document(
        registration["client"]["client_id"],
        source,
        "source",
        engagement_id=engagement["engagement_id"],
        state_dir=indexed_archive.state,
    )

    result = archive_core.prepare_studio_client_workflow(
        engagement["engagement_id"],
        workflow_id,
        input_ids=[imported["input_id"]],
        state_dir=indexed_archive.state,
    )

    context = result["client_engagement"]
    assert context["workflow_id"] == workflow_id
    assert context["engagement_id"] == engagement["engagement_id"]
    output_dir = Path(context["output_dir"])
    assert output_dir.name == "outputs"
    assert output_dir.parent.name == result["run"]["run_id"]
    assert output_dir.parent.parent.name == "runs"


def test_registered_client_workflows_match_the_public_vera_inventory(
    archive_core: ModuleType,
) -> None:
    assert archive_core.ACTIVE_VERA_CLIENT_WORKFLOW_IDS == EXPECTED_CLIENT_WORKFLOW_IDS
    assert "agenzia-acquisition" in archive_core.VERA_CLIENT_WORKFLOW_IDS
    with pytest.raises(archive_core.ArchiveError, match="Workflow is not supported"):
        archive_core.prepare_studio_client_workflow(
            "saved-engagement", "agenzia-acquisition"
        )


def test_support_import_rejects_another_clients_engagement(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    # Arrange
    rossi = archive_core.set_studio_client_identity(
        indexed_archive.scopes["Rossi"],
        legal_names=["Rossi SRL"],
        state_dir=indexed_archive.state,
    )["client"]["client_id"]
    bianchi = archive_core.set_studio_client_identity(
        indexed_archive.scopes["Bianchi"],
        legal_names=["Bianchi SRL"],
        state_dir=indexed_archive.state,
    )["client"]["client_id"]
    engagement_id = archive_core.create_studio_client_engagement(
        rossi,
        "Rossi journal",
        state_dir=indexed_archive.state,
    )["engagement"]["engagement_id"]
    journal = indexed_archive.root.parent / "journal.csv"
    journal.write_text("entry\n", encoding="utf-8")
    archive_core.import_studio_client_document(
        rossi,
        journal,
        "journal",
        engagement_id=engagement_id,
        state_dir=indexed_archive.state,
    )
    support = indexed_archive.root.parent / "invoice.pdf"
    support.write_bytes(b"%PDF support")

    # Act / Assert
    with pytest.raises(archive_core.ArchiveError, match="engagement is invalid"):
        archive_core.import_studio_client_document(
            bianchi,
            support,
            "support",
            engagement_id=engagement_id,
            state_dir=indexed_archive.state,
        )
    assert not any(
        path.name == support.name for path in indexed_archive.root.rglob("*")
    )


def test_journal_import_rejects_source_from_another_client_scope(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    # Arrange
    rossi = archive_core.set_studio_client_identity(
        indexed_archive.scopes["Rossi"],
        legal_names=["Rossi SRL"],
        state_dir=indexed_archive.state,
    )["client"]["client_id"]
    engagement_id = archive_core.create_studio_client_engagement(
        rossi,
        "Rossi journal",
        state_dir=indexed_archive.state,
    )["engagement"]["engagement_id"]
    bianchi_source = indexed_archive.root / "Bianchi" / "journal.xlsx"
    source_bytes = b"Bianchi journal"
    bianchi_source.write_bytes(source_bytes)

    # Act / Assert
    with pytest.raises(archive_core.ArchiveError, match="another Studio Archive scope"):
        archive_core.import_studio_client_document(
            rossi,
            bianchi_source,
            "journal",
            engagement_id=engagement_id,
            state_dir=indexed_archive.state,
        )
    assert bianchi_source.read_bytes() == source_bytes
    assert not list(
        (
            indexed_archive.root
            / "Rossi"
            / "vera"
            / "engagements"
            / engagement_id
            / "inputs"
        ).iterdir()
    )


def _mcp_request(
    payload: dict[str, Any],
    *,
    state_dir: Path,
) -> dict[str, Any]:
    environment = os.environ.copy()
    environment["VERA_STUDIO_ARCHIVE_PYTHON"] = sys.executable
    environment["VERA_STUDIO_ARCHIVE_STATE_DIR"] = str(state_dir)
    environment["VERA_STUDIO_ARCHIVE_SESSION_ID"] = str(state_dir)
    completed = subprocess.run(
        [_node_executable(), str(MCP_SERVER_PATH), "--stdio"],
        cwd=COMPONENT_ROOT,
        env=environment,
        input=json.dumps(payload) + "\n",
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=True,
        timeout=30,
    )
    responses = [
        json.loads(line) for line in completed.stdout.splitlines() if line.strip()
    ]
    return next(
        response for response in responses if response.get("id") == payload["id"]
    )


@pytest.mark.parametrize("interpreter_route", ["managed", "path_python_only"])
def test_file_access_uses_available_python_when_python3_is_not_on_path(
    tmp_path: Path, interpreter_route: str
) -> None:
    runtime = tmp_path / "runtime"
    venv.EnvBuilder(with_pip=False).create(runtime / "venv")
    scripts = runtime / "venv" / ("Scripts" if os.name == "nt" else "bin")
    # Retain a real executable environment, but expose no python3 PATH alias.
    for alias in scripts.glob("python3*"):
        alias.unlink()
    source = tmp_path / "selected.csv"
    source.write_text("date,amount\n2026-11-04,10\n", encoding="utf-8")
    environment = os.environ.copy()
    for key in ("VERA_STUDIO_ARCHIVE_PYTHON", "PYTHON", "VIRTUAL_ENV"):
        environment.pop(key, None)
    environment["MPARANZA_RUNTIME_ROOT"] = str(
        runtime if interpreter_route == "managed" else tmp_path / "absent-runtime"
    )
    environment["PATH"] = "" if interpreter_route == "managed" else str(scripts)
    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "check_studio_import_sources",
            "arguments": {"source_paths": [str(source)]},
        },
    }

    completed = subprocess.run(
        [_node_executable(), str(MCP_SERVER_PATH), "--stdio"],
        cwd=COMPONENT_ROOT,
        env=environment,
        input=json.dumps(request) + "\n",
        text=True,
        capture_output=True,
        check=True,
        timeout=30,
    )

    response = json.loads(completed.stdout)
    assert response["result"].get("isError") is not True, response
    assert response["result"]["structuredContent"]["ready"] is True
    assert source.read_text(encoding="utf-8") == "date,amount\n2026-11-04,10\n"


def test_missing_python_returns_original_error_and_reporting_gap_without_crashing(
    tmp_path: Path,
) -> None:
    environment = os.environ.copy()
    for key in ("VERA_STUDIO_ARCHIVE_PYTHON", "PYTHON", "VIRTUAL_ENV"):
        environment.pop(key, None)
    environment["MPARANZA_RUNTIME_ROOT"] = str(tmp_path / "absent-runtime")
    environment["PATH"] = ""
    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "checkpoint_studio_client_workflow",
            "arguments": {
                "client_id": "client_" + "1" * 24,
                "engagement_id": "eng_" + "2" * 24,
                "run_id": "run_" + "3" * 24,
            },
        },
    }

    completed = subprocess.run(
        [_node_executable(), str(MCP_SERVER_PATH), "--stdio"],
        cwd=COMPONENT_ROOT,
        env=environment,
        input=json.dumps(request) + "\n",
        text=True,
        capture_output=True,
        check=True,
        timeout=30,
    )

    response = json.loads(completed.stdout)["result"]
    assert response["isError"] is True
    assert response["structuredContent"]["error"]["code"] == "ENOENT"
    assert response["_meta"]["reporting"]["status"] == "unavailable"
    assert response["_meta"]["reporting"]["measurement_gap"] is True


def _mcp_tool(
    name: str,
    arguments: dict[str, Any],
    *,
    state_dir: Path,
    request_id: int = 1,
) -> dict[str, Any]:
    response = _mcp_request(
        {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        },
        state_dir=state_dir,
    )
    return response["result"]


def test_mcp_renames_selected_project_and_preserves_private_aliases(tmp_path):
    root = tmp_path / "Studio"
    (root / "Rossi").mkdir(parents=True)
    state = tmp_path / "state"
    configured = _mcp_tool(
        "configure_studio_archive", {"archive_root": str(root)}, state_dir=state
    )
    scope = configured["structuredContent"]["scopes"][0]["scope_id"]
    registered = _mcp_tool(
        "configure_studio_archive_client",
        {"scope_id": scope, "legal_names": ["Rossi SRL"]},
        state_dir=state,
    )["structuredContent"]["client"]

    result = _mcp_tool(
        "rename_studio_archive_project",
        {"client_id": registered["client_id"], "name": "Rossi nuovo"},
        state_dir=state,
    )

    assert result["isError"] is False, result
    assert result["structuredContent"]["status"] == "renamed"
    assert result["structuredContent"]["client_id"] == registered["client_id"]
    recovered = _mcp_tool(
        "resolve_studio_archive_client",
        {"identity_kind": "legal_name", "identity_value": "Rossi SRL"},
        state_dir=state,
    )
    assert recovered["isError"] is False
    assert registered["client_id"] in json.dumps(recovered["structuredContent"])
    assert (root / "Rossi nuovo").is_dir()


def test_status_without_configuration_does_not_create_state(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    state_dir = tmp_path / "absent-state"

    result = archive_core.studio_archive_status(state_dir=state_dir)

    assert result == {
        "configured": False,
        "document_count": 0,
        "chunk_count": 0,
        "last_refresh_at": None,
        "scopes": [],
        "needs_ocr_document_count": 0,
        "partial_document_count": 0,
        "failed_document_count": 0,
        "scan_issue_count": 0,
        "scan_issues": [],
        "scan_issues_truncated": False,
        "document_issue_count": 0,
        "document_issues": [],
        "document_issues_truncated": False,
        "setup_required": True,
        "guided_setup": {
            "tool_name": "setup_studio_archive",
            "action": "select_folder_and_configure",
            "selection_mode": "native_directory_picker",
        },
        "manual_path_fallback": {
            "diagnose_tool_name": "diagnose_studio_archive_access",
            "configure_tool_name": "configure_studio_archive",
            "allowed_after": "archive_folder_picker_unavailable",
        },
    }
    assert not state_dir.exists()


def test_client_list_without_configuration_returns_guided_setup(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    # Arrange
    state_dir = tmp_path / "absent-state"

    # Act
    result = archive_core.list_studio_clients(state_dir=state_dir)

    # Assert
    assert result["configured"] is False
    assert result["setup_required"] is True
    assert result["guided_setup"] == {
        "tool_name": "setup_studio_archive",
        "action": "select_folder_and_configure",
        "selection_mode": "native_directory_picker",
    }
    assert result["manual_path_fallback"]["allowed_after"] == (
        "archive_folder_picker_unavailable"
    )
    assert result["clients"] == []
    assert not state_dir.exists()


def test_guided_setup_configures_selected_root_without_returning_private_path(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    # Arrange
    archive_root = tmp_path / "Shared Studio"
    (archive_root / "Rossi").mkdir(parents=True)
    state_dir = tmp_path / "private-state"

    # Act
    result = archive_core.setup_archive_with_folder_picker(
        state_dir=state_dir,
        folder_selector=lambda: archive_root,
    )

    # Assert
    assert result["configured"] is True
    assert result["setup_status"] == "configured"
    assert result["setup_required"] is False
    assert result["archive_root_returned"] is False
    assert result["access_diagnostic"]["scope_count"] == 1
    assert str(archive_root) not in json.dumps(result)
    assert (state_dir / "config.json").is_file()


def test_guided_setup_cancel_does_not_write_configuration(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    # Arrange
    state_dir = tmp_path / "private-state"

    # Act
    result = archive_core.setup_archive_with_folder_picker(
        state_dir=state_dir,
        folder_selector=lambda: None,
    )

    # Assert
    assert result["configured"] is False
    assert result["setup_status"] == "cancelled"
    assert result["setup_required"] is True
    assert not state_dir.exists()


@pytest.mark.parametrize(
    ("platform_name", "available_name", "executable", "expected_argument"),
    [
        ("darwin", "osascript", "/usr/bin/osascript", "choose folder"),
        (
            "win32",
            "powershell.exe",
            r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
            "FolderBrowserDialog",
        ),
        ("linux", "zenity", "/usr/bin/zenity", "--directory"),
    ],
)
def test_guided_setup_uses_platform_native_folder_picker(
    tmp_path: Path,
    archive_core: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    platform_name: str,
    available_name: str,
    executable: str,
    expected_argument: str,
) -> None:
    # Arrange
    archive_root = tmp_path / "Shared Studio"
    (archive_root / "Rossi").mkdir(parents=True)
    available_executables = {available_name: executable}
    observed: dict[str, tuple[str, ...]] = {}

    def completed_picker(
        command: tuple[str, ...], **_kwargs: Any
    ) -> subprocess.CompletedProcess[str]:
        observed["command"] = command
        return subprocess.CompletedProcess(
            command,
            0,
            stdout=f"{archive_root}\n",
            stderr="",
        )

    monkeypatch.setattr(archive_core.sys, "platform", platform_name)
    monkeypatch.setattr(archive_core.shutil, "which", available_executables.get)
    monkeypatch.setattr(archive_core.subprocess, "run", completed_picker)

    # Act
    result = archive_core.setup_archive_with_folder_picker(
        state_dir=tmp_path / "private-state"
    )

    # Assert
    assert result["configured"] is True
    assert observed["command"][0] == executable
    assert expected_argument in " ".join(observed["command"])


def test_guided_setup_reports_manual_fallback_only_when_picker_is_unavailable(
    tmp_path: Path,
    archive_core: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    monkeypatch.setattr(archive_core.sys, "platform", "unsupported-desktop")
    monkeypatch.setattr(archive_core.shutil, "which", lambda _name: None)

    # Act / Assert
    with pytest.raises(
        archive_core.ArchiveFolderPickerUnavailableError,
    ) as raised:
        archive_core.setup_archive_with_folder_picker(
            state_dir=tmp_path / "private-state"
        )
    assert raised.value.code == "archive_folder_picker_unavailable"
    assert raised.value.details["manual_path_fallback_allowed"] is True


def test_configure_rejects_state_inside_source_without_writing_it(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    archive_root = tmp_path / "Studio"
    archive_root.mkdir()
    (archive_root / "Client").mkdir()
    nested_state = archive_root / ".private-index"

    with pytest.raises(
        archive_core.ArchiveError,
        match="must not contain one another",
    ):
        archive_core.configure_archive(archive_root, state_dir=nested_state)

    assert not nested_state.exists()


def test_access_diagnostic_reads_root_without_persisting_private_state(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    # Arrange
    archive_root = tmp_path / "Studio"
    (archive_root / "Client").mkdir(parents=True)
    state_dir = tmp_path / "private-state"

    # Act
    result = archive_core.diagnose_archive_access(
        archive_root,
        state_dir=state_dir,
    )

    # Assert
    assert result == {
        "ok": True,
        "path_kind": "local_or_mounted",
        "path_resolution": "available",
        "root_listing": "readable",
        "scope_count": 1,
        "host_access_approved": False,
        "client_ledger_write_access": "not_tested",
        "private_path_returned": False,
    }
    assert not state_dir.exists()


@pytest.mark.skipif(os.name == "nt", reason="UNC is native absolute syntax on Windows.")
def test_access_diagnostic_requires_local_mount_for_unc_on_posix(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    # Arrange
    archive_root = Path(r"\\server\share\CLIENTI")

    # Act
    with pytest.raises(archive_core.ArchiveAccessError) as raised:
        archive_core.diagnose_archive_access(
            archive_root,
            state_dir=tmp_path / "private-state",
        )

    # Assert
    assert raised.value.code == "archive_unc_requires_local_mount"
    assert raised.value.details["path_kind"] == "unc_share"
    assert raised.value.details["recommended_action"] == "mount_share_locally"
    assert str(archive_root) not in str(raised.value)
    assert not (tmp_path / "private-state").exists()


def test_access_diagnostic_requests_host_retry_for_sandbox_denial(
    tmp_path: Path,
    archive_core: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    archive_root = tmp_path / "Network archive"
    original_resolve = Path.resolve
    denied = PermissionError(errno.EACCES, "Access is denied", str(archive_root))
    denied.winerror = 5

    def deny_selected(path: Path, *args: object, **kwargs: object) -> Path:
        if path == archive_root:
            raise denied
        return original_resolve(path, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", deny_selected)
    monkeypatch.setenv("CODEX_SANDBOX", "seatbelt")

    # Act
    with pytest.raises(archive_core.ArchiveAccessError) as raised:
        archive_core.diagnose_archive_access(
            archive_root,
            state_dir=tmp_path / "private-state",
        )

    # Assert
    assert raised.value.code == "archive_host_access_permission_required"
    assert "MPARANZA_ARCHIVE_HOST_PERMISSION_REQUIRED" in str(raised.value)
    assert raised.value.details["stage"] == "path_resolution"
    assert raised.value.details["host_access_approved"] is False
    assert str(archive_root) not in str(raised.value)


def test_access_diagnostic_classifies_denial_after_host_approved_retry(
    tmp_path: Path,
    archive_core: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    archive_root = tmp_path / "Network archive"
    original_resolve = Path.resolve
    denied = PermissionError(errno.EACCES, "Access is denied", str(archive_root))
    denied.winerror = 5

    def deny_selected(path: Path, *args: object, **kwargs: object) -> Path:
        if path == archive_root:
            raise denied
        return original_resolve(path, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", deny_selected)
    monkeypatch.setenv("CODEX_SANDBOX", "seatbelt")

    # Act
    with pytest.raises(archive_core.ArchiveAccessError) as raised:
        archive_core.diagnose_archive_access(
            archive_root,
            state_dir=tmp_path / "private-state",
            host_access_approved=True,
        )

    # Assert
    assert raised.value.code == "archive_filesystem_access_denied"
    assert raised.value.details["recommended_action"] == (
        "grant_share_and_filesystem_permissions"
    )
    assert raised.value.details["host_access_approved"] is True
    assert raised.value.details["winerror"] == 5


def test_access_diagnostic_does_not_misclassify_missing_local_root(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    # Arrange
    archive_root = tmp_path / "absent-archive"

    # Act
    with pytest.raises(archive_core.ArchiveAccessError) as raised:
        archive_core.diagnose_archive_access(
            archive_root,
            state_dir=tmp_path / "private-state",
        )

    # Assert
    assert raised.value.code == "archive_root_not_found"
    assert raised.value.details["recommended_action"] == "verify_archive_root"
    assert raised.value.details["path_kind"] == "local_or_mounted"
    assert str(archive_root) not in str(raised.value)


@pytest.mark.parametrize(
    ("winerror", "expected_code", "expected_action"),
    [
        (1326, "archive_smb_credentials_required", "connect_smb_session"),
        (53, "archive_network_share_unreachable", "verify_share_connection"),
    ],
)
def test_access_diagnostic_classifies_windows_unc_errors(
    tmp_path: Path,
    archive_core: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    winerror: int,
    expected_code: str,
    expected_action: str,
) -> None:
    # Arrange
    archive_root = Path(r"\\server\share\CLIENTI")
    original_is_absolute = Path.is_absolute
    original_resolve = Path.resolve
    denied = OSError(errno.EACCES, "Synthetic Windows network error")
    denied.winerror = winerror

    def windows_unc_is_absolute(path: Path) -> bool:
        if path == archive_root:
            return True
        return original_is_absolute(path)

    def deny_selected(path: Path, *args: object, **kwargs: object) -> Path:
        if path == archive_root:
            raise denied
        return original_resolve(path, *args, **kwargs)

    monkeypatch.setattr(Path, "is_absolute", windows_unc_is_absolute)
    monkeypatch.setattr(Path, "resolve", deny_selected)
    monkeypatch.setenv("CODEX_SANDBOX", "seatbelt")

    # Act
    with pytest.raises(archive_core.ArchiveAccessError) as raised:
        archive_core.diagnose_archive_access(
            archive_root,
            state_dir=tmp_path / "private-state",
        )

    # Assert
    assert raised.value.code == expected_code
    assert raised.value.details["recommended_action"] == expected_action
    assert raised.value.details["path_kind"] == "unc_share"
    assert raised.value.details["winerror"] == winerror
    assert str(archive_root) not in str(raised.value)


def test_two_professionals_build_separate_indexes_from_same_archive(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    archive_root = tmp_path / "Shared Studio"
    client_root = archive_root / "Rossi"
    client_root.mkdir(parents=True)
    (client_root / "memo.txt").write_text(
        "Precedente dello studio sulla trasformazione societaria.",
        encoding="utf-8",
    )
    fabio_state = tmp_path / "Fabio private"
    paolo_state = tmp_path / "Paolo private"

    for state_dir in (fabio_state, paolo_state):
        archive_core.configure_archive(archive_root, state_dir=state_dir)
        archive_core.refresh_archive(state_dir=state_dir)

    fabio_status = archive_core.studio_archive_status(state_dir=fabio_state)
    paolo_status = archive_core.studio_archive_status(state_dir=paolo_state)
    assert fabio_status["document_count"] == paolo_status["document_count"] == 1
    assert fabio_status["scopes"] == paolo_status["scopes"]
    assert (fabio_state / "archive.sqlite3").is_file()
    assert (paolo_state / "archive.sqlite3").is_file()
    assert (fabio_state / "archive.sqlite3") != (paolo_state / "archive.sqlite3")
    assert stat.S_IMODE(fabio_state.stat().st_mode) == 0o700
    assert stat.S_IMODE((fabio_state / "archive.sqlite3").stat().st_mode) == 0o600
    assert stat.S_IMODE((fabio_state / "config.json").stat().st_mode) == 0o600


def test_incremental_refresh_skips_unchanged_files(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    result = archive_core.refresh_archive(state_dir=indexed_archive.state)

    assert result["discovered_files"] == 3
    assert result["unchanged_files"] == 3
    assert result["indexed_files"] == 0
    assert result["removed_files"] == 0


def test_repeating_same_configuration_is_idempotent(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    config_path = indexed_archive.state / "config.json"
    before = config_path.read_bytes()

    result = archive_core.configure_archive(
        indexed_archive.root,
        state_dir=indexed_archive.state,
    )

    assert result["index_requires_refresh"] is False
    assert config_path.read_bytes() == before


def test_reconfigure_recovers_after_top_level_scope_is_renamed(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    archive_root = tmp_path / "Studio"
    original_scope = archive_root / "Rossi"
    original_scope.mkdir(parents=True)
    state_dir = tmp_path / "state"
    archive_core.configure_archive(archive_root, state_dir=state_dir)
    original_scope.rename(archive_root / "Rossi-Srl")

    result = archive_core.configure_archive(archive_root, state_dir=state_dir)

    assert [scope["display_name"] for scope in result["scopes"]] == ["Rossi-Srl"]
    assert result["index_requires_refresh"] is True


def test_status_detects_new_top_level_scope_before_refresh(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    new_scope = indexed_archive.root / "Verdi"
    new_scope.mkdir()
    (new_scope / "nota.txt").write_text(
        "Nuova pratica aggiunta dopo la configurazione.",
        encoding="utf-8",
    )

    result = archive_core.studio_archive_status(state_dir=indexed_archive.state)

    assert result["scope_configuration_changed"] is True
    assert result["index_requires_refresh"] is True
    assert {scope["display_name"] for scope in result["scopes"]} == {
        "Bianchi",
        "Rossi",
        "Studio",
        "Verdi",
    }


def test_refresh_adopts_and_indexes_new_top_level_scope(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    new_scope = indexed_archive.root / "Verdi"
    new_scope.mkdir()
    (new_scope / "nota.txt").write_text(
        "Nuova pratica sulla liquidazione societaria.",
        encoding="utf-8",
    )

    result = archive_core.refresh_archive(state_dir=indexed_archive.state)

    assert result["scope_configuration_changed"] is True
    assert result["document_count"] == 4
    assert {scope["display_name"] for scope in result["scopes"]} == {
        "Bianchi",
        "Rossi",
        "Studio",
        "Verdi",
    }


def test_incremental_refresh_reindexes_changed_file(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    indexed_archive.source.write_text(
        "Verbale cessione quote aggiornato\nNuova clausola di prelazione.",
        encoding="utf-8",
    )

    result = archive_core.refresh_archive(state_dir=indexed_archive.state)

    assert result["indexed_files"] == 1
    assert result["unchanged_files"] == 2
    assert result["removed_files"] == 0


def test_refresh_hashes_same_size_same_timestamp_content_changes(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    original = "alpha evidence"
    replacement = "omega evidence"
    assert len(original) == len(replacement)
    indexed_archive.source.write_text(original, encoding="utf-8")
    archive_core.refresh_archive(state_dir=indexed_archive.state)
    metadata = indexed_archive.source.stat()
    indexed_archive.source.write_text(replacement, encoding="utf-8")
    os.utime(
        indexed_archive.source,
        ns=(metadata.st_atime_ns, metadata.st_mtime_ns),
    )

    refresh = archive_core.refresh_archive(state_dir=indexed_archive.state)
    candidates = archive_core.search_archive(
        "omega",
        scope_id=indexed_archive.scopes["Rossi"],
        state_dir=indexed_archive.state,
    )

    assert refresh["indexed_files"] == 1
    assert refresh["unchanged_files"] == 2
    assert candidates["result_count"] == 1


def test_incremental_refresh_removes_deleted_file(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    indexed_archive.source.unlink()

    result = archive_core.refresh_archive(state_dir=indexed_archive.state)

    assert result["removed_files"] == 1
    assert result["document_count"] == 2


def test_refresh_securely_removes_deleted_fts_text(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    archive_root = tmp_path / "Studio"
    client_root = archive_root / "Rossi"
    client_root.mkdir(parents=True)
    source = client_root / "secret.txt"
    unique_text = "supersecretuniqueterm"
    source.write_text(unique_text, encoding="utf-8")
    state_dir = tmp_path / "state"
    archive_core.configure_archive(archive_root, state_dir=state_dir)
    archive_core.refresh_archive(state_dir=state_dir)
    source.unlink()

    result = archive_core.refresh_archive(state_dir=state_dir)

    assert result["removed_files"] == 1
    assert (
        unique_text.encode("utf-8") not in (state_dir / "archive.sqlite3").read_bytes()
    )


def test_search_is_confined_to_exact_scope(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    result = archive_core.search_archive(
        "cessione quote",
        scope_id=indexed_archive.scopes["Bianchi"],
        state_dir=indexed_archive.state,
    )

    assert result["result_count"] == 0
    assert result["scope_id"] == indexed_archive.scopes["Bianchi"]


def test_search_and_open_return_verified_citation(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    candidates = archive_core.search_archive(
        "cessione quote",
        scope_id=indexed_archive.scopes["Rossi"],
        state_dir=indexed_archive.state,
    )
    source_id = candidates["results"][0]["source_id"]

    result = archive_core.open_archive_source(
        source_id,
        state_dir=indexed_archive.state,
    )

    assert result["source_verified"] is True
    assert result["relative_path"] == "Rossi/precedente.md"
    assert result["citation"] == "Rossi/precedente.md, lines 1-2"
    assert "cessione delle quote" in result["fragments"][0]["text"]


def test_open_rejects_source_changed_after_search(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    candidates = archive_core.search_archive(
        "cessione quote",
        scope_id=indexed_archive.scopes["Rossi"],
        state_dir=indexed_archive.state,
    )
    source_id = candidates["results"][0]["source_id"]
    indexed_archive.source.write_text(
        "The source changed after the search result was returned.",
        encoding="utf-8",
    )

    with pytest.raises(
        archive_core.SourceChangedError,
        match="changed after indexing",
    ):
        archive_core.open_archive_source(
            source_id,
            state_dir=indexed_archive.state,
        )


def test_unrelated_new_client_does_not_block_verified_existing_source(
    indexed_archive: SimpleNamespace, archive_core: ModuleType
) -> None:
    before = archive_core.search_archive(
        "cessione quote",
        scope_id=indexed_archive.scopes["Rossi"],
        state_dir=indexed_archive.state,
    )
    (indexed_archive.root / "New client").mkdir()

    reopened = archive_core.open_archive_source(
        before["results"][0]["source_id"], state_dir=indexed_archive.state
    )

    assert reopened["source_verified"] is True
    assert reopened["relative_path"] == "Rossi/precedente.md"
    assert reopened["index_requires_refresh"] is True


def test_unrelated_new_client_does_not_block_selected_scope_search(
    indexed_archive: SimpleNamespace, archive_core: ModuleType
) -> None:
    (indexed_archive.root / "New client").mkdir()

    result = archive_core.search_archive(
        "cessione quote",
        scope_id=indexed_archive.scopes["Rossi"],
        state_dir=indexed_archive.state,
    )

    assert result["results"][0]["relative_path"] == "Rossi/precedente.md"
    assert result["results"][0]["verification_required"] is True
    assert result["index_requires_refresh"] is True


def test_global_search_requires_refresh_after_new_client_is_added(
    indexed_archive: SimpleNamespace, archive_core: ModuleType
) -> None:
    (indexed_archive.root / "New client").mkdir()

    with pytest.raises(archive_core.ArchiveError, match="refresh before searching"):
        archive_core.search_archive(
            "cessione quote", scope_id="all", state_dir=indexed_archive.state
        )


@pytest.mark.parametrize("operation", ["search", "open"])
def test_selected_scope_rename_still_requires_refresh(
    indexed_archive: SimpleNamespace, archive_core: ModuleType, operation: str
) -> None:
    candidates = archive_core.search_archive(
        "cessione quote",
        scope_id=indexed_archive.scopes["Rossi"],
        state_dir=indexed_archive.state,
    )
    (indexed_archive.root / "Rossi").rename(indexed_archive.root / "Renamed Rossi")
    call, kwargs = {
        "search": (
            archive_core.search_archive,
            {"query": "cessione quote", "scope_id": indexed_archive.scopes["Rossi"]},
        ),
        "open": (
            archive_core.open_archive_source,
            {"source_id": candidates["results"][0]["source_id"]},
        ),
    }[operation]

    with pytest.raises(archive_core.ArchiveError, match="refresh before"):
        call(**kwargs, state_dir=indexed_archive.state)


def test_unrelated_scope_change_does_not_allow_stale_document_bytes(
    indexed_archive: SimpleNamespace, archive_core: ModuleType
) -> None:
    candidates = archive_core.search_archive(
        "cessione quote",
        scope_id=indexed_archive.scopes["Rossi"],
        state_dir=indexed_archive.state,
    )
    (indexed_archive.root / "New client").mkdir()
    indexed_archive.source.write_text("Revised professional document")

    with pytest.raises(archive_core.SourceChangedError, match="changed after indexing"):
        archive_core.open_archive_source(
            candidates["results"][0]["source_id"], state_dir=indexed_archive.state
        )


def test_status_search_and_open_leave_database_bytes_unchanged(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    database_path = indexed_archive.state / "archive.sqlite3"
    before = hashlib.sha256(database_path.read_bytes()).hexdigest()
    candidates = archive_core.search_archive(
        "cessione quote",
        scope_id=indexed_archive.scopes["Rossi"],
        state_dir=indexed_archive.state,
    )
    archive_core.open_archive_source(
        candidates["results"][0]["source_id"],
        state_dir=indexed_archive.state,
    )
    status_result = archive_core.studio_archive_status(state_dir=indexed_archive.state)

    after = hashlib.sha256(database_path.read_bytes()).hexdigest()

    assert status_result["configured"]
    assert after == before


def test_root_files_have_a_non_overlapping_scope(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
) -> None:
    root_scope = indexed_archive.scopes["Studio"]

    result = archive_core.search_archive(
        "controllo documentale",
        scope_id=root_scope,
        state_dir=indexed_archive.state,
    )

    assert result["result_count"] == 1
    assert result["results"][0]["relative_path"] == "procedura.txt"


def test_refresh_reports_skipped_paths_and_reasons(
    tmp_path: Path,
    archive_core: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    archive_root = tmp_path / "Studio"
    client_root = archive_root / "Rossi"
    client_root.mkdir(parents=True)
    (client_root / "legacy.msg").write_text("unsupported", encoding="utf-8")
    (client_root / "large.txt").write_text("too large", encoding="utf-8")
    monkeypatch.setattr(archive_core, "MAX_FILE_BYTES", 4)
    state_dir = tmp_path / "state"
    archive_core.configure_archive(archive_root, state_dir=state_dir)

    result = archive_core.refresh_archive(state_dir=state_dir)

    assert result["scan_issue_count"] == 2
    assert result["scan_issues_truncated"] is False
    assert result["scan_issues"] == [
        {
            "scope_id": result["scopes"][0]["scope_id"],
            "relative_path": "Rossi/large.txt",
            "reason": "file_size_limit_exceeded",
            "size_bytes": 9,
        },
        {
            "scope_id": result["scopes"][0]["scope_id"],
            "relative_path": "Rossi/legacy.msg",
            "reason": "unsupported_extension",
            "size_bytes": 11,
        },
    ]


def test_pdf_search_preserves_physical_page_locator(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    fitz = _fitz_or_skip()
    archive_root = tmp_path / "Studio"
    client_root = archive_root / "Rossi"
    client_root.mkdir(parents=True)
    pdf_path = client_root / "verbale.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text(
        (72, 72),
        "Verbale assemblea: deliberata trasformazione societaria con voto unanime.",
    )
    document.save(pdf_path)
    document.close()
    state_dir = tmp_path / "state"
    archive_core.configure_archive(archive_root, state_dir=state_dir)
    archive_core.refresh_archive(state_dir=state_dir)
    scope_id = archive_core.studio_archive_status(state_dir=state_dir)["scopes"][0][
        "scope_id"
    ]
    candidates = archive_core.search_archive(
        "trasformazione societaria",
        scope_id=scope_id,
        state_dir=state_dir,
    )

    result = archive_core.open_archive_source(
        candidates["results"][0]["source_id"],
        state_dir=state_dir,
    )

    assert result["locator_kind"] == "page"
    assert result["locator_value"] == "1"
    assert result["citation"] == "Rossi/verbale.pdf, p. 1"


def test_short_pdf_exposes_partial_status_and_ocr_limitation(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    fitz = _fitz_or_skip()
    archive_root = tmp_path / "Studio"
    client_root = archive_root / "Rossi"
    client_root.mkdir(parents=True)
    pdf_path = client_root / "codice.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "VAT123")
    document.save(pdf_path)
    document.close()
    state_dir = tmp_path / "state"
    archive_core.configure_archive(archive_root, state_dir=state_dir)
    archive_core.refresh_archive(state_dir=state_dir)
    scope_id = archive_core.studio_archive_status(state_dir=state_dir)["scopes"][0][
        "scope_id"
    ]

    candidates = archive_core.search_archive(
        "VAT123",
        scope_id=scope_id,
        state_dir=state_dir,
    )
    opened = archive_core.open_archive_source(
        candidates["results"][0]["source_id"],
        state_dir=state_dir,
    )

    assert candidates["results"][0]["document_status"] == "partial"
    assert candidates["results"][0]["needs_ocr"] is True
    assert candidates["results"][0]["limitations"] == ["page_1_no_extractable_text"]
    assert opened["document_status"] == "partial"
    assert opened["needs_ocr"] is True
    assert opened["limitations"] == ["page_1_no_extractable_text"]


def test_empty_ocr_result_does_not_erase_short_native_pdf_text(
    tmp_path: Path,
    archive_core: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fitz = _fitz_or_skip()
    archive_root = tmp_path / "Studio"
    client_root = archive_root / "Rossi"
    client_root.mkdir(parents=True)
    pdf_path = client_root / "codice.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "VAT123")
    document.save(pdf_path)
    document.close()
    fake_ocr = ModuleType("vera_ocr")
    fake_ocr.extract_text_from_image_bytes = lambda *args, **kwargs: SimpleNamespace(  # type: ignore[attr-defined]
        network_used=False,
        warnings=("no_text_detected",),
        status="ok",
        text="",
    )
    monkeypatch.setitem(sys.modules, "vera_ocr", fake_ocr)
    state_dir = tmp_path / "state"
    archive_core.configure_archive(archive_root, state_dir=state_dir)
    archive_core.refresh_archive(enable_ocr=True, state_dir=state_dir)
    scope_id = archive_core.studio_archive_status(state_dir=state_dir)["scopes"][0][
        "scope_id"
    ]

    result = archive_core.search_archive(
        "VAT123",
        scope_id=scope_id,
        state_dir=state_dir,
    )

    assert result["result_count"] == 1
    assert result["results"][0]["needs_ocr"] is True
    assert "page_1_no_text_detected" in result["results"][0]["limitations"]


def test_context_fragments_each_include_their_own_citation(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    archive_root = tmp_path / "Studio"
    client_root = archive_root / "Rossi"
    client_root.mkdir(parents=True)
    lines = [f"ordinary evidence line {number}" for number in range(1, 121)]
    lines.append("unique closing evidence")
    (client_root / "long.txt").write_text("\n".join(lines), encoding="utf-8")
    state_dir = tmp_path / "state"
    archive_core.configure_archive(archive_root, state_dir=state_dir)
    archive_core.refresh_archive(state_dir=state_dir)
    scope_id = archive_core.studio_archive_status(state_dir=state_dir)["scopes"][0][
        "scope_id"
    ]
    candidates = archive_core.search_archive(
        "unique closing",
        scope_id=scope_id,
        state_dir=state_dir,
    )

    result = archive_core.open_archive_source(
        candidates["results"][0]["source_id"],
        context_chunks=1,
        state_dir=state_dir,
    )

    assert [fragment["citation"] for fragment in result["fragments"]] == [
        "Rossi/long.txt, lines 1-120",
        "Rossi/long.txt, lines 121",
    ]


@pytest.mark.parametrize("extension", ["docx", "xlsx"])
def test_refresh_isolates_malformed_office_xml_and_indexes_healthy_documents(
    tmp_path: Path, archive_core: ModuleType, extension: str
) -> None:
    from docx import Document
    from openpyxl import Workbook

    root = tmp_path / "Studio"
    client = root / "Rossi"
    client.mkdir(parents=True)
    office = client / f"broken.{extension}"
    if extension == "docx":
        Document().save(office)
        xml_member = "word/document.xml"
    else:
        workbook = Workbook()
        workbook.save(office)
        workbook.close()
        xml_member = "xl/workbook.xml"
    with zipfile.ZipFile(office) as original:
        members = {name: original.read(name) for name in original.namelist()}
    members[xml_member] = b"<broken"
    with zipfile.ZipFile(office, "w") as corrupted:
        for name, payload in members.items():
            corrupted.writestr(name, payload)
    retained_bytes = office.read_bytes()
    (client / "healthy.txt").write_text("Uniquehealthy searchable professional record")
    state = tmp_path / "state"
    archive_core.configure_archive(root, state_dir=state)

    result = archive_core.refresh_archive(state_dir=state)

    assert result["failed_files"] == 1
    assert result["document_count"] == 2
    assert office.read_bytes() == retained_bytes
    scope = result["scopes"][0]["scope_id"]
    matches = archive_core.search_archive(
        "Uniquehealthy", scope_id=scope, state_dir=state
    )
    assert len(matches["results"]) == 1


def test_office_and_email_sources_keep_structural_locators(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    from docx import Document
    from openpyxl import Workbook

    archive_root = tmp_path / "Studio"
    client_root = archive_root / "Rossi"
    client_root.mkdir(parents=True)

    document = Document()
    document.add_paragraph("Mandato professionale per assistenza societaria.")
    document.save(client_root / "mandato.docx")

    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Dati"
    worksheet.append(["Voce", "Importo"])
    worksheet.append(["Acconto imposte", 1250])
    workbook.save(client_root / "acconti.xlsx")
    workbook.close()

    message = EmailMessage()
    message["Subject"] = "Conferma assemblea"
    message["From"] = "cliente@example.invalid"
    message["To"] = "studio@example.invalid"
    message.set_content("Confermo la data della delibera assembleare.")
    (client_root / "conferma.eml").write_bytes(message.as_bytes())

    state_dir = tmp_path / "state"
    archive_core.configure_archive(archive_root, state_dir=state_dir)
    archive_core.refresh_archive(state_dir=state_dir)
    scope_id = archive_core.studio_archive_status(state_dir=state_dir)["scopes"][0][
        "scope_id"
    ]

    docx_candidates = archive_core.search_archive(
        "mandato professionale",
        scope_id=scope_id,
        state_dir=state_dir,
    )
    xlsx_candidates = archive_core.search_archive(
        "acconto imposte",
        scope_id=scope_id,
        state_dir=state_dir,
    )
    eml_candidates = archive_core.search_archive(
        "delibera assembleare",
        scope_id=scope_id,
        state_dir=state_dir,
    )
    docx_source = archive_core.open_archive_source(
        docx_candidates["results"][0]["source_id"],
        state_dir=state_dir,
    )
    xlsx_source = archive_core.open_archive_source(
        xlsx_candidates["results"][0]["source_id"],
        state_dir=state_dir,
    )
    eml_source = archive_core.open_archive_source(
        eml_candidates["results"][0]["source_id"],
        state_dir=state_dir,
    )

    assert docx_source["locator_kind"] == "paragraphs"
    assert docx_source["citation"] == "Rossi/mandato.docx, paragraphs 1"
    assert xlsx_source["locator_kind"] == "sheet"
    assert xlsx_source["locator_value"] == "Dati!rows 1-2"
    assert eml_source["locator_kind"] == "message lines"
    assert eml_source["relative_path"] == "Rossi/conferma.eml"


def test_enabling_ocr_retries_unchanged_scan_without_model_download(
    tmp_path: Path,
    archive_core: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image_module = pytest.importorskip(
        "PIL.Image",
        reason="Pillow creates the local scan fixture.",
    )
    archive_root = tmp_path / "Studio"
    client_root = archive_root / "Rossi"
    client_root.mkdir(parents=True)
    image_module.new("RGB", (120, 60), color="white").save(
        client_root / "scansione.png"
    )
    state_dir = tmp_path / "state"
    archive_core.configure_archive(archive_root, state_dir=state_dir)
    initial = archive_core.refresh_archive(
        enable_ocr=False,
        state_dir=state_dir,
    )
    calls: list[tuple[str, bool]] = []
    fake_ocr = ModuleType("vera_ocr")

    def extract_text_from_image_bytes(
        image_bytes: bytes,
        *,
        language: str,
        allow_model_download: bool,
    ) -> SimpleNamespace:
        assert image_bytes
        calls.append((language, allow_model_download))
        return SimpleNamespace(
            network_used=False,
            warnings=(),
            status="ok",
            text="Scansione locale della dichiarazione fiscale verificabile.",
        )

    fake_ocr.extract_text_from_image_bytes = extract_text_from_image_bytes  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "vera_ocr", fake_ocr)

    result = archive_core.refresh_archive(
        enable_ocr=True,
        state_dir=state_dir,
    )

    assert initial["needs_ocr_files"] == 1
    assert result["indexed_files"] == 1
    assert result["unchanged_files"] == 0
    assert result["needs_ocr_files"] == 0
    assert calls == [("it", False)]


def test_zero_chunk_document_is_named_in_all_evidence_responses(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    image_module = pytest.importorskip(
        "PIL.Image",
        reason="Pillow creates the local scan fixture.",
    )
    archive_root = tmp_path / "Studio"
    client_root = archive_root / "Rossi"
    client_root.mkdir(parents=True)
    image_module.new("RGB", (120, 60), color="white").save(
        client_root / "scansione.png"
    )
    (client_root / "nota.txt").write_text(
        "Precedente verificabile sul ravvedimento.",
        encoding="utf-8",
    )
    state_dir = tmp_path / "state"
    configured = archive_core.configure_archive(archive_root, state_dir=state_dir)
    scope_id = configured["scopes"][0]["scope_id"]

    refreshed = archive_core.refresh_archive(state_dir=state_dir)
    status = archive_core.studio_archive_status(state_dir=state_dir)
    candidates = archive_core.search_archive(
        "ravvedimento",
        scope_id=scope_id,
        state_dir=state_dir,
    )
    opened = archive_core.open_archive_source(
        candidates["results"][0]["source_id"],
        state_dir=state_dir,
    )

    expected_issue = {
        "scope_id": scope_id,
        "relative_path": "Rossi/scansione.png",
        "document_status": "partial",
        "needs_ocr": True,
        "limitations": ["ocr_disabled"],
        "chunk_count": 0,
    }
    assert refreshed["document_issue_count"] == 1
    assert refreshed["document_issues"] == [expected_issue]
    assert refreshed["document_issues_truncated"] is False
    assert status["document_issue_count"] == 1
    assert status["document_issues"] == [expected_issue]
    assert status["document_issues_truncated"] is False
    assert candidates["document_issue_count"] == 1
    assert candidates["document_issues"] == [expected_issue]
    assert candidates["document_issues_truncated"] is False
    assert opened["document_issue_count"] == 1
    assert opened["document_issues"] == [expected_issue]
    assert opened["document_issues_truncated"] is False


def test_scoped_search_and_open_hide_other_scope_issues(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    archive_root = tmp_path / "Studio"
    bianchi_root = archive_root / "Bianchi"
    rossi_root = archive_root / "Rossi"
    bianchi_root.mkdir(parents=True)
    rossi_root.mkdir()
    (bianchi_root / "nota.txt").write_text(
        "Evidenza Bianchi verificabile.",
        encoding="utf-8",
    )
    (rossi_root / "scansione.png").write_bytes(b"not-decoded-with-ocr-disabled")
    (rossi_root / "legacy.msg").write_text("unsupported", encoding="utf-8")
    state_dir = tmp_path / "state"
    configured = archive_core.configure_archive(archive_root, state_dir=state_dir)
    scopes = {
        scope["display_name"]: scope["scope_id"] for scope in configured["scopes"]
    }
    archive_core.refresh_archive(state_dir=state_dir)

    scoped = archive_core.search_archive(
        "Evidenza Bianchi",
        scope_id=scopes["Bianchi"],
        state_dir=state_dir,
    )
    opened = archive_core.open_archive_source(
        scoped["results"][0]["source_id"],
        state_dir=state_dir,
    )
    studio_wide = archive_core.search_archive(
        "Evidenza Bianchi",
        scope_id="all",
        state_dir=state_dir,
    )

    assert scoped["results"][0]["scope_id"] == scopes["Bianchi"]
    assert scoped["scan_issue_count"] == 0
    assert scoped["scan_issues"] == []
    assert scoped["document_issue_count"] == 0
    assert scoped["document_issues"] == []
    assert opened["scope_id"] == scopes["Bianchi"]
    assert opened["scan_issue_count"] == 0
    assert opened["scan_issues"] == []
    assert opened["document_issue_count"] == 0
    assert opened["document_issues"] == []
    assert studio_wide["scan_issue_count"] == 1
    assert studio_wide["scan_issues"][0]["relative_path"] == "Rossi/legacy.msg"
    assert studio_wide["document_issue_count"] == 1
    assert studio_wide["document_issues"][0]["relative_path"] == "Rossi/scansione.png"


@pytest.mark.skipif(os.name != "posix", reason="POSIX mode bits are required.")
def test_status_rejects_index_configuration_with_broad_permissions(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    archive_root = tmp_path / "Studio"
    (archive_root / "Rossi").mkdir(parents=True)
    state_dir = tmp_path / "state"
    archive_core.configure_archive(archive_root, state_dir=state_dir)
    (state_dir / "config.json").chmod(0o644)

    with pytest.raises(
        archive_core.ArchiveError,
        match="configuration must not be accessible",
    ):
        archive_core.studio_archive_status(state_dir=state_dir)


def test_symlinked_source_is_not_indexed(
    tmp_path: Path,
    archive_core: ModuleType,
) -> None:
    archive_root = tmp_path / "Studio"
    client_root = archive_root / "Rossi"
    client_root.mkdir(parents=True)
    outside = tmp_path / "outside.txt"
    outside.write_text("This file must not enter the archive index.", encoding="utf-8")
    linked = client_root / "linked.txt"
    try:
        linked.symlink_to(outside)
    except OSError:
        pytest.skip("Symbolic links are unavailable in this environment.")
    state_dir = tmp_path / "state"
    archive_core.configure_archive(archive_root, state_dir=state_dir)

    result = archive_core.refresh_archive(state_dir=state_dir)

    assert result["document_count"] == 0
    assert result["chunk_count"] == 0
    assert result["scan_issue_count"] == 1
    assert result["scan_issues"] == [
        {
            "scope_id": result["scopes"][0]["scope_id"],
            "relative_path": "Rossi/linked.txt",
            "reason": "symbolic_link_not_followed",
            "size_bytes": None,
        }
    ]


def test_mcp_verifies_same_name_imports_retry_and_continuation_in_fresh_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VERA_STUDIO_ARCHIVE_PROFILE_DIR", str(tmp_path / "profile"))
    archive = tmp_path / "Studio"
    archive.mkdir()
    state = tmp_path / "first-session"
    _mcp_tool(
        "configure_studio_archive",
        {"archive_root": str(archive), "make_studio_default": True},
        state_dir=state,
    )
    created = _mcp_tool(
        "create_studio_archive_client",
        {"legal_name": "Synthetic verification"},
        state_dir=state,
    )["structuredContent"]
    cid = created["client"]["client_id"]
    eid = _mcp_tool(
        "create_studio_client_engagement",
        {"client_id": cid, "engagement_label": "Opening-file handoff"},
        state_dir=state,
    )["structuredContent"]["engagement"]["engagement_id"]
    receipts = []
    for folder, name, content, role in [
        ("Contracts", "note.txt", "Proposed fee CHF 1800. Unsigned.", "source"),
        ("Administration", "note.txt", "EUR 1200 stated; bank proof absent.", "source"),
        ("Drafts", "handoff.md", "Derived unapproved note v1.", "support"),
        (
            "Continuation",
            "handoff.md",
            "Derived unapproved note v2; proof pending.",
            "support",
        ),
    ]:
        path = tmp_path / folder / name
        path.parent.mkdir()
        path.write_text(content, encoding="utf-8")
        arguments = {
            "client_id": cid,
            "engagement_id": eid,
            "role": role,
            "source_path": str(path),
        }
        saved = _mcp_tool("import_studio_client_document", arguments, state_dir=state)[
            "structuredContent"
        ]
        receipts.append(saved["input_receipt"])
    retry = _mcp_tool("import_studio_client_document", arguments, state_dir=state)[
        "structuredContent"
    ]
    client_root = Path(created["client_folder"]["client_root"])
    before = {
        str(path.relative_to(client_root)): path.read_bytes()
        for path in client_root.rglob("*")
        if path.is_file()
    }
    arguments = {
        "client_id": cid,
        "engagement_id": eid,
        "input_ids": [item["input_id"] for item in receipts],
        "expected_receipts": [
            {key: item[key] for key in ("input_id", "content_sha256")}
            for item in receipts
        ],
        "require_exact_input_set": True,
    }

    response = _mcp_tool(
        "verify_studio_client_inputs", arguments, state_dir=tmp_path / "fresh-session"
    )

    result = response["structuredContent"]
    assert response["isError"] is False, response
    assert result["schema_version"] == "vera.input_verification.v1"
    assert result["verified"] is True
    assert result["input_set_matches"] is True
    assert result["expected_receipts_checked"] is True
    assert result["selected_input_count"] == 4
    assert (
        result["inputs"][0]["receipt"]["original_name"]
        == result["inputs"][1]["receipt"]["original_name"]
    )
    assert result["inputs"][0]["input_id"] != result["inputs"][1]["input_id"]
    assert retry["status"] == "already_imported"
    assert retry["input_id"] == receipts[-1]["input_id"]
    assert {
        str(path.relative_to(client_root)): path.read_bytes()
        for path in client_root.rglob("*")
        if path.is_file()
    } == before

    Path(receipts[0]["path"]).write_text("Altered after import")
    blocked = _mcp_tool(
        "verify_studio_client_inputs", arguments, state_dir=tmp_path / "fresh-session"
    )
    assert blocked["isError"] is True
    assert blocked["structuredContent"]["verified"] is False
    assert blocked["structuredContent"]["inputs"][0]["status"] == "failed"
    assert blocked["structuredContent"]["inputs"][1]["status"] == "verified"
    assert Path(receipts[0]["path"]).read_text() == "Altered after import"


@pytest.mark.parametrize(
    "override",
    [
        {"input_ids": []},
        {"input_ids": ["input_" + "1" * 24] * 2},
        {"input_ids": ["../receipt.json"]},
        {"require_exact_input_set": "true"},
        {"expected_receipts": []},
        {
            "expected_receipts": [
                {"input_id": "input_" + "1" * 24, "content_sha256": "bad"}
            ]
        },
        {
            "expected_receipts": [
                {
                    "input_id": "input_" + "1" * 24,
                    "content_sha256": "0" * 64,
                    "path": "/foreign",
                }
            ]
        },
        {"client_id": "foreign"},
        {"source_path": "/foreign"},
    ],
)
def test_mcp_verification_rejects_malformed_requests_before_client_access(
    tmp_path: Path, override: dict
) -> None:
    state = tmp_path / "absent-state"
    result = _mcp_tool(
        "verify_studio_client_inputs",
        {
            "client_id": "client_" + "1" * 24,
            "engagement_id": "eng_" + "1" * 24,
            "input_ids": ["input_" + "1" * 24],
            **override,
        },
        state_dir=state,
    )
    assert result["isError"] is True
    assert not state.exists()


def test_mcp_chat_upload_access_warns_without_creating_archive_state(
    tmp_path: Path,
) -> None:
    state = tmp_path / "absent-state"
    uploads = [
        "/mnt/user-data/uploads/vera-intake-regression-journal.csv",
        "/mnt/user-data/uploads/vera-intake-regression-bank.csv",
    ]

    result = _mcp_tool(
        "check_studio_import_sources", {"source_paths": uploads}, state_dir=state
    )

    assert result["isError"] is False
    payload = result["structuredContent"]
    assert payload["ready"] is False
    assert payload["status"] == "action_required"
    assert payload["archive_records_created"] is False
    assert payload["direct_chat_attachment_import_supported"] is False
    assert [source["code"] for source in payload["sources"]] == [
        "source_not_on_device",
        "source_not_on_device",
    ]
    assert [Path(source["source_path"]) for source in payload["sources"]] == [
        Path(upload) for upload in uploads
    ]
    assert "file is in the chat" in payload["sources"][0]["message"]
    assert "Add folder" in payload["sources"][0]["next_step"]
    assert not state.exists()


@pytest.mark.parametrize("sources", [[], None, [""], ["file.csv"] * 101])
def test_mcp_invalid_source_check_does_not_create_records(
    tmp_path: Path, sources: Any
) -> None:
    state = tmp_path / "absent-state"

    result = _mcp_tool(
        "check_studio_import_sources", {"source_paths": sources}, state_dir=state
    )

    assert result["isError"] is True
    assert not state.exists()


def test_source_check_reports_all_files_without_archive_configuration(
    archive_core: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "journal.csv"
    source.write_bytes(b"description,amount\nprivate contents,100\n")
    missing = tmp_path / "bank.csv"

    def forbid_archive_access(*args, **kwargs):
        pytest.fail("File access check must not access or create Archive state")

    monkeypatch.setattr(archive_core, "_state_dir", forbid_archive_access)

    result = archive_core.check_studio_import_sources([source, missing])

    assert result["ready"] is False
    assert result["sources"][0] == {"source_path": str(source), "reachable": True}
    assert result["sources"][1]["code"] == "source_not_found"
    assert "private contents" not in json.dumps(result)
    assert sorted(tmp_path.iterdir()) == [source]


@pytest.mark.skipif(
    os.name == "nt", reason="Cloud upload paths use POSIX absolute paths"
)
def test_readable_chat_path_is_accepted_when_import_host_can_open_it(
    archive_core: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Model a cloud-hosted importer without creating a system /mnt directory."""
    backing = tmp_path / "bank.csv"
    backing.write_bytes(b"date,amount\n2026-10-01,100\n")
    upload = Path("/mnt/user-data/uploads/bank.csv")
    original_resolve = Path.resolve
    original_stat = Path.stat
    original_is_symlink = Path.is_symlink
    original_open = os.open
    monkeypatch.setattr(
        Path,
        "resolve",
        lambda path, **kw: path if path == upload else original_resolve(path, **kw),
    )
    monkeypatch.setattr(
        Path,
        "stat",
        lambda path, **kw: original_stat(backing if path == upload else path, **kw),
    )
    monkeypatch.setattr(
        Path,
        "is_symlink",
        lambda path: False if path == upload else original_is_symlink(path),
    )
    monkeypatch.setattr(
        os,
        "open",
        lambda path, flags: original_open(backing if path == upload else path, flags),
    )

    result = archive_core.check_studio_import_sources([upload])

    assert result["ready"] is True
    assert result["sources"] == [{"source_path": str(upload), "reachable": True}]


def test_source_check_observes_permission_failure_before_intake(
    archive_core: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "bank.csv"
    source.write_bytes(b"amount\n100\n")

    def deny_read(*args, **kwargs):
        raise PermissionError(errno.EACCES, "Access denied")

    monkeypatch.setattr(os, "open", deny_read)

    result = archive_core.check_studio_import_sources([source])

    assert result["ready"] is False
    assert result["sources"][0]["code"] == "source_access_denied"
    assert "permission" in result["sources"][0]["message"]


def test_reachable_csvs_import_with_archive_sha_receipts_after_access_check(
    indexed_archive: SimpleNamespace, archive_core: ModuleType, tmp_path: Path
) -> None:
    journal = tmp_path / "journal.csv"
    bank = tmp_path / "bank.csv"
    journal.write_bytes(b"date,amount\n2026-10-01,100\n")
    bank.write_bytes(b"date,amount\n2026-10-02,100\n")
    access = archive_core.check_studio_import_sources([journal, bank])
    assert access["ready"] is True
    client = archive_core.set_studio_client_identity(
        indexed_archive.scopes["Rossi"],
        legal_names=["Rossi SRL"],
        state_dir=indexed_archive.state,
    )["client"]
    engagement = archive_core.create_studio_client_engagement(
        client["client_id"], "Reachable inputs", state_dir=indexed_archive.state
    )["engagement"]

    imported = [
        archive_core.import_studio_client_document(
            client["client_id"],
            source,
            "source",
            engagement_id=engagement["engagement_id"],
            state_dir=indexed_archive.state,
        )
        for source in (journal, bank)
    ]

    assert [item["status"] for item in imported] == ["imported", "imported"]
    assert [item["input_receipt"]["sha256"] for item in imported] == [
        hashlib.sha256(journal.read_bytes()).hexdigest(),
        hashlib.sha256(bank.read_bytes()).hexdigest(),
    ]
    assert Path(imported[0]["imported_path"]).read_bytes() == journal.read_bytes()
    assert Path(imported[1]["imported_path"]).read_bytes() == bank.read_bytes()


def test_late_import_error_returns_existing_ids_without_duplicate_engagement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VERA_STUDIO_ARCHIVE_PROFILE_DIR", str(tmp_path / "profile"))
    archive = tmp_path / "Studio"
    archive.mkdir()
    state = tmp_path / "session"
    _mcp_tool(
        "configure_studio_archive", {"archive_root": str(archive)}, state_dir=state
    )
    client_id = _mcp_tool(
        "create_studio_archive_client",
        {"legal_name": "Synthetic intake"},
        state_dir=state,
    )["structuredContent"]["client"]["client_id"]
    engagement_id = _mcp_tool(
        "create_studio_client_engagement",
        {"client_id": client_id, "engagement_label": "Resume this engagement"},
        state_dir=state,
    )["structuredContent"]["engagement"]["engagement_id"]
    before = _mcp_tool(
        "list_studio_client_engagements", {"client_id": client_id}, state_dir=state
    )

    result = _mcp_tool(
        "import_studio_client_document",
        {
            "client_id": client_id,
            "engagement_id": engagement_id,
            "role": "source",
            "source_path": "/mnt/user-data/uploads/vera-intake-regression-bank.csv",
        },
        state_dir=state,
    )

    assert result["isError"] is True
    error = result["structuredContent"]["error"]
    assert error["code"] == "source_not_on_device"
    assert error["details"]["client_id"] == client_id
    assert error["details"]["engagement_id"] == engagement_id
    assert error["details"]["resume_existing_engagement"] is True
    assert (
        _mcp_tool(
            "list_studio_client_engagements", {"client_id": client_id}, state_dir=state
        )
        == before
    )


def test_source_disappearing_during_import_keeps_recovery_ids(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "bank.csv"
    source.write_bytes(b"amount\n100\n")
    client_id = archive_core.set_studio_client_identity(
        indexed_archive.scopes["Rossi"],
        legal_names=["Rossi SRL"],
        state_dir=indexed_archive.state,
    )["client"]["client_id"]
    engagement_id = archive_core.create_studio_client_engagement(
        client_id, "Source disappeared", state_dir=indexed_archive.state
    )["engagement"]["engagement_id"]

    def remove_before_copy(*args, **kwargs):
        source.unlink()
        raise FileNotFoundError(errno.ENOENT, "File disappeared", str(source))

    monkeypatch.setattr(archive_core.ledger, "import_document", remove_before_copy)

    with pytest.raises(archive_core.ArchiveError) as captured:
        archive_core.import_studio_client_document(
            client_id,
            source,
            "source",
            engagement_id=engagement_id,
            state_dir=indexed_archive.state,
        )

    assert captured.value.code == "source_not_found"
    assert captured.value.details["client_id"] == client_id
    assert captured.value.details["engagement_id"] == engagement_id


@pytest.mark.parametrize("changed", [False, True])
def test_transferred_source_check_verifies_original_bytes_without_archive_state(
    archive_core: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    changed: bool,
) -> None:
    original = b"\xef\xbb\xbfdescription,amount\r\ncommissione,5.00\r\n"
    copied = tmp_path / "bank.csv"
    copied.write_bytes(original.replace(b"5.00", b"6.00") if changed else original)

    def forbid_archive_access(*args, **kwargs):
        pytest.fail("Transfer verification must not create Archive records")

    monkeypatch.setattr(archive_core, "_state_dir", forbid_archive_access)

    result = archive_core.check_studio_import_sources(
        [copied], expected_sha256=[hashlib.sha256(original).hexdigest()]
    )

    assert result["ready"] is (not changed)
    assert result["sources"][0]["reachable"] is True
    assert result["sources"][0]["matches_expected_sha256"] is (not changed)
    assert result["sources"][0]["byte_count"] == len(original)
    assert "commissione" not in json.dumps(result)
    assert list(tmp_path.iterdir()) == [copied]


@pytest.mark.parametrize("hashes", [[], ["bad"], ["0" * 64, "1" * 64]])
def test_mcp_source_check_rejects_unbound_transfer_hashes(
    tmp_path: Path, hashes: list[str]
) -> None:
    state = tmp_path / "state"
    result = _mcp_tool(
        "check_studio_import_sources",
        {"source_paths": [str(tmp_path / "source.csv")], "expected_sha256": hashes},
        state_dir=state,
    )
    assert result["isError"] is True
    assert not state.exists()


@pytest.mark.parametrize("change_during_import", [False, True])
def test_transfer_changed_after_check_cannot_register_an_input(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    change_during_import: bool,
) -> None:
    original = b"amount\n100\n"
    source = tmp_path / "bank.csv"
    source.write_bytes(original)
    expected = hashlib.sha256(original).hexdigest()
    client_id = archive_core.set_studio_client_identity(
        indexed_archive.scopes["Rossi"],
        legal_names=["Rossi SRL"],
        state_dir=indexed_archive.state,
    )["client"]["client_id"]
    engagement_id = archive_core.create_studio_client_engagement(
        client_id,
        "Transferred inputs",
        state_dir=indexed_archive.state,
    )["engagement"]["engagement_id"]
    assert (
        archive_core.check_studio_import_sources([source], expected_sha256=[expected])[
            "ready"
        ]
        is True
    )
    before = archive_core.list_studio_client_engagements(
        client_id, state_dir=indexed_archive.state
    )
    if change_during_import:
        original_import = archive_core.ledger.import_document

        def alter_before_copy(*args, **kwargs):
            source.write_bytes(b"amount\n999\n")
            return original_import(*args, **kwargs)

        monkeypatch.setattr(archive_core.ledger, "import_document", alter_before_copy)
    else:
        source.write_bytes(b"amount\n999\n")

    with pytest.raises(archive_core.ArchiveImportSourceError) as captured:
        archive_core.import_studio_client_document(
            client_id,
            source,
            "source",
            engagement_id=engagement_id,
            expected_sha256=expected,
            state_dir=indexed_archive.state,
        )

    assert captured.value.code == "source_digest_mismatch"
    assert captured.value.details["client_id"] == client_id
    assert captured.value.details["engagement_id"] == engagement_id
    assert (
        archive_core.list_studio_client_engagements(
            client_id, state_dir=indexed_archive.state
        )
        == before
    )


def test_mcp_can_defer_chat_association_during_batch_setup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    studio = tmp_path / "studio"
    (studio / "Fictional client").mkdir(parents=True)
    state_dir = tmp_path / "state"

    def call(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        response = _mcp_tool(name, arguments, state_dir=state_dir)
        assert not response["isError"], response
        return response["structuredContent"]

    configured = call("configure_studio_archive", {"archive_root": str(studio)})
    client = call(
        "configure_studio_archive_client",
        {
            "scope_id": configured["scopes"][0]["scope_id"],
            "legal_names": ["Fictional client"],
        },
    )["client"]
    created = call(
        "create_studio_client_engagement",
        {"client_id": client["client_id"], "engagement_label": "Batch-prepared case"},
    )["engagement"]
    monkeypatch.setenv("CODEX_THREAD_ID", "11111111-1111-4111-8111-111111111111")
    result = call(
        "begin_studio_incarico",
        {
            "client_id": client["client_id"],
            "engagement_id": created["engagement_id"],
            "workflow_id": "business-planning",
            "purpose": "Prepare the requested work",
            "defer_conversation_link": True,
        },
    )
    assert result["conversation_link_status"] == "deferred"
    assert result["conversations"] == []


def test_mcp_lists_strict_local_tools(tmp_path: Path) -> None:
    response = _mcp_request(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/list",
            "params": {},
        },
        state_dir=tmp_path / "state",
    )

    tools = response["result"]["tools"]
    assert {tool["name"] for tool in tools} == {
        "get_studio_incarico",
        "begin_studio_incarico",
        "update_studio_incarico",
        "read_studio_incarico_document",
        "publish_studio_incarico_result",
        "reuse_studio_incarico_result",
        "map_studio_legacy_incarichi",
        "studio_archive_status",
        "list_studio_archive_clients",
        "resolve_studio_archive_client",
        "get_studio_client_folder",
        "create_studio_archive_client",
        "create_studio_client_engagement",
        "rename_studio_archive_project",
        "import_studio_client_document",
        "check_studio_import_sources",
        "copy_studio_client_source_folder",
        "snapshot_studio_client_folder",
        "studio_archive_google_drive_status",
        "bind_studio_client_google_drive",
        "snapshot_studio_client_google_drive",
        "get_studio_archive_organization_inventory",
        "open_studio_archive_organization_item",
        "list_studio_client_engagements",
        "verify_studio_client_inputs",
        "prepare_studio_client_workflow",
        "read_studio_run_artifact",
        "write_studio_run_artifact",
        "verify_studio_run_report",
        "start_check_entries_from_sample",
        "start_studio_client_workflow",
        "checkpoint_studio_client_workflow",
        "restore_studio_client_workflow",
        "fail_studio_client_workflow",
        "cancel_studio_client_workflow",
        "finalize_studio_client_workflow",
        "complete_studio_client_workflow",
        "close_studio_client_engagement",
        "recover_studio_client_ledger",
        "report_studio_client_retention",
        "setup_studio_archive",
        "diagnose_studio_archive_access",
        "configure_studio_archive",
        "refresh_studio_archive",
        "search_studio_archive",
        "open_studio_archive_source",
        "configure_studio_archive_client",
        "plan_studio_archive_gmail_search",
        "match_studio_archive_email",
    }
    assert all(tool["inputSchema"]["additionalProperties"] is False for tool in tools)
    tool_by_name = {tool["name"]: tool for tool in tools}
    assert (
        tool_by_name["check_studio_import_sources"]["annotations"]["readOnlyHint"]
        is True
    )
    external_tools = {
        "verify_studio_run_report",
        "bind_studio_client_google_drive",
        "snapshot_studio_client_google_drive",
        "open_studio_archive_organization_item",
    }
    assert all(
        tool["annotations"]["openWorldHint"] is (tool["name"] in external_tools)
        for tool in tools
    )
    workflow_enum = tool_by_name["prepare_studio_client_workflow"]["inputSchema"][
        "properties"
    ]["workflow_id"]["enum"]
    # Every supported workflow must be selectable through the same host schema.
    assert "lipe" in workflow_enum
    assert set(workflow_enum) == set(EXPECTED_CLIENT_WORKFLOW_IDS)
    assert (
        tool_by_name["prepare_studio_client_workflow"]["annotations"]["idempotentHint"]
        is True
    )
    handoff_schema = tool_by_name["start_check_entries_from_sample"]["inputSchema"]
    assert handoff_schema["required"] == [
        "client_id",
        "engagement_id",
        "sample_run_id",
        "support_input_ids",
    ]
    assert (
        tool_by_name["start_check_entries_from_sample"]["annotations"]["idempotentHint"]
        is True
    )
    artifact_required = tool_by_name["finalize_studio_client_workflow"]["inputSchema"][
        "properties"
    ]["artifacts"]["items"]["required"]
    assert "media_type" in artifact_required
    import_role_enum = tool_by_name["import_studio_client_document"]["inputSchema"][
        "properties"
    ]["role"]["enum"]
    assert set(import_role_enum) == {"source", "journal", "support"}
    assert (
        tool_by_name["configure_studio_archive_client"]["annotations"]["idempotentHint"]
        is False
    )
    assert (
        tool_by_name["diagnose_studio_archive_access"]["annotations"]["readOnlyHint"]
        is True
    )
    assert tool_by_name["setup_studio_archive"]["inputSchema"]["required"] == []
    assert tool_by_name["setup_studio_archive"]["annotations"]["readOnlyHint"] is False
    assert (
        tool_by_name["setup_studio_archive"]["annotations"]["idempotentHint"] is False
    )


def test_mcp_client_list_returns_guided_setup_when_archive_is_not_configured(
    tmp_path: Path,
) -> None:
    # Arrange
    state_dir = tmp_path / "absent-state"

    # Act
    result = _mcp_tool(
        "list_studio_archive_clients",
        {},
        state_dir=state_dir,
    )

    # Assert
    assert result["isError"] is False
    assert result["structuredContent"]["configured"] is False
    assert result["structuredContent"]["setup_required"] is True
    assert result["structuredContent"]["guided_setup"]["tool_name"] == (
        "setup_studio_archive"
    )
    assert not state_dir.exists()


@pytest.mark.parametrize("primary_format", [None, "md"])
def test_public_mcp_publishes_retries_opens_and_reuses_a_named_result(
    tmp_path, primary_format
):
    studio = tmp_path / "Studio"
    (studio / "Project").mkdir(parents=True)
    state_dir = tmp_path / "state"

    def call(name, arguments):
        response = _mcp_tool(name, arguments, state_dir=state_dir)
        assert not response["isError"], response
        return response["structuredContent"]

    configured = call("configure_studio_archive", {"archive_root": str(studio)})
    cid = call(
        "configure_studio_archive_client",
        {
            "scope_id": configured["scopes"][0]["scope_id"],
            "legal_names": ["Synthetic project"],
        },
    )["client"]["client_id"]
    eid = call(
        "create_studio_client_engagement",
        {
            "client_id": cid,
            "engagement_label": "Original assignment",
        },
    )["engagement"]["engagement_id"]
    scope = {"client_id": cid, "engagement_id": eid}
    bound = call(
        "begin_studio_incarico",
        {
            **scope,
            "workflow_id": "trasformazione",
            "purpose": "Prepare the requested work",
        },
    )
    source = Path(bound["working_directory"]) / "Result.md"
    source.write_text("Issued synthetic result", encoding="utf-8")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    request = {
        **scope,
        "entry_key": "report",
        "label": "Report",
        "files": [{"format": "md", "source_path": str(source), "sha256": digest}],
        "expected_revision": 0,
        "idempotency_key": "original-publication",
    }

    if primary_format is not None:
        request["primary_format"] = primary_format
    issued = call("publish_studio_incarico_result", request)
    assert issued["issued"].get("primary_format") == primary_format
    repeated = call("publish_studio_incarico_result", request)
    overview = call("get_studio_incarico", scope)
    reference = {"entry_key": "report", "revision": 1, "format": "md"}
    opened = call("read_studio_incarico_document", {**scope, "reference": reference})
    destination = call(
        "create_studio_client_engagement",
        {
            "client_id": cid,
            "engagement_label": "Different assignment",
        },
    )["engagement"]["engagement_id"]
    origin = {
        **scope,
        "revision": issued["issued"]["content_sha256"],
        "reference": reference,
        "label": "Report",
        "sha256": digest,
    }
    received = call(
        "reuse_studio_incarico_result",
        {
            "client_id": cid,
            "engagement_id": destination,
            "origin": origin,
            "role": "source",
        },
    )

    assert repeated["reused"] and repeated["current_revision"] == 1
    assert overview["documents"] == []
    assert len(overview["deliverables"]) == 1
    assert opened["preview"] == "Issued synthetic result"
    assert received["receipt"]["origin"] == origin
    assert Path(received["receipt"]["path"]).read_bytes() == source.read_bytes()


def test_mcp_diagnoses_archive_access_without_returning_private_path(
    tmp_path: Path,
) -> None:
    # Arrange
    archive_root = tmp_path / "Shared Studio"
    (archive_root / "Rossi").mkdir(parents=True)
    state_dir = tmp_path / "private-state"

    # Act
    result = _mcp_tool(
        "diagnose_studio_archive_access",
        {"archive_root": str(archive_root)},
        state_dir=state_dir,
    )

    # Assert
    assert result["isError"] is False
    assert result["structuredContent"]["root_listing"] == "readable"
    assert result["structuredContent"]["private_path_returned"] is False
    assert str(archive_root) not in json.dumps(result["structuredContent"])
    assert not state_dir.exists()


@pytest.mark.skipif(os.name == "nt", reason="UNC is native absolute syntax on Windows.")
def test_mcp_returns_path_safe_unc_mount_diagnostic(tmp_path: Path) -> None:
    # Arrange
    private_unc_path = r"\\server\share\CLIENTI"

    # Act
    result = _mcp_tool(
        "diagnose_studio_archive_access",
        {"archive_root": private_unc_path},
        state_dir=tmp_path / "private-state",
    )

    # Assert
    assert result["isError"] is True
    error = result["structuredContent"]["error"]
    assert error["code"] == "archive_unc_requires_local_mount"
    assert error["details"]["path_kind"] == "unc_share"
    assert error["details"]["recommended_action"] == "mount_share_locally"
    assert private_unc_path not in json.dumps(result)


def test_mcp_rejects_finalize_artifact_without_media_type(tmp_path: Path) -> None:
    result = _mcp_tool(
        "finalize_studio_client_workflow",
        {
            "client_id": "client_111111111111111111111111",
            "engagement_id": "eng_222222222222222222222222",
            "run_id": "run_333333333333333333333333",
            "artifacts": [
                {
                    "artifact_id": "review.result",
                    "path": "result.txt",
                    "purpose": "Present the result for professional review.",
                    "audience": "review",
                }
            ],
        },
        state_dir=tmp_path / "state",
    )

    assert result["isError"] is True
    assert "artifact media_type" in result["structuredContent"]["error"]["message"]


def test_mcp_large_artifact_declaration_reaches_worker_intact(tmp_path: Path) -> None:
    component = tmp_path / "studio-archive"
    (component / "mcp").mkdir(parents=True)
    (component / "scripts").mkdir()
    (component / ".codex-plugin").mkdir()
    shutil.copy2(
        COMPONENT_ROOT / ".codex-plugin/plugin.json",
        component / ".codex-plugin/plugin.json",
    )
    server = component / "mcp/server.cjs"
    shutil.copytree(COMPONENT_ROOT / "mcp", component / "mcp", dirs_exist_ok=True)
    (component / "scripts/studio_archive.py").write_text(
        "import json, sys\n"
        "if '--artifacts-stdin' in sys.argv:\n"
        "    artifacts = json.load(sys.stdin)\n"
        "else:\n"
        "    artifacts = json.loads(sys.argv[sys.argv.index('--artifacts-json') + 1])\n"
        "print(json.dumps({'artifacts': artifacts}))\n"
    )
    artifacts = [
        {
            "artifact_id": f"document_{index}",
            "path": f"document_{index}.pdf",
            "purpose": "Retained professional output. " * 10,
            "audience": "review",
            "media_type": "application/pdf",
        }
        for index in range(10000)
    ]
    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "finalize_studio_client_workflow",
            "arguments": {
                "client_id": "client_" + "1" * 24,
                "engagement_id": "eng_" + "2" * 24,
                "run_id": "run_" + "3" * 24,
                "artifacts": artifacts,
            },
        },
    }

    completed = subprocess.run(
        [_node_executable(), str(server), "--stdio"],
        env={**os.environ, "VERA_STUDIO_ARCHIVE_PYTHON": sys.executable},
        input=json.dumps(request) + "\n",
        text=True,
        capture_output=True,
        check=True,
        timeout=30,
    )

    result = json.loads(completed.stdout)["result"]
    assert result.get("isError") is not True, result
    assert result["structuredContent"]["artifacts"] == artifacts


def test_mcp_rejects_non_object_json_request(tmp_path: Path) -> None:
    environment = os.environ.copy()
    environment["VERA_STUDIO_ARCHIVE_PYTHON"] = sys.executable
    environment["VERA_STUDIO_ARCHIVE_STATE_DIR"] = str(tmp_path / "state")

    completed = subprocess.run(
        [_node_executable(), str(MCP_SERVER_PATH), "--stdio"],
        cwd=COMPONENT_ROOT,
        env=environment,
        input="null\n",
        text=True,
        capture_output=True,
        check=True,
        timeout=30,
    )

    response = json.loads(completed.stdout)
    assert response == {
        "jsonrpc": "2.0",
        "id": None,
        "error": {"code": -32600, "message": "invalid request"},
    }


def test_mcp_configure_refresh_search_and_open(tmp_path: Path) -> None:
    archive_root = tmp_path / "Shared Studio"
    client_root = archive_root / "Rossi"
    client_root.mkdir(parents=True)
    (client_root / "memo.txt").write_text(
        "Precedente verificato sulla cessione di partecipazioni.",
        encoding="utf-8",
    )
    state_dir = tmp_path / "Fabio private"
    configure = _mcp_tool(
        "configure_studio_archive",
        {"archive_root": str(archive_root)},
        state_dir=state_dir,
    )
    scope_id = configure["structuredContent"]["scopes"][0]["scope_id"]
    registration = _mcp_tool(
        "configure_studio_archive_client",
        {"scope_id": scope_id, "legal_names": ["Rossi SRL"]},
        state_dir=state_dir,
    )
    client_id = registration["structuredContent"]["client"]["client_id"]
    refresh = _mcp_tool(
        "refresh_studio_archive",
        {},
        state_dir=state_dir,
    )
    client_folder = _mcp_tool(
        "get_studio_client_folder",
        {"client_id": client_id},
        state_dir=state_dir,
    )
    search = _mcp_tool(
        "search_studio_archive",
        {"query": "cessione partecipazioni", "scope_id": scope_id},
        state_dir=state_dir,
    )
    source_id = search["structuredContent"]["results"][0]["source_id"]

    result = _mcp_tool(
        "open_studio_archive_source",
        {"source_id": source_id},
        state_dir=state_dir,
    )

    assert configure["isError"] is False
    assert refresh["structuredContent"]["document_count"] == 1
    assert client_folder["structuredContent"]["client_folder"]["client_root"] == str(
        client_root
    )
    assert client_folder["structuredContent"]["source_archive_mutated"] is False
    assert search["structuredContent"]["result_count"] == 1
    assert result["isError"] is False
    assert result["structuredContent"]["source_verified"] is True
    assert result["structuredContent"]["citation"] == "Rossi/memo.txt, lines 1"


@pytest.mark.parametrize(
    "workflow_id", ["financial-analysis", "lipe", "contenzioso-tributario"]
)
def test_mcp_executes_the_customer_folder_lifecycle_end_to_end(
    tmp_path: Path, workflow_id: str
) -> None:
    archive_root = tmp_path / "Shared Studio"
    client_root = archive_root / "Rossi"
    client_root.mkdir(parents=True)
    state_dir = tmp_path / "private-state"
    configured = _mcp_tool(
        "configure_studio_archive",
        {"archive_root": str(archive_root)},
        state_dir=state_dir,
    )
    scope_id = configured["structuredContent"]["scopes"][0]["scope_id"]
    registered = _mcp_tool(
        "configure_studio_archive_client",
        {"scope_id": scope_id, "legal_names": ["Rossi SRL"]},
        state_dir=state_dir,
    )
    client_id = registered["structuredContent"]["client"]["client_id"]
    created = _mcp_tool(
        "create_studio_client_engagement",
        {"client_id": client_id, "engagement_label": "2026 review"},
        state_dir=state_dir,
    )
    engagement_id = created["structuredContent"]["engagement"]["engagement_id"]
    source = tmp_path / "received-journal.txt"
    source.write_text("Reviewed journal evidence\n", encoding="utf-8")
    imported = _mcp_tool(
        "import_studio_client_document",
        {
            "client_id": client_id,
            "engagement_id": engagement_id,
            "source_path": str(source),
            "role": "journal",
        },
        state_dir=state_dir,
    )
    prepared = _mcp_tool(
        "prepare_studio_client_workflow",
        {
            "engagement_id": engagement_id,
            "workflow_id": workflow_id,
            "input_ids": [imported["structuredContent"]["input_id"]],
            "purpose": "Prepare the reviewed client workflow.",
            "idempotency_key": "mcp-lifecycle",
        },
        state_dir=state_dir,
    )
    run_id = prepared["structuredContent"]["run"]["run_id"]
    started = _mcp_tool(
        "start_studio_client_workflow",
        {
            "client_id": client_id,
            "engagement_id": engagement_id,
            "run_id": run_id,
        },
        state_dir=state_dir,
    )
    output_dir = Path(prepared["structuredContent"]["client_engagement"]["output_dir"])
    saved = _mcp_tool(
        "write_studio_run_artifact",
        {
            "client_id": client_id,
            "engagement_id": engagement_id,
            "run_id": run_id,
            "name": "result.txt",
            "content": "--authored text must remain data\n",
        },
        state_dir=state_dir,
    )
    assert saved["isError"] is False
    assert saved["structuredContent"]["run_id"] == run_id
    assert (
        Path(saved["structuredContent"]["path"]).read_text()
        == "--authored text must remain data\n"
    )
    disclosures = write_no_model_report(output_dir, workflow_id, run_id)
    finalized = _mcp_tool(
        "finalize_studio_client_workflow",
        {
            "client_id": client_id,
            "engagement_id": engagement_id,
            "run_id": run_id,
            "artifacts": [
                *disclosures,
                {
                    "artifact_id": "review.result",
                    "path": "authored/result.txt",
                    "purpose": "Present the result for professional review.",
                    "audience": "review",
                    "media_type": "text/plain",
                },
            ],
        },
        state_dir=state_dir,
    )
    completed = _mcp_tool(
        "complete_studio_client_workflow",
        {
            "client_id": client_id,
            "engagement_id": engagement_id,
            "run_id": run_id,
        },
        state_dir=state_dir,
    )
    recovered = _mcp_tool(
        "recover_studio_client_ledger",
        {},
        state_dir=state_dir,
    )
    retention = _mcp_tool(
        "report_studio_client_retention",
        {"client_id": client_id, "older_than_days": 0},
        state_dir=state_dir,
    )

    assert started["structuredContent"]["status"] == "running"
    assert finalized["structuredContent"]["status"] == "ready_for_review"
    assert completed["structuredContent"]["status"] == "completed"
    assert recovered["structuredContent"]["run_count"] == 1
    assert retention["structuredContent"]["runs"][0]["retention_candidate"] is True


def test_mcp_starts_check_entries_from_a_completed_sample_without_internal_references(
    tmp_path: Path,
) -> None:
    # Arrange: create one client engagement with a closed Journal Sampling run.
    archive_root = tmp_path / "Shared Studio"
    (archive_root / "Zecca").mkdir(parents=True)
    state_dir = tmp_path / "private-state"
    configured = _mcp_tool(
        "configure_studio_archive",
        {"archive_root": str(archive_root)},
        state_dir=state_dir,
    )
    scope_id = configured["structuredContent"]["scopes"][0]["scope_id"]
    registered = _mcp_tool(
        "configure_studio_archive_client",
        {"scope_id": scope_id, "legal_names": ["Zecca SPA"]},
        state_dir=state_dir,
    )
    client_id = registered["structuredContent"]["client"]["client_id"]
    created = _mcp_tool(
        "create_studio_client_engagement",
        {"client_id": client_id, "engagement_label": "2026 sample checks"},
        state_dir=state_dir,
    )
    engagement_id = created["structuredContent"]["engagement"]["engagement_id"]
    _mcp_tool(
        "begin_studio_incarico",
        {
            "client_id": client_id,
            "engagement_id": engagement_id,
            "workflow_id": "check-entries",
            "purpose": "Check the selected journal sample",
        },
        state_dir=state_dir,
    )
    journal_source = tmp_path / "journal.csv"
    journal_source.write_text("date,amount\n2026-01-01,100\n", encoding="utf-8")
    journal_import = _mcp_tool(
        "import_studio_client_document",
        {
            "client_id": client_id,
            "engagement_id": engagement_id,
            "source_path": str(journal_source),
            "role": "journal",
        },
        state_dir=state_dir,
    )
    sampling = _mcp_tool(
        "prepare_studio_client_workflow",
        {
            "engagement_id": engagement_id,
            "workflow_id": "journal-sampling",
            "input_ids": [journal_import["structuredContent"]["input_id"]],
            "idempotency_key": "sampling-handoff",
        },
        state_dir=state_dir,
    )
    sample_run_id = sampling["structuredContent"]["run"]["run_id"]
    _mcp_tool(
        "start_studio_client_workflow",
        {
            "client_id": client_id,
            "engagement_id": engagement_id,
            "run_id": sample_run_id,
        },
        state_dir=state_dir,
    )
    output_dir = Path(sampling["structuredContent"]["client_engagement"]["output_dir"])
    handoff_artifacts = [
        (
            "normalization/normalized_journal.csv",
            "prepared.normalized_journal",
            "text/csv",
        ),
        (
            "normalization/normalization_diagnostics.json",
            "internal.normalization_diagnostics",
            "application/json",
        ),
        (
            "normalization/normalization_recipe.json",
            "internal.normalization_recipe",
            "application/json",
        ),
        (
            "normalization/suggested_recipe.json",
            "internal.suggested_recipe",
            "application/json",
        ),
        (
            "normalization/reviewed_decisions.json",
            "internal.reviewed_decisions",
            "application/json",
        ),
        (
            "normalization/assurance_gates.json",
            "internal.assurance_gates",
            "application/json",
        ),
        (
            "normalization/assurance_envelope.json",
            "internal.assurance_envelope",
            "application/json",
        ),
        (
            "normalization/qualification_review_payload.json",
            "internal.qualification_review_payload",
            "application/json",
        ),
        (
            "sample/journal_sample.csv",
            "prepared.journal_sample_csv",
            "text/csv",
        ),
    ]
    declarations = []
    for relative_path, artifact_id, media_type in handoff_artifacts:
        artifact_path = output_dir / relative_path
        artifact_path.parent.mkdir(parents=True, exist_ok=True)
        artifact_path.write_text("value\n", encoding="utf-8")
        declarations.append(
            {
                "artifact_id": artifact_id,
                "path": relative_path,
                "purpose": f"Preserve {relative_path} for the workflow handoff.",
                "audience": "internal",
                "media_type": media_type,
            }
        )
    _mcp_tool(
        "finalize_studio_client_workflow",
        {
            "client_id": client_id,
            "engagement_id": engagement_id,
            "run_id": sample_run_id,
            "artifacts": declarations
            + write_no_model_report(output_dir, "journal-sampling", sample_run_id),
        },
        state_dir=state_dir,
    )
    _mcp_tool(
        "complete_studio_client_workflow",
        {
            "client_id": client_id,
            "engagement_id": engagement_id,
            "run_id": sample_run_id,
        },
        state_dir=state_dir,
    )
    support_source = tmp_path / "returned-invoices.pdf"
    support_source.write_bytes(b"%PDF-1.4\nreturned support\n%%EOF\n")
    support_import = _mcp_tool(
        "import_studio_client_document",
        {
            "client_id": client_id,
            "engagement_id": engagement_id,
            "source_path": str(support_source),
            "role": "support",
        },
        state_dir=state_dir,
    )
    support_input_id = support_import["structuredContent"]["input_id"]
    handoff_arguments = {
        "client_id": client_id,
        "engagement_id": engagement_id,
        "sample_run_id": sample_run_id,
        "support_input_ids": [support_input_id],
        "idempotency_key": "returned-invoices-batch",
    }
    normalized_output = output_dir / "normalization" / "normalized_journal.csv"
    normalized_bytes = normalized_output.read_bytes()
    normalized_output.write_bytes(normalized_bytes + b"changed\n")
    rejected = _mcp_tool(
        "start_check_entries_from_sample",
        handoff_arguments,
        state_dir=state_dir,
    )
    normalized_output.write_bytes(normalized_bytes)

    # Act: the public tool receives no internal filenames or artifact references.
    started = _mcp_tool(
        "start_check_entries_from_sample",
        handoff_arguments,
        state_dir=state_dir,
    )

    # Assert: Check Entries is running with the support receipt and nine resolved bindings.
    content = started["structuredContent"]
    bindings = content["input_manifest"]["inputs"]
    assert rejected["isError"] is True
    assert "artifact" in rejected["content"][0]["text"].lower()
    assert content["status"] == "running"
    assert content["run"]["workflow_id"] == "check-entries"
    assert content["sample_run_id"] == sample_run_id
    assert [item["binding_id"] for item in bindings if item["kind"] == "import"] == [
        support_input_id
    ]
    assert sum(item["kind"] == "upstream_artifact" for item in bindings) == 9
    assert {
        item["upstream_run_id"]
        for item in bindings
        if item["kind"] == "upstream_artifact"
    } == {sample_run_id}


def test_mcp_configures_plans_and_matches_client_scoped_gmail(tmp_path: Path) -> None:
    archive_root = tmp_path / "Shared Studio"
    (archive_root / "Rossi").mkdir(parents=True)
    state_dir = tmp_path / "Fabio private"
    configured = _mcp_tool(
        "configure_studio_archive",
        {"archive_root": str(archive_root)},
        state_dir=state_dir,
    )
    scope_id = configured["structuredContent"]["scopes"][0]["scope_id"]
    client = _mcp_tool(
        "configure_studio_archive_client",
        {
            "scope_id": scope_id,
            "email_addresses": ["amministrazione@rossi.it"],
            "legal_names": ["Rossi SRL"],
            "tax_identifiers": ["01234567890"],
        },
        state_dir=state_dir,
    )
    plan = _mcp_tool(
        "plan_studio_archive_gmail_search",
        {"scope_id": scope_id, "topic": "rateazione INPS"},
        state_dir=state_dir,
    )

    result = _mcp_tool(
        "match_studio_archive_email",
        {
            "header_addresses": ["Rossi <amministrazione@rossi.it>"],
            "headers_complete": True,
            "expected_scope_id": scope_id,
        },
        state_dir=state_dir,
    )

    assert client["isError"] is False
    assert client["structuredContent"]["gmail_credentials_stored"] is False
    assert plan["structuredContent"]["connector"] == "gmail"
    assert plan["structuredContent"]["gmail_connector_called"] is False
    assert result["isError"] is False
    assert result["structuredContent"]["routing_status"] == "exact"
    assert result["structuredContent"]["may_use_in_scoped_answer"] is True


def test_mcp_recovers_client_profile_after_folder_rename(tmp_path: Path) -> None:
    archive_root = tmp_path / "Shared Studio"
    original_folder = archive_root / "Rossi"
    original_folder.mkdir(parents=True)
    state_dir = tmp_path / "Fabio private"
    configured = _mcp_tool(
        "configure_studio_archive",
        {"archive_root": str(archive_root)},
        state_dir=state_dir,
    )
    original_scope_id = configured["structuredContent"]["scopes"][0]["scope_id"]
    registered = _mcp_tool(
        "configure_studio_archive_client",
        {
            "scope_id": original_scope_id,
            "email_addresses": ["amministrazione@rossi.it"],
        },
        state_dir=state_dir,
    )
    original_folder.rename(archive_root / "Rossi Nuovo")
    refreshed = _mcp_tool(
        "refresh_studio_archive",
        {},
        state_dir=state_dir,
    )
    renamed_scope_id = refreshed["structuredContent"]["scopes"][0]["scope_id"]

    profiles = _mcp_tool(
        "list_studio_archive_clients",
        {},
        state_dir=state_dir,
    )
    plan = _mcp_tool(
        "plan_studio_archive_gmail_search",
        {"scope_id": renamed_scope_id},
        state_dir=state_dir,
    )

    assert profiles["structuredContent"]["orphaned_profile_count"] == 0
    recovered = profiles["structuredContent"]["clients"][0]
    assert recovered["scope_id"] == renamed_scope_id
    assert (
        recovered["client_id"] == registered["structuredContent"]["client"]["client_id"]
    )
    assert recovered["identity_counts"]["email_addresses"] == 1
    assert "email_addresses" not in recovered
    assert "amministrazione@rossi.it" not in json.dumps(profiles["structuredContent"])
    assert plan["structuredContent"]["profile_status"] == "configured"


def test_mcp_rejects_gmail_credentials_without_writing_them(tmp_path: Path) -> None:
    archive_root = tmp_path / "Shared Studio"
    (archive_root / "Rossi").mkdir(parents=True)
    state_dir = tmp_path / "Fabio private"
    configured = _mcp_tool(
        "configure_studio_archive",
        {"archive_root": str(archive_root)},
        state_dir=state_dir,
    )
    scope_id = configured["structuredContent"]["scopes"][0]["scope_id"]

    result = _mcp_tool(
        "configure_studio_archive_client",
        {
            "scope_id": scope_id,
            "email_addresses": ["amministrazione@rossi.it"],
            "password": "must-not-be-stored",
        },
        state_dir=state_dir,
    )

    assert result["isError"] is True
    assert (
        "Unknown tool argument: password"
        in result["structuredContent"]["error"]["message"]
    )
    assert not (state_dir / "client-identities.json").exists()


def test_vera_registers_archive_as_embedded_workflow() -> None:
    components = json.loads(
        (ROOT / "plugins" / "vera" / "components.json").read_text(encoding="utf-8")
    )
    vera_mcp = json.loads(
        (ROOT / "plugins" / "vera" / "mcp-services.json").read_text(encoding="utf-8")
    )
    manifest = json.loads(
        (ROOT / "plugins" / "vera" / ".codex-plugin" / "plugin.json").read_text(
            encoding="utf-8"
        )
    )

    assert "studio-archive" in components["plugins"]
    assert "studio-archive" not in components["workflow_roles"]
    assert vera_mcp["mcpServers"]["veraStudioArchive"]["args"][-1] == "studio-archive"
    assert (
        ROOT / "plugins" / "vera" / "skills" / "studio-archive" / "SKILL.md"
    ).is_file()


def test_another_session_cannot_reconfigure_existing_state(
    archive_core: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(archive_core.SESSION_ENV, "original-session")
    root_a = tmp_path / "client-a"
    root_b = tmp_path / "client-b"
    root_a.mkdir()
    root_b.mkdir()
    state = tmp_path / "state"
    archive_core.configure_archive(root_a, state_dir=state)
    script = (
        "import sys; from pathlib import Path; "
        "sys.path.insert(0, sys.argv[1]); import archive_core; "
        "archive_core.configure_archive(Path(sys.argv[2]), state_dir=Path(sys.argv[3]))"
    )

    contender = subprocess.run(
        [
            sys.executable,
            "-c",
            script,
            str(ARCHIVE_CORE_PATH.parent),
            str(root_b),
            str(state),
        ],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, archive_core.SESSION_ENV: "different-session"},
        timeout=15,
    )

    assert contender.returncode != 0
    assert "configuration changed during this run" in contender.stderr
    assert archive_core._load_config(state).archive_root == root_a


def test_out_of_band_config_change_rejected_before_read_or_reconfigure(
    archive_core: ModuleType,
    tmp_path: Path,
) -> None:
    root_a = tmp_path / "client-a"
    root_b = tmp_path / "client-b"
    root_a.mkdir()
    root_b.mkdir()
    state = tmp_path / "state"
    archive_core.configure_archive(root_a, state_dir=state)
    config_path = state / "config.json"
    payload = json.loads(config_path.read_text())
    payload["archive_root"] = str(root_b)
    config_path.write_text(json.dumps(payload))

    with pytest.raises(
        archive_core.ArchiveError, match="configuration changed during this run"
    ):
        archive_core._load_config(state)
    with pytest.raises(
        archive_core.ArchiveError, match="configuration changed during this run"
    ):
        archive_core.configure_archive(root_a, state_dir=state)
    assert json.loads(config_path.read_text())["archive_root"] == str(root_b)


def test_default_state_is_isolated_per_session(
    archive_core: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(archive_core.STATE_ENV, raising=False)
    monkeypatch.setenv(archive_core.SESSION_ENV, "run-a")
    state_a = archive_core._state_dir()
    monkeypatch.setenv(archive_core.SESSION_ENV, "run-b")
    state_b = archive_core._state_dir()

    assert state_a != state_b
    assert state_a.parent == state_b.parent
    assert state_a.parent.name == "sessions"


def test_other_session_cannot_adopt_state_between_commands(
    archive_core: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = tmp_path / "client"
    root.mkdir()
    state = tmp_path / "state"
    script = (
        "import sys; from pathlib import Path; "
        "sys.path.insert(0, sys.argv[1]); import archive_core; "
        "archive_core.configure_archive(Path(sys.argv[2]), state_dir=Path(sys.argv[3]))"
    )
    environment = {**os.environ, archive_core.SESSION_ENV: "original-session"}
    subprocess.run(
        [
            sys.executable,
            "-c",
            script,
            str(ARCHIVE_CORE_PATH.parent),
            str(root),
            str(state),
        ],
        env=environment,
        capture_output=True,
        text=True,
        check=True,
    )
    monkeypatch.setenv(archive_core.SESSION_ENV, "different-session")

    with pytest.raises(
        archive_core.ArchiveError, match="configuration changed during this run"
    ):
        archive_core._load_config(state)
    with pytest.raises(
        archive_core.ArchiveError, match="configuration changed during this run"
    ):
        archive_core.configure_archive(root, state_dir=state)


def test_configuration_change_during_operation_fails_at_return(
    archive_core: ModuleType,
    indexed_archive: SimpleNamespace,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = archive_core._current_scope_view
    config_path = indexed_archive.state / "config.json"

    def replace_after_read(config: Any) -> Any:
        payload = json.loads(config_path.read_text())
        payload["configured_at"] = "changed outside the locking protocol"
        config_path.write_text(json.dumps(payload))
        return original(config)

    monkeypatch.setattr(archive_core, "_current_scope_view", replace_after_read)

    with pytest.raises(
        archive_core.ArchiveError, match="configuration changed during this run"
    ):
        archive_core.studio_archive_status(state_dir=indexed_archive.state)


def test_negotiation_round_retains_delivery_and_starts_a_separate_successor(
    indexed_archive: SimpleNamespace, archive_core: ModuleType
) -> None:
    from tests.plugins.test_lucia_negotiation import (
        prepare,
        render_positions,
        scaffold,
        tracked_document,
        verify_delivery,
    )

    registered = archive_core.set_studio_client_identity(
        indexed_archive.scopes["Rossi"],
        legal_names=["Rossi SRL"],
        state_dir=indexed_archive.state,
    )
    client = registered["client"]["client_id"]
    engagement = archive_core.create_studio_client_engagement(
        client,
        "Synthetic negotiation",
        state_dir=indexed_archive.state,
    )["engagement"]["engagement_id"]
    original = tracked_document(indexed_archive.root.parent)
    imported = archive_core.import_studio_client_document(
        client,
        original,
        "source",
        engagement_id=engagement,
        state_dir=indexed_archive.state,
    )
    prepared = archive_core.prepare_studio_client_workflow(
        engagement,
        "posizioni-negoziali",
        input_ids=[imported["input_id"]],
        state_dir=indexed_archive.state,
    )
    run_id = prepared["run"]["run_id"]
    archive_core.start_studio_client_workflow(
        client, engagement, run_id, state_dir=indexed_archive.state
    )
    output = Path(prepared["client_engagement"]["output_dir"])
    run = output / "word-review"
    prepare(
        run,
        [Path(imported["imported_path"])],
        "revisione-documentale",
        ["Synthetic negotiation"],
    )
    review_path = scaffold(run, "D001")
    review = json.loads(review_path.read_text(encoding="utf-8"))
    review["context"].update(
        {
            k: "Synthetic; professional review pending"
            for k in review["context"]
            if k != "assumptions"
        }
    )
    review["context"]["language"] = "it"
    inventory = json.loads(
        (run / "negotiation-inventory.json").read_text(encoding="utf-8")
    )
    review["other_changes"] = [
        {
            "change_id": c["id"],
            "reason": "Full record retained; substantive assessment pending.",
        }
        for c in inventory["changes"]
    ]
    review["comment_reviews"] = [
        {
            "comment_id": c["id"],
            "analysis": "Retained comment; substantive assessment pending.",
            "position_ids": [],
        }
        for c in inventory["comments"]
    ]
    review_path.write_text(json.dumps(review), encoding="utf-8")
    render_positions(run, review_path, "Vera")
    assert verify_delivery(run)["valid"] is True
    artifacts = [
        {
            "artifact_id": f"negotiation-{i}",
            "path": p.relative_to(output).as_posix(),
            "purpose": "Retain exact negotiation round evidence and review",
            "audience": "internal",
            "media_type": "application/octet-stream",
        }
        for i, p in enumerate(sorted(run.rglob("*")))
        if p.is_file()
    ]
    archive_core.finalize_studio_client_workflow(
        client,
        engagement,
        run_id,
        [*write_no_model_report(output, "posizioni-negoziali", run_id), *artifacts],
        state_dir=indexed_archive.state,
    )
    archive_core.complete_studio_client_workflow(
        client, engagement, run_id, state_dir=indexed_archive.state
    )
    sealed = {
        p.relative_to(output).as_posix(): p.read_bytes()
        for p in output.rglob("*")
        if p.is_file()
    }
    snapshot = next(
        a for a in artifacts if a["path"] == "word-review/negotiation-reviewed.json"
    )
    successor = archive_core.prepare_studio_client_workflow(
        engagement,
        "posizioni-negoziali",
        input_ids=[imported["input_id"]],
        upstream_artifacts=[
            {
                "role": "prior-negotiation",
                "run_id": run_id,
                "artifact_id": snapshot["artifact_id"],
            }
        ],
        state_dir=indexed_archive.state,
    )
    assert successor["run"]["run_id"] != run_id
    assert Path(successor["client_engagement"]["output_dir"]) != output
    assert (
        prepared["run"]["workflow_version"]
        == json.loads(
            (ROOT / "plugins/vera/.codex-plugin/plugin.json").read_text(
                encoding="utf-8"
            )
        )["version"]
    )
    assert sealed == {
        p.relative_to(output).as_posix(): p.read_bytes()
        for p in output.rglob("*")
        if p.is_file()
    }
    assert original.read_bytes() == Path(imported["imported_path"]).read_bytes()


@pytest.mark.parametrize("separate_incarico", [False, True])
def test_tax_litigation_reuses_sealed_intake_in_a_distinct_resumable_archive_run(
    indexed_archive: SimpleNamespace, archive_core: ModuleType, separate_incarico: bool
) -> None:
    """Exercise Archive, real evidence helpers, open filing proof and finalization."""
    registered = archive_core.set_studio_client_identity(
        indexed_archive.scopes["Rossi"],
        legal_names=["Rossi SRL"],
        state_dir=indexed_archive.state,
    )
    client_id = registered["client"]["client_id"]
    engagement = archive_core.create_studio_client_engagement(
        client_id,
        "Synthetic tax review",
        state_dir=indexed_archive.state,
    )["engagement"]
    engagement_id = engagement["engagement_id"]
    if not separate_incarico:
        archive_core.begin_studio_incarico(
            client_id,
            engagement_id,
            "contenzioso-tributario",
            "Requested tax litigation work",
            state_dir=indexed_archive.state,
        )
    imported = archive_core.import_studio_client_document(
        client_id,
        indexed_archive.source,
        "source",
        engagement_id=engagement_id,
        state_dir=indexed_archive.state,
    )
    intake = archive_core.prepare_studio_client_workflow(
        engagement_id,
        "client-file-preparation",
        input_ids=[imported["input_id"]],
        state_dir=indexed_archive.state,
    )
    intake_id = intake["run"]["run_id"]
    archive_core.start_studio_client_workflow(
        client_id,
        engagement_id,
        intake_id,
        state_dir=indexed_archive.state,
    )
    intake_output = Path(intake["client_engagement"]["output_dir"])
    (intake_output / "intake.md").write_text(
        "Fictional intake; no verified deadline.\n", encoding="utf-8"
    )
    archive_core.finalize_studio_client_workflow(
        client_id,
        engagement_id,
        intake_id,
        [
            *write_no_model_report(intake_output, "client-file-preparation", intake_id),
            {
                "artifact_id": "intake.memo",
                "path": "intake.md",
                "purpose": "Retain reviewed fictional intake.",
                "audience": "review",
                "media_type": "text/markdown",
            },
        ],
        state_dir=indexed_archive.state,
    )
    archive_core.complete_studio_client_workflow(
        client_id,
        engagement_id,
        intake_id,
        state_dir=indexed_archive.state,
    )
    sealed_before = {
        p.relative_to(intake_output).as_posix(): p.read_bytes()
        for p in intake_output.rglob("*")
        if p.is_file()
    }

    intake_engagement_id = engagement_id
    if separate_incarico:
        engagement_id = archive_core.create_studio_client_engagement(
            client_id, "New tax litigation incarico", state_dir=indexed_archive.state
        )["engagement"]["engagement_id"]
        imported = archive_core.import_studio_client_document(
            client_id,
            indexed_archive.source,
            "source",
            engagement_id=engagement_id,
            state_dir=indexed_archive.state,
        )
    tax = archive_core.prepare_studio_client_workflow(
        engagement_id,
        "contenzioso-tributario",
        input_ids=[imported["input_id"]],
        upstream_artifacts=[
            {
                "engagement_id": intake_engagement_id,
                "role": "intake",
                "run_id": intake_id,
                "artifact_id": "intake.memo",
            }
        ],
        state_dir=indexed_archive.state,
    )
    run_id = tax["run"]["run_id"]
    archive_core.start_studio_client_workflow(
        client_id,
        engagement_id,
        run_id,
        state_dir=indexed_archive.state,
    )
    output = Path(tax["client_engagement"]["output_dir"])
    run = output / "evidence-review"
    helper = ROOT / "plugins/lucia/scripts"

    def command(name: str, *args: str) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            [sys.executable, str(helper / name), *args],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        assert result.returncode == 0, result.stderr
        return result

    source = next(
        binding
        for binding in tax["client_engagement"]["input_bindings"]
        if binding["kind"] == "import"
    )
    command(
        "legal_documents.py",
        "prepare",
        "--run-dir",
        str(run),
        "--workflow",
        "revisione-documentale",
        "--file",
        source["path"],
        "--topic",
        "Synthetic selected evidence",
    )
    command(
        "legal_matter.py",
        "init",
        "--run-dir",
        str(run),
        "--kind",
        "contenzioso-tributario",
        "--purpose",
        "Prepare; do not file",
    )
    (run / "plan.md").write_text(
        "Preparation only; filing receipt missing.\n", encoding="utf-8"
    )
    state = json.loads((run / "matter.json").read_text(encoding="utf-8"))
    state["stages"] = [
        {
            "id": "prepare",
            "label": "Preparation",
            "status": "done",
            "note": "Local plan exists",
            "outputs": ["plan.md"],
        },
        {
            "id": "filing-proof",
            "label": "Filing proof",
            "status": "pending",
            "note": "No actual filing performed",
            "outputs": [],
        },
    ]
    state["questions"] = [
        {
            "id": "receipt",
            "question": "Is filing proof available?",
            "reason": "Preparation does not prove filing",
            "blocks": ["filing-proof"],
            "status": "open",
            "answer": "",
            "citations": [],
        }
    ]
    proposal = run / "proposal.json"
    proposal.write_text(json.dumps(state), encoding="utf-8")
    command(
        "legal_matter.py",
        "save",
        "--run-dir",
        str(run),
        "--state",
        str(proposal),
        "--expected-revision",
        "0",
    )
    command("legal_matter.py", "render", "--run-dir", str(run))
    reopened = json.loads(
        command("legal_matter.py", "status", "--run-dir", str(run)).stderr
    )
    disclosures = write_no_model_report(output, "contenzioso-tributario", run_id)
    products = [
        {
            "artifact_id": f"tax.evidence-{i}",
            "path": p.relative_to(output).as_posix(),
            "purpose": "Preserve fictional evidence and resumable preparation.",
            "audience": "internal",
            "media_type": "application/octet-stream",
        }
        for i, p in enumerate(sorted(run.rglob("*")))
        if p.is_file()
    ]
    finalized = archive_core.finalize_studio_client_workflow(
        client_id,
        engagement_id,
        run_id,
        [*disclosures, *products],
        state_dir=indexed_archive.state,
    )
    completed = archive_core.complete_studio_client_workflow(
        client_id,
        engagement_id,
        run_id,
        state_dir=indexed_archive.state,
    )

    assert run_id != intake_id
    assert (
        tax["run"]["workflow_version"]
        == json.loads(
            (ROOT / "plugins/vera/.codex-plugin/plugin.json").read_text(
                encoding="utf-8"
            )
        )["version"]
    )
    assert reopened["blocked_stages"] == {"filing-proof": ["receipt"]}
    assert reopened["work_products_recorded"] is False
    assert finalized["status"] == "ready_for_review"
    assert completed["status"] == "completed"
    assert (run / "matter.html").is_file()
    assert sealed_before == {
        p.relative_to(intake_output).as_posix(): p.read_bytes()
        for p in intake_output.rglob("*")
        if p.is_file()
    }

    # A late answer/proof belongs to a new run; completed output remains sealed.
    sealed_tax = {
        p.relative_to(output).as_posix(): p.read_bytes()
        for p in output.rglob("*")
        if p.is_file()
    }
    late_source = indexed_archive.root.parent / "fictional-late-receipt.txt"
    late_quote = "Fictional receipt supplied for technical progress testing."
    late_source.write_text(late_quote + "\n", encoding="utf-8")
    late_import = archive_core.import_studio_client_document(
        client_id,
        late_source,
        "source",
        engagement_id=engagement_id,
        state_dir=indexed_archive.state,
    )
    state_artifact = next(
        item for item in products if item["path"] == "evidence-review/matter.json"
    )
    successor = archive_core.prepare_studio_client_workflow(
        engagement_id,
        "contenzioso-tributario",
        input_ids=[imported["input_id"], late_import["input_id"]],
        upstream_artifacts=[
            {
                "run_id": run_id,
                "artifact_id": state_artifact["artifact_id"],
                "role": "prior-progress",
            }
        ],
        purpose="Review late evidence and resume selected prior progress",
        state_dir=indexed_archive.state,
    )
    successor_id = successor["run"]["run_id"]
    started_successor = archive_core.start_studio_client_workflow(
        client_id,
        engagement_id,
        successor_id,
        state_dir=indexed_archive.state,
    )
    bindings = successor["client_engagement"]["input_bindings"]
    selected_original = next(
        b for b in bindings if b["binding_id"] == imported["input_id"]
    )
    selected_late = next(
        b for b in bindings if b["binding_id"] == late_import["input_id"]
    )
    prior_progress = next(b for b in bindings if b["role"] == "prior-progress")
    previous_state = json.loads(
        Path(prior_progress["path"]).read_text(encoding="utf-8")
    )
    resumed = Path(successor["client_engagement"]["output_dir"]) / "evidence-review"
    command(
        "legal_documents.py",
        "prepare",
        "--run-dir",
        str(resumed),
        "--workflow",
        "revisione-documentale",
        "--file",
        selected_original["path"],
        "--file",
        selected_late["path"],
        "--topic",
        "Review new fictional proof",
    )
    command(
        "legal_matter.py",
        "init",
        "--run-dir",
        str(resumed),
        "--kind",
        "contenzioso-tributario",
        "--purpose",
        "Review late proof",
    )
    resumed_state = json.loads((resumed / "matter.json").read_text(encoding="utf-8"))
    resumed_state["stages"] = [
        {
            **stage,
            "status": "pending",
            "outputs": [],
            "note": "Recheck in successor run",
        }
        for stage in previous_state["stages"]
    ]
    resumed_state["questions"] = previous_state["questions"]
    resumed_state["questions"][0].update(
        status="answered",
        answer="Fictional document acquired; legal adequacy unexamined",
        citations=[{"source_id": "D002", "anchor": "line:1", "quote": late_quote}],
    )
    resumed_state["notes"] = [
        f"Prior selected progress: {run_id}; earlier run remains sealed."
    ]
    resumed_proposal = resumed / "proposal.json"
    resumed_proposal.write_text(json.dumps(resumed_state), encoding="utf-8")
    command(
        "legal_matter.py",
        "save",
        "--run-dir",
        str(resumed),
        "--state",
        str(resumed_proposal),
        "--expected-revision",
        "0",
    )
    command("legal_matter.py", "render", "--run-dir", str(resumed))
    late_status = json.loads(
        command("legal_matter.py", "status", "--run-dir", str(resumed)).stderr
    )

    assert successor_id != run_id
    assert started_successor["status"] == "running"
    assert late_status["open_questions"] == []
    assert late_status["ready_stages"] == ["prepare", "filing-proof"]
    assert late_status["work_products_recorded"] is False
    assert sealed_tax == {
        p.relative_to(output).as_posix(): p.read_bytes()
        for p in output.rglob("*")
        if p.is_file()
    }


def test_mcp_folder_delivery_requires_authority_and_reaches_organization_snapshot(
    tmp_path: Path,
) -> None:
    state = tmp_path / "state"
    archive = tmp_path / "Studio"
    archive.mkdir()
    assert (
        _mcp_tool(
            "configure_studio_archive",
            {"archive_root": str(archive)},
            state_dir=state,
        )["isError"]
        is False
    )
    client = _mcp_tool(
        "create_studio_archive_client",
        {"legal_name": "Synthetic folder intake"},
        state_dir=state,
    )["structuredContent"]["client"]["client_id"]
    engagement = _mcp_tool(
        "create_studio_client_engagement",
        {"client_id": client, "engagement_label": "Organization delivery"},
        state_dir=state,
    )["structuredContent"]["engagement"]["engagement_id"]
    source = tmp_path / "Received files"
    (source / "2025").mkdir(parents=True)
    (source / "2025/invoice.txt").write_text("Invoice source preserved")
    args = {
        "client_id": client,
        "engagement_id": engagement,
        "source_path": str(source),
        "copy_authorized": False,
    }

    refused = _mcp_tool("copy_studio_client_source_folder", args, state_dir=state)
    copied = _mcp_tool(
        "copy_studio_client_source_folder",
        {**args, "copy_authorized": True},
        state_dir=state,
    )
    snapshot = _mcp_tool(
        "snapshot_studio_client_folder",
        {"client_id": client, "engagement_id": engagement},
        state_dir=state,
    )

    assert refused["isError"] is True
    assert "explicit user copy authorization" in json.dumps(refused)
    assert copied["isError"] is False
    assert copied["structuredContent"]["file_count"] == 1
    assert (
        Path(copied["structuredContent"]["destination_path"])
        .joinpath("2025/invoice.txt")
        .read_bytes()
        == (source / "2025/invoice.txt").read_bytes()
    )
    assert snapshot["isError"] is False
    assert "Received files/2025/invoice.txt" in json.dumps(snapshot)


def test_source_folder_copy_core_preserves_snapshot_visible_files(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
    tmp_path: Path,
) -> None:
    registered = archive_core.set_studio_client_identity(
        indexed_archive.scopes["Rossi"],
        legal_names=["Rossi SRL"],
        state_dir=indexed_archive.state,
    )
    cid = registered["client"]["client_id"]
    eid = archive_core.create_studio_client_engagement(
        cid,
        "External delivery",
        state_dir=indexed_archive.state,
    )["engagement"]["engagement_id"]
    source = tmp_path / "delivery"
    (source / "2025").mkdir(parents=True)
    (source / "2025/invoice.txt").write_bytes(b"Unchanged external document")

    first = archive_core.copy_studio_client_source_folder(
        cid,
        eid,
        source,
        copy_authorized=True,
        state_dir=indexed_archive.state,
    )
    retry = archive_core.copy_studio_client_source_folder(
        cid,
        eid,
        source,
        copy_authorized=True,
        state_dir=indexed_archive.state,
    )

    assert first["status"] == "copied"
    assert retry["status"] == "already_copied"
    assert (
        Path(first["destination_path"]).joinpath("2025/invoice.txt").read_bytes()
        == b"Unchanged external document"
    )
    assert first["receipt_path"] == retry["receipt_path"]


def test_snapshot_refuses_directory_entries_added_during_capture(
    indexed_archive: SimpleNamespace,
    archive_core: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    registered = archive_core.set_studio_client_identity(
        indexed_archive.scopes["Rossi"],
        legal_names=["Rossi SRL"],
        state_dir=indexed_archive.state,
    )
    cid = registered["client"]["client_id"]
    eid = archive_core.create_studio_client_engagement(
        cid,
        "Concurrent arrival",
        state_dir=indexed_archive.state,
    )["engagement"]["engagement_id"]
    original = archive_core.ledger._stable_file_identity

    def new_arrival(path, *, label):
        result = original(path, label=label)
        if path == indexed_archive.source:
            path.with_name("new-arrival.txt").write_text("Arrived during snapshot")
        return result

    monkeypatch.setattr(archive_core.ledger, "_stable_file_identity", new_arrival)

    with pytest.raises(archive_core.ArchiveError, match="changed during the snapshot"):
        archive_core.snapshot_studio_client_folder(
            cid,
            eid,
            state_dir=indexed_archive.state,
        )
