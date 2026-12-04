"""Archive outages must not become prerequisites for otherwise usable work."""

from __future__ import annotations

import importlib
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
SHARED_MODULES = ROOT / "plugins/_shared/vendor/modules"
if str(SHARED_MODULES) not in sys.path:
    sys.path.insert(0, str(SHARED_MODULES))

from tests.plugins.test_vera_client_workflow_filesystem import (  # noqa: E402
    ACTIVE_CLIENT_WORKFLOW_IDS,
)


@pytest.mark.parametrize("command_index", [0, 1, 2])
def test_documented_fallback_command_selects_archive_before_launching(
    monkeypatch, command_index
):
    from tests.plugins.test_managed_plugin_python_runtime import _load_vera_manager

    manager = _load_vera_manager(monkeypatch)
    reference = ROOT / "plugins/vera/skills/vera/references/archive-failure.md"
    commands = re.findall(r"```sh\n(.*?)\n```", reference.read_text(), re.DOTALL)
    arguments = shlex.split(commands[command_index])[2:]
    observed = []
    monkeypatch.setattr(manager, "prepare_execution_root", lambda root, *a, **k: root)
    monkeypatch.setattr(manager, "release_execution_root", lambda root: None)
    monkeypatch.setattr(
        manager,
        "_independent_failure",
        lambda *a, **k: pytest.fail("Invalid documented entrypoint"),
    )
    monkeypatch.setattr(
        manager,
        "run_verified_helper",
        lambda root, args, module, report: observed.append(module) or 0,
    )

    result = manager.main(arguments)

    assert result == 0
    assert observed == ["studio-archive"]


@pytest.fixture
def work(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "plugins/_shared/vendor/modules"))
    monkeypatch.syspath_prepend(str(ROOT / "plugins/studio-archive/scripts"))
    api = importlib.import_module("work_folder")
    # These tests exercise execution storage, not an external receipt service.
    runtime = SimpleNamespace(
        begin_report=lambda loaded: {"status": "not_applicable"},
        finish_report=lambda loaded: {"status": "not_applicable"},
        report_declarations=lambda output: [],
        retain_artifact_manifest=lambda *args: None,
    )
    monkeypatch.setattr(api.ledger, "_reporting_runtime", lambda: runtime)
    broken_state = tmp_path / "unavailable-archive"
    broken_state.write_text("not a directory")
    monkeypatch.setenv("VERA_STUDIO_ARCHIVE_STATE_DIR", str(broken_state))
    monkeypatch.setenv("VERA_STUDIO_ARCHIVE_PROFILE_DIR", str(broken_state))
    return api


def prepare(work, tmp_path, workflow="financial-analysis", **options):
    source = tmp_path / "selected.txt"
    source.write_text("Selected evidence; preserve these bytes")
    return work.prepare_work(
        tmp_path / "Working result",
        workflow_id=workflow,
        sources=[(source, "source")],
        label="Requested professional work",
        purpose="Review the supplied evidence",
        **options,
    )


@pytest.mark.parametrize("workflow", ACTIVE_CLIENT_WORKFLOW_IDS)
def test_work_starts_without_archive_and_passes_ordinary_engine_contract(
    work, tmp_path, workflow
):
    from vera_assurance import load_client_engagement_context_file

    prepared = prepare(work, tmp_path, workflow)

    context = load_client_engagement_context_file(
        prepared["client_engagement_path"],
        expected_workflow_id=workflow,
        output_dir=prepared["client_engagement"]["output_dir"],
    )

    assert context["run_id"] == prepared["run"]["run_id"]
    assert prepared["run"]["status"] == "running"
    assert prepared["archive"]["status"] == "pending"
    assert prepared["workspace_kind"] == "general"
    assert prepared["client_identity_asserted"] is False
    assert (
        Path(context["input_bindings"][0]["path"]).read_text()
        == "Selected evidence; preserve these bytes"
    )


