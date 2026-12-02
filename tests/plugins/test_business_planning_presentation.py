"""Shared presentation regressions: exact figures, source closure and draft status."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path

import pytest

from tests.plugins.test_business_planning_shared import (
    FIXTURE,
    REPORT_MODULE,
    PlanningError,
    bind_plugin_imports,
    build_plan,
    case_data,
    compile_html,
    export_pdf,
    write_package,
)


@pytest.fixture(autouse=True)
def bind_reporting_component(monkeypatch):
    """Restore the shared component path after repository import isolation."""
    monkeypatch.syspath_prepend(
        str(Path(__file__).resolve().parents[2] / "plugins/_shared/vendor/modules")
    )


def presentation_case():
    case = case_data()
    case["presentation"] = {
        "language": "it",
        "tables": [
            {
                "id": "annual",
                "title": "Scenario sintetico",
                "section": "economics",
                "headers": ["Voce", "EUR"],
                "rows": [
                    [
                        {"text": "Ricavi"},
                        {
                            "calculation_ids": [
                                f"base/2027-{m}/revenue" for m in ("01", "02", "03")
                            ],
                            "operation": "sum",
                            "value": "3000",
                        },
                    ]
                ],
                "caption_id": "profit-risk",
            }
        ],
        "actions": [
            {
                "action_id": "actions",
                "owner": "Fondatori",
                "when": "Prima degli ordini",
                "criterion_id": "change",
            }
        ],
        "source_notes": [
            {
                "source_id": case["sources"][0]["id"],
                "claim": "Confronto ricavi",
                "locator": "Tabella A, righe 1-3",
                "url": "https://example.org/evidence",
            }
        ],
    }
    return case


def test_native_tables_sources_and_legend_render_without_wrapper():
    case = presentation_case()
    rendered = compile_html(build_plan(case, source_root=FIXTURE), source_root=FIXTURE)
    assert '<html lang="it">' in rendered
    assert ">3.000<" in rendered
    assert "Tabella A, righe 1-3" in rendered
    assert case["sources"][0]["version"] in rendered
    assert 'class="source-url">https://example.org/evidence' in rendered
    assert 'svg class="legend-key"' in rendered
    assert 'stroke-dasharray="8 4"' in rendered
    assert "Fondatori" in rendered and "Prova / criterio di decisione" in rendered
    assert rendered.count('id="narrative-actions"') == 1
    assert "base/2027-01/revenue … base/2027-03/revenue (3)" in rendered


def comparison_case():
    case = presentation_case()
    case["presentation"]["tables"] = [
        {
            "id": "forecast-comparison",
            "title": "Gennaio 2027 · Base e scenario avverso",
            "section": "economics",
            "headers": ["Voce", "Base", "Avverso"],
            "rows": [
                [
                    {"text": "Ricavi"},
                    {"calculation_ids": ["base/2027-01/revenue"], "value": "1000"},
                    {"calculation_ids": ["downside/2027-01/revenue"], "value": "800"},
                ],
                [
                    {"text": "Costi variabili"},
                    {"calculation_ids": ["base/2027-01/cogs"], "value": "600"},
                    {"calculation_ids": ["downside/2027-01/cogs"], "value": "600"},
                ],
                [
                    {"text": "EBITDA"},
                    {"calculation_ids": ["base/2027-01/ebitda"], "value": "-100"},
                    {"calculation_ids": ["downside/2027-01/ebitda"], "value": "-300"},
                ],
                [
                    {"text": "Imposte"},
                    {"calculation_ids": ["base/2027-01/tax_expense"], "value": "0"},
                    {"calculation_ids": ["downside/2027-01/tax_expense"], "value": "0"},
                ],
            ],
            "comparison": {
                "baseline_column": 1,
                "comparison_column": 2,
                "favorable_directions": ["higher", "lower", "higher", "lower"],
                "row_types": ["detail", "detail", "subtotal", "detail"],
            },
            "caption_id": "profit-risk",
        }
    ]
    return case


def test_monetary_report_reuses_variance_bars_and_pins_with_both_measures():
    case = comparison_case()

    rendered = compile_html(build_plan(case, source_root=FIXTURE), source_root=FIXTURE)

    assert 'class="reporting-comparison"' in rendered
    assert 'class="variance-bar negative"' in rendered
    assert 'class="variance-pin-line negative"' in rendered
    assert ">-0,2<" in rendered
    assert ">-20,0%<" in rendered
    assert 'class="detail-row lower"' in rendered
    assert 'class="summary-row"' in rendered
    assert 'id="ebitda-scenarios"' in rendered
    assert "base/2027-01/revenue" in rendered


def test_zero_and_negative_baselines_keep_amount_variance_without_percentage():
    from planning_presentation import comparison_rows

    case = comparison_case()
    plan = build_plan(case, source_root=FIXTURE)

    rows, unit = comparison_rows(case["presentation"]["tables"][0], plan)

    assert unit == "EUR"
    assert rows[2]["absolute_variance"] == "-200"
    assert rows[2]["relative_variance"] is None
    assert rows[3]["absolute_variance"] == "0"
    assert rows[3]["relative_variance"] is None


@pytest.mark.parametrize(
    "comparison",
    [
        {"baseline_column": 0, "comparison_column": 2},
        {"baseline_column": 1, "comparison_column": 1},
        {"baseline_column": True, "comparison_column": 2},
        {
            "baseline_column": 1,
            "comparison_column": 2,
            "favorable_directions": ["higher"],
        },
        {"baseline_column": 1, "comparison_column": 2, "row_types": ["guessed"] * 4},
    ],
)
def test_invalid_financial_comparison_contract_is_rejected(comparison):
    case = comparison_case()
    case["presentation"]["tables"][0]["comparison"] = comparison

    with pytest.raises(PlanningError):
        build_plan(case, source_root=FIXTURE)


def test_single_value_table_is_not_misclassified_as_variance():
    rendered = compile_html(
        build_plan(presentation_case(), source_root=FIXTURE), source_root=FIXTURE
    )

    assert 'class="reporting-comparison"' not in rendered
    assert ">3.000<" in rendered


def test_blocked_presentation_retains_bindings_without_rendering_conclusions():
    case = presentation_case()
    for row in case["financial"]["scenarios"][0]["schedule"]:
        row["operating_expenses"] = "385"

    plan = build_plan(case, source_root=FIXTURE)
    rendered = compile_html(plan, source_root=FIXTURE)

    assert plan["status"] == "blocked"
    assert plan["accepted_narrative"] == []
    assert plan["case"]["presentation"] == case["presentation"]
    visible = rendered.split('<script type="application/json"')[0]
    assert "Valutazione del business sospesa" in visible
    assert 'id="table-annual"' not in visible
    assert 'id="narrative-actions"' not in visible
    assert "Tabella A, righe 1-3" in visible
    assert "Authoritative calculation register" in visible


@pytest.mark.parametrize("invalid_binding", ["caption", "action", "amount"])
def test_blocked_presentation_still_rejects_broken_bindings(invalid_binding):
    case = presentation_case()
    for row in case["financial"]["scenarios"][0]["schedule"]:
        row["operating_expenses"] = "385"
    if invalid_binding == "caption":
        case["presentation"]["tables"][0]["caption_id"] = "missing"
    elif invalid_binding == "action":
        case["presentation"]["actions"][0]["action_id"] = "missing"
    else:
        case["presentation"]["tables"][0]["rows"][0][1]["value"] = "2999"

    with pytest.raises(PlanningError):
        build_plan(case, source_root=FIXTURE)


@pytest.mark.parametrize(
    "mutation",
    [
        lambda p: p["tables"][0]["rows"][0][1].update(value="2999"),
        lambda p: p["tables"][0]["rows"][0][1].update(calculation_ids=["missing"]),
        lambda p: p["tables"][0]["rows"][0][1].update(
            calculation_ids=["base/2027-01/revenue"] * 2
        ),
        lambda p: p["tables"][0]["rows"][0][1].update(style="percent"),
        lambda p: p["source_notes"][0].update(url="javascript:alert(1)"),
        lambda p: p["source_notes"][0].update(source_id="unknown"),
        lambda p: p["actions"][0].update(criterion_id="missing"),
        lambda p: p.update(actions="invalid"),
        lambda p: p.update(language="invalid"),
    ],
)
def test_invalid_presentation_is_rejected_before_output(mutation):
    case = presentation_case()
    mutation(case["presentation"])
    with pytest.raises(PlanningError):
        build_plan(case, source_root=FIXTURE)


def test_table_tampering_rejected_by_canonical_replay():
    plan = build_plan(presentation_case(), source_root=FIXTURE)
    plan["case"]["presentation"]["tables"][0]["rows"][0][1]["value"] = "3001"
    with pytest.raises(PlanningError):
        compile_html(plan, source_root=FIXTURE)


def test_draft_pdf_preserves_partial_status_and_hashes_actual_output(
    tmp_path, monkeypatch
):
    case = presentation_case()
    case["review"] = {"status": "pending"}
    plan = build_plan(case, source_root=FIXTURE)

    def render(plan, *, source_root, output, draft=False):
        assert draft and plan["status"] == "partial"
        output.write_bytes(b"%PDF-fixture")

    monkeypatch.setattr(REPORT_MODULE, "export_pdf", render)
    write_package(plan, source_root=FIXTURE, output=tmp_path, draft_pdf=True)
    receipt = json.loads((tmp_path / "execution_receipt.json").read_text())
    assert receipt["status"] == "partial" and receipt["pdf_mode"] == "draft"
    assert {
        "path": "business_plan_draft.pdf",
        "sha256": hashlib.sha256(b"%PDF-fixture").hexdigest(),
    } in receipt["outputs"]


def test_partial_final_export_still_refused(tmp_path):
    case = presentation_case()
    case["review"] = {"status": "pending"}
    with pytest.raises(PlanningError):
        export_pdf(
            build_plan(case, source_root=FIXTURE),
            source_root=FIXTURE,
            output=tmp_path / "invalid.pdf",
        )
    assert not (tmp_path / "invalid.pdf").exists()


def test_failed_draft_removes_partial_pdf_and_records_failure(tmp_path, monkeypatch):
    plan = build_plan(presentation_case(), source_root=FIXTURE)

    def fail(plan, *, source_root, output, draft=False):
        output.write_bytes(b"partial")
        raise PlanningError("renderer interrupted")

    monkeypatch.setattr(REPORT_MODULE, "export_pdf", fail)
    with pytest.raises(PlanningError, match="renderer interrupted"):
        write_package(plan, source_root=FIXTURE, output=tmp_path, draft_pdf=True)
    receipt = json.loads((tmp_path / "execution_receipt.json").read_text())
    assert receipt["status"] == "partial"
    assert receipt["pdf_error"] == "renderer interrupted"
    assert not (tmp_path / "business_plan_draft.pdf").exists()
    assert (tmp_path / "business_plan_review.html").exists()


def test_french_chf_report_preserves_shared_calculations():
    case = json.loads(json.dumps(presentation_case()).replace('"EUR"', '"CHF"'))
    case["presentation"]["language"] = "fr"
    plan = build_plan(case, source_root=FIXTURE)
    rendered = compile_html(plan, source_root=FIXTURE)
    assert '<html lang="fr">' in rendered
    assert "Plan d’affaires" in rendered
    assert "Incertitudes et limites significatives" in rendered
    assert "Prochaines actions et responsabilités" in rendered
    assert ">3\u202f000<" in rendered
    assert plan["calculations"]["base/2027-01/ebitda"]["value"] == "-100"
    assert plan["calculations"]["base/2027-01/ebitda"]["unit"] == "CHF"


def test_authored_currency_does_not_duplicate_bound_calculation_unit():
    case = case_data()
    case["narrative"][0]["text"] = "The adjusted operating result is {{ebitda}} EUR."
    plan = build_plan(case, source_root=FIXTURE)
    page = compile_html(plan, source_root=FIXTURE)
    assert ">-100 EUR</a>." in page
    assert ">-100 EUR</a> EUR" not in page


def test_october_interim_equity_reaches_html_once_in_each_scenario():
    import re
    from decimal import Decimal

    # Move the fixture horizon to the three months following the October close.
    case = json.loads(
        re.sub(
            r"2027-0[123]",
            lambda m: {
                "2027-01": "2026-11",
                "2027-02": "2026-12",
                "2027-03": "2027-01",
            }[m.group()],
            json.dumps(case_data()),
        )
    )
    financial = case["financial"]
    opening = Decimal("115219.23") + Decimal("180761.13")
    financial["opening_balance"].update(equity=str(opening), cash=str(opening + 300))
    for scenario in financial["scenarios"]:
        scenario["schedule"][1].update(dividends="10000", equity_contributions="2000")
    plan = build_plan(case, source_root=FIXTURE)
    rendered = compile_html(plan, source_root=FIXTURE)
    section = rendered.split('<section id="equity">')[1].split("</section>")[0]
    for scenario in plan["statements"]["scenarios"]:
        table = section.split(f"<caption>{scenario['label']} · EUR</caption>")[1].split(
            "</table>"
        )[0]
        expected = opening
        for i, period in enumerate(scenario["periods"]):
            start = expected
            profit = Decimal(period["profit_and_loss"]["net_income"])
            expected += profit - (8000 if i == 1 else 0)
            assert Decimal(period["balance_sheet"]["equity"]) == expected
            row = table.split(f"<th>{period['period']}</th>")[1].split("</tr>")[0]
            cells = re.findall(r"<td>(.*?)</td>", row)
            assert cells == [
                f"{v:,.2f}"
                for v in (
                    start,
                    profit,
                    2000 if i == 1 else 0,
                    10000 if i == 1 else 0,
                    expected,
                )
            ]

    # Keeping the independent asset/liability balances fixed exposes a duplicated
    # October result at opening, even if all later roll-forwards are consistent.
    financial["opening_balance"]["equity"] = str(opening + Decimal("180761.13"))
    duplicate = build_plan(case, source_root=FIXTURE)
    assert not duplicate["statements"]["reconciliation"]["all_passed"]
    assert "Financial statement reconciliation failed" in duplicate["unresolved_matters"]
