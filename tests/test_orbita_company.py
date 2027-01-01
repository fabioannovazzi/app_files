"""Regression tests for the company ledger API."""

from __future__ import annotations

import json
from contextlib import closing
from pathlib import Path

import pytest
from fastapi import HTTPException

from modules.hosted_services import orbita, orbita_local

__all__ = []


@pytest.fixture
def ledger(tmp_path: Path):
    chart = {
        "a": "Bank",
        "b": "Bank two",
        "d": "Due",
        "u": "Result",
        "r": "Revenue",
        "z": "Closing",
    }
    cfg = {
        "first_year": 2019,
        "name": "Two Banks",
        "banks": ["a", "b"],
        "result": "u",
        "controls": ["d"],
    }
    seed = [
        [],
        chart,
        {},
        chart,
        {"Cliente": {}, "Fornitore": {}},
        ["r"],
        {"retained": True, "ledger": cfg},
    ]
    (tmp_path / "galactic.json").write_text(json.dumps(seed))
    with closing(orbita.connect(tmp_path)) as db:
        actor = db.execute("SELECT email FROM members WHERE id=1").fetchone()[0]

    def send(rev, action, data):
        return orbita_local.execute(
            tmp_path,
            actor,
            dict(
                revision=rev,
                action=action,
                event_id=f"{rev}-{action}",
                data=data,
                workspace=1,
            ),
        )

    return send


def year():
    return dict(
        year=2019,
        journal=[
            ["op", "APERTURA", "2019-01-01", [["a", "x", 100], ["d", "x", -100]]],
            ["sale", "GESTIONE", "2019-01-10", [["b", "x", 30], ["r", "x", -30]]],
            ["ce", "EPILOGO", "2019-12-31", [["r", "x", 30], ["z", "x", -30]]],
            ["net", "RISULTATO", "2019-12-31", [["z", "x", 30], ["u", "x", -30]]],
            [
                "end",
                "CHIUSURA",
                "2019-12-31",
                [["a", "x", -100], ["b", "x", -30], ["u", "x", 30], ["d", "x", 100]],
            ],
        ],
        items=[["d", "x", "invoice", "2020-01-04", "a", -100]],
    )


def test_history_wrong_residual_rolls_back(ledger):
    data = year()
    data["items"][0][-1] = -99
    with pytest.raises(HTTPException):
        ledger(0, "import_year", data)
    assert len(ledger(0, "import_year", year())["rows"]) == 12


def test_history_close_prevents_backdating(ledger):
    ledger(0, "import_year", year())
    ledger(1, "close", {"year": 2019})
    with pytest.raises(HTTPException):
        ledger(2, "draft", ["2019-12-31", [["a", "x", 1], ["b", "x", -1]]])


def test_imported_payment_is_replayable_and_cannot_overpay(ledger):
    ledger(0, "import_year", year())
    ledger(1, "close", {"year": 2019})
    part = dict(item=0, amount=60, date="2020-01-04")
    receipt = ledger(2, "settle_item", part)
    assert [r[4] for r in receipt["rows"][-2:]] == [-60, 60]
    assert ledger(2, "settle_item", part) == receipt
    with pytest.raises(HTTPException):
        ledger(3, "settle_item", part)
    assert (
        ledger(3, "settle_item", dict(part, amount=40))["books"]["settlements"]["2019"][
            "0"
        ]
        == 100
    )


def test_large_ledger_allows_regular_post_after_rollover(ledger):
    data = year()
    data["journal"][2:2] = [
        [
            f"t{i}",
            "GESTIONE",
            "2019-01-11",
            [["a", "x", 1], ["b", "x", -1], ["b", "x", 1], ["a", "x", -1]],
        ]
        for i in range(2500)
    ]
    ledger(0, "import_year", data)
    ledger(1, "close", {"year": 2019})
    draft = ledger(2, "draft", ["2020-01-01", [["a", "x", 1], ["b", "x", -1]]])
    result = ledger(3, "post", draft["rows"][-1][1])
    assert len(result["rows"]) == 10014
    assert result["rows"][-1][10] is True


@pytest.mark.parametrize("index", [0, 1, 2, 3, 4])
def test_incomplete_year_is_rejected(ledger, index):
    data = year()
    del data["journal"][index]
    with pytest.raises(HTTPException):
        ledger(0, "import_year", data)


def test_imported_settlement_reversal_releases_only_from_actual_date(ledger):
    ledger(0, "import_year", year())
    ledger(1, "close", {"year": 2019})
    payment = dict(item=0, amount=100, date="2020-01-05")
    result = ledger(2, "settle_item", payment)
    ledger(3, "reverse", dict(target=result["rows"][-1][1], date="2020-01-07"))
    with pytest.raises(HTTPException):
        ledger(4, "settle_item", payment)
    assert (
        ledger(4, "settle_item", dict(payment, date="2020-01-07"))["books"][
            "settlements"
        ]["2019"]["0"]
        == 100
    )