def test_bank_reconciliation_calculates_and_delivers_during_archive_outage(
    work, tmp_path, monkeypatch
):
    from vera_assurance import load_client_engagement_context_file

    from tests.plugins.test_journal_bank_reconciliation_plugin import (
        _save_workbook,
        _seal_relationship_recipe,
        load_core,
    )

    bank = tmp_path / "bank.xlsx"
    journal = tmp_path / "journal.xlsx"
    _save_workbook(
        bank,
        [
            ["Date", "Description", "Amount", "Reference", "Beneficiary"],
            ["2025-01-02", "Payment invoice INV100 ACME", 123.45, "INV100", "ACME"],
            ["2025-01-05", "Unmatched fee", 9.99, "FEE9", "Bank"],
        ],
    )
    _save_workbook(
        journal,
        [
            ["Data", "Descrizione", "Dare", "Avere", "Riferimento", "Beneficiario"],
            ["2025-01-01", "Invoice INV100 ACME", 123.45, None, "INV100", "ACME"],
            ["2025-01-07", "Unmatched supplier", 77.0, None, "SUP77", "Supplier"],
        ],
    )
    prepared = work.prepare_work(
        tmp_path / "Working result",
        workflow_id="journal-bank-reconciliation",
        sources=[(bank, "source"), (journal, "journal")],
        label="Synthetic bank reconciliation",
        purpose="Verify calculation and delivery during an Archive outage",
    )
    context = load_client_engagement_context_file(
        prepared["client_engagement_path"],
        expected_workflow_id="journal-bank-reconciliation",
        output_dir=prepared["client_engagement"]["output_dir"],
    )
    inputs = {
        Path(item["path"]).name: Path(item["path"])
        for item in context["input_bindings"]
    }
    output = Path(context["output_dir"])
    core = load_core()
    core.inspect_inputs(
        inputs["bank.xlsx"],
        inputs["journal.xlsx"],
        output,
        language="it",
        document_language="it",
    )
    recipe = _seal_relationship_recipe(
        core, output / "suggested_recipe.json", output / "input_receipts.json"
    )
    result = core.run_reconciliation(
        inputs["bank.xlsx"],
        inputs["journal.xlsx"],
        output / "reconciliation",
        recipe,
        language="it",
        document_language="it",
        client_run_id=context["run_id"],
        client_run_root=Path(prepared["client_engagement_path"]).parent,
    )
    saved = {path: path.read_bytes() for path in output.rglob("*") if path.is_file()}

    def unavailable(*args, **kwargs):
        raise OSError("Archive finalization is unavailable")

    monkeypatch.setattr(work.ledger, "finalize_run", unavailable)
    delivered = work.finish_work(Path(prepared["work_folder"]))

    assert result.matches.height == 1
    assert result.matches.to_dicts()[0]["stage"] == "reference"
    assert result.unmatched_bank.height == 1
    assert result.unmatched_journal.height == 1
    assert delivered["processing"]["status"] == "result_ready"
    assert delivered["processing"]["finalization"]["status"] == "pending"
    assert delivered["archive"]["status"] == "pending"
    assert any(Path(item["path"]).suffix == ".xlsx" for item in delivered["outputs"])
    assert {path: path.read_bytes() for path in saved} == saved


def test_repeated_request_retains_job_and_progress_after_original_is_removed(
    work, tmp_path
):
    first = prepare(work, tmp_path)
    output = Path(first["client_engagement"]["output_dir"]) / "draft.md"
    output.write_text("Completed analysis; continue from this point")
    source = tmp_path / "selected.txt"
    source.unlink()

    repeated = work.prepare_work(
        Path(first["work_folder"]),
        workflow_id="financial-analysis",
        sources=[(source, "source")],
        label="Requested professional work",
        purpose="Review the supplied evidence",
    )

    assert repeated["run"]["run_id"] == first["run"]["run_id"]
    assert output.read_text() == "Completed analysis; continue from this point"
    assert len(list(Path(first["work_folder"]).rglob("run.json"))) == 1


def test_existing_known_client_id_is_preserved_without_registration(work, tmp_path):
    client_id = "client_" + "a" * 24

    prepared = prepare(work, tmp_path, client_id=client_id)

    assert prepared["client_engagement"]["client_id"] == client_id
    assert prepared["client_identity_asserted"] is True
    assert prepared["archive"]["status"] == "pending"


@pytest.mark.parametrize("operation", ["resume_work", "deliver_work"])
@pytest.mark.parametrize("client_id", [None, "client_" + "b" * 24])
def test_reopening_preserves_actual_identity_and_reporting(
    work, tmp_path, operation, client_id
):
    prepared = prepare(work, tmp_path, client_id=client_id)
    Path(prepared["client_engagement"]["output_dir"], "result.md").write_text(
        "Saved result"
    )
    finished = work.finish_work(Path(prepared["work_folder"]))

    result = getattr(work, operation)(
        Path(prepared["client_engagement_path"]), "financial-analysis"
    )

    assert result["workspace_kind"] == ("client" if client_id else "general")
    assert result["client_identity_asserted"] is (client_id is not None)
    assert result["privacy_reporting"] == finished["privacy_reporting"]
    assert result["run"]["run_id"] == prepared["run"]["run_id"]
    assert result["outputs"] == finished["outputs"]


