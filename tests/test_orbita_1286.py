"""Effective-date, import and retained evidence regressions after PR 1286."""

import csv
import json
import subprocess
from copy import deepcopy
from pathlib import Path

import pytest
from fastapi import HTTPException
from test_orbita_1285 import decision, purchase, send, snapshot, variant
from test_orbita_followup import DEC, JAN, doc, ledger, original, seed

from modules.hosted_services import orbita
from modules.hosted_services import orbita_books as books
from modules.hosted_services import orbita_local as local

APR = "2032-04-15"
DAYS = ["2032-04-14", APR, "2032-04-16"]


def test_csv_source():
    raw = 'Data;Descrizione;Importo\r\n02/01/2032;"Bonifico;122,00";-80,00\r\n03/01/2032;"A ""B""";+122,00;"id;1"'
    script = Path("static/js/orbita-books.js").read_text()
    result = subprocess.check_output(
        [
            "node",
            "-e",
            script
            + """
const raw=JSON.parse(require('fs').readFileSync(0,'utf8'))
const assert=require('assert/strict')
for(const bad of ['02/01/2032;"open;100','02/01/2032;bad";20','02/01/2032;A;20;B;C','02/01/2032;A;xx']){
 assert.throws(()=>parseStatement(raw+'\\n'+bad))
}
console.log(JSON.stringify(parseStatement(raw)))
""",
        ],
        input=json.dumps(raw),
        text=True,
    )
    from decimal import Decimal

    expected = [
        [
            d[6:] + "-" + d[3:5] + "-" + d[:2],
            n,
            int(Decimal(v.replace(",", ".")) * 100),
            ids[0] if ids else None,
        ]
        for d, n, v, *ids in list(
            csv.reader(raw.splitlines(), delimiter=";", strict=True)
        )[1:]
    ]
    assert json.loads(result) == expected


def balances(rows, code):
    return [
        sum(r[4] for r in rows if r[10] and r[2] == code and r[0] <= d) for d in DAYS
    ]


