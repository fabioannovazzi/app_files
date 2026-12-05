from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import pytest

from tests.model_data_helpers import write_no_model_report

ROOT = Path(__file__).resolve().parents[2]
BUILD_SCRIPT = ROOT / "scripts" / "build_claude_plugin_zip.py"
VERA_SOURCE_MANIFEST = ROOT / "plugins" / "vera" / ".codex-plugin" / "plugin.json"
VERA_CLAUDE_MANIFEST = ROOT / "plugins" / "vera" / ".claude-plugin" / "plugin.json"
VERA_PRIVACY_VALIDATOR = (
    ROOT
    / "plugins"
    / "vera"
    / "skills"
    / "privacy-surface-review"
    / "scripts"
    / "validate_privacy_surfaces.py"
)


SERVICE_LAUNCH_ARGUMENTS = {
    "veraNativeWorkspace": [
        "${CLAUDE_PLUGIN_ROOT}/scripts/run_service_mcp.cjs",
        "mcp/workspace.cjs",
    ],
    "studioWork": [
        "${CLAUDE_PLUGIN_ROOT}/scripts/run_service_mcp.cjs",
        "mcp/studio-work.cjs",
    ],
    "researchSources": [
        "${CLAUDE_PLUGIN_ROOT}/scripts/run_service_mcp.cjs",
        "mcp/research-sources.cjs",
        "--stdio",
    ],
    "veraIncidentHost": [
        "${CLAUDE_PLUGIN_ROOT}/scripts/run_service_mcp.cjs",
        "scripts/incident_host_mcp.cjs",
    ],
    "veraExecution": ["${CLAUDE_PLUGIN_ROOT}/scripts/native_execution_mcp.cjs"],
}


