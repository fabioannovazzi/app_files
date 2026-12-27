"""Ordering, mapped identities and exact same-day credit recovery."""

from copy import deepcopy

import pytest
from fastapi import HTTPException
from test_orbita_followup import JAN, doc, ledger, seed

from modules.hosted_services.orbita_books import reconcile

APR = "2032-04-15"


def test_late_bank_reversal(ledger):
    run, rows, meta = ledger
    for number in ("A", "B"):
        run("invoice", **dict(doc(), number=number))
    run("import", lines=[[JAN, "receipt", 12200]])
    for invoice in ("900000", "900003"):
        run("pay", invoice=invoice, date=JAN, value=12200)
        run(
            "match",
            pos=0,
            ref=str(rows[-2][6] if rows[-2][2] == "3205001" else rows[-1][6]),
        )
        if invoice == "900000":
            old = rows[-1][1]
            run("unmatch", pos=0)
    before = deepcopy((rows, meta))
    with pytest.raises(HTTPException):
        run("reverse", target=old, date=APR)
    assert (rows, meta) == before
    run("reverse", target=old, date=JAN)
    # Simulate a restored pre-upgrade ledger with a late reversal.
    legacy = deepcopy(rows)
    for r in legacy:
        if r[11].get("reverses") == old:
            r[0] = APR
    assert any(
        e["type"] == "duplicate_cash"
        for e in reconcile([], legacy, meta, 2032)["exceptions"]
    )
    assert sum(r[4] for r in rows if r[2] == "3205001") == 12200


def test_mapped_supplier(seed, ledger):
    run, rows, meta = ledger
    seed[6]["suppliers"]["2"] = "IT001"
    data = doc("purchase", code="6605005")
    run("invoice", **data)
    data["party"] = "2"
    with pytest.raises(HTTPException):
        run("invoice", **data)
    seed[6]["suppliers"]["2"] = "IT002"
    run("invoice", **data)


@pytest.mark.parametrize("side", ["sale", "purchase"])
def test_reenter_identical_credit(ledger, side):
    run, rows, meta = ledger
    run(
        "invoice",
        **doc(side, base=11000, code="5805005" if side == "sale" else "6605005"),
    )
    april = dict(
        invoice="900000",
        line="900001",
        date=APR,
        number="APR",
        base=1002,
        note="credit",
    )
    march = dict(april, date="2032-03-01", number="MAR", base=1001)
    run("credit", **april)
    old = rows[-1][1]
    with pytest.raises(HTTPException, match="cronologico"):
        run("credit", **march)
    run("reverse", target=old, date=APR)
    run("credit", **march)
    for change in [dict(base=1003), dict(date="2032-04-16")]:
        with pytest.raises(HTTPException):
            run("credit", **dict(april, **change))
    run("credit", **april)
    assert rows[-1][11]["replaces"] == [old]
    with pytest.raises(HTTPException):
        run("credit", **april)
    assert sorted(v[1] for v in meta["links"].values()) == [1221, 1223]


def test_legacy_alias_close(seed, ledger):
    run, rows, meta = ledger
    for party in ["1", "2"]:
        run("invoice", **dict(doc("purchase", code="6605005"), party=party))
    seed[6]["suppliers"]["2"] = "IT001"
    with pytest.raises(HTTPException):
        run("close", year=2031)
    run("reverse", target=rows[-1][1], date=rows[-1][0])
    run("close", year=2031)


def test_credit_later_cancellation_stays_reserved(ledger):
    run, rows, meta = ledger
    run("invoice", **doc())
    data = dict(
        invoice="900000",
        line="900001",
        date=APR,
        number="APR",
        base=1002,
        note="credit",
    )
    run("credit", **data)
    run("reverse", target=rows[-1][1], date="2032-04-16")
    with pytest.raises(HTTPException):
        run("credit", **data)
    with pytest.raises(HTTPException):
        run("credit", **dict(data, number="MAR", date="2032-03-01"))


def test_two_historical_matches_cannot_overlap(ledger):
    run, rows, meta = ledger
    for number in ("A", "B"):
        run("invoice", **dict(doc(), number=number))
    run("import", lines=[[JAN, "one transfer", 12200]])
    old = []
    for invoice in ("900000", "900003"):
        run("pay", invoice=invoice, date=JAN, value=12200)
        old.append(rows[-1][1])
        run("match", pos=0, ref=str(rows[-2][6]))
        run("unmatch", pos=0)
    run("reverse", target=old[1], date="2032-04-14")
    before = deepcopy((rows, meta))
    with pytest.raises(HTTPException, match="sovrapposti"):
        run("reverse", target=old[0], date=APR)
    assert (rows, meta) == before
    run("reverse", target=old[0], date=JAN)
    run("pay", invoice="900003", date="2032-04-14", value=12200)
    run(
        "match",
        pos=0,
        ref=str(rows[-2][6]),
        reason="April correction of January transfer",
    )
    run("close", year=2031)
    # A same-day cancellation is empty and adjacent effective intervals are valid.
    assert not reconcile([], rows, meta, 2032)["blocked"]
    # Reconstruct a pre-upgrade overlap between two former matches.
    for row in rows:
        if row[11].get("reverses") == old[0]:
            row[0] = "2032-04-14"
    issues = reconcile([], rows, meta, 2032)["exceptions"]
    assert any(e["type"] == "duplicate_cash" and e["blocks"] for e in issues)
    with pytest.raises(HTTPException):
        run("close", year=2032, exercise=True, reason="test")
    assert meta["closed"] == [2031]
