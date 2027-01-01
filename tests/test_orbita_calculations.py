"""Synthetic company evidence only. Legal opinions below are test fixtures."""

from decimal import Decimal, ROUND_HALF_UP
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from modules.hosted_services import (
    orbita_local as local,
    orbita_calculations as calc,
    orbita_grants as auth,
    orbita_mcp as mcp,
)

OWNER = "owner@example.org"
REVIEW = "reviewer@example.org"
THIRD = "other@example.org"


@pytest.fixture
def invoke(tmp_path):
    local.initialize(tmp_path, OWNER)
    with auth.session(True, root=tmp_path) as db:
        db.executemany(
            "insert into members(email,role,active) values(?,'reviewer',1)",
            [(REVIEW,), (THIRD,)],
        )

    def call(tool, actor=OWNER, company="mill", **kw):
        return local.call(tmp_path, actor, tool, dict(company=company, **kw))

    for c in ["mill", "farm"]:
        call(
            "create_company",
            company=c,
            name=c,
            first_year=2032,
            accounts={"CAP": "Capital"},
        )
        call(
            "add_document",
            company=c,
            document_id="meter",
            title="Meter",
            date="2032-01-31",
            content="Approved machine production log",
        )
        call(
            "add_document",
            company=c,
            document_id="private",
            title="Confidential",
            date="2032-01-31",
            content="Private employee data",
        )
    return call


def record(call, k="one", company="mill", units=10000, **changes):
    params = dict(
        run_id=k,
        method="units",
        version="v1",
        problem="Depreciation in EUR cents",
        assumptions="Assume proportional wear up to residual value.",
        inputs=dict(units=units, capacity=600000, cost=6000000, residual=600000),
        sources=["meter"],
        jurisdiction="TEST",
        framework="Fictional local rule",
        effective="2032-01-31",
        reviewer=REVIEW,
        source_code="def charge(cost,residual,units,capacity):\n return ((cost-residual)*min(units,capacity)+capacity//2)//capacity",
        environment="Python 3.12",
        result=dict(cents=9 * min(units, 600000)),
        tests="Zero, normal and above capacity.",
    )
    return call("register_calculation", company=company, **(params | changes))


def verify(call, k="one", company="mill", **changes):
    request = dict(office=OWNER, run_id=k, company=company, actor=REVIEW)
    packet = call("get_blind_calculation", **request)
    assert not {"result", "source_code", "tests", "source_hash"} & packet.keys()
    assert [x["id"] for x in packet["documents"]] == ["meter"]
    # Independent arithmetic uses decimal unit cost, with a residual-value cap.
    i = packet["inputs"]
    base = Decimal(i["cost"]) - i["residual"]
    expected = int(
        min(base, base / i["capacity"] * i["units"]).quantize(
            Decimal("1"), ROUND_HALF_UP
        )
    )
    args = dict(
        digest=packet["digest"],
        expected=dict(cents=expected),
        derivation="Decimal cost per unit capped at depreciable amount",
        suitability="appropriate",
        suitability_basis="Test log and wear assumption",
        legal="supported",
        authority="Synthetic fixture section 3",
        legal_basis="Simulation only",
        valid_from="2032-01-01",
        valid_through="2032-12-31",
    )
    return call("verify_calculation", **request, **(args | changes))


def promote(call, target=2):
    return call(
        "update_calculation",
        action="promote",
        run_id="one",
        target=target,
        reason="Review",
        boundary_tests="Observed zero and cap",
        counterexamples="Reject time-based wear",
        generality="Machine output in different units",
    )


def test_independent_review(invoke):
    rec = record(invoke)
    assert rec["level"] == 1 and rec["legal"] == "unreviewed"
    with pytest.raises(HTTPException):
        record(invoke, "other", reviewer=OWNER)
    for name in [OWNER, THIRD]:
        with pytest.raises(HTTPException):
            invoke("get_blind_calculation", actor=name, office=OWNER, run_id="one")
    with pytest.raises(HTTPException):
        verify(invoke, valid_through="2031-12-31")
    with pytest.raises(HTTPException):
        verify(invoke, digest="wrong")
    assert verify(invoke, expected={"cents": 90001}) == dict(matches=False, sealed=True)
    with pytest.raises(HTTPException):
        verify(invoke)
    with pytest.raises(HTTPException):
        promote(invoke)
    assert not invoke("get_calculations", run_id="one")["eligible_for_this_case"]
    with pytest.raises(HTTPException):
        record(invoke, "altered", source_code="pass")
    with pytest.raises(HTTPException):
        record(invoke, "float", result={"cents": 1.1})
    with pytest.raises(HTTPException):
        record(invoke, "missing", sources=["unknown"])


