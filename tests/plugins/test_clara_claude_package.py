from __future__ import annotations

import importlib.util
import io
import json
import re
import subprocess
import sys
import tarfile
from dataclasses import replace
from pathlib import Path
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[2]
BUILD_SCRIPT = ROOT / "scripts" / "build_claude_plugin_zip.py"
CLARA_SOURCE_MANIFEST = ROOT / "plugins" / "clara" / ".codex-plugin" / "plugin.json"
CLARA_CLAUDE_MANIFEST = ROOT / "plugins" / "clara" / ".claude-plugin" / "plugin.json"
EXPECTED_ROOT_SKILLS = {
    "privacy-surface-review",
    "learn-with-clara",
    "advisory-deliverable-validator",
    "advisory-brief-planner",
    "advisory-case-director",
    "attribute-reporting",
    "brand-fit",
    "business-planning",
    "claim-basis-map",
    "clara",
    "html-deck",
    "reporting-engine",
    "research-video",
    "studio-archive",
}


def test_git_catalog_source_contains_archive_runtime_without_rebuilding() -> None:
    catalog = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
    source = next(p for p in catalog["plugins"] if p["name"] == "clara")[
        "source"
    ].removeprefix("./")
    snapshot = subprocess.run(
        ["git", "archive", "HEAD", "--", source],
        cwd=ROOT,
        capture_output=True,
        check=True,
    )
    with tarfile.open(fileobj=io.BytesIO(snapshot.stdout)) as archive:
        shipped = set(archive.getnames())
    required = {
        "scripts/clara_studio_archive.py",
        "modules/studio-archive/scripts/archive_core.py",
        "modules/studio-archive/scripts/client_ledger.py",
        "skills/mparanza-studio-archive/SKILL.md",
        "privacy/contracts/studio-archive.json",
    }
    assert {f"{source}/{name}" for name in required} <= shipped


def load_builder():
    # Match the CLI entrypoint import path when loading its script directly.
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "build_clara_claude_plugin_zip",
        BUILD_SCRIPT,
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def configured_clara():
    builder = load_builder()
    marketplace, packages = builder.load_configuration()
    package = next(package for package in packages if package.plugin == "clara")
    return builder, marketplace, packages, package


@pytest.fixture(scope="module")
def clara_entries(configured_clara):
    builder, _, _, package = configured_clara
    return builder.claude_package_entries(package)


def test_clara_manifest_matches_canonical_identity_and_listing(clara_entries) -> None:
    source = json.loads(CLARA_SOURCE_MANIFEST.read_text(encoding="utf-8"))
    template = json.loads(CLARA_CLAUDE_MANIFEST.read_text(encoding="utf-8"))
    manifest = json.loads(clara_entries[".claude-plugin/plugin.json"])

    assert source["version"] == manifest["version"]
    assert manifest["name"] == "clara"
    assert manifest["displayName"] == "Clara"
    assert manifest["homepage"].endswith("/clara/index.html?lang=en")
    assert manifest["description"].startswith("AI companion for consultants.")
    assert manifest["skills"] == "./skills/"
    assert manifest["agents"] == ["./agents/clara.md"]
    assert "interface" not in manifest
    # Claude auto-loads this file; declaring it would load it twice.
    assert "hooks" not in template
    assert "hooks" not in manifest
    assert "hooks/hooks.json" in clara_entries
    assert "mcpServers" not in manifest


def test_clara_package_uses_claude_archive_name(configured_clara) -> None:
    _, _, _, package = configured_clara

    assert package.output_zip.name == "clara-claude-plugin.zip"
    assert (
        package.public_zip
        == ROOT / "static/shared/clara/downloads/clara-cowork-plugin.zip"
    )


def test_clara_failed_build_preserves_public_release(
    configured_clara, tmp_path, monkeypatch
) -> None:
    builder, _, _, package = configured_clara
    public = tmp_path / "public.zip"
    public.write_bytes(b"previous release")

    def fail_write(*args):
        raise ValueError("Invalid candidate")

    monkeypatch.setattr(builder, "_write_zip", fail_write)
    with pytest.raises(ValueError, match="Invalid candidate"):
        builder.build_package(replace(package, public_zip=public))
    assert public.read_bytes() == b"previous release"


def test_clara_cowork_includes_claude_agent(clara_entries) -> None:
    agent = clara_entries["agents/clara.md"].decode("utf-8")

    assert "You are Clara" in agent
    assert "connected folder" in agent