@pytest.mark.parametrize("metadata", ["missing", "corrupt", "foreign_run"])
def test_unavailable_identity_metadata_does_not_invent_identity_or_block_delivery(
    work, tmp_path, metadata
):
    prepared = prepare(work, tmp_path)
    Path(prepared["client_engagement"]["output_dir"], "result.md").write_text(
        "Saved result"
    )
    root = Path(prepared["work_folder"])
    record_path = root / "pending-archive-work.json"
    if metadata == "missing":
        record_path.unlink()
    elif metadata == "corrupt":
        record_path.write_text("{broken")
    else:
        record = json.loads(record_path.read_text())
        record["run_id"] = "run_" + "c" * 24
        record["request"]["client_id"] = prepared["client_engagement"]["client_id"]
        record.pop("content_sha256")
        work.ledger._write_json(record_path, work.ledger._sealed(record))

    result = work.deliver_work(
        Path(prepared["client_engagement_path"]), "financial-analysis"
    )

    assert result["client_identity_asserted"] is False
    assert result["workspace_kind"] == "existing"
    assert result["processing"]["status"] == "result_ready"
    assert result["run"]["run_id"] == prepared["run"]["run_id"]


@pytest.mark.parametrize("workflow", ACTIVE_CLIENT_WORKFLOW_IDS)
@pytest.mark.parametrize("failure_at", ["finalize", "complete", "status_record"])
def test_saved_result_is_delivered_when_optional_closure_fails(
    work, tmp_path, monkeypatch, failure_at, workflow
):
    prepared = prepare(work, tmp_path, workflow)
    output = Path(prepared["client_engagement"]["output_dir"]) / "result.md"
    output.write_bytes(b"Completed professional result")

    def unavailable(*args, **kwargs):
        raise OSError("Synthetic unavailable Archive bookkeeping")

    if failure_at == "status_record":
        monkeypatch.setattr(work, "_save", unavailable)
    else:
        monkeypatch.setattr(work.ledger, failure_at + "_run", unavailable)

    delivered = work.finish_work(Path(prepared["work_folder"]))

    assert delivered["processing"]["status"] == "result_ready"
    assert delivered["archive"]["status"] == "pending"
    assert delivered["outputs"][0]["path"] == str(output)
    assert output.read_bytes() == b"Completed professional result"


def completed(work, tmp_path):
    prepared = prepare(work, tmp_path)
    (Path(prepared["client_engagement"]["output_dir"]) / "result.md").write_text(
        "Useful result"
    )
    work.finish_work(Path(prepared["work_folder"]))
    return prepared


def test_archive_failure_then_exact_retry_preserves_result_and_copies_one_job(
    work, tmp_path, monkeypatch
):
    prepared = completed(work, tmp_path)
    root = Path(prepared["work_folder"])
    target = tmp_path / "Archive destination"

    def unavailable(*args, **kwargs):
        raise OSError("Archive disconnected")

    with monkeypatch.context() as scoped:
        scoped.setattr(work.ledger, "_stable_copy", unavailable)
        failed = work.archive_work(root, target)
    archived = work.archive_work(root, target)
    replayed = work.archive_work(root, target)

    assert failed["processing"]["status"] == "result_ready"
    assert failed["archive"]["status"] == "pending"
    assert archived["archive"]["status"] == replayed["archive"]["status"] == "saved"
    assert (
        archived["run"]["run_id"]
        == replayed["run"]["run_id"]
        == prepared["run"]["run_id"]
    )
    assert len(list(target.rglob("run.json"))) == 1
    assert next(target.rglob("result.md")).read_text() == "Useful result"


def test_archive_retry_after_lost_status_write_reuses_committed_copy(
    work, tmp_path, monkeypatch
):
    prepared = completed(work, tmp_path)
    root = Path(prepared["work_folder"])
    target = tmp_path / "Archive destination"

    def unavailable(*args, **kwargs):
        raise OSError("Response bookkeeping failed after the archive copy")

    with monkeypatch.context() as scoped:
        scoped.setattr(work, "_save", unavailable)
        first = work.archive_work(root, target)
    retried = work.archive_work(root, target)

    assert first["status_record"]["status"] == "pending"
    assert retried["archive"]["status"] == "saved"
    assert len(list(target.rglob("run.json"))) == 1


def test_archive_destination_conflict_keeps_work_deliverable_and_other_client_unchanged(
    work, tmp_path
):
    prepared = completed(work, tmp_path)
    target = tmp_path / "Other client"
    target.mkdir()
    work.ledger.create_client_manifest(target, "client_" + "b" * 24)
    original = (target / "vera/client.json").read_bytes()

    result = work.archive_work(Path(prepared["work_folder"]), target)

    assert result["archive"]["status"] == "pending"
    assert result["processing"]["status"] == "result_ready"
    assert (target / "vera/client.json").read_bytes() == original
    assert not list(target.rglob("result.md"))