@pytest.mark.parametrize(
    "change",
    [
        dict(legal="uncertain"),
        dict(legal="prohibited"),
        dict(suitability="inappropriate"),
    ],
)
def test_correct_number_does_not_approve_treatment(invoke, change):
    record(invoke)
    assert verify(invoke, **change)["matches"]
    record(invoke, "second", units=0)
    verify(invoke, "second")
    assert not invoke("get_calculations", run_id="one")["eligible_for_this_case"]
    with pytest.raises(HTTPException):
        promote(invoke)


def test_maturity_and_withdrawal(invoke, tmp_path):
    rec = record(invoke)
    verify(invoke)
    with pytest.raises(HTTPException):
        promote(invoke)
    record(invoke, "second", units=0)
    verify(invoke, "second")
    with pytest.raises(HTTPException):
        promote(invoke, 3)
    assert promote(invoke)["level"] == 2
    with pytest.raises(HTTPException):
        promote(invoke, 3)
    record(invoke, "elsewhere", "farm", units=650000)
    verify(invoke, "elsewhere", "farm")
    assert promote(invoke, 3)["level"] == 3
    with pytest.raises(ValidationError):
        promote(invoke, 4)
    kwargs = dict(
        approval="Test only",
        engineering_review="Report",
        privacy_review="Sanitised example",
        legal_review="Test fixture",
        maintenance="Maintainer",
    )
    with pytest.raises(HTTPException):
        calc.approve_permanent(
            tmp_path, OWNER, "mill", "one", record_digest="other", **kwargs
        )
    assert (
        calc.approve_permanent(
            tmp_path, OWNER, "mill", "one", record_digest=rec["digest"], **kwargs
        )["level"]
        == 4
    )
    invoke("update_calculation", action="withdraw", run_id="one", reason="Superseded")
    result = invoke("get_calculations", run_id="one")
    assert result["withdrawn"] and not result["eligible_for_this_case"]
    assert [x["kind"] for x in result["events"]] == [
        "record",
        "verify",
        "promote",
        "promote",
        "promote",
        "withdraw",
    ]
    assert len(invoke("get_calculations", company="farm")["items"]) == 1


def test_link_and_workspace(invoke, tmp_path):
    record(invoke)
    with pytest.raises(HTTPException):
        invoke(
            "update_calculation",
            action="link",
            run_id="one",
            postings=["2032-01-01|missing"],
            reason="Test",
        )
    invoke(
        "post_journal_entry",
        date="2032-01-31",
        revision=0,
        event_id="fund-0001",
        description="Contribution",
        lines=[dict(account="BANK", cents=100), dict(account="CAP", cents=-100)],
    )
    with auth.session(True, root=tmp_path) as db:
        from modules.hosted_services import orbita_play as p

        ref = p.reference(p.snapshot(db, 1, "mill")["rows"][0])
        req = SimpleNamespace(state=SimpleNamespace(orbita_connection="test"))
        with pytest.raises(HTTPException):
            mcp.workspace_call(db, req, OWNER, "update_calculation", {})
    invoke(
        "update_calculation", action="link", run_id="one", postings=[ref], reason="Test"
    )
    assert invoke("get_calculations", run_id="one")["events"][-1]["data"][
        "postings"
    ] == [ref]


def test_native_and_blind_verification(invoke):
    def run(engine, data):
        return invoke(
            "run_calculation",
            run_id=engine,
            engine=engine,
            inputs=data,
            problem="Calculate from supplied inputs",
            assumptions="Simulation",
            sources=["meter"],
            jurisdiction="TEST",
            framework="Fictional rule",
            effective="2032-01-31",
            reviewer=REVIEW,
            tests="Compare against independent examples",
        )

    dep = run(
        "depreciation",
        dict(plan=dict(start=2032 * 12, cost=101, opening=0, life=2, residual=0)),
    )
    assert dep["origin"] == "native"
    request = dict(actor=REVIEW, office=OWNER, run_id="depreciation")
    packet = invoke("get_blind_calculation", **request)
    assert "result" not in packet and "source_code" not in packet
    # The odd cent rounds up in January, leaving the balance in leap-year February.
    expected = [
        dict(date="2032-01-31", amount=51, fund=51, net=50),
        dict(date="2032-02-29", amount=50, fund=101, net=0),
    ]
    receipt = invoke(
        "verify_calculation",
        **request,
        digest=packet["digest"],
        expected=dict(result=expected),
        derivation="Half of 101 rounded up then remaining 50",
        suitability="appropriate",
        suitability_basis="Uniform use",
        legal="uncertain",
        authority="Missing",
        legal_basis="No applicable authority supplied",
        valid_from="2032-01-01",
        valid_through="2032-12-31",
    )
    assert receipt["matches"]
    assert not invoke("get_calculations", run_id="depreciation")[
        "eligible_for_this_case"
    ]
    stock = run(
        "inventory",
        dict(
            documents=[dict(kind="stock_invoice", site="S", lines=[["A", 100, 70000]])],
            inputs=dict(
                opening=[["S", "A", "kg", 100, 50000]],
                moves=[],
                recipes={},
                counts=[["S", "A", 50]],
            ),
        ),
    )
    assert stock["result"]["sites"]["S"]["closing"] == 30000
    imu = run(
        "imu",
        dict(
            properties=[
                dict(
                    municipality="F205",
                    id="office",
                    site="SHOP",
                    address="Test",
                    category="C/1",
                    use="direct_commercial",
                    income_cents=1000000,
                    share_bp=10000,
                    acquired="2028-01-01",
                    source="deed",
                    parcel="XX",
                )
            ],
            rule=dict(
                municipality="F205",
                year=2032,
                previous_ppm=10000,
                current_ppm=10000,
                status="simulation",
                minimum_cents=1200,
                previous_source="test",
                current_source="test",
                basis="test",
            ),
        ),
    )
    assert imu["result"]["annual"] == 577500
    with pytest.raises(HTTPException):
        record(invoke, method="orbita.imu")