def test_restored_bank_history(send, tmp_path):
    for i in (0, 2):
        send(i, "invoice", dict(doc(date=JAN, base=10000), number=str(i)))
        send(i + 1, "post", "FV" + str(900000 + 3 * i // 2))
    send(4, "import", dict(lines=[[JAN, "transfer", 12200]], ids=["T"]))
    send(5, "pay", dict(invoice="900000", date=JAN, value=12200))
    send(6, "match", dict(pos=0, ref="900006"))
    send(7, "unmatch", dict(pos=0))
    send(8, "reverse", dict(target="INC900006", date=APR))
    root = tmp_path / "restored"
    local.snapshot(tmp_path, root)
    parts = [dict(invoice="900003", value=12200)]
    result = local.execute(
        root,
        orbita.ADMIN,
        dict(
            action="split",
            revision=9,
            workspace=1,
            event_id="9",
            data=dict(pos=0, parts=parts, instruction=dict(reference="T", parts=parts)),
        ),
    )
    for code in ("2310", books.BANK):
        assert balances(result["rows"], code) == [12200] * 3


def test_restored_xml_dates(send, tmp_path):
    def dated(raw):
        return raw.replace(DEC.encode(), JAN.encode())

    old = local.register_xml(tmp_path, orbita.ADMIN, dated(variant()))

    def invoice(src):
        return dict(purchase(src), date=JAN, due=JAN)

    send(0, "invoice", invoice(old))
    send(1, "post", "FA900000")
    new = local.register_xml(tmp_path, orbita.ADMIN, dated(original()))
    send(2, "reverse", dict(target="FA900000", date=APR))
    send(3, "resolve_xml", decision(tmp_path, dated(original())))
    root = tmp_path / "restored"
    local.snapshot(tmp_path, root)

    def go(i, act, data):
        return local.execute(
            root,
            orbita.ADMIN,
            dict(action=act, revision=i, workspace=1, event_id=str(i), data=data),
        )

    draft = go(4, "invoice", invoice(new))
    rows = go(5, "post", draft["rows"][-1][1])["rows"]
    assert rows[-1][11]["source"]["date"] == JAN
    assert balances(rows, "4510") == [-13420] * 3
    assert balances(rows, "2720005") == [1220, 2420, 2420]


def test_manual_late_source(tmp_path, send):
    send(0, "invoice", dict(doc("purchase", rate="10", base=12200, code="6605005")))
    send(1, "post", "FA900000")
    local.register_xml(tmp_path, orbita.ADMIN, original())
    with pytest.raises(HTTPException, match="XML"):
        send(2, "close", dict(year=2031))
    assert local.xml_cases(tmp_path, orbita.ADMIN)[0]["selected"] is None


def test_pending_and_exclusion(send, tmp_path):
    old = local.register_xml(tmp_path, orbita.ADMIN, variant())
    send(0, "invoice", purchase(old))
    send(1, "post", "FA900000")
    local.register_xml(tmp_path, orbita.ADMIN, original())
    send(2, "reverse", dict(target="FA900000", date=DEC))
    choice = decision(tmp_path, original())
    send(3, "resolve_xml", choice)
    before = snapshot(tmp_path)
    with pytest.raises(HTTPException, match="XML"):
        send(4, "close", dict(year=2031))
    assert snapshot(tmp_path) == before
    send(4, "resolve_xml", dict(choice, exclude=True, reason="cancelled by supplier"))
    assert send(5, "close", dict(year=2031))["books"]["closed"] == [2031]


def test_controlled_journal(send):
    with pytest.raises(HTTPException):
        send(
            0, "draft", [DEC, [["3310005", "manual", 100], ["6605005", "manual", -100]]]
        )
    send(0, "draft", [DEC, [["5805005", "sale", 100], ["6605005", "cost", -100]]])


def test_earlier_credit(ledger):
    run, rows, meta = ledger
    run("invoice", **doc(base=10000))

    def credit(day, number, base):
        run(
            "credit",
            invoice="900000",
            line="900001",
            date=day,
            number=number,
            base=base,
            note="return",
        )

    credit(APR, "APR", 1002)
    with pytest.raises(HTTPException, match="cronologico"):
        credit(JAN, "JAN", 1001)
    credit("2032-05-01", "MAY", 1001)


def test_foreign(tmp_path, send):
    for raw in (variant(), original()):
        local.register_xml(tmp_path, orbita.ADMIN, raw.replace(b">003<", b">004<"))
    assert not local.xml_cases(tmp_path, orbita.ADMIN)
    send(0, "close", dict(year=2031))


def test_next_year_reopen(send):
    send(0, "close", dict(year=2031))
    send(1, "close", dict(year=2032))
    day = "2033-01-02"
    draft = send(
        2, "draft", [day, [["5805005", "sale", 100], ["6605005", "cost", -100]]]
    )
    ref = draft["rows"][0][1]
    send(3, "post", ref)
    with pytest.raises(HTTPException):
        send(4, "reopen", dict(year=2032, reason="review"))
    send(4, "reverse", dict(target=ref, date=day))
    assert send(5, "reopen", dict(year=2032, reason="review"))["books"]["closed"] == [
        2031
    ]


def test_independent_payment(ledger):
    run, rows, meta = ledger
    run("invoice", **doc())

    def pay(day, value):
        run("pay", invoice="900000", date=day, value=value)

    pay(JAN, 12200)
    run("reverse", target=rows[-1][1], date=APR)
    with pytest.raises(HTTPException):
        pay("2032-03-01", 12201)
    pay("2032-03-01", 12200)
    assert balances(rows, "2310") == [0, 12200, 12200]


def test_mixed_ids(ledger):
    run, rows, meta = ledger
    run("import", lines=[[JAN, "A", 100], [JAN, "B", 200]], ids=[None, "T"])
    assert meta["bank_ids"] == {"T": 1}


def test_manual_matching_original(tmp_path, send):
    data = purchase(local.register_xml(tmp_path, orbita.ADMIN, original()))
    del data["xml"]
    send(0, "invoice", data)
    send(1, "post", "FA900000")
    send(2, "close", dict(year=2031))
