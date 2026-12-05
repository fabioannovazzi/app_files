from __future__ import annotations

import json
import re
from pathlib import Path

__all__: list[str] = []


ROOT = Path(__file__).resolve().parents[2]
VERA_ROOT = ROOT / "plugins" / "vera"
ROUTER_PATH = VERA_ROOT / "skills" / "vera" / "SKILL.md"
CATALOG_PATH = VERA_ROOT / "skills" / "vera" / "references" / "workflow-catalog.md"
MARKETPLACE_CARDS_PATH = VERA_ROOT / "marketplace_skill_instructions.json"
BROWSER_AUTOMATION_WRAPPER_PATH = (
    VERA_ROOT / "skills" / "browser-automation" / "SKILL.md"
)


def _read_text(path: Path) -> str:
    """Return UTF-8 text for one Vera contract file."""

    return path.read_text(encoding="utf-8")


def test_vera_router_frontmatter_triggers_for_explicit_invocation() -> None:
    router = _read_text(ROUTER_PATH)

    frontmatter = router.split("---", maxsplit=2)[1]

    assert "whenever Vera or @vera is explicitly invoked" in frontmatter
    assert "Select the narrowest supported specialist" in frontmatter
    assert "Explicit invocation does not add unsupported services" in frontmatter
    assert "reopen a Vera privacy report" in frontmatter
    assert "capability gap" not in frontmatter
    assert "out of scope" not in frontmatter


def test_vera_router_defines_supported_and_no_match_outcomes() -> None:
    router = _read_text(ROUTER_PATH)

    required_contracts = (
        "Supported professional work",
        "No matching specialist workflow",
        "Do not fall back to general-assistant behavior inside Vera",
        "User insistence does not authorize a general-assistant fallback",
        "Vera workflow: vera:<specialist-skill>",
    )

    assert all(contract in router for contract in required_contracts)
    assert "Professional capability gap" not in router
    assert "Unrelated work" not in router
    assert "fourteen professional workflows" not in router


def test_vera_workflow_catalog_covers_every_specialist_skill() -> None:
    skill_root = VERA_ROOT / "skills"
    expected_skills = {path.parent.name for path in skill_root.glob("*/SKILL.md")} - {
        "vera",
        "privacy-surface-review",
    }
    catalog = _read_text(CATALOG_PATH)

    catalogued_skills = set(
        re.findall(
            r"^- `([a-z0-9-]+)`(?: \(\*\*[^*]+\*\*\))?:", catalog, flags=re.MULTILINE
        )
    )
    # Installation adaptations have an explicit skill link outside the lesson list.
    catalogued_skills.update(re.findall(r"\.\./\.\./([a-z0-9-]+)/SKILL\.md", catalog))

    # Merger workpapers are registered separately from prepared professional lessons.
    foundation = catalog.split("## Merger workpapers", 1)[1].split(
        "## Professional workflows", 1
    )[0]
    catalogued_skills.update(
        re.findall(r"^`([a-z0-9-]+)` prepares", foundation, re.MULTILINE)
    )

    assert catalogued_skills == expected_skills


def test_vera_router_distinguishes_open_items_from_bank_movements() -> None:
    router = _read_text(ROUTER_PATH)
    catalog = _read_text(CATALOG_PATH)
    normalized_catalog = " ".join(catalog.split())
    fixtures = json.loads(_read_text(VERA_ROOT / "evals" / "trigger_fixtures.json"))[
        "should_trigger"
    ]
    cases = {case["id"]: case for case in fixtures}

    assert cases["vera-open-item-reconciliation"]["required_signals"] == [
        "vera:open-item-reconciliation"
    ]
    assert cases["vera-journal-bank-reconciliation"]["required_signals"] == [
        "vera:journal-bank-reconciliation"
    ]
    assert "population reported as open at a cut-off" in normalized_catalog
    assert "start from bank-statement movements" in normalized_catalog
    assert "Route direct bank-statement-to-journal" in router


def test_vera_routes_generic_browser_process_discovery_to_browser_automation() -> None:
    router = _read_text(ROUTER_PATH)
    catalog = _read_text(CATALOG_PATH)
    wrapper = _read_text(BROWSER_AUTOMATION_WRAPPER_PATH)
    cards = json.loads(_read_text(MARKETPLACE_CARDS_PATH))["skills"]

    exact_request = (
        "Usa il mio Chrome per capire questo processo sul gestionale e crea "
        "una automazione robusta che possa usare anche Francesco."
    )

    assert "Use the ordinary named operation skill" in " ".join(router.split())
    assert "download Agenzia invoices" not in router
    normalized_catalog = " ".join(catalog.split())
    assert (
        "keeping demonstrations, attempts and CRs linked across conversations"
        in normalized_catalog
    )
    assert (
        "Ordinary work uses a separately installed named operation skill"
        in normalized_catalog
    )
    assert (
        "Do not use the local development catalog as the ordinary-use menu"
        in normalized_catalog
    )
    assert (
        "No matching released skill means the operation is unavailable"
        in normalized_catalog
    )
    assert "connected Chrome extension" in wrapper
    assert "developer pack sanitizzato" in cards["browser-automation"]["instructions"]
    assert (
        "guided, autonomous oppure hybrid"
        in cards["browser-automation"]["instructions"]
    )
    assert exact_request in _read_text(
        ROOT / "plugins" / "browser-automation" / "evals" / "trigger_fixtures.json"
    )
    assert "Never look for runtime scripts inside this wrapper directory" in " ".join(
        wrapper.split()
    )


