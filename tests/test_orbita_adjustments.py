from copy import deepcopy

import pytest
from fastapi import HTTPException

from modules.hosted_services.orbita_books import ACCRUALS, operate


def post(rows, meta, action, **data):
    chart = dict.fromkeys(
        ["1510015", "1610015", "7510015", "5805005", *ACCRUALS.values()]
    )
    trial = deepcopy(rows)
    operate([[], {}, {}, chart, {}, ["5805005"]], trial, meta, action, data)
    rows[:] = trial
    assert sum(r[4] for r in rows) == 0


def test_asset():
    rows = [
        [
            "2032-03-01",
            "LAB900000",
            c,
            "test",
            v,
            "",
            900000 + i,
            "Prima nota di prova",
            "",
            "",
            True,
        ]
        for i, (c, v) in enumerate([("1510015", 10000), ("5805005", -10000)])
    ]
    meta = {}
    charge = dict(source="900000", date="2032-12-31", value=2000)
    post(rows, meta, "depreciate", **charge)
    assert [(r[2], r[4]) for r in rows[-2:]] == [("7510015", 2000), ("1610015", -2000)]
    with pytest.raises(HTTPException):
        post(rows, meta, "depreciate", **charge)
    with pytest.raises(HTTPException):
        post(rows, meta, "reverse", date=charge["date"], target="LAB900000")
    meta["closed"] = [2031, 2032]
    charge.update(date="2033-12-31", value=8001)
    with pytest.raises(HTTPException):
        post(rows, meta, "depreciate", **charge)
    charge["value"] = 8000
    post(rows, meta, "depreciate", **charge)
    post(rows, meta, "reverse", date=charge["date"], target=rows[-1][1])
    assert sum(r[4] for r in rows if r[2] == "1610015") == -2000


@pytest.mark.parametrize(
    "kind,value",
    [
        ("Rateo attivo", 3100),
        ("Rateo passivo", -3100),
        ("Risconto attivo", 6000),
        ("Risconto passivo", -6000),
    ],
)
def test_leap_year(kind, value):
    rows = []
    meta = {}
    data = dict(
        kind=kind,
        start="2031-12-01",
        end="2032-02-29",
        total=9100,
        code="5805005",
        note="test",
    )
    post(rows, meta, "adjust", **data)
    assert rows[0][4] == value
    with pytest.raises(HTTPException):
        post(rows, meta, "adjust", **data)
    post(rows, meta, "release", target=rows[0][1])
    assert rows[-2][4] == -value and rows[-2][0] == "2032-01-01"
    with pytest.raises(HTTPException):
        post(rows, meta, "release", target=rows[0][1])
    with pytest.raises(HTTPException):
        post(rows, meta, "reverse", target=rows[0][1], date=rows[0][0])