def test_clara_cowork_retains_specialist_runtime_files(clara_entries) -> None:
    required_runtime_files = {
        "skills/mparanza-advisory-deliverable-validator/scripts/advisory_validation.py",
        "skills/mparanza-advisory-deliverable-validator/references/advisory-contract.md",
        "skills/mparanza-advisory-deliverable-validator/references/advisory_validation_review.schema.json",
        "skills/mparanza-claim-basis-map/scripts/render_claim_basis_map.py",
        "skills/mparanza-html-deck/assets/deck-engine/deck.css",
        "skills/mparanza-html-deck/scripts/build_html_deck.py",
        "skills/mparanza-html-deck/scripts/validate_html_deck.py",
        "skills/mparanza-research-video/scripts/research_video.py",
        "scripts/clara_studio_archive.py",
        "modules/studio-archive/scripts/archive_core.py",
        "modules/studio-archive/scripts/client_ledger.py",
    }

    assert required_runtime_files <= set(clara_entries)
    assert not any("mcp" in Path(name).parts for name in clara_entries)


def test_clara_cowork_exposes_only_reviewed_root_skills(clara_entries) -> None:
    root_skills = {
        Path(name).parts[1]
        for name in clara_entries
        if name.startswith("skills/")
        and name.endswith("/SKILL.md")
        and len(Path(name).parts) == 3
    }

    assert root_skills == {f"mparanza-{name}" for name in EXPECTED_ROOT_SKILLS}
    for omitted in (
        "beautify-deck",
        "deck-correction",
        "interview",
        "transcribe",
    ):
        assert not any(
            name.startswith(f"skills/mparanza-{omitted}/") for name in clara_entries
        )


def test_clara_cowork_includes_reviewed_feedback_and_omits_other_host_paths(
    clara_entries,
) -> None:
    forbidden_exact = {
        "scripts/check_for_update.py",
        "scripts/launch_hosted_voice.py",
        "scripts/manage_hosted_interview.py",
        "scripts/upload_hosted_audio.py",
    }

    assert forbidden_exact.isdisjoint(clara_entries)
    assert "scripts/change_requests.py" in clara_entries
    assert "scripts/check_change_requests.py" in clara_entries
    servers = json.loads(clara_entries[".mcp.json"])["mcpServers"]
    assert set(servers) == {"clara"}
    assert servers["clara"]["args"] == [
        "${CLAUDE_PLUGIN_ROOT}/scripts/on_demand_mcp.cjs"
    ]
    services = json.loads(clara_entries["mcp-services.json"])["mcpServers"]
    assert set(services) == {"claraIncidentHost", "claraReports"}
    assert services["claraReports"]["args"] == [
        "${CLAUDE_PLUGIN_ROOT}/scripts/report_mcp.cjs"
    ]
    assert "ui/report.html" in clara_entries
    assert services["claraIncidentHost"]["command"] == "node"
    assert "url" not in services["claraIncidentHost"]
    assert "scripts/incident_tool_schemas.json" in clara_entries
    assert "privacy/registry.json" in clara_entries
    assert "privacy/contracts/index.json" in clara_entries
    assert "skills/mparanza-privacy-surface-review/SKILL.md" in clara_entries
    assert not any(name.endswith("/agents/openai.yaml") for name in clara_entries)
    assert not any(".codex-plugin/" in name for name in clara_entries)
    assert not any(
        name.endswith((".app.json", ".pyc"))
        or (name.endswith(".mcp.json") and name != ".mcp.json")
        for name in clara_entries
    )
    assert not any("beautify" in name.lower() for name in clara_entries)


def test_clara_cowork_does_not_install_during_session_start(
    clara_entries,
) -> None:
    hooks = json.loads(clara_entries["hooks/hooks.json"])
    command_hooks = hooks["hooks"]["SessionStart"][0]["hooks"]

    assert command_hooks == [
        {
            "type": "command",
            "command": (
                'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/check_change_requests.py"'
            ),
            "timeout": 10,
        },
    ]
    assert "scripts/bootstrap_python_dependencies.py" in clara_entries
    scatter = clara_entries[
        "modules/scatter-bubble-analysis/skills/mparanza-scatter-bubble-analysis/SKILL.md"
    ].decode()
    assert "python scripts/check_dependencies.py" not in scatter
    assert (
        "--module scatter-bubble-analysis run scripts/check_dependencies.py" in scatter
    )
    requirements = clara_entries["requirements.txt"].decode("utf-8")
    assert "-r modules/reporting-engine/requirements.txt" in requirements
    reporting_requirements = clara_entries[
        "modules/reporting-engine/requirements.txt"
    ].decode("utf-8")
    assert "polars>=1.0" in reporting_requirements


def test_clara_cowork_vendors_every_registered_analysis_component(
    clara_entries,
) -> None:
    components = json.loads(
        (ROOT / "plugins" / "clara" / "components.json").read_text(encoding="utf-8")
    )["plugins"]

    for component in components:
        assert any(
            name.startswith(f"modules/{component}/") for name in clara_entries
        ), component


def test_cowork_research_video_preserves_local_bundle_path_without_hosted_action(
    clara_entries,
) -> None:
    skill = clara_entries["skills/mparanza-research-video/SKILL.md"].decode()
    catalog = clara_entries[
        "skills/mparanza-clara/references/workflow-catalog.md"
    ].decode()

    assert "https://mparanza.com/case-notes/research-video/voice" not in skill
    assert "Hosted voice generation is unavailable in Cowork" in catalog
    assert "research_video.py attach-voice" in skill
    assert "research_video.py render" in skill
    assert "research_video.py verify" in skill
    assert "changed request/approval hashes" in skill
    assert "rendering is blocked by the missing bundle" in skill