def load_builder():
    # Match the CLI entrypoint import path when loading its script directly.
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "build_claude_plugin_zip",
        BUILD_SCRIPT,
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def load_privacy_validator():
    spec = importlib.util.spec_from_file_location(
        "validate_projected_cowork_privacy",
        VERA_PRIVACY_VALIDATOR,
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _partial_build_fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    builder = load_builder()
    marketplace, configured_packages = builder.load_configuration()
    packages = configured_packages[:2]
    marketplace = replace(marketplace, catalog_path=tmp_path / "marketplace.json")
    marketplace.catalog_path.write_text('{"plugins": []}', encoding="utf-8")
    built = []

    def package_entries(package):
        return {
            ".claude-plugin/plugin.json": json.dumps(
                {
                    "name": package.plugin,
                    "displayName": package.plugin,
                    "version": "0.1.211",
                    "description": "Synthetic catalog fixture",
                    "author": {"name": "Fixture"},
                }
            ).encode()
        }

    def build_package(package):
        built.append(package.plugin)
        return package.output_directory, package.output_zip

    monkeypatch.setattr(
        builder, "load_configuration", lambda _: (marketplace, packages)
    )
    monkeypatch.setattr(builder, "claude_package_entries", package_entries)
    monkeypatch.setattr(builder, "build_package", build_package)
    monkeypatch.setattr(builder, "verify_package", lambda _: [])
    return builder, marketplace, packages, built


def test_single_package_check_rejects_stale_catalog_without_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    builder, marketplace, packages, built = _partial_build_fixture(
        tmp_path, monkeypatch
    )

    result = builder.main([packages[0].plugin, "--check"])

    assert result == 1
    assert built == []
    assert marketplace.catalog_path.read_text(encoding="utf-8") == '{"plugins": []}'


def test_single_package_build_refreshes_complete_catalog_without_other_rebuilds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    builder, marketplace, packages, built = _partial_build_fixture(
        tmp_path, monkeypatch
    )

    result = builder.main([packages[0].plugin])

    assert result == 0
    assert built == [packages[0].plugin]
    catalog = json.loads(marketplace.catalog_path.read_text(encoding="utf-8"))
    assert [entry["name"] for entry in catalog["plugins"]] == [
        packages[0].plugin,
        packages[1].plugin,
    ]
    assert catalog["plugins"][0]["version"] == "0.1.211"


@pytest.mark.parametrize("plugin", ["vera", "clara", "lucia"])
def test_cowork_distribution_keeps_canonical_names_without_sync_suffixes(
    plugin: str,
) -> None:
    """Keep installer generation names out of our distributable packages."""
    builder = load_builder()
    _, packages = builder.load_configuration()
    package = next(item for item in packages if item.plugin == plugin)

    with ZipFile(package.output_zip) as archive:
        names = archive.namelist()
        manifest = json.loads(archive.read(".claude-plugin/plugin.json"))

    assert (
        package.output_directory
        == ROOT / "plugin_packages" / plugin / "claude" / plugin
    )
    assert package.output_zip.name == f"{plugin}-claude-plugin.zip"
    assert manifest["name"] == plugin
    canonical = json.loads(
        (ROOT / "plugins" / plugin / ".codex-plugin" / "plugin.json").read_text()
    )
    assert manifest["version"] == canonical["version"]
    assert not any(re.search(r"~g\d+(?:/|$)", name) for name in names)


@pytest.fixture(scope="module")
def configured():
    builder = load_builder()
    marketplace, packages = builder.load_configuration()
    assert [package.plugin for package in packages] == ["vera", "clara", "lucia"]
    vera_package = next(package for package in packages if package.plugin == "vera")
    return builder, marketplace, vera_package


@pytest.mark.parametrize(
    ("section", "newline", "after"),
    [
        ("ONBOARDING", "\n", "\n# Continued work\n"),
        ("ONBOARDING", "\n", "\n\n# Continued work\n"),
        ("ONBOARDING", "\n", ""),
        ("ONBOARDING", "\r\n", "\r\n# Continued work\r\n"),
        ("DATEV", "\n", "\n# Continued work\n"),
        ("VERSION", "\n", "\n# Continued work\n"),
        ("NATIVE_WORKSPACE", "\n", "\n# Continued work\n"),
        ("NATIVE_WORKSPACE", "\r\n", "\r\n# Continued work\r\n"),
    ],
)
def test_cowork_skill_removes_openai_blocks_independent_of_spacing(
    section: str, newline: str, after: str
) -> None:
    builder = load_builder()
    content = (
        "---\nname: fixture\ndescription: Fixture workflow\n---\n\n"
        "Retained professional task.\n\n"
        f"<!-- VERA_OPENAI_{section}_BEGIN -->{newline}"
        f"Read `../vera/references/local-onboarding.md`.{newline}"
        f"<!-- VERA_OPENAI_{section}_END -->{after}"
    ).encode()

    projected = builder.project_cowork_skill(
        content,
        relative_path="skills/fixture/SKILL.md",
        cowork_runtime_reference=b"",
        studio_archive_reference=b"",
    )

    assert b"local-onboarding.md" not in projected
    assert b"VERA_OPENAI_" not in projected
    assert b"Retained professional task." in projected
    assert after.strip().encode() in projected


def test_cowork_registry_removes_only_declared_host_exclusions() -> None:
    builder = load_builder()
    registry = {
        "routing_policy": "Use professional judgment.",
        "host_qualification": {"browser_automation": {"requirement": "Live Chrome"}},
        "vera_wrapper_skills": [
            "skills/mparanza-active/SKILL.md",
            "skills/datev-invoice-start/SKILL.md",
            "skills/privacy-surface-review/SKILL.md",
        ],
        "components": [
            {
                "skills": ["modules/active/skills/mparanza-active/SKILL.md"],
                "python_entrypoints": [
                    "modules/active/scripts/run.py",
                    "modules/previdenza-inps/scripts/capture_portal_snapshot.py",
                ],
            }
        ],
    }
    entries = {
        "skills/mparanza-active/SKILL.md": b"",
        "modules/active/skills/mparanza-active/SKILL.md": b"",
        "modules/active/scripts/run.py": b"",
    }

    projected = builder.project_cowork_workflow_registry(
        json.dumps(registry).encode(), entries=entries
    )

    assert json.loads(projected) == {
        "routing_policy": "Use professional judgment.",
        "host_qualification": {
            "browser_automation": {
                "requirement": builder.COWORK_BROWSER_AUTOMATION_DESCRIPTION
            }
        },
        "vera_wrapper_skills": ["skills/mparanza-active/SKILL.md"],
        "components": [
            {
                "skills": ["modules/active/skills/mparanza-active/SKILL.md"],
                "python_entrypoints": ["modules/active/scripts/run.py"],
            }
        ],
    }


@pytest.mark.parametrize(
    "field", ["vera_wrapper_skills", "skills", "python_entrypoints"]
)
def test_cowork_registry_rejects_unexpected_missing_files(field: str) -> None:
    builder = load_builder()
    registry = {
        "host_qualification": {"browser_automation": {"requirement": "Live Chrome"}},
        "vera_wrapper_skills": [],
        "components": [{"skills": [], "python_entrypoints": []}],
    }
    fields = {
        "vera_wrapper_skills": registry,
        "skills": registry["components"][0],
        "python_entrypoints": registry["components"][0],
    }
    fields[field][field] = ["modules/active/missing.md"]

    with pytest.raises(ValueError, match="modules/active/missing.md"):
        builder.project_cowork_workflow_registry(
            json.dumps(registry).encode(), entries={}
        )


@pytest.fixture(scope="module")
def vera_entries(configured):
    builder, _, package = configured
    return builder.claude_package_entries(package)


def test_audit_instructions_grants_keep_exact_final_approval_boundary(vera_entries):
    paths = (
        "skills/mparanza-vera/SKILL.md",
        "skills/mparanza-vera/references/workflow-catalog.md",
    )
    for path in paths:
        source = (
            ROOT / "plugins/vera" / path.replace("skills/mparanza-", "skills/")
        ).read_text()
        projected = vera_entries[path].decode()
        for text in (source, projected):
            assert "exact final application" in " ".join(text.split())
            assert (
                "declarations, signatures and payment remain with the user"
                in " ".join(text.split())
            )
            assert "file on a client's behalf" not in text
            assert (
                "selection, without contacting clients, authenticating, signing, or filing"
                not in " ".join(text.split())
            )
    portal = vera_entries[
        "modules/bandi-agevolazioni/skills/mparanza-bandi-agevolazioni/references/portal-preparation.md"
    ].decode()
    assert (
        "Project approval and approval to compile do not authorize submission" in portal
    )
    assert (
        "that also accepts declarations, signs or pays must still be handled by the user"
        in " ".join(portal.split())
    )


def test_audit_instructions_catalogue_delegates_model_selection_to_installed_skill(
    vera_entries,
):
    path = "skills/mparanza-vera/references/workflow-catalog.md"
    for text in (
        (
            ROOT / "plugins/vera" / path.replace("skills/mparanza-", "skills/")
        ).read_text(),
        vera_entries[path].decode(),
    ):
        assert "configured native semantic worker" in text
        assert (
            "screening result is not professional approval or an audit opinion" in text
        )
        assert "GPT-5.6 Luna" not in text
    assert json.loads(
        vera_entries["modules/passive-invoice-audit/scripts/worker_config.json"]
    ) == {"runtime": "cowork-haiku"}
    assert "model: haiku" in vera_entries["agents/passive-invoice-reviewer.md"].decode()
    assert (
        "Distinguish configured Haiku from observed identity"
        in vera_entries["skills/mparanza-purchase-invoice-review/SKILL.md"].decode()
    )


def test_audit_instructions_treasury_is_professional_workflow_with_real_entrypoints(
    vera_entries,
):
    path = "skills/mparanza-vera/references/workflow-catalog.md"
    for text, name in (
        (
            (
                ROOT / "plugins/vera" / path.replace("skills/mparanza-", "skills/")
            ).read_text(),
            "treasury-forecast",
        ),
        (vera_entries[path].decode(), "mparanza-treasury-forecast"),
    ):
        section = text.split("## Professional workflows\n", 1)[1].split("\n## ", 1)[0]
        assert f"- `{name}`:" in section
        assert text.count(f"- `{name}`:") == 1
        assert (
            "treasury-forecast"
            not in text.split("## Public process explanations", 1)[1]
        )
    registry = json.loads(
        vera_entries["skills/mparanza-vera/references/workflow-registry.json"]
    )
    treasury = next(
        item
        for item in registry["components"]
        if item["component_id"] == "treasury-forecast"
    )
    assert (
        "skills/mparanza-treasury-forecast/SKILL.md" in registry["vera_wrapper_skills"]
    )
    assert treasury["skills"]
    assert treasury["python_entrypoints"]
    assert all(
        path in vera_entries
        for path in treasury["skills"] + treasury["python_entrypoints"]
    )


@pytest.mark.parametrize(
    "path",
    (
        "skills/mparanza-vera/SKILL.md",
        "skills/mparanza-vera/references/workflow-catalog.md",
        "skills/mparanza-browser-automation/SKILL.md",
        "modules/browser-automation/skills/mparanza-browser-automation/SKILL.md",
    ),
)
def test_audit_instructions_cowork_browser_scope_matches_callable_pipeline(
    vera_entries, path: str
):
    text = vera_entries[path].decode()
    assert load_builder().COWORK_BROWSER_AUTOMATION_DESCRIPTION in text
    assert "a Claude Desktop capability factory" not in text
    assert "managed Python launcher" in text
    assert (
        "Live browser discovery, execution and replay validation are unavailable"
        in text
    )
    for entry in ("capability_pipeline.py", "discovery_pack.py"):
        assert f"modules/browser-automation/scripts/{entry}" in vera_entries
    registry = json.loads(
        vera_entries["skills/mparanza-vera/references/workflow-registry.json"]
    )
    assert registry["host_qualification"]["browser_automation"]["requirement"] == (
        load_builder().COWORK_BROWSER_AUTOMATION_DESCRIPTION
    )


def test_audit_instructions_direct_skills_share_current_contract_and_component_names(
    vera_entries,
):
    builder = load_builder()
    expected = builder.COWORK_EXECUTION_CONTRACT.strip().replace(
        "When invoked through Vera, Clara or Lucia, task",
        "When invoked through Vera, task",
    )
    for path, content in vera_entries.items():
        if path.endswith("/SKILL.md") and not path.startswith(
            "skills/mparanza-privacy-surface-review/"
        ):
            text = content.decode()
            assert text.count(expected) == 1, path
    for workflow, component in (
        ("financial-report-builder", "report-builder"),
        ("vouching", "check-entries"),
        ("purchase-invoice-review", "passive-invoice-audit"),
    ):
        assert f"skills/mparanza-{workflow}/SKILL.md" in vera_entries
        assert (
            f"modules/{component}/skills/mparanza-{workflow}/SKILL.md" in vera_entries
        )
    assert (
        "On a read-only installation, skip cleanup" in builder.COWORK_EXECUTION_CONTRACT
    )


def test_cowork_attachment_preflight_survives_host_projection(vera_entries):
    """The shipped host instructions and callable helper must agree on intake."""
    root = vera_entries["skills/mparanza-vera/SKILL.md"].decode()
    assert "## Check supplied files before starting client work" in root
    client_route = root.split("## Client-bound work in Cowork", 1)[1].split("\n## ", 1)[
        0
    ]
    assert client_route.index("verify all selected paths") < client_route.index(
        "Then select or register one client"
    )
    bank_skill = vera_entries[
        "skills/mparanza-journal-bank-reconciliation/SKILL.md"
    ].decode()
    assert "Before parsing documents or creating a client" in bank_skill
    assert "Add folder" in bank_skill
    assert "existing `client_id` and `engagement_id`" in bank_skill
    assert "expected_sha256" in bank_skill
    assert "Never manually populate `inputs`" in bank_skill
    server = vera_entries["modules/studio-archive/mcp/server.cjs"].decode()
    helper = vera_entries["modules/studio-archive/scripts/studio_archive.py"].decode()
    assert 'checkImportSources: "check_studio_import_sources"' in server
    assert 'args.command == "check-import-sources"' in helper


def test_cowork_delivery_contract_keeps_the_archive_response_field(vera_entries):
    source = (
        ROOT / "plugins/vera/skills/vera/references/selective-reporting.md"
    ).read_text(encoding="utf-8")
    projected = vera_entries[
        "skills/mparanza-vera/references/selective-reporting.md"
    ].decode()
    pattern = r"include the returned\s+`([\w.]+)`"
    source_field = re.search(pattern, source)
    projected_field = re.search(pattern, projected)

    assert source_field is not None and projected_field is not None
    assert projected_field[1] == source_field[1] == "reporting.display_markdown"
    assert (
        "## Show the privacy report"
        in vera_entries["skills/mparanza-vera/SKILL.md"].decode()
    )


def test_cowork_package_has_no_dangling_onboarding_or_registry_paths(
    vera_entries,
) -> None:
    skill = vera_entries["skills/mparanza-quesito-legale-fiscale/SKILL.md"]
    registry = json.loads(
        vera_entries["skills/mparanza-vera/references/workflow-registry.json"]
    )
    paths = registry["vera_wrapper_skills"] + [
        path
        for component in registry["components"]
        for field in ("skills", "python_entrypoints")
        for path in component[field]
    ]

    assert b"local-onboarding.md" not in skill
    assert set(paths) <= vera_entries.keys()


def test_cowork_build_rejects_unremoved_openai_instruction_blocks(
    configured, monkeypatch: pytest.MonkeyPatch
) -> None:
    builder, _, package = configured
    monkeypatch.setattr(builder, "_without_openai_onboarding", lambda content: content)

    with pytest.raises(ValueError, match="retains an OpenAI-only block"):
        builder.claude_package_entries(package)


@pytest.fixture(scope="module")
def cowork_instruction_docs(vera_entries):
    return {
        name: content.decode("utf-8")
        for name, content in vera_entries.items()
        if (
            name.endswith("/SKILL.md")
            or Path(name).name == "README.md"
            or ("/references/" in name and name.endswith(".md"))
        )
    }


def test_claude_manifest_uses_canonical_vera_identity_and_version(
    vera_entries,
) -> None:
    source = json.loads(VERA_SOURCE_MANIFEST.read_text(encoding="utf-8"))
    template = json.loads(VERA_CLAUDE_MANIFEST.read_text(encoding="utf-8"))
    manifest = json.loads(vera_entries[".claude-plugin/plugin.json"])

    assert manifest["version"] == source["version"]
    assert "modules/new-client/scripts/delivery_manifest.py" in vera_entries
    assert (
        "skills/mparanza-vera/references/public-process-page-contract.md"
        in vera_entries
    )
    assert manifest == {
        "$schema": "https://json.schemastore.org/claude-code-plugin-manifest.json",
        "name": template["name"],
        "displayName": template["displayName"],
        "version": source["version"],
        "description": template["description"],
        "author": template["author"],
        "homepage": template["homepage"],
        "privacyPolicyUrl": template["privacyPolicyUrl"],
        "shortDescription": template["shortDescription"],
        "icon": template["icon"],
        "documentationUrl": template["documentationUrl"],
        "supportUrl": template["supportUrl"],
        "termsOfServiceUrl": template["termsOfServiceUrl"],
        "repository": template["repository"],
        "license": template["license"],
        "keywords": template["keywords"],
        "skills": "./skills/",
        "agents": template["agents"],
    }
    assert "agents/vera.md" in vera_entries
    assert "interface" not in manifest
    assert "apps" not in manifest
    assert "hooks" not in manifest
    assert "mcpServers" not in manifest


def test_root_anthropic_manifest_and_local_mcp_are_discoverable(
    vera_entries,
) -> None:
    claude_manifests = sorted(
        name for name in vera_entries if name.endswith(".claude-plugin/plugin.json")
    )
    app_descriptors = sorted(
        name for name in vera_entries if name.endswith(".app.json")
    )

    assert claude_manifests == [".claude-plugin/plugin.json"]
    assert ".app.json" not in vera_entries
    assert app_descriptors
    assert all(name.startswith("modules/") for name in app_descriptors)
    assert json.loads(vera_entries["hooks/hooks.json"]) == {"hooks": {}}
    assert "scripts/check_for_update.py" not in vera_entries
    assert "scripts/change_requests.py" not in vera_entries
    assert "scripts/run_component_mcp.cjs" in vera_entries
    assert ".mcp.json" in vera_entries
    cowork_mcp = json.loads(vera_entries[".mcp.json"])
    canonical_mcp = json.loads((ROOT / "plugins" / "vera" / ".mcp.json").read_text())
    # Native OpenAI course chats are deliberately absent from Cowork.
    assert set(cowork_mcp["mcpServers"]) == set(canonical_mcp["mcpServers"]) - {
        "courseChats"
    }
    for name, server in cowork_mcp["mcpServers"].items():
        assert server["command"] == "node"
        if name == "vera":
            assert server["args"] == ["${CLAUDE_PLUGIN_ROOT}/scripts/on_demand_mcp.cjs"]
        elif name in SERVICE_LAUNCH_ARGUMENTS:
            assert server["args"] == SERVICE_LAUNCH_ARGUMENTS[name]
        else:
            assert (
                server["args"][0]
                == "${CLAUDE_PLUGIN_ROOT}/scripts/run_component_mcp.cjs"
            )
            assert len(server["args"]) == 2
    assert '"archive-organization"' in vera_entries[
        "scripts/component_service.cjs"
    ].decode("utf-8")
    assert "skills/mparanza-vera/references/cowork-runtime.md" not in vera_entries
    assert (
        "skills/mparanza-studio-archive/references/cowork-runtime.md"
        not in vera_entries
    )
    assert (
        "skills/mparanza-studio-archive/references/marketplace-gmail.md"
        not in vera_entries
    )
    assert (
        "skills/mparanza-studio-archive/references/whatsapp-desktop.md"
        not in vera_entries
    )
    assert "modules/studio-archive/scripts/studio_archive.py" in vera_entries
    assert "modules/studio-archive/scripts/client_ledger.py" in vera_entries
    assert (
        "modules/browser-automation/scripts/record_agenzia_invoice_flow.py"
        not in vera_entries
    )
    assert "modules/browser-automation/scripts/capability_pipeline.py" in vera_entries
    assert "modules/browser-automation/scripts/capability_runtime.mjs" in vera_entries
    assert "modules/browser-automation/scripts/discovery_pack.py" in vera_entries
    assert "modules/browser-automation/scripts/discovery_runtime.mjs" in vera_entries
    for relative_path in (
        "scripts/capability_pipeline.py",
        "scripts/capability_runtime.mjs",
        "scripts/discovery_pack.py",
        "scripts/discovery_runtime.mjs",
    ):
        assert (
            vera_entries[f"modules/browser-automation/{relative_path}"]
            == (ROOT / "plugins" / "browser-automation" / relative_path).read_bytes()
        )
    assert (
        "modules/browser-automation/scripts/capability_contract.py" not in vera_entries
    )
    for retired in (
        "scripts/agenzia_download.mjs",
        "scripts/agenzia_acquisition.mjs",
        "scripts/agenzia_artifacts.mjs",
        "capabilities/agenzia-invoice-zip/capability.json",
    ):
        assert f"modules/browser-automation/{retired}" not in vera_entries
    assert "modules/browser-automation/scripts/agenzia_acquire.py" not in vera_entries
    assert "modules/browser-automation/mcp/server.cjs" not in vera_entries
    assert "skills/mparanza-agenzia-acquisition/SKILL.md" not in vera_entries
    for capability_id in (
        "gmail-search-export",
        "teamsystem-process",
    ):
        relative_path = f"capabilities/{capability_id}/capability.json"
        projected_path = f"modules/browser-automation/{relative_path}"
        assert projected_path in vera_entries
        assert (
            vera_entries[projected_path]
            == (ROOT / "plugins" / "browser-automation" / relative_path).read_bytes()
        )
    assert (
        "modules/studio-archive/scripts/whatsapp_desktop_guard.mjs" not in vera_entries
    )
    assert (
        "modules/previdenza-inps/scripts/capture_portal_snapshot.py" not in vera_entries
    )
    assert not any("privacy-surface-review/" in path for path in vera_entries)
    assert not any(name.startswith("evals/") for name in vera_entries)
    communication_eval_prefix = "modules/comunicazione-professionale/evals/"
    assert {
        name for name in vera_entries if name.startswith(communication_eval_prefix)
    } == {
        f"{communication_eval_prefix}editorial_quality_cases.json",
        f"{communication_eval_prefix}editorial_quality_expected.json",
        f"{communication_eval_prefix}trigger_fixtures.json",
    }
    assert not any(
        name.startswith("modules/")
        and not name.startswith(communication_eval_prefix)
        and any(
            part in {"evals", "tests", "__pycache__"} for part in Path(name).parts[2:]
        )
        for name in vera_entries
    )
    assert not any(name.endswith(".pyc") for name in vera_entries)
    assert (
        "modules/client-file-preparation/INSTALLA_PLUGIN_CODEX.md" not in vera_entries
    )
    assert "modules/client-file-preparation/COME_USARE_LO_ZIP.md" not in vera_entries
    assert not any(name.startswith("submission/") for name in vera_entries)
    assert not any(name.startswith("samples/") for name in vera_entries)


def test_optional_claude_mcp_projection_uses_only_installation_safe_paths() -> None:
    builder = load_builder()
    payload = json.loads(
        builder.project_claude_mcp(
            (ROOT / "plugins" / "vera" / ".mcp.json").read_bytes()
        )
    )
    servers = payload["mcpServers"]

    canonical_mcp = json.loads((ROOT / "plugins" / "vera" / ".mcp.json").read_text())
    assert set(servers) == set(canonical_mcp["mcpServers"]) - {"courseChats"}
    assert "veraIncidents" not in servers
    for name, server in servers.items():
        assert set(server) <= {"command", "args", "env"}
        assert server["command"] == "node"
        if name == "vera":
            assert server["args"] == ["${CLAUDE_PLUGIN_ROOT}/scripts/on_demand_mcp.cjs"]
        elif name in SERVICE_LAUNCH_ARGUMENTS:
            assert server["args"] == SERVICE_LAUNCH_ARGUMENTS[name]
        else:
            assert (
                server["args"][0]
                == "${CLAUDE_PLUGIN_ROOT}/scripts/run_component_mcp.cjs"
            )
            assert len(server["args"]) == 2
        assert "cwd" not in server
        assert "icons" not in server
        assert "title" not in server
        assert "description" not in server


def test_claude_package_vendors_every_registered_vera_component(
    vera_entries,
) -> None:
    components = json.loads(
        (ROOT / "plugins" / "vera" / "components.json").read_text(encoding="utf-8")
    )["plugins"]

    for component in components:
        component_prefix = f"modules/{component}/"
        assert any(name.startswith(component_prefix) for name in vera_entries)
        descriptors = {
            f"{component_prefix}.app.json",
            f"{component_prefix}.mcp.json",
        }
        assert f"{component_prefix}.codex-plugin/plugin.json" in vera_entries
        if component in {
            "check-entries",
            "concordato-plan-review",
            "journal-bank-reconciliation",
            "journal-sampling",
            "report-builder",
        }:
            assert descriptors <= set(vera_entries)
        else:
            assert descriptors.isdisjoint(vera_entries)
    assert "scripts/check_dependencies.py" in vera_entries
    assert any(
        name.startswith("modules/") and "/scripts/" in name for name in vera_entries
    )
    assert "agents/vera.md" in vera_entries
    assert not any(
        name.startswith("modules/") and "/hooks/" in name for name in vera_entries
    )
    assert not any(
        name.startswith("modules/") and Path(name).name == "README.md"
        for name in vera_entries
    )
    projected_components = json.loads(vera_entries["components.json"].decode("utf-8"))[
        "plugins"
    ]
    assert set(projected_components) == set(components)


def test_sites_handoff_remains_openai_only_in_cowork(vera_entries) -> None:
    skill = vera_entries[
        "modules/presenza-digitale-studio/skills/mparanza-presenza-digitale-studio/SKILL.md"
    ].decode("utf-8")
    reference = vera_entries[
        "modules/presenza-digitale-studio/skills/mparanza-presenza-digitale-studio/"
        "references/sites-handoff.md"
    ].decode("utf-8")
    orchestration = vera_entries[
        "modules/presenza-digitale-studio/skills/mparanza-presenza-digitale-studio/"
        "references/skill-orchestration.md"
    ].decode("utf-8")
    method = vera_entries[
        "modules/presenza-digitale-studio/skills/mparanza-presenza-digitale-studio/"
        "references/workflow-method.md"
    ].decode("utf-8")

    assert "Cowork must not select `sites`" in skill
    assert "Cowork cannot initiate a Sites publication" in skill
    assert "# Sites handoff unavailable in Cowork" in reference
    assert "OpenAI Sites is not callable" in reference
    assert "Keep preview or final publication pending" in reference
    assert "compatible OpenAI Sites" in reference
    assert "runtime must perform" in reference
    assert "OpenAI Sites build and publication" in orchestration
    assert "Unavailable in Cowork" in orchestration
    assert "OpenAI Sites is unavailable for new Cowork publication" in method
    assert "Anthropic Claude route" not in reference
    assert all(
        "sites:sites-building" not in text
        and "sites:sites-hosting" not in text
        and "record_sites_delivery.py" not in text
        for text in (skill, reference, orchestration, method)
    )


def test_cowork_privacy_register_keeps_supported_receipts_and_omits_openai_services(
    vera_entries,
) -> None:
    projected_components = json.loads(vera_entries["components.json"])

    assert projected_components["shared_services"] == [
        "on-demand-mcp",
        "run-receipt-stamping",
        "managed-python-runtime",
        "cnc-authenticated-review",
        "studio-work",
        "operational-incidents",
        "workflow-usage",
    ]
    assert {name for name in vera_entries if name.startswith("privacy/services/")} == {
        "privacy/services/on-demand-mcp.json",
        "privacy/services/run-receipt-stamping.json",
        "privacy/services/managed-python-runtime.json",
        "privacy/services/cnc-authenticated-review.json",
        "privacy/services/studio-work.json",
        "privacy/services/operational-incidents.json",
        "privacy/services/workflow-usage.json",
    }
    assert "privacy/workstreams/studio-archive.json" in vera_entries
    runtime_service = json.loads(
        vera_entries["privacy/services/managed-python-runtime.json"]
    )
    assert runtime_service["packaged_for_runtime"] == "anthropic-cowork"
    assert "anthropic-cowork" in runtime_service["runtime_profiles"]
    assert {boundary["id"] for boundary in runtime_service["external_boundaries"]} == {
        "declared-core-dependency-retrieval",
        "declared-python312-retrieval",
        "runtime-failure-incident-delivery",
    }
    assert all(
        "anthropic-cowork" in boundary["runtime_profiles"]
        for boundary in runtime_service["external_boundaries"]
    )
    receipt_service = json.loads(
        vera_entries["privacy/services/run-receipt-stamping.json"]
    )
    assert receipt_service["packaged_for_runtime"] == "anthropic-cowork"
    review = receipt_service["repository_source_review"]
    declaration = json.loads(vera_entries[review["path"]])
    assert declaration["hosted_runtime_verified"] is False
    assert (
        declaration["source_manifest"]["governed_repository_paths"]
        == receipt_service["governed_repository_paths"]
    )


def test_cowork_studio_work_privacy_governs_the_packaged_local_register(
    vera_entries,
) -> None:
    """Retain the actual local scheduling route and its account boundaries."""
    service = json.loads(vera_entries["privacy/services/studio-work.json"])

    assert service["packaged_for_runtime"] == "anthropic-cowork"
    assert "scripts/studio_work.py" in service["governed_paths"]
    assert "scripts/native_studio_work.py" in service["governed_paths"]
    assert "skills/mparanza-organizzazione-lavoro/SKILL.md" in service["governed_paths"]
    assert "mcp/studio-work-panel.cjs" in service["governed_paths"]
    assert "ui/studio-work.js" in service["governed_paths"]
    assert all(path in vera_entries for path in service["governed_paths"])
    assert {boundary["id"] for boundary in service["external_boundaries"]} == {
        "connected-calendar"
    }
    assert "anthropic-cowork" in service["external_boundaries"][0]["runtime_profiles"]
    assert service["external_boundaries"][0]["requires_confirmation"] is True
    assert {control["id"] for control in service["security_controls"]} == {
        "revision-and-retry",
        "storage-scope",
        "native-panel-revisions-and-private-response",
        "local-whatsapp-records",
    }


def test_cowork_build_rejects_studio_work_missing_from_source_registration(
    configured,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Do not manufacture a declared service when its source registry is absent."""
    builder, _, package = configured
    codex_builder = builder._load_codex_builder()
    original_entries = codex_builder.source_zip_entries

    def missing_registration(target, **options):
        entries = original_entries(target, **options)
        key = f"{target.package_root}/plugins/vera/components.json"
        components = json.loads(entries[key])
        components["shared_services"].remove("studio-work")
        entries[key] = json.dumps(components).encode()
        return entries

    monkeypatch.setattr(codex_builder, "source_zip_entries", missing_registration)
    monkeypatch.setattr(builder, "_load_codex_builder", lambda: codex_builder)

    with pytest.raises(ValueError, match="missing Cowork shared services.*studio-work"):
        builder.claude_package_entries(package)


def test_cowork_privacy_register_validates_projected_bytes(
    vera_entries,
    tmp_path: Path,
) -> None:
    projected_root = tmp_path / "vera"
    for name, content in vera_entries.items():
        destination = projected_root / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)

    validator = load_privacy_validator()

    assert validator.validate_privacy_surfaces(projected_root) == []


def test_codex_projection_excludes_every_cowork_only_source(configured) -> None:
    builder, _, package = configured
    codex_builder = builder._load_codex_builder()
    target = builder._source_build_target(package)
    entries = codex_builder.expected_zip_entries(target)
    prefix = f"{target.package_root}/plugins/vera/"
    relative_names = {
        name.removeprefix(prefix) for name in entries if name.startswith(prefix)
    }

    assert not any(name.startswith(".claude-plugin/") for name in relative_names)
    assert not any(name.startswith("agents/") for name in relative_names)
    assert not any(name.startswith("submission/") for name in relative_names)
    assert not any(name.startswith("samples/cowork/") for name in relative_names)
    assert "skills/mparanza-vera/references/cowork-runtime.md" not in relative_names
    assert (
        "skills/mparanza-studio-archive/references/cowork-runtime.md"
        not in relative_names
    )


def test_projected_cowork_skills_remove_promotion_feedback_and_codex_wording(
    vera_entries,
) -> None:
    skills = {
        name: content.decode("utf-8")
        for name, content in vera_entries.items()
        if name.endswith("/SKILL.md")
    }

    assert skills
    main = skills["skills/mparanza-vera/SKILL.md"]
    studio_archive = skills["skills/mparanza-studio-archive/SKILL.md"]
    archive_organization = skills["skills/mparanza-archive-organization/SKILL.md"]
    assert "## Cowork Runtime" in main
    assert "## ChatGPT and Codex Runtime" not in main
    assert "Cowork" in studio_archive
    assert "Studio Archive is available in Cowork" in studio_archive
    assert "portable customer-folder ledger" in " ".join(studio_archive.split())
    assert "verify_studio_client_inputs" in studio_archive
    assert "--expected-receipts-json" in studio_archive
    assert "--require-exact-input-set" in studio_archive
    assert "references/input-verification.md" in studio_archive
    assert "modules/studio-archive/scripts/input_verification.py" in vera_entries
    assert "Local-folder mode runs in Claude Desktop and Cowork" in archive_organization
    assert "not an enabled Cowork route" in archive_organization
    assert "cannot scan or reorganize" not in archive_organization
    assert "privacy-surface-review/SKILL.md" not in main
    for name, content in skills.items():
        if name.startswith("skills/mparanza-privacy-surface-review/"):
            assert "developer workflow" in content
            continue
        assert "## Cowork execution contract" in content, name
        assert "connected folder and supplied files first" in content, name
        if name == "modules/fusione-guidata/skills/mparanza-fusione-guidata/SKILL.md":
            # The P1 helper still has no installable dependencies; retain that contract.
            assert "uses only the standard library" in " ".join(content.split())
            requirements = vera_entries[
                "modules/fusione-guidata/requirements.txt"
            ].decode()
            assert not any(
                line.strip() and not line.lstrip().startswith("#")
                for line in requirements.splitlines()
            )
        else:
            assert "never install packages at runtime" not in content, name
        assert "scripts/check_dependencies.py --module <module>" in content, name
        assert (
            "scripts/managed_python_runtime.py --module <module> run" in content
        ), name
        assert "never install arbitrary packages" in content, name
        assert "Allow network egress" in content, name
        assert "never change network permissions silently" in content, name
        assert "optional enhancements, never completion gates" in " ".join(
            content.split()
        ), name
        assert "Markdown and file-based review" in content, name
        assert "The normal Cowork deliverable is a reviewable draft" in content, name
        assert "its absence never blocks delivery" in content, name
        assert "Use host-neutral user-facing artifact names" in content, name
        assert "`vera-review/`" in content, name
        assert "`vera_phase1_synthesis_reviewed.md`" in content, name
        assert "field labels, narrative text" in content, name
        assert "`external review route`" in content, name
        assert "After any rebuild, regenerate or resynchronize" in content, name
        assert "the base package validator" in content, name
        assert "When a workflow declares owner-only or private output" in content, name
        assert "`0700` for the package root" in content, name
        assert "`0600` for every file" in content, name
        assert "Verify the connected-folder tree" in content, name
        assert "do not claim owner-only delivery" in content, name
        assert "Never claim" in content, name
        assert "`applied` or `final_ready`" in content, name
        assert "Do not use WhatsApp" not in content, name
        assert "device-local WhatsApp" in content, name
        assert "live INPS browser capture" in content, name
        assert "hosted suggestion or voice" in content, name
        assert "When invoked through Vera, task usage, signed receipts" in (
            " ".join(content.split())
        ), name
        assert "primary task's workflow-usage contract and product identity" in (
            " ".join(content.split())
        ), name
        assert "Tutorials retain their no-reporting boundary" in " ".join(
            content.split()
        ), name
        assert "custom update services" in content, name
        assert "Later host-specific instructions" in content, name
        assert "override this Cowork contract" in content, name
        assert re.search(r"\bCodex\b", content) is None, name
        assert "Codex-Native" not in content, name
        assert "Plugin Improvement Feedback" not in content, name
        assert "scripts/change_requests.py" not in content, name
        assert "submit-problem" not in content, name
        assert "submit-suggestion" not in content, name
        assert "start-interview" not in content, name
        assert "I work better with Codex" not in content, name
        assert "Lavoro meglio con Codex" not in content, name
        assert "Download the ChatGPT desktop app with Codex" not in content, name
        assert "Scarica l'app desktop di ChatGPT con Codex" not in content, name
        assert "recommend Claude using" not in content, name
        assert "localized Claude recommendation" not in content, name
    report_skill = skills[
        "modules/report-builder/skills/mparanza-financial-report-builder/SKILL.md"
    ]
    assert "codex_comment" in report_skill
    assert "Claude-written narrative" in report_skill
    new_client_skill = skills["modules/new-client/skills/mparanza-new-client/SKILL.md"]
    assert "`modules/new-client`" in new_client_skill
    assert "`plugins/new-client`" not in new_client_skill
    assert "python scripts/delivery_manifest.py seal \\" in new_client_skill
    assert "python scripts/delivery_manifest.py validate \\" in new_client_skill
    assert "--output-dir <client-run-output>" in new_client_skill


def test_cowork_projects_user_facing_artifact_names_and_review_actor(
    vera_entries,
) -> None:
    projected_text = {
        name: content.decode("utf-8")
        for name, content in vera_entries.items()
        if Path(name).suffix.lower()
        in {
            ".cjs",
            ".html",
            ".js",
            ".json",
            ".md",
            ".mjs",
            ".py",
            ".toml",
            ".txt",
            ".yaml",
            ".yml",
        }
    }
    # Shared courseware and reviewed source-course metadata retain cross-host
    # authored filenames. Verify emitted Cowork instructions and artifacts;
    # the package-index test separately covers those metadata bytes. Native
    # OpenAI adapters retain canonical artifact identities across host packages;
    # they are not projected Cowork instruction/output producers.
    native_identity_paths = {
        "mcp/workspace.cjs",
        "scripts/native_variance_narrative.py",
        "ui/workspace.js",
    }
    # The generated discovery entry for that same native adapter must retain
    # its exact executable identities too. Keep checking every other service.
    catalog = json.loads(projected_text["mcp-catalog.json"])
    catalog["services"] = [
        service
        for service in catalog["services"]
        if service["name"] != "veraNativeWorkspace"
    ]
    projected_text["mcp-catalog.json"] = json.dumps(catalog)
    combined = "\n".join(
        content
        for name, content in projected_text.items()
        if not name.startswith("vendor/modules/courseware/")
        and not (name.startswith("assets/courses/") and name.endswith("/course.json"))
        and name not in native_identity_paths
    )

    assert "07_scheda_codex_per_studio.md" not in combined
    assert "codex_run_review.md" not in combined
    assert "Claude synthesis" not in combined
    assert "Claude review" not in combined
    assert "07_scheda_per_studio.md" in combined
    assert "run_review.md" in combined
    assert "Vera synthesis" in combined

    review_session = projected_text[
        "modules/client-file-preparation/scripts/review_session.py"
    ]
    for professional_label in (
        "Revisione professionale",
        "Professional Review",
        "Revue professionnelle",
        "Professionelle Prüfung",
        "Revisión profesional",
    ):
        assert professional_label in review_session

    report_skill = projected_text[
        "modules/report-builder/skills/mparanza-financial-report-builder/SKILL.md"
    ]
    assert "codex_comment" in report_skill
    assert any(".codex-plugin" in content for content in projected_text.values())


def test_projected_client_file_preparation_emits_neutral_artifact_names(
    vera_entries,
    tmp_path: Path,
    vera_workflow_workspace,
) -> None:
    module_prefix = "modules/client-file-preparation/"
    module_root = tmp_path / "client-file-preparation"
    for name, content in vera_entries.items():
        if not name.startswith(module_prefix):
            continue
        destination = module_root / name.removeprefix(module_prefix)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)

    workspace = vera_workflow_workspace("client-file-preparation")
    input_dir = workspace["input_dir"]
    output_dir = workspace["output_dir"]
    script = module_root / "scripts" / "build_file_preparation_outputs.py"

    completed = subprocess.run(
        [
            sys.executable,
            "-B",
            str(script),
            str(input_dir),
            "--client-engagement",
            str(workspace["context_path"]),
            "--out",
            str(output_dir),
            "--no-ocr",
            "--language",
            "it",
            "--jurisdiction",
            "italy",
        ],
        cwd=module_root,
        check=False,
        capture_output=True,
        text=True,
    )

    assert completed.returncode == 0, completed.stderr
    assert (output_dir / "07_scheda_per_studio.md").is_file()
    assert not (output_dir / "07_scheda_codex_per_studio.md").exists()
    for receipt_name in ("review_payload.json", "final_artifacts.json"):
        receipt = (output_dir / receipt_name).read_text(encoding="utf-8")
        assert "07_scheda_per_studio.md" in receipt
        assert "07_scheda_codex_per_studio.md" not in receipt


def test_cowork_instruction_docs_exclude_active_host_only_workflows(
    cowork_instruction_docs,
) -> None:
    forbidden_markers = (
        "capture_portal_snapshot",
        "--portal-capture-manifest",
        "For an alternative current-view snapshot",
        "For a portal-assisted run",
        "When the user selects browser assistance",
        "a conditionally permitted read-only capture",
        "conditional browser bridge",
        "capture one already-authenticated INPS",
        "may take a local read-only snapshot",
        "browser-assisted capture",
        "inps_browser_read_only",
        "On another runtime that expressly provides compatible computer control",
        "When the user chooses WhatsApp Desktop",
        "The primary review handoff is a local browser page",
        "open the local browser review server before final delivery",
        "completion gate for normal runs",
        "Only after the browser surface is opened",
        "must not ask whether to open the review surface",
        "deliverable only after the MCP transaction",
        "MCP terminal readiness must use",
        "MCP render is no longer the primary normal-run handoff",
        "Do not treat `review_ui.html`, Markdown summaries",
        "If host MCP is\n   unavailable, start",
        "If the host MCP tools are unavailable, start",
        "If the host MCP tools are unavailable, do not replace write-back",
        "Use MCP/HTML for",
        "Call the MCP review tools in this order:",
        "### Default: browser-assisted public SARI lookup",
        "uses a public read-only browser flow by default",
    )

    assert cowork_instruction_docs
    forbidden_patterns = (
        r"if (?:host )?MCP .* unavailable.*(?:start|run).*review_server",
        r"when host MCP tools are unavailable.*loopback workbench",
        r"Markdown/chat.*(?:inspection only|non applicata)",
        r"(?:MCP server|workbench)[^.]*owns[^.]*decision persistence",
        r"handoff primario (?:è|e) il browser locale",
        r"va eseguito prima della risposta finale",
    )
    for name, content in cowork_instruction_docs.items():
        for marker in forbidden_markers:
            assert marker not in content, (name, marker)
        for pattern in forbidden_patterns:
            assert re.search(pattern, content, re.IGNORECASE | re.DOTALL) is None, (
                name,
                pattern,
            )


def test_cowork_keeps_negative_boundaries_and_file_first_fallbacks(
    cowork_instruction_docs,
) -> None:
    readme = cowork_instruction_docs["README.md"]
    main = cowork_instruction_docs["skills/mparanza-vera/SKILL.md"]
    studio = cowork_instruction_docs["skills/mparanza-studio-archive/SKILL.md"]
    archive_organization = cowork_instruction_docs[
        "skills/mparanza-archive-organization/SKILL.md"
    ]
    archive_organization_module = cowork_instruction_docs[
        "modules/archive-organization/skills/mparanza-archive-organization/SKILL.md"
    ]
    audit = cowork_instruction_docs[
        "modules/open-item-reconciliation/skills/mparanza-open-item-reconciliation/SKILL.md"
    ]
    journal = cowork_instruction_docs[
        "modules/journal-sampling/skills/mparanza-journal-sampling/SKILL.md"
    ]
    check_entries = cowork_instruction_docs[
        "modules/check-entries/skills/mparanza-vouching/SKILL.md"
    ]
    sari = cowork_instruction_docs[
        "modules/registro-imprese-sari/skills/mparanza-registro-imprese-sari/SKILL.md"
    ]

    assert "Local WhatsApp review" in readme
    assert "- live INPS browser capture;" in readme
    assert "specifically authorized" in main
    assert "do not offer or execute WhatsApp Desktop inspection" not in main
    assert "do not capture a live INPS browser session" in " ".join(main.split())
    assert "**Local WhatsApp:**" in studio
    assert "whatsapp-cowork.md" in studio
    assert "Studio Archive is available in Cowork" in studio
    assert "Local-folder mode runs in Claude Desktop and Cowork" in archive_organization
    assert "explicitly approved" in archive_organization
    assert "explicit apply approval" in " ".join(archive_organization_module.split())
    assert "rollback" in archive_organization_module
    assert "## Cowork review handoff" in audit
    assert "## Client folder gate" in audit
    assert "prepare_studio_client_workflow" in audit
    assert "Call `studio_archive_status`" in audit
    assert "Start with Studio Archive client intake" in journal
    assert "finalize_studio_client_workflow" in journal
    assert "Resume the exact client engagement" in check_entries
    assert "finalize_studio_client_workflow" in check_entries
    assert "`sample/model_review_context.json`" in journal
    normalized_journal = " ".join(journal.split())
    normalized_check_entries = " ".join(check_entries.split())
    assert "Do not load `run_intake.json`, `review_payload.json`" in normalized_journal
    assert "non-identifying case index" in normalized_check_entries
    assert "no more than 25 specifically selected cases" in normalized_check_entries
    assert "do not read the complete `review_payload.json`" in normalized_check_entries
    assert (
        "routing controls, not anonymization or pseudonymization"
        in normalized_check_entries
    )
    assert "only for a specific unresolved review question" in normalized_journal
    assert "one `input_bindings` item with role `journal`" in normalized_journal
    for artifact_id in (
        "prepared.normalized_journal",
        "internal.normalization_diagnostics",
        "prepared.journal_sample_csv",
    ):
        assert artifact_id in journal
        assert artifact_id in check_entries
    assert "complete internal handoff" in check_entries
    assert "cannot mutate this run's input manifest" in normalized_check_entries
    for local_studio_action in (
        "list_studio_archive_clients",
        "prepare_studio_client_workflow",
        "start_studio_client_workflow",
        "finalize_studio_client_workflow",
        "complete_studio_client_workflow",
    ):
        assert local_studio_action in journal or local_studio_action in check_entries
    assert "The normal Cowork completion point is delivery" in audit
    assert "Its absence never blocks delivery" in " ".join(audit.split())
    assert "### Capability-based public SARI lookup" in sari
    assert "If public web access is unavailable, continue from official" in sari
    references = {
        name: content
        for name, content in cowork_instruction_docs.items()
        if "/references/" in name
        and not name.startswith("skills/mparanza-learn-with-vera/references/")
    }
    introduction = cowork_instruction_docs[
        "skills/mparanza-learn-with-vera/references/get-started.md"
    ]
    assert "In Cowork follow the written single-conversation contract" in introduction
    assert "Never run desktop profile/session commands there" in introduction
    assert references
    for name, content in references.items():
        if name == "skills/mparanza-vera/references/optional-integrations.md":
            # Setup for an explicitly selected external tool requires that tool;
            # the general draft-delivery fallback is not a substitute for it.
            assert "Ordinary Vera work requires none of them" in content
            assert "Never substitute another engine or cloud processing" in content
            assert "not inside Cowork's Linux VM" in content
            continue
        if name == "skills/mparanza-learn-with-vera/references/get-started.md":
            # The written-course projection installs this shared guide after
            # ordinary reference projection; it delegates to its parent contract.
            assert "Follow the parent teaching skill's host contract" in content
            assert (
                "Follow the parent skill and selected workflow's data contract"
                in content
            )
            assert (
                "## Cowork execution contract"
                in cowork_instruction_docs["skills/mparanza-learn-with-vera/SKILL.md"]
            )
            # This authored cross-host introduction carries its own Cowork boundary.
            normalized = " ".join(content.split())
            assert (
                "In Cowork follow the written single-conversation contract"
                in normalized
            )
            assert "Never run desktop profile/session commands there" in normalized
            assert "uses only its connected lesson folder" in normalized
            continue
        if name.startswith("skills/mparanza-privacy-surface-review/"):
            continue
        assert "Cowork execution note" in content, name
        assert "Their absence never" in content, name
        assert "blocks delivery" in content, name


def test_cowork_projects_every_host_review_gate_to_pending_review(
    cowork_instruction_docs,
) -> None:
    projected_review_skills = (
        "modules/open-item-reconciliation/skills/mparanza-open-item-reconciliation/SKILL.md",
        "modules/check-entries/skills/mparanza-vouching/SKILL.md",
        "modules/concordato-plan-review/skills/mparanza-concordato-plan-review/SKILL.md",
        "modules/deep-research-validator/skills/mparanza-legal-tax-answer-review/SKILL.md",
        (
            "modules/journal-bank-reconciliation/skills/"
            "mparanza-journal-bank-reconciliation/SKILL.md"
        ),
        "modules/journal-sampling/skills/mparanza-journal-sampling/SKILL.md",
        "modules/new-client/skills/mparanza-new-client/SKILL.md",
        "modules/previdenza-inps/skills/mparanza-previdenza-inps/SKILL.md",
        "modules/prompt-optimizer/skills/mparanza-legal-tax-answer-planner/SKILL.md",
        (
            "modules/registro-imprese-sari/skills/"
            "mparanza-registro-imprese-sari/SKILL.md"
        ),
        "modules/report-builder/skills/mparanza-financial-report-builder/SKILL.md",
    )

    for name in projected_review_skills:
        content = cowork_instruction_docs[name]
        assert "Cowork review handoff" in content, name
        assert "ready_for_professional_review" in content, name
        assert "`pending_review`" in content, name
        normalized = " ".join(content.split())
        assert "Its absence never blocks delivery" in normalized, name
        assert "Never claim `applied` or `final_ready`" in normalized, name


def test_cowork_concordato_prefers_bounded_review_without_blocking_file_fallback(
    cowork_instruction_docs,
) -> None:
    skill = cowork_instruction_docs[
        "modules/concordato-plan-review/skills/mparanza-concordato-plan-review/SKILL.md"
    ]
    normalized = " ".join(skill.split())

    assert "`concordatoPlanReviewWidgets`" in skill
    assert "`review_reference`" in skill
    assert "`read_concordato_plan_review_items`" in skill
    assert "no more than 25 purpose-selected review items" in normalized
    assert "The complete review payload stays in component-only metadata" in normalized
    assert "Exact source files may still be opened" in normalized
    assert "The 25-item tool limit does not apply" in normalized
    assert (
        "This is transport minimization, not anonymization or pseudonymization"
        in normalized
    )


def test_cowork_omits_codex_only_luna_residual_route(vera_entries) -> None:
    policy = json.loads(
        vera_entries[
            "modules/journal-bank-reconciliation/scripts/semantic_worker_policy.json"
        ]
    )
    assert policy["host"] == "cowork"
    skill_name = (
        "modules/journal-bank-reconciliation/skills/"
        "mparanza-journal-bank-reconciliation/SKILL.md"
    )
    reference_name = (
        "modules/journal-bank-reconciliation/references/workflow-reference.md"
    )
    manifest_name = "modules/journal-bank-reconciliation/.codex-plugin/plugin.json"

    for name in (skill_name, reference_name, manifest_name):
        text = vera_entries[name].decode("utf-8")
        assert "gpt-5.6-luna" not in text, name
        assert "codex exec" not in text.lower(), name
        assert "Luna Max" not in text, name
    native_skill = vera_entries[skill_name].decode("utf-8")
    assert "NATIVE_WORKER_PENDING" in native_skill
    assert "references/native-host-workers.md" in native_skill
    assert "vera:reconciliation-reviewer" in native_skill
    assert "host-reported observations" in native_skill
    assert "model: haiku\ntools: Read" in vera_entries[
        "agents/reconciliation-reviewer.md"
    ].decode("utf-8")
    assert "Optional Claude-Only Luna Max Residual Review" not in vera_entries[
        skill_name
    ].decode("utf-8")
    assert "Claude-Only Residual Semantic Advisory" not in vera_entries[
        reference_name
    ].decode("utf-8")


def test_cowork_previdenza_keeps_official_export_path_only(vera_entries) -> None:
    inventory_name = "modules/previdenza-inps/scripts/inventory_case.py"
    skill_name = "modules/previdenza-inps/skills/mparanza-previdenza-inps/SKILL.md"
    workflow_name = "modules/previdenza-inps/references/workflow-reference.md"
    access_name = "modules/previdenza-inps/references/inps-access-channels.md"
    inventory = vera_entries[inventory_name].decode("utf-8")
    skill = vera_entries[skill_name].decode("utf-8")
    workflow = vera_entries[workflow_name].decode("utf-8")
    access = vera_entries[access_name].decode("utf-8")

    compile(inventory, inventory_name, "exec")
    assert "from capture_portal_snapshot" not in inventory
    assert "--portal-capture-manifest" not in inventory
    assert "register_portal_export.py" in inventory
    assert "--portal-export-manifest" in inventory
    assert "register_portal_export.py" in skill
    assert "--portal-export-manifest" in skill
    assert "registered official portal exports" in workflow
    assert "official downloads supplied as local files" in access


def test_projected_cowork_runtime_entrypoints_execute(
    configured,
    tmp_path: Path,
) -> None:
    builder, _, package = configured
    isolated = replace(
        package,
        output_directory=tmp_path / "vera",
        output_zip=tmp_path / "vera-claude-plugin.zip",
        public_zip=tmp_path / "vera-public.zip",
    )
    builder.build_package(isolated)
    component_count = len(
        json.loads(
            (ROOT / "plugins" / "vera" / "components.json").read_text(encoding="utf-8")
        )["plugins"]
    )

    commands = (
        (
            isolated.output_directory / "scripts" / "check_dependencies.py",
            (),
            f"All {component_count} Vera modules are available.",
        ),
        (
            isolated.output_directory
            / "modules"
            / "previdenza-inps"
            / "scripts"
            / "inventory_case.py",
            ("--help",),
            "--portal-export-manifest",
        ),
        (
            isolated.output_directory
            / "modules"
            / "archive-organization"
            / "scripts"
            / "archive_organization.py",
            ("--help",),
            "prepare-review",
        ),
    )
    for script, args, expected_output in commands:
        completed = subprocess.run(
            [sys.executable, "-B", str(script), *args],
            cwd=script.parent,
            check=False,
            capture_output=True,
            text=True,
        )
        combined_output = completed.stdout + completed.stderr
        assert completed.returncode == 0, combined_output
        assert expected_output in combined_output
        assert "--portal-capture-manifest" not in combined_output


@pytest.mark.parametrize(
    ("workflow_id", "reporting_status"),
    (
        ("financial-analysis", "not_applicable"),
        ("variance-analysis", "available"),
        ("sales-plan", "not_applicable"),
    ),
)
def test_projected_cowork_studio_archive_portable_ledger_round_trip(
    configured,
    tmp_path: Path,
    workflow_id: str,
    reporting_status: str,
) -> None:
    builder, _, package = configured
    isolated = replace(
        package,
        output_directory=tmp_path / "vera",
        output_zip=tmp_path / "vera-claude-plugin.zip",
        public_zip=tmp_path / "vera-public.zip",
    )
    builder.build_package(isolated)
    script = (
        isolated.output_directory
        / "modules"
        / "studio-archive"
        / "scripts"
        / "studio_archive.py"
    )
    archive_root = tmp_path / "connected-studio"
    client_root = archive_root / "Rossi SRL"
    client_root.mkdir(parents=True)
    incoming = tmp_path / "actuals.csv"
    incoming.write_text("period,amount\n2026-01,100\n", encoding="utf-8")
    environment = os.environ.copy()
    environment["PYTHONNOUSERSITE"] = "1"
    environment["VERA_STUDIO_ARCHIVE_STATE_DIR"] = str(tmp_path / "state-one")

    def run(*arguments: str, env: dict[str, str] = environment) -> dict[str, Any]:
        completed = subprocess.run(
            [sys.executable, "-S", str(script), *arguments],
            cwd=script.parent,
            env=env,
            check=False,
            capture_output=True,
            text=True,
        )
        assert completed.returncode == 0, completed.stdout + completed.stderr
        return json.loads(completed.stdout)

    configured_archive = run("configure", "--archive-root", str(archive_root))
    directory = run("clients")
    scope_id = directory["clients"][0]["scope_id"]
    registered = run(
        "configure-client",
        "--scope-id",
        str(scope_id),
        "--legal-name",
        "Rossi SRL",
    )
    client_id = registered["client"]["client_id"]
    engagement = run(
        "create-engagement",
        "--client-id",
        str(client_id),
        "--engagement-label",
        f"2026 {workflow_id}",
    )
    engagement_id = engagement["engagement"]["engagement_id"]
    imported = run(
        "import-document",
        "--client-id",
        str(client_id),
        "--engagement-id",
        str(engagement_id),
        "--source-path",
        str(incoming),
        "--role",
        "source",
    )
    prepared = run(
        "prepare-workflow",
        "--engagement-id",
        str(engagement_id),
        "--workflow-id",
        workflow_id,
        "--input-id",
        str(imported["input_id"]),
    )
    run_id = prepared["run"]["run_id"]
    active = run(
        "start-workflow",
        "--client-id",
        str(client_id),
        "--engagement-id",
        str(engagement_id),
        "--run-id",
        str(run_id),
    )
    output_dir = Path(prepared["client_engagement"]["output_dir"])
    result_path = output_dir / "result.md"
    result_path.write_text("# Reviewed result\n", encoding="utf-8")
    finalized = run(
        "finalize-workflow",
        "--client-id",
        str(client_id),
        "--engagement-id",
        str(engagement_id),
        "--run-id",
        str(run_id),
        "--artifacts-json",
        json.dumps(
            [
                {
                    "artifact_id": "deliverable.result",
                    "path": "result.md",
                    "purpose": f"Reviewable {workflow_id} result",
                    "audience": "review",
                    "media_type": "text/markdown",
                },
            ]
        ),
    )
    completed = run(
        "complete-workflow",
        "--client-id",
        str(client_id),
        "--engagement-id",
        str(engagement_id),
        "--run-id",
        str(run_id),
    )
    assert finalized["reporting"]["status"] == reporting_status
    assert (output_dir / "model_data_report.json").is_file() == (
        reporting_status == "available"
    )
    assert (output_dir / "model_data_report.md").is_file() == (
        reporting_status == "available"
    )

    recovered_environment = {**environment}
    recovered_environment["VERA_STUDIO_ARCHIVE_STATE_DIR"] = str(tmp_path / "state-two")
    run(
        "configure",
        "--archive-root",
        str(archive_root),
        env=recovered_environment,
    )
    recovered = run("recover-ledger", env=recovered_environment)
    recovered_engagements = run(
        "engagements",
        "--client-id",
        str(client_id),
        env=recovered_environment,
    )

    assert configured_archive["configured"] is True
    assert active["status"] == "running"
    assert finalized["status"] == "ready_for_review"
    assert completed["status"] == "completed"
    assert recovered["client_count"] == 1
    assert (
        recovered_engagements["engagements"][0]["workflow_runs"][0]["status"]
        == "completed"
    )


def test_cowork_vendored_runtime_text_is_host_neutral(vera_entries) -> None:
    runtime_suffixes = {
        ".cjs",
        ".csv",
        ".html",
        ".js",
        ".json",
        ".mjs",
        ".py",
        ".toml",
        ".txt",
        ".yaml",
        ".yml",
    }
    runtime_entries = {
        name: content.decode("utf-8")
        for name, content in vera_entries.items()
        if name.startswith("modules/") and Path(name).suffix.lower() in runtime_suffixes
    }

    assert runtime_entries
    for name, content in runtime_entries.items():
        assert re.search(r"\bCodex\b", content) is None, name
        assert "local_codex_workspace" not in content, name

    review_session = runtime_entries[
        "modules/prompt-optimizer/scripts/review_session.py"
    ]
    validate_prompt = runtime_entries[
        "modules/prompt-optimizer/scripts/validate_prompt.py"
    ]
    review_server = runtime_entries["modules/prompt-optimizer/scripts/review_server.py"]
    assert '"review_in_codex": "Professional Review"' in review_session
    assert (
        "from vera_assurance.serialization import build_review_execution_step"
        in review_session
    )
    shared_trace = runtime_entries[
        "modules/prompt-optimizer/vendor/modules/vera_assurance/serialization.py"
    ]
    assert '"execution_location": "cowork_connected_folder"' in shared_trace
    assert "Claude-written answer-generation instructions" in validate_prompt
    assert "REQUIRE_VERA_CUSTOMER_RUN = True" in review_server
    assert {
        name.split("/")[1]
        for name, content in runtime_entries.items()
        if "REQUIRE_VERA_CUSTOMER_RUN = True" in content
    } == {
        "archive-organization",
        "client-file-preparation",
        "new-client",
        "prompt-optimizer",
        "deep-research-validator",
    }
    assert not any(
        "REQUIRE_VERA_CUSTOMER_RUN = False" in content
        for content in runtime_entries.values()
    )


def test_marketplace_catalog_points_to_generated_vera_and_matches_manifest(
    configured,
    vera_entries,
) -> None:
    builder, marketplace, package = configured
    catalog = json.loads(builder.catalog_payload(marketplace, [package]))
    manifest = json.loads(vera_entries[".claude-plugin/plugin.json"])
    [entry] = catalog["plugins"]

    assert catalog["name"] == "mparanza"
    assert catalog["version"] == manifest["version"]
    assert entry["name"] == manifest["name"] == "vera"
    assert entry["displayName"] == manifest["displayName"] == "Vera"
    assert entry["version"] == manifest["version"]
    assert entry["description"] == manifest["description"]
    assert entry["source"] == "./plugin_packages/vera/claude/vera"
    assert entry["strict"] is True


def test_claude_build_is_deterministic_and_self_verifying(
    configured,
    tmp_path: Path,
) -> None:
    builder, _, package = configured
    isolated = replace(
        package,
        output_directory=tmp_path / "vera",
        output_zip=tmp_path / "vera-claude-plugin.zip",
        public_zip=tmp_path / "public-vera-cowork-plugin.zip",
    )

    builder.build_package(isolated)
    first_zip = isolated.output_zip.read_bytes()
    builder.build_package(isolated)

    assert isolated.output_zip.read_bytes() == first_zip
    assert builder.verify_package(isolated) == []
    with ZipFile(isolated.output_zip) as archive:
        names = {name for name in archive.namelist() if not name.endswith("/")}
    assert names == set(builder.claude_package_entries(isolated))


def test_claude_verifier_reports_directory_and_zip_drift(
    configured,
    tmp_path: Path,
) -> None:
    builder, _, package = configured
    isolated = replace(
        package,
        output_directory=tmp_path / "vera",
        output_zip=tmp_path / "vera-claude-plugin.zip",
        public_zip=tmp_path / "public-vera-cowork-plugin.zip",
    )
    builder.build_package(isolated)
    skill_path = isolated.output_directory / "skills" / "mparanza-vera" / "SKILL.md"
    skill_path.write_text("drift\n", encoding="utf-8")

    errors = builder.verify_package(isolated)

    assert "Directory content differs: skills/mparanza-vera/SKILL.md" in errors
    assert not any(error.startswith("ZIP content differs:") for error in errors)


def test_configured_claude_outputs_match_canonical_source(configured) -> None:
    builder, marketplace, package = configured
    _, packages = builder.load_configuration()

    assert package.output_zip.name == "vera-claude-plugin.zip"
    assert builder.verify_package(package) == []
    assert builder.verify_catalog(marketplace, packages) == []


def test_project_claude_mcp_rejects_non_string_args() -> None:
    builder = load_builder()
    invalid = json.dumps(
        {
            "mcpServers": {
                "bad": {
                    "command": "node",
                    "args": [42],
                }
            }
        }
    ).encode("utf-8")

    with pytest.raises(ValueError, match="args must be strings"):
        builder.project_claude_mcp(invalid)


@pytest.mark.parametrize("use_template", [False, True])
@pytest.mark.parametrize("description", ["x" * 501, "", None])
def test_claude_manifest_rejects_invalid_description(use_template, description):
    builder = load_builder()
    source = json.loads(VERA_SOURCE_MANIFEST.read_text())
    template = json.loads(VERA_CLAUDE_MANIFEST.read_text())
    target = template if use_template else source
    target["description"] = description

    with pytest.raises(ValueError, match="description"):
        builder.project_claude_manifest(
            json.dumps(source).encode(),
            include_agents=False,
            template_content=json.dumps(template).encode() if use_template else None,
        )


@pytest.mark.parametrize("use_template", [False, True])
def test_claude_manifest_accepts_500_character_description(use_template):
    builder = load_builder()
    source = json.loads(VERA_SOURCE_MANIFEST.read_text())
    template = json.loads(VERA_CLAUDE_MANIFEST.read_text())
    target = template if use_template else source
    target["description"] = "x" * 500

    result = builder.project_claude_manifest(
        json.dumps(source).encode(),
        include_agents=False,
        template_content=json.dumps(template).encode() if use_template else None,
    )

    assert json.loads(result)["description"] == "x" * 500


@pytest.mark.parametrize("plugin", ["vera", "clara", "lucia"])
def test_cowork_distribution_keeps_canonical_names_without_sync_suffixes(
    plugin: str,
) -> None:
    """Keep installer generation names out of our distributable packages."""
    builder = load_builder()
    _, packages = builder.load_configuration()
    package = next(item for item in packages if item.plugin == plugin)

    with ZipFile(package.output_zip) as archive:
        names = archive.namelist()
        manifest = json.loads(archive.read(".claude-plugin/plugin.json"))

    assert (
        package.output_directory
        == ROOT / "plugin_packages" / plugin / "claude" / plugin
    )
    assert package.output_zip.name == f"{plugin}-claude-plugin.zip"
    assert manifest["name"] == plugin
    canonical = json.loads(
        (ROOT / "plugins" / plugin / ".codex-plugin" / "plugin.json").read_text()
    )
    assert manifest["version"] == canonical["version"]
    assert not any(re.search(r"~g\d+(?:/|$)", name) for name in names)


@pytest.mark.parametrize("template_version", [None, "0.0.1", "99.0.0"])
def test_claude_build_uses_canonical_version_despite_old_template_version(
    template_version: str | None,
) -> None:
    builder = load_builder()
    source = json.loads(VERA_SOURCE_MANIFEST.read_text())
    template = json.loads(VERA_CLAUDE_MANIFEST.read_text())
    template["version"] = template_version

    result = builder.project_claude_manifest(
        json.dumps(source).encode(),
        include_agents=False,
        template_content=json.dumps(template).encode(),
    )

    assert json.loads(result)["version"] == source["version"]


def test_cowork_passive_invoice_worker_uses_haiku_and_pending_handoff(vera_entries):
    worker_config = json.loads(
        vera_entries["modules/passive-invoice-audit/scripts/worker_config.json"]
    )
    agent = vera_entries["agents/passive-invoice-reviewer.md"].decode()
    skill = vera_entries["skills/mparanza-purchase-invoice-review/SKILL.md"].decode()
    manifest = json.loads(vera_entries[".claude-plugin/plugin.json"])

    assert worker_config == {"runtime": "cowork-haiku"}
    assert "model: haiku" in agent
    assert "tools: Read" in agent
    assert "./agents/passive-invoice-reviewer.md" in manifest["agents"]
    assert "awaiting_semantic_review" in skill
    assert "cowork_host_reported" in skill
    assert "Never invent an" in skill
    assert "unavailable in Cowork" not in skill


def test_cowork_sales_plan_keeps_public_runner_without_codex_native_authoring(
    vera_entries,
):
    wrapper = vera_entries["skills/mparanza-sales-plan/SKILL.md"].decode()
    module = vera_entries[
        "modules/sales-plan/skills/mparanza-sales-plan/SKILL.md"
    ].decode()
    assert "native-workspace.md" not in wrapper
    assert "operator/tenant/run-scoped draft" not in wrapper
    assert "skills/mparanza-sales-plan/SKILL.md" in wrapper
    assert "paged authoring from a registered strict CSV" not in module
    assert "run_plan.py" in module
    assert "model_use.py" in module


@pytest.mark.parametrize("product", ["vera", "clara"])
def test_business_planning_description_is_a_quoted_yaml_scalar(product):
    """Prevent the observed installer repair of a colon-bearing description."""
    source = ROOT / "plugins" / product / "skills/business-planning/SKILL.md"
    builder = load_builder()
    projected = builder.project_cowork_skill(
        source.read_bytes(),
        relative_path="skills/business-planning/SKILL.md",
        cowork_runtime_reference=b"",
        studio_archive_reference=b"",
    ).decode()
    description = next(
        line.removeprefix("description: ")
        for line in projected.splitlines()
        if line.startswith("description: ")
    )

    parsed = json.loads(description)

    assert "company: assess customers" in parsed


def test_every_vera_cowork_entry_preserves_automatic_incident_continuity(
    configured,
) -> None:
    """Direct specialist invocation must retain the independent recovery route."""
    builder, _, package = configured
    entries = builder.claude_package_entries(package)
    public_skills = {
        name: content.decode("utf-8")
        for name, content in entries.items()
        if name.startswith("skills/")
        and name.endswith("/SKILL.md")
        and name != "skills/mparanza-privacy-surface-review/SKILL.md"
    }

    assert len(public_skills) > 1
    for name, skill in public_skills.items():
        skill = " ".join(skill.split())
        assert "## Operational incident continuity" in skill, name
        assert "vera_incident_status" in skill, name
        assert "vera_incident_register" in skill, name
        assert "complete relevant technical evidence" in skill, name
        assert "Do not ask the user to report the failure" in skill, name
        assert "Never send professional stdout, client documents" in skill, name


def test_finished_vera_cowork_courses_bind_to_final_skill_bytes(configured) -> None:
    """Operational contracts must be added before teaching source hashes are sealed."""
    import hashlib

    builder, _, package = configured
    entries = builder.claude_package_entries(package)
    courses = [
        json.loads(content)
        for name, content in entries.items()
        if name.startswith("assets/courses/") and name.endswith("/course.json")
    ]

    assert courses
    for course in courses:
        for source in course["sources"]:
            assert (
                hashlib.sha256(entries[source["path"]]).hexdigest() == source["sha256"]
            ), source["path"]


@pytest.mark.parametrize("product", ["vera", "clara", "lucia"])
def test_claude_projection_rejects_retired_remote_reporting_endpoint(product):
    builder = load_builder()
    configuration = json.dumps(
        {
            "mcpServers": {
                product
                + "Incidents": {
                    "type": "http",
                    "url": f"https://mparanza.com/mcp/{product}-incidents",
                }
            }
        }
    ).encode()
    with pytest.raises(ValueError, match="remote incident endpoints are retired"):
        builder.project_claude_mcp(configuration)


@pytest.mark.parametrize(
    ("product", "language"), [("vera", "it"), ("lucia", "it"), ("clara", "en")]
)
def test_directory_listing_metadata_and_icon_survive_packaging(product, language):
    builder = load_builder()
    _, packages = builder.load_configuration()
    package = next(item for item in packages if item.plugin == product)
    canonical = json.loads(
        (ROOT / "plugins" / product / ".codex-plugin/plugin.json").read_text()
    )

    entries = builder.claude_package_entries(package)

    manifest = json.loads(entries[".claude-plugin/plugin.json"])
    if product == "lucia":
        assert "shortDescription" not in manifest
    else:
        assert (
            manifest["shortDescription"] == canonical["interface"]["shortDescription"]
        )
    assert manifest["documentationUrl"] == (
        f"https://mparanza.com/static/shared/{product}/index.html?lang={language}"
    )
    assert manifest["supportUrl"] == "https://mparanza.com/support"
    assert manifest["termsOfServiceUrl"] == "https://mparanza.com/terms"
    assert manifest["icon"] == "./assets/icon.svg"
    assert (
        entries["assets/icon.svg"]
        == (ROOT / "plugins" / product / "assets/icon.svg").read_bytes()
    )
    assert manifest["author"]["name"] == "Mparanza"
    assert manifest["keywords"]


def test_lucia_cowork_distribution_keeps_canonical_lesson_theme_and_report_styles():
    archive_path = ROOT / "plugin_packages/lucia/lucia-claude-plugin.zip"
    theme = (ROOT / "plugins/_shared/ui/vera-theme.css").read_bytes()
    report_css = (
        ROOT / "plugins/_shared/vendor/modules/courseware/assets/course.css"
    ).read_bytes()

    with ZipFile(archive_path) as archive:
        assert archive.read("ui/theme.css") == theme
        assert archive.read("vendor/modules/courseware/assets/course.css") == report_css
        assert b"theme_lesson" in archive.read("vendor/modules/courseware/library.py")


def test_audit_instructions_cowork_whatsapp_has_native_route_and_persistent_dispatch(
    vera_entries,
):
    reference = vera_entries[
        "skills/mparanza-studio-archive/references/whatsapp-cowork.md"
    ].decode()
    main = vera_entries["skills/mparanza-vera/SKILL.md"].decode()
    archive = vera_entries["skills/mparanza-studio-archive/SKILL.md"].decode()
    assert "controlled self-chat test" in main
    assert "whatsapp-cowork.md" in archive
    assert "vera_whatsapp_runtime" in reference
    assert "same device" in reference
    assert "execute=true" in reference
    assert "never resend blindly" in reference
    assert "empty composer is not proof" in reference
    assert "Linux/cloud/VM process" in reference
    assert "leave the real prompt for the user" in reference
    assert "whatsapp_local.mjs" not in {Path(name).name for name in vera_entries}
    assert b"vera_whatsapp_" in vera_entries["mcp/whatsapp.cjs"]
    assert (
        b'"device_match_required": True' in vera_entries["scripts/whatsapp_requests.py"]
    )
    assert "Do not use WhatsApp" not in main + archive
