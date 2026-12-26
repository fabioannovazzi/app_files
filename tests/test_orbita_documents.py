from copy import deepcopy

import pytest
from fastapi import HTTPException

from modules.hosted_services.orbita_books import operate


@pytest.mark.parametrize("sale", [True, False])
def test_documents(sale):
    seed = [
        [],
        {},
        {},
        dict.fromkeys("2310 4510 5805005 6605005 5205045 2720005 3205001".split()),
        {"Cliente": {"1": "A", "2": "B"}, "Fornitore": {"1": "X", "2": "Y"}},
        ["5805005", "6605005"],
    ]
    rows = []
    meta = {}

    def run(action, **data):
        new, state = deepcopy(rows), deepcopy(meta)
        operate(seed, new, state, action, data)
        assert sum(r[4] for r in new) == 0
        rows[:] = new
        meta.update(state)

    day = "2032-03-01"
    sign = 1 if sale else -1
    xml = dict(type="TD01", party="Prova", total=11000)
    invoice = dict(
        date=day,
        due=day,
        side="sale" if sale else "purchase",
        note="test",
        party="1",
        items=[dict(code="5805005" if sale else "6605005", base=10000, rate="10")],
    )
    with pytest.raises(HTTPException):
        run("invoice", number="A", xml=dict(xml, total=11001), **invoice)
    for number in ["A", "B", "C"]:
        run(
            "invoice",
            number=number,
            xml=xml,
            **dict(invoice, party="2" if number == "C" else "1"),
        )
        for r in rows:
            r[10] = True
    assert rows[0][11]["xml"] == "Prova"
    credit = dict(
        invoice="900000", line="900001", number="N1", base=2000, note="Reso", date=day
    )
    run("credit", **credit)
    assert [r[4] for r in rows[-3:]] == [-sign * 2200, sign * 2000, sign * 200]
    for change in [
        {},
        {"line": "900004", "number": "N2"},
        {"base": 8001, "number": "N2"},
    ]:
        with pytest.raises(HTTPException):
            run("credit", **{**credit, **change})
    run("import", lines=[[day, "bank", sign * 15000]])

    def split(ref, value):
        run(
            "split",
            pos=0,
            parts=[dict(invoice="900000", value=8800), dict(invoice=ref, value=value)],
        )

    for ref, v in [("900006", 6200), ("900003", 6201), ("900000", 6200)]:
        with pytest.raises(HTTPException):
            split(ref, v)
    split("900003", 6200)
    assert meta["matches"] == {"0": "900012"}
    with pytest.raises(HTTPException):
        split("900003", 6200)
    with pytest.raises(HTTPException):
        run("pay", invoice="900000", value=1, date=day)
    with pytest.raises(HTTPException):
        run("reverse", target="REG900012", date=day)
    run("unmatch", pos=0)
    run("reverse", target="REG900012", date=day)
    assert meta["links"] == {"900009": ["900000", 2200]}
    run("reverse", target="NC900009", date=day)
    assert not meta["links"]