def test_full_research_video_source_keeps_authorized_hosted_generation() -> None:
    skill = (ROOT / "plugins/clara/skills/research-video/SKILL.md").read_text()

    assert "Open `https://mparanza.com/case-notes/research-video/voice`" in skill
    assert "research_video.py attach-voice" in skill


def test_clara_cowork_instructions_are_host_neutral(clara_entries) -> None:
    instruction_docs = {
        name: content.decode("utf-8")
        for name, content in clara_entries.items()
        if (
            name.endswith("/SKILL.md")
            or Path(name).name == "README.md"
            or ("/references/" in name and name.endswith(".md"))
        )
    }
    # Developer governance must describe all reviewed hosts accurately; only
    # professional instructions are rewritten for the installed Cowork host.
    combined = "\n".join(
        text
        for name, text in instruction_docs.items()
        if not name.startswith("skills/mparanza-privacy-surface-review/")
    )

    assert (
        "This package is for Claude Cowork"
        in instruction_docs["skills/mparanza-clara/SKILL.md"]
    )
    assert (
        "image-generation capability"
        in instruction_docs["skills/mparanza-clara/SKILL.md"]
    )
    assert (
        "## Plugin Improvement Feedback"
        in instruction_docs["skills/mparanza-clara/SKILL.md"]
    )
    assert (
        "without a support questionnaire"
        in instruction_docs["skills/mparanza-clara/SKILL.md"]
    )
    assert "claraIncidents" not in combined
    assert (
        "clara_workflow_usage" not in instruction_docs["skills/mparanza-clara/SKILL.md"]
    )
    assert (
        "HTTPS browser recovery page"
        in instruction_docs["skills/mparanza-clara/SKILL.md"]
    )
    assert (
        "https://mparanza.com/clara/incident-recovery"
        in instruction_docs["skills/mparanza-clara/references/incident-recovery.md"]
    )
    assert "actual signed receipt" in instruction_docs["skills/mparanza-clara/SKILL.md"]
    assert (
        "Professional capability gap"
        in instruction_docs["skills/mparanza-clara/SKILL.md"]
    )
    assert (
        "Clara workflow: clara:<specialist-skill>"
        in instruction_docs["skills/mparanza-clara/SKILL.md"]
    )
    catalog = instruction_docs["skills/mparanza-clara/references/workflow-catalog.md"]
    catalogued = set(re.findall(r"^- `([a-z0-9-]+)`:", catalog, re.MULTILINE))
    assert catalogued == {
        f"mparanza-{name}"
        for name in EXPECTED_ROOT_SKILLS - {"clara", "privacy-surface-review"}
    }
    assert (
        "../mparanza-clara/references/workflow-catalog.md"
        in instruction_docs["skills/mparanza-advisory-brief-planner/SKILL.md"]
    )
    for marker in (
        "ChatGPT",
        "Codex",
        "OpenAI",
        "developers.openai.com",
        "beautify-deck",
        "Beautify Deck",
        "`deck-correction`",
        "`interview`",
        "`transcribe`",
    ):
        assert marker not in combined


def test_clara_cowork_directory_and_zip_are_deterministic(
    configured_clara,
    tmp_path: Path,
) -> None:
    builder, _, _, package = configured_clara
    isolated = replace(
        package,
        output_directory=tmp_path / "clara",
        output_zip=tmp_path / "clara-claude-plugin.zip",
        public_zip=tmp_path / "public-clara-cowork-plugin.zip",
    )

    builder.build_package(isolated)
    first_zip = isolated.output_zip.read_bytes()
    builder.build_package(isolated)

    assert isolated.output_zip.read_bytes() == first_zip
    assert builder.verify_package(isolated) == []
    with ZipFile(isolated.output_zip) as archive:
        names = {name for name in archive.namelist() if not name.endswith("/")}
        assert archive.testzip() is None
    assert names == set(builder.claude_package_entries(isolated))


def test_marketplace_catalog_contains_configured_plugins(configured_clara) -> None:
    builder, marketplace, packages, package = configured_clara
    catalog = json.loads(builder.catalog_payload(marketplace, packages))
    entries = {entry["name"]: entry for entry in catalog["plugins"]}

    assert set(entries) == {"clara", "lucia", "vera"}
    assert entries["clara"]["source"] == "./plugin_packages/clara/claude/clara"
    assert (
        entries["clara"]["version"]
        == json.loads(CLARA_SOURCE_MANIFEST.read_text(encoding="utf-8"))["version"]
    )
    assert entries["clara"]["strict"] is True
    assert "version" not in catalog
    assert builder.verify_package(package) == []