def test_vera_validated_answer_route_is_automatic_but_not_a_filing_fallback() -> None:
    router = _read_text(ROUTER_PATH)
    question_workflow = _read_text(
        VERA_ROOT / "skills" / "quesito-legale-fiscale" / "SKILL.md"
    )
    prompt_optimizer = _read_text(
        VERA_ROOT / "skills" / "legal-tax-answer-planner" / "SKILL.md"
    )
    validator = _read_text(
        VERA_ROOT / "skills" / "legal-tax-answer-review" / "SKILL.md"
    )

    required_contracts = (
        "start one question-to-validated-answer journey",
        "select `quesito-legale-fiscale`",
        "references/answer-journey.md",
        "operational filing, statutory return, tax declaration, or form",
        "stop under the no-matching-specialist-workflow outcome",
        "Use automatically before Vera answers",
        "Use automatically before Vera delivers",
    )

    combined_contract = "\n".join(
        (router, question_workflow, prompt_optimizer, validator)
    )
    assert all(contract in combined_contract for contract in required_contracts)


def test_vera_trigger_fixtures_cover_explicit_scope_boundaries() -> None:
    fixtures = json.loads(
        (VERA_ROOT / "evals" / "trigger_fixtures.json").read_text(encoding="utf-8")
    )

    trigger_ids = {case["id"] for case in fixtures["should_trigger"]}
    non_trigger_ids = {case["id"] for case in fixtures["should_not_trigger"]}

    assert "vera-explicit-unrelated" in trigger_ids
    assert "vera-explicit-no-matching-workflow" in trigger_ids
    assert "vera-ordinary-legal-question" in trigger_ids
    assert "generic-pizza" in non_trigger_ids

    tenancy_case = next(
        case
        for case in fixtures["should_trigger"]
        if case["id"] == "vera-ordinary-legal-question"
    )
    assert tenancy_case["prompt"].startswith("@vera")
    assert "vera:quesito-legale-fiscale" in tenancy_case["required_signals"]


def test_vera_journal_bank_card_keeps_unsupported_pdfs_blocked() -> None:
    payload = json.loads(_read_text(MARKETPLACE_CARDS_PATH))
    instructions = payload["skills"]["journal-bank-reconciliation"]["instructions"]

    assert "PDF testuale con colonne riconoscibili" in instructions
    assert "approvare intestazioni, segni, colonne entrate/uscite" in instructions
    assert "Un PDF generico, incoerente o solo OCR resta bloccato" in instructions
    assert "non passa a estrazione generica o script ad hoc" in instructions
    assert "dichiara il workflow" in instructions


def test_vera_chatgpt_root_card_is_router_only_and_catalog_complete() -> None:
    payload = json.loads(_read_text(MARKETPLACE_CARDS_PATH))
    instructions = payload["skills"]["vera"]["instructions"]
    expected_specialists = {
        path.parent.name
        for path in (VERA_ROOT / "skills").glob("*/SKILL.md")
        if path.parent.name != "vera"
    }

    assert "opera esclusivamente come router" in instructions
    assert "non risponde mai direttamente alla richiesta sostanziale" in instructions
    assert "interpreta semanticamente la richiesta" in instructions
    assert (
        "Se nessun workflow elencato copre la richiesta, Vera si ferma" in instructions
    )
    assert "non risponde alla richiesta né offre percorsi alternativi" in instructions
    assert "privacy-surface-review" not in instructions
    assert all(
        f"`{skill_name}`" in instructions
        for skill_name in expected_specialists - {"privacy-surface-review"}
    )


def test_professional_question_is_an_orchestrator_not_a_third_data_workstream() -> None:
    components = json.loads((VERA_ROOT / "components.json").read_text(encoding="utf-8"))
    workflow = _read_text(VERA_ROOT / "skills" / "quesito-legale-fiscale" / "SKILL.md")

    assert "quesito-legale-fiscale" not in components["plugins"]
    # Privacy coverage includes the orchestrator without creating an Archive engine.
    privacy = json.loads(
        (VERA_ROOT / "privacy/workstreams/quesito-legale-fiscale.json").read_text()
    )
    assert privacy["workstream"] == "quesito-legale-fiscale"
    assert "references/answer-journey.md" in workflow
    shared = _read_text(
        ROOT
        / "plugins/deep-research-validator/skills/legal-tax-answer-review/references/answer-journey.md"
    )
    assert "does not create a third Studio Archive workstream" in shared
