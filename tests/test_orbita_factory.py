"""Release invariants. Each fault has a named regression test."""

from collections import Counter
from fastapi import HTTPException
import pytest
from modules.hosted_services import orbita, orbita_books, orbita_balances as balances


def test_journal_conserves_cents():
    rows = []
    with pytest.raises(HTTPException):
        orbita.append_draft(
            rows,
            ["2032-01-01", [["CA", "one", 300], ["MA", "two", -299]]],
            {"CA": "cash", "MA": "cost"},
        )
    assert rows == []


def test_closed_period_is_immutable():
    with pytest.raises(HTTPException):
        orbita_books.writable({"closed": [2031]}, "2031-12-31")


def test_identical_receipts_are_distinct():
    rows = [
        [d, n, k, "settlement", a]
        for n, d in [("A", "2031-12-22"), ("B", "2031-12-22"), ("C", "2031-12-23")]
        for k, a in [("B2", -7320000), ("DF", 7320000)]
    ]
    p = balances.project(
        dict(company="napoli", income=set(), rows=rows), "2031-12", "2031-12-22"
    )
    assert p.movements["B2"] == [0, 14640000]
    assert Counter(r[1] for r in p.lines) == {"A": 2, "B": 2}
    assert sum(p.balances.values()) == 0


def test_opening_across_years():
    rows = [
        ["2031-12-31", "A", k, "NAV | SP | Chiusura", v]
        for k, v in [("MG", -5100000), ("UT", 5100000)]
    ]
    p = balances.project(dict(company="napoli", income=set(), rows=rows), "2032")
    assert p.balances == {"MG": 5100000, "UT": -5100000}


def test_rent_acceptance_adapter(tmp_path, monkeypatch):
    from engineering.orbita.rent import exercise

    monkeypatch.setattr(orbita, "ROOT", tmp_path)
    exercise(
        lambda prompt, schema: dict(
            actions=["obligation", "payment"],
            number="TRN-501",
            evidence="Contratto e bonifico",
        )
    )