def test_changed_execution_input_is_not_accepted_as_an_archive_outage(work, tmp_path):
    prepared = prepare(work, tmp_path)
    source = Path(prepared["client_engagement"]["input_bindings"][0]["path"])
    source.write_text("Changed evidence")

    with pytest.raises(work.ledger.LedgerError):
        work.inspect_work(Path(prepared["work_folder"]))


def test_an_empty_run_cannot_claim_a_delivered_result(work, tmp_path):
    prepared = prepare(work, tmp_path)

    with pytest.raises(ValueError, match="No saved result"):
        work.finish_work(Path(prepared["work_folder"]))


def test_treasury_engine_calculates_and_delivers_while_archive_is_unavailable(
    work, tmp_path, monkeypatch
):
    monkeypatch.syspath_prepend(str(ROOT / "plugins/treasury-forecast/scripts"))
    from run_treasury import validate_context
    from treasury_session import create_session

    from tests.plugins.test_treasury_forecast import first

    source = tmp_path / "treasury-inputs.json"
    source.write_text(json.dumps(first()))
    prepared = work.prepare_work(
        tmp_path / "Forecast work",
        workflow_id="treasury-forecast",
        sources=[(source, "source")],
        label="Forecast",
        purpose="Prepare the requested cash forecast",
    )
    context = validate_context(Path(prepared["client_engagement_path"]))
    bound_source = Path(context["input_bindings"][0]["path"])
    inputs = json.loads(bound_source.read_text())
    inputs.update(
        client_id=context["client_id"], engagement_id=context["engagement_id"]
    )

    forecast = create_session(
        Path(context["output_dir"]),
        inputs,
        None,
        source_paths=[bound_source],
        context_path=Path(prepared["client_engagement_path"]),
    )
    delivered = work.finish_work(Path(prepared["work_folder"]))

    assert forecast["daily"][-1]["closing_cash"] == "15000.00"
    assert forecast["status"] == "draft_for_review"
    assert delivered["processing"]["status"] == "result_ready"
    assert delivered["archive"]["status"] == "pending"
    assert (Path(context["output_dir"]) / "treasury_session.json").is_file()


