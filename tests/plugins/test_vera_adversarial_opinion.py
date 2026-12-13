"""Exercise the opinion lifecycle with synthetic, already-authored reviews."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "plugins/deep-research-validator/scripts/adversarial_opinion.py"


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def opinion() -> Any:
    return _load("test_vera_adversarial_module", SCRIPT)


@pytest.fixture(scope="module")
def examples() -> Any:
    return _load(
        "test_vera_adversarial_review_examples",
        ROOT / "tests/plugins/test_vera_validated_answer_pipeline.py",
    )


def _write(path: Path, value: dict[str, Any]) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def _phase(
    path: Path,
    examples: Any,
    *,
    opposing: bool = False,
    generation_route: str = "codex_direct",
) -> None:
    path.mkdir(exist_ok=True)
    if not (path / "answer_contract.json").is_file():
        contract = examples._answer_contract(generation_route, "legal opinion")
        contract["adversarial_policy"] = "required"
        _write(path / "answer_contract.json", contract)
    review = examples._claims_review("legal opinion")
    if opposing:
        # Separate fictional authority; the test verifies packaging, not law.
        review = json.loads(json.dumps(review).replace("30 days", "20 days"))
    _write(path / "claims_review.json", review)
    document = review["validated_document"]
    (path / "validated_document.md").write_text(document + "\n")
    _write(
        path / "document_inventory.json", {"character_count": len(document), "urls": []}
    )
    passage = (
        "The response must be filed within 20 days."
        if opposing
        else "The response must be filed within 30 days."
    )
    _write(
        path / "source_inventory.json",
        {
            "sources": [
                {"source_id": "source-001", "status": "available", "excerpt": passage}
            ]
        },
    )


def _assessment(
    root: Path, *, outcome: str = "credible_counterposition"
) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "language": "it",
        "brief_sha256": hashlib.sha256(
            (root / "adversarial_brief.json").read_bytes()
        ).hexdigest(),
        "outcome": outcome,
        "rationale": "Synthetic model-authored assessment for lifecycle testing.",
        "search_record": [
            {
                "question": "Which fictional deadline applies?",
                "search_or_source": "Reviewed fictional rule B",
                "finding": "Rule B contains a different deadline.",
                "source_refs": ["source-001"],
            }
        ],
        "comparison": {
            "original_conclusion": "The original applies fictional rule A.",
            "opposing_conclusion": "The opposing reading applies fictional rule B.",
            "decisive_issues": ["Applicability of rule B."],
            "evidence_gaps": [],
            "professional_choices": ["Assess applicability."],
            "original_position_effect": "unchanged",
            "effect_analysis": "The original remains a supported position.",
        },
        "comparison_review": {
            "status": "reviewed",
            "analysis": "Both reviewed positions were compared.",
        },
    }


def _case(root: Path, opinion: Any, examples: Any) -> dict[str, Any]:
    _phase(root / "position", examples)
    opinion.prepare_adversarial(root)
    _phase(root / "adversarial", examples, opposing=True)
    assessment = _assessment(root)
    _write(root / "adversarial_assessment.json", assessment)
    return assessment


def test_supported_original_gets_separately_reviewed_opposing_delivery(
    tmp_path: Path, opinion: Any, examples: Any
) -> None:
    _case(tmp_path, opinion, examples)

    delivery = opinion.package_opinion(tmp_path)

    assert delivery["status"] == "complete"
    assert delivery["original_validation_readiness"] == "reviewed_answer_ready"
    assert delivery["adversarial_validation_readiness"] == "reviewed_answer_ready"
    assert delivery["adversarial_outcome"] == "credible_counterposition"
    assert "opinion_comparison.md" in delivery["files"]
    assert (
        "Parere e posizione contraria" in (tmp_path / "opinion_package.md").read_text()
    )
    assert opinion.verify_opinion(tmp_path) == delivery


@pytest.mark.parametrize(
    "outcome", ["no_substantial_counterposition", "evidence_limited"]
)
def test_bounded_negative_or_limited_result_is_preserved(
    tmp_path: Path, opinion: Any, examples: Any, outcome: str
) -> None:
    assessment = _case(tmp_path, opinion, examples)
    assessment["outcome"] = outcome
    assessment["rationale"] = (
        "The examined fictional evidence does not resolve applicability."
    )
    assessment["comparison"][
        "opposing_conclusion"
    ] = "No substantial opposing case established within the examined scope."
    _write(tmp_path / "adversarial_assessment.json", assessment)

    delivery = opinion.package_opinion(tmp_path)

    assert delivery["adversarial_outcome"] == outcome
    assert delivery["status"] == (
        "evidence_limited" if outcome == "evidence_limited" else "complete"
    )
    assert (
        "No substantial opposing case"
        in (tmp_path / "opinion_comparison.md").read_text()
    )


@pytest.mark.parametrize(
    "outcome,revision,expected",
    [
        ("not_reliable", "required", "not_reliable"),
        ("evidence_limited", "not_required", "evidence_limited"),
        (
            "professional_review_required",
            "professional_review_required",
            "professional_review_required",
        ),
    ],
)
def test_preparation_does_not_gate_on_original_validation_outcome(
    tmp_path: Path,
    opinion: Any,
    examples: Any,
    outcome: str,
    revision: str,
    expected: str,
) -> None:
    _phase(tmp_path / "position", examples)
    path = tmp_path / "position/claims_review.json"
    review = json.loads(path.read_text())
    review["overall_assessment"]["outcome"] = outcome
    review["document_revision"]["status"] = revision
    _write(path, review)

    brief = opinion.prepare_adversarial(tmp_path)

    assert brief["original_validation_readiness"] == expected
    assert (tmp_path / "adversarial/answer_contract.json").is_file()


@pytest.mark.parametrize("generation_route", ["codex_direct", "deep_research_plugin"])
def test_informational_contract_cannot_start_an_opposing_examination(
    tmp_path: Path, opinion: Any, examples: Any, generation_route: str
) -> None:
    _phase(tmp_path / "position", examples, generation_route=generation_route)
    path = tmp_path / "position/answer_contract.json"
    contract = json.loads(path.read_text())
    contract.update(
        adversarial_policy="not_required",
        adversarial_rationale="The user asked to understand the rules, not for a position.",
    )
    _write(path, contract)
    original = path.read_bytes()

    with pytest.raises(ValueError, match="adversarial_policy=required"):
        opinion.prepare_adversarial(tmp_path)

    assert path.read_bytes() == original
    assert not (tmp_path / "adversarial").exists()
    assert not (tmp_path / "adversarial_brief.json").exists()
    assert not (tmp_path / "opinion_progress.json").exists()


@pytest.mark.parametrize("generation_route", ["codex_direct", "deep_research_plugin"])
def test_informational_answer_can_finish_ordinary_validation_without_opinion_package(
    tmp_path: Path, examples: Any, generation_route: str
) -> None:
    # Synthetic, authored evidence tests packaging, not legal truth or intent inference.
    source = tmp_path / "input"
    _phase(source, examples, generation_route=generation_route)
    contract_path = source / "answer_contract.json"
    contract = json.loads(contract_path.read_text())
    contract.update(
        document_type="informational research note",
        purpose="Explain the published response deadline",
        adversarial_policy="not_required",
        adversarial_rationale="The requested result is an explanation of the rule.",
    )
    _write(contract_path, contract)
    _write(
        source / "claims_review.json",
        examples._claims_review(contract["document_type"]),
    )
    validator = examples._load_script(
        f"scope_validator_{generation_route}",
        ROOT / "plugins/deep-research-validator/scripts/package_validation.py",
    )
    output = tmp_path / "validation"

    paths = validator.write_validation_package(
        source / "document_inventory.json",
        source / "source_inventory.json",
        source / "claims_review.json",
        output,
        answer_contract_path=contract_path,
    )

    audit = json.loads(paths["validation_audit"].read_text())
    assert audit["delivery_readiness"] == "reviewed_answer_ready"
    assert json.loads(paths["answer_contract"].read_text()) == contract
    assert (
        paths["validated_document"].read_text().strip()
        == examples._claims_review(contract["document_type"])["validated_document"]
    )
    assert not (output / "position").exists()
    assert not (output / "adversarial").exists()
    assert not (output / "opinion_delivery.json").exists()


def test_original_validation_alone_cannot_complete_opinion_journey(
    tmp_path: Path, opinion: Any, examples: Any
) -> None:
    _phase(tmp_path / "position", examples)
    opinion.prepare_adversarial(tmp_path)

    with pytest.raises(ValueError, match="Missing adversarial/"):
        opinion.package_opinion(tmp_path)


def test_stale_original_cannot_be_paired_with_prior_counter_opinion(
    tmp_path: Path, opinion: Any, examples: Any
) -> None:
    _case(tmp_path, opinion, examples)
    (tmp_path / "position/validated_document.md").write_text(
        "Changed original position."
    )

    with pytest.raises(ValueError, match="Original position changed"):
        opinion.package_opinion(tmp_path)


@pytest.mark.parametrize(
    "field", ["jurisdiction", "output_language", "evidence_display"]
)
def test_opposing_contract_cannot_change_original_basis(
    tmp_path: Path, opinion: Any, examples: Any, field: str
) -> None:
    _case(tmp_path, opinion, examples)
    path = tmp_path / "adversarial/answer_contract.json"
    contract = json.loads(path.read_text())
    contract[field] = "Changed basis"
    _write(path, contract)

    with pytest.raises(ValueError, match="bound jurisdiction"):
        opinion.package_opinion(tmp_path)


def test_missing_counter_source_reference_is_rejected(
    tmp_path: Path, opinion: Any, examples: Any
) -> None:
    _case(tmp_path, opinion, examples)
    path = tmp_path / "adversarial/source_inventory.json"
    _write(path, {"sources": []})

    with pytest.raises(ValueError, match="source reference"):
        opinion.package_opinion(tmp_path)


@pytest.mark.parametrize(
    "filename",
    [
        "opinion_comparison.md",
        "adversarial/validated_document.md",
        "position/claims_review.json",
    ],
)
def test_reopen_rejects_changed_delivered_artifacts(
    tmp_path: Path, opinion: Any, examples: Any, filename: str
) -> None:
    _case(tmp_path, opinion, examples)
    opinion.package_opinion(tmp_path)
    (tmp_path / filename).write_text("Unreviewed edit")

    with pytest.raises(ValueError, match="changed opinion artifact"):
        opinion.verify_opinion(tmp_path)


def test_reprepare_invalidates_previously_completed_delivery(
    tmp_path: Path, opinion: Any, examples: Any
) -> None:
    _case(tmp_path, opinion, examples)
    opinion.package_opinion(tmp_path)
    opinion.prepare_adversarial(tmp_path)

    with pytest.raises(ValueError, match="last preparation"):
        opinion.verify_opinion(tmp_path)


def test_new_counter_evidence_invalidates_delivery(
    tmp_path: Path, opinion: Any, examples: Any
) -> None:
    _case(tmp_path, opinion, examples)
    opinion.package_opinion(tmp_path)
    (tmp_path / "adversarial/new-evidence.txt").write_text("New material evidence")

    with pytest.raises(ValueError, match="Opinion phase changed"):
        opinion.verify_opinion(tmp_path)


def test_counter_opinion_cannot_be_replaced_without_review(
    tmp_path: Path, opinion: Any, examples: Any
) -> None:
    _case(tmp_path, opinion, examples)
    (tmp_path / "adversarial/validated_document.md").write_text(
        "A different counter-opinion"
    )

    with pytest.raises(ValueError, match="reviewed text differs"):
        opinion.package_opinion(tmp_path)


@pytest.mark.parametrize(
    "effect", ["revision_required", "professional_review_required"]
)
def test_comparison_objection_preserves_required_followup(
    tmp_path: Path, opinion: Any, examples: Any, effect: str
) -> None:
    assessment = _case(tmp_path, opinion, examples)
    assessment["comparison"]["original_position_effect"] = effect
    _write(tmp_path / "adversarial_assessment.json", assessment)

    delivery = opinion.package_opinion(tmp_path)

    assert delivery["status"] == effect
    assert delivery["original_validation_readiness"] == "reviewed_answer_ready"


def test_source_capture_cannot_escape_run(
    tmp_path: Path, opinion: Any, examples: Any
) -> None:
    _case(tmp_path, opinion, examples)
    source_path = tmp_path / "adversarial/source_inventory.json"
    sources = json.loads(source_path.read_text())
    sources["sources"][0]["captured_text_path"] = "../../other-case.txt"
    _write(source_path, sources)

    with pytest.raises(ValueError, match="Invalid artifact path"):
        opinion.package_opinion(tmp_path)


def test_symlink_evidence_is_rejected(
    tmp_path: Path, opinion: Any, examples: Any
) -> None:
    _case(tmp_path, opinion, examples)
    (tmp_path / "adversarial/source-copy.txt").symlink_to(
        tmp_path / "position/validated_document.md"
    )

    with pytest.raises(ValueError, match="Symlink artifact rejected"):
        opinion.package_opinion(tmp_path)


def test_cli_rejects_unbound_client_context(tmp_path: Path) -> None:
    context = tmp_path / "context.json"
    _write(context, {})

    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "prepare",
            "--output-dir",
            str(tmp_path),
            "--client-engagement",
            str(context),
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
    assert not (tmp_path / "adversarial_brief.json").exists()


@pytest.mark.parametrize(
    "generation_route",
    [
        "codex_direct",
        "deep_research_plugin",
        "chatgpt_deep_research",
        "external_document",
    ],
)
def test_counter_contract_uses_current_host_without_repeating_original_route(
    tmp_path: Path, opinion: Any, examples: Any, generation_route: str
) -> None:
    _phase(tmp_path / "position", examples, generation_route=generation_route)
    original = (tmp_path / "position/answer_contract.json").read_bytes()

    brief = opinion.prepare_adversarial(tmp_path)

    assert "adversarial_policy" not in brief["counter_contract"]
    assert brief["counter_contract"]["generation_route"] == "codex_direct"
    assert brief["counter_contract"]["validation_scope"] == "all_material_claims"
    assert (tmp_path / "position/answer_contract.json").read_bytes() == original


@pytest.fixture
def completed_case(tmp_path: Path, opinion: Any, examples: Any) -> tuple[Path, Path]:
    """Seal a real Studio Archive run so reopening tests the actual boundary."""
    ledger = _load(
        "adversarial_test_ledger",
        ROOT / "plugins/studio-archive/scripts/client_ledger.py",
    )
    reports = _load("adversarial_test_model_data", ROOT / "tests/model_data_helpers.py")
    client = tmp_path / "Synthetic Client"
    client.mkdir()
    client_id = "client_aaaaaaaaaaaaaaaaaaaaaaaa"
    ledger.create_client_manifest(client, client_id)
    engagement = ledger.create_engagement(
        client, client_id, "Synthetic opinion exercise"
    )
    source = tmp_path / "source.txt"
    source.write_text("Fictional source for lifecycle verification.")
    imported = ledger.import_document(
        client, client_id, engagement["engagement_id"], source, "source"
    )
    prepared = ledger.prepare_run(
        client,
        client_id,
        engagement["engagement_id"],
        "deep-research-validator",
        "adversarial-regression",
        input_ids=[imported["receipt"]["input_id"]],
    )
    run_id = prepared["run"]["run_id"]
    running = ledger.start_run(client, engagement["engagement_id"], run_id)
    output = Path(running["output_dir"])
    _case(output, opinion, examples)
    opinion.package_opinion(output)
    reports.write_no_model_report(output, "deep-research-validator", run_id)
    declarations = [
        {
            "artifact_id": f"artifact_{index:03d}",
            "path": path.relative_to(output).as_posix(),
            "purpose": "Preserve the synthetic opinion review artifact.",
            "audience": "review",
            "media_type": "application/octet-stream",
        }
        for index, path in enumerate(sorted(output.rglob("*")), 1)
        if path.is_file()
    ]
    ledger.finalize_run(client, engagement["engagement_id"], run_id, declarations)
    ledger.complete_run(client, engagement["engagement_id"], run_id)
    return output, Path(running["context"]["context_path"])


def test_cli_reopens_completed_run_without_writing(
    completed_case: tuple[Path, Path],
) -> None:
    output, context = completed_case
    before = (output / "opinion_delivery.json").read_bytes()

    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "verify",
            "--output-dir",
            str(output),
            "--client-engagement",
            str(context),
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert (output / "opinion_delivery.json").read_bytes() == before


@pytest.mark.parametrize("action", ["prepare", "package"])
def test_cli_cannot_mutate_completed_run(
    completed_case: tuple[Path, Path], action: str
) -> None:
    output, context = completed_case
    before = (output / "opinion_progress.json").read_bytes()

    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            action,
            "--output-dir",
            str(output),
            "--client-engagement",
            str(context),
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
    assert "running state" in result.stderr
    assert (output / "opinion_progress.json").read_bytes() == before


@pytest.mark.parametrize("product", ["vera", "lucia"])
@pytest.mark.parametrize(
    "archive_suffix", ["plugin", "chatgpt-upload", "claude-plugin"]
)
def test_packaged_shared_opinion_reopens_completed_run(
    tmp_path: Path, completed_case: tuple[Path, Path], product: str, archive_suffix: str
) -> None:
    """Each shipped host package must execute the same sealed-run verification."""
    output, context = completed_case
    extracted = tmp_path / f"{product}-{archive_suffix}"
    archive_path = (
        ROOT / "plugin_packages" / product / f"{product}-{archive_suffix}.zip"
    )
    with ZipFile(archive_path) as archive:
        helper_names = [
            name
            for name in archive.namelist()
            if name.endswith("scripts/adversarial_opinion.py")
        ]
        assert len(helper_names) == 1
        assert helper_names[0].endswith(
            "modules/deep-research-validator/scripts/adversarial_opinion.py"
        )
        archive.extractall(extracted)
    before = (output / "opinion_delivery.json").read_bytes()

    result = subprocess.run(
        [
            sys.executable,
            str(extracted / helper_names[0]),
            "verify",
            "--output-dir",
            str(output),
            "--client-engagement",
            str(context),
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert (output / "opinion_delivery.json").read_bytes() == before


@pytest.mark.parametrize(
    "archive_suffix", ["plugin", "chatgpt-upload", "claude-plugin"]
)
def test_lucia_and_vera_package_the_identical_opinion_component(
    archive_suffix: str,
) -> None:
    """Opinion helpers and methods stay identical across product UI projections."""

    def component(product: str) -> dict[str, bytes]:
        with ZipFile(
            ROOT / "plugin_packages" / product / f"{product}-{archive_suffix}.zip"
        ) as archive:
            return {
                name.split("modules/deep-research-validator/", 1)[1]: archive.read(name)
                for name in archive.namelist()
                if "modules/deep-research-validator/" in name and not name.endswith("/")
            }

    vera = component("vera")
    lucia = component("lucia")

    if archive_suffix == "claude-plugin":
        assert vera == {
            name: (
                data.replace(
                    b"When invoked through Vera, Clara or Lucia, task",
                    b"When invoked through Vera, task",
                )
                if name.endswith("/SKILL.md")
                else data
            )
            for name, data in lucia.items()
        }
    else:
        # Both products retire the inspector; product handoffs and MCP transport
        # differ while the professional opinion engine remains identical.
        widget = "assets/deep-research-review-widget.html"
        transport = {
            "mcp/server.cjs",
            "skills/deep-research/SKILL.md",
            "skills/legal-tax-answer-review/SKILL.md",
        }
        assert widget not in lucia and widget not in vera
        assert set(lucia) == set(vera)
        assert not set(vera) - set(lucia)
        assert {name for name in vera if vera[name] != lucia[name]} == transport
        assert {name: data for name, data in vera.items() if name not in transport} == {
            name: data
            for name, data in lucia.items()
            if name not in transport | {widget}
        }
        assert b"serve_forever" not in vera["scripts/review_server.py"]
        assert b"vera_open_review" in vera["skills/legal-tax-answer-review/SKILL.md"]
    assert "scripts/adversarial_opinion.py" in lucia
    prefix = "mparanza-" if archive_suffix == "claude-plugin" else ""
    assert f"skills/{prefix}adversarial-opinion/SKILL.md" in lucia
    assert (
        f"skills/{prefix}legal-tax-answer-review/references/answer-journey.md" in lucia
    )
    assert (
        f"skills/{prefix}legal-tax-answer-review/references/research-choice.md" in lucia
    )


def test_prepare_exposes_actual_brief_digest_and_review_conflict(
    tmp_path, opinion, examples
):
    _phase(tmp_path / "position", examples)
    opinion.prepare_adversarial(tmp_path)
    progress = json.loads((tmp_path / "opinion_progress.json").read_bytes())
    assert (
        progress["brief_sha256"]
        == hashlib.sha256(
            (tmp_path / "adversarial_brief.json").read_bytes()
        ).hexdigest()
    )
    path = tmp_path / "position/claims_review.json"
    review = json.loads(path.read_bytes())
    review["overall_assessment"]["outcome"] = "corrected"
    review["document_revision"]["status"] = "not_required"
    _write(path, review)
    with pytest.raises(
        ValueError, match="revision_status_conflicts_with_overall_outcome"
    ):
        opinion.prepare_adversarial(tmp_path)