def test_private_until_assigned(invoke):
    record(invoke, reviewer=None)
    with pytest.raises(HTTPException):
        verify(invoke)
    invoke(
        "update_calculation",
        action="assign",
        reviewer=REVIEW,
        run_id="one",
        reason="Sharing authorised",
    )
    with pytest.raises(HTTPException):
        invoke(
            "update_calculation",
            action="assign",
            reviewer=THIRD,
            run_id="one",
            reason="Switch",
        )
    assert verify(invoke)["matches"]
    info = invoke("get_engine_assessments")
    assert len(info["items"]) == 26
    assert not any(x["formal_promotion"] for x in info["items"])


def test_failed_method_is_not_promoted_by_cherry_picking(invoke):
    for k, n in (("one", 10000), ("two", 5000), ("bad", 20)):
        record(invoke, k, units=n)
        verify(invoke, k, **({"expected": {"cents": 1}} if k == "bad" else {}))
    with pytest.raises(HTTPException):
        promote(invoke)
    assert (
        invoke("get_calculations", run_id="one")["version_summary"][
            "failed_comparisons"
        ]
        == 1
    )


def test_catalogue_has_no_client_records(invoke):
    import ast
    import hashlib
    import json

    record(invoke, reviewer=None)
    catalogue = invoke("get_method_catalogue", company="farm")["samples"]
    assert catalogue == invoke("get_engine_assessments")["method_catalogue"]
    summary = invoke("get_calculations", company="farm")
    assert summary["method_catalogue"] == dict(
        samples=catalogue, source_tool="get_method_catalogue"
    )
    assert summary["items"] == []
    assert len(catalogue) == len({m["key"] for m in catalogue}) == 6
    for method in catalogue:
        assert set(method) == {"key", "title", "scope", "sha256"}
        item = invoke("get_method_catalogue", company="farm", key=method["key"])[
            "samples"
        ]
        assert set(item) == set(method) | {"source"}
        assert hashlib.sha256(item["source"].encode()).hexdigest() == method["sha256"]
        tree = ast.parse(item["source"])
        statements = tree.body[1:] if ast.get_docstring(tree) is not None else tree.body
        assert all(
            isinstance(node, (ast.FunctionDef, ast.Import, ast.ImportFrom, ast.Assign))
            for node in statements
        )
        assert not any(
            v in json.dumps(item).lower()
            for v in (
                "napoli",
                "ambrosia",
                "np-72",
                "fin847",
                "240000",
                "600000",
                "replay@",
                "meter",
                "example.org",
                "galactic",
                "fr91",
                "pv74",
                "50000000",
                "36000000",
            )
        )
    with pytest.raises(HTTPException):
        invoke("get_method_catalogue", company="farm", key="one")
    assert not invoke("get_calculations", company="farm")["items"]


def test_irregular_sample_preserves_day_count(invoke):
    # Execute only the reviewed, static example, never a private register script.
    from modules.hosted_services.orbita_catalogue import catalogue

    sample = invoke("get_method_catalogue", company="farm", key="M06")["samples"]
    assert sample == catalogue("M06")
    ns = {}
    exec(catalogue("M06")["source"], ns)

    def schedule(end):
        return ns["piano"](
            "2024-01-01", 1000000, 5000, [("2024-06-30", 0, 360), (end, 1000000, 360)]
        )

    short = schedule("2024-07-01")
    long = schedule("2024-12-31")
    assert short["rate"][1]["cedola"] == 100
    assert long["rate"][1]["cedola"] == 18400
    assert short["tir"] != long["tir"]
    with pytest.raises(ValueError):
        schedule("2024-06-30")