@pytest.mark.parametrize(
    ("workflow", "script", "artifact"),
    [
        ("prompt-optimizer", "inspect_question.py", "question_inventory.json"),
        ("deep-research-validator", "inspect_document.py", "document_inventory.json"),
    ],
)
def test_legal_engine_inspects_and_delivers_with_archive_unavailable(
    work, tmp_path, workflow, script, artifact
):
    prepared = prepare(work, tmp_path, workflow)
    context = prepared["client_engagement"]

    subprocess.run(
        [
            sys.executable,
            str(ROOT / "plugins" / workflow / "scripts" / script),
            context["input_bindings"][0]["path"],
            "--client-engagement",
            prepared["client_engagement_path"],
            "--output-dir",
            context["output_dir"],
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    delivered = work.finish_work(Path(prepared["work_folder"]))

    assert (Path(context["output_dir"]) / artifact).is_file()
    assert delivered["processing"]["status"] == "result_ready"
    assert delivered["archive"]["status"] == "pending"
    assert delivered["run"]["run_id"] == prepared["run"]["run_id"]


@pytest.mark.parametrize(
    "command", ["prepare", "status", "finish", "archive", "resume", "deliver"]
)
def test_documented_cli_returns_same_job_and_separate_archive_status(
    work, tmp_path, capsys, command
):
    prepared = completed(work, tmp_path)
    if command == "prepare":
        arguments = [
            "prepare",
            "--destination",
            prepared["work_folder"],
            "--workflow",
            "financial-analysis",
            "--source",
            str(tmp_path / "selected.txt"),
            "--label",
            "Requested professional work",
            "--purpose",
            "Review the supplied evidence",
        ]
    elif command in {"resume", "deliver"}:
        arguments = [
            command,
            "--context",
            prepared["client_engagement_path"],
            "--workflow",
            "financial-analysis",
        ]
    else:
        arguments = [command, "--destination", prepared["work_folder"]]
        if command == "archive":
            arguments += ["--archive-destination", str(tmp_path / "Archive copy")]

    status = work.main(arguments)
    response = json.loads(capsys.readouterr().out)

    assert status == 0
    assert response["run"]["run_id"] == prepared["run"]["run_id"]
    assert response["archive"]["status"] == (
        "saved" if command == "archive" else "pending"
    )
    assert response["outputs"]


def test_failed_archive_copy_keeps_later_foreign_output_bytes(work, tmp_path):
    prepared = completed(work, tmp_path)
    root = Path(prepared["work_folder"])
    target = tmp_path / "Archived work"
    work.archive_work(root, target)
    output = next(target.rglob("result.md"))
    output.write_text("Later manually edited result")

    retried = work.archive_work(root, target)

    assert retried["archive"]["status"] == "pending"
    assert output.read_text() == "Later manually edited result"
    assert next(root.rglob("result.md")).read_text() == "Useful result"


def test_archiving_one_job_does_not_copy_unselected_sibling_work(work, tmp_path):
    prepared = completed(work, tmp_path)
    root = Path(prepared["work_folder"])
    sibling = work.ledger.create_engagement(
        root, prepared["run"]["client_id"], "Unselected work"
    )
    secret = root / "vera/engagements" / sibling["engagement_id"] / "unselected.txt"
    secret.write_text("Outside this archival request")
    target = tmp_path / "Selected archive copy"

    archived = work.archive_work(root, target)

    assert archived["archive"]["status"] == "saved"
    assert not (target / "vera/engagements" / sibling["engagement_id"]).exists()
    assert secret.read_text() == "Outside this archival request"


def test_changed_completed_result_is_deliverable_but_not_falsely_finalized(
    work, tmp_path
):
    prepared = completed(work, tmp_path)
    root = Path(prepared["work_folder"])
    target = tmp_path / "Previously archived result"
    work.archive_work(root, target)
    output = next(root.rglob("result.md"))
    output.write_text("Later edited draft; closure requires review")

    result = work.finish_work(root)

    assert result["processing"]["status"] == "result_ready"
    assert result["processing"]["finalization"]["status"] == "pending"
    assert result["archive"]["status"] == "pending"
    assert output.read_text() == "Later edited draft; closure requires review"
    assert next(target.rglob("result.md")).read_text() == "Useful result"


@pytest.mark.parametrize(
    "interrupted_name",
    ["client.json", "engagement.json", "context.json", "run.json", "result.md"],
)
def test_retry_preserves_interrupted_copy_and_completes_without_rerunning(
    work, tmp_path, monkeypatch, interrupted_name
):
    prepared = completed(work, tmp_path)
    root = Path(prepared["work_folder"])
    target = tmp_path / "Archive retry"
    original_copy = work.ledger._stable_copy

    def interrupted(source, destination, **kwargs):
        if destination.name == interrupted_name:
            destination.write_bytes(b"Partial bytes followed by a later user note")
            raise OSError("Synthetic interrupted exclusive publication")
        return original_copy(source, destination, **kwargs)

    with monkeypatch.context() as scoped:
        scoped.setattr(work.ledger, "_stable_copy", interrupted)
        failed = work.archive_work(root, target)
    retried = work.archive_work(root, target)

    assert failed["processing"]["status"] == "result_ready"
    assert failed["archive"]["status"] == "pending"
    assert retried["archive"]["status"] == "saved"
    assert (
        Path(retried["archive"]["preserved_partial_files"][0]).read_bytes()
        == b"Partial bytes followed by a later user note"
    )
    assert next(target.rglob("result.md")).read_text() == "Useful result"
    assert len(list(target.rglob("run.json"))) == 1


@pytest.mark.parametrize("workflow", ACTIVE_CLIENT_WORKFLOW_IDS)
@pytest.mark.parametrize("failure", [BlockingIOError, PermissionError])
def test_saved_result_delivery_does_not_require_a_writable_bookkeeping_lock(
    work, tmp_path, monkeypatch, workflow, failure
):
    prepared = prepare(work, tmp_path, workflow)
    root = Path(prepared["work_folder"])
    output = Path(prepared["client_engagement"]["output_dir"]) / "result.md"
    output.write_bytes(b"Completed result awaiting archival")
    before = (root / "pending-archive-work.json").read_bytes()

    def unavailable_lock(*args, **kwargs):
        raise failure("Archive bookkeeping is busy or read-only")

    monkeypatch.setattr(work, "exclusive_file_lock", unavailable_lock)

    delivered = work.finish_work(root)

    assert delivered["processing"]["status"] == "result_ready"
    assert delivered["processing"]["finalization"]["status"] == "pending"
    assert delivered["archive"]["status"] == "pending"
    assert delivered["status_record"]["status"] == "pending"
    assert delivered["outputs"][0]["path"] == str(output)
    assert output.read_bytes() == b"Completed result awaiting archival"
    assert (root / "pending-archive-work.json").read_bytes() == before
