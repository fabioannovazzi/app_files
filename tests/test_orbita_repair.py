from copy import deepcopy

import pytest
from fastapi import HTTPException

from modules.hosted_services.orbita_books import operate, reconcile

DAY = "2032-03-01"
APRIL = "2032-04-01"


@pytest.fixture(params=["sale", "purchase"])
def ledger(request):
    sale = request.param == "sale"
    chart = dict.fromkeys("2310 4510 5805005 6605005 5205045 2720005 3205001".split())
    people = {"Cliente": {"1": "A"}, "Fornitore": {"1": "X"}}
    seed = [[], {}, {}, chart, people, ["5805005", "6605005"]]
    rows, meta = [], {}

    def run(action, **data):
        operate(seed, rows, meta, action, data)

    for number in ("A", "B"):
        run(
            "invoice",
            date=DAY,
            due=DAY,
            side=request.param,
            note="test",
            party="1",
            number=number,
            items=[dict(code="5805005" if sale else "6605005", base=20000, rate="10")],
        )
        for row in rows:
            row[10] = True
    return run, rows, meta, 11000 if sale else -11000


def test_detach_keeps_cash_source(ledger):
    run, rows, meta, cash = ledger
    run("import", lines=[[DAY, "a", cash], [DAY, "b", cash]])
    parts = [dict(invoice="900000", value=11000)]
    run("split", pos=0, parts=parts)
    run("unmatch", pos=0)
    before = deepcopy((rows, meta))
    for invoice in ("900000", "900003"):
        with pytest.raises(HTTPException, match="REG900006"):
            run("split", pos=0, parts=[dict(invoice=invoice, value=11000)])
        assert (rows, meta) == before
    run("split", pos=1, parts=parts)
    run("reverse", target="REG900006", date=DAY)
    run("split", pos=0, parts=parts)
    assert sum(r[4] for r in rows if r[2] == "3205001") == cash * 2


def test_failure_preserves_state(ledger):
    run, rows, meta, cash = ledger
    before = deepcopy((rows, meta))
    with pytest.raises(HTTPException):
        run("import", lines=[[DAY, "a", cash], []])
    assert (rows, meta) == before
    with pytest.raises(HTTPException):
        run("pay", invoice="900000", value=22001, date=DAY)
    assert (rows, meta) == before
    run("pay", invoice="900000", value=22000, date=DAY)
    assert rows[-1][6] == 900007


@pytest.mark.parametrize("kind", ["pay", "credit"])
def test_effective_reversal(ledger, kind):
    run, rows, meta, cash = ledger

    def apply(date, number):
        if kind == "pay":
            run("pay", invoice="900000", value=22000, date=date)
        else:
            run(
                "credit",
                invoice="900000",
                line="900001",
                base=20000,
                date=date,
                number=number,
                note="reso",
            )

    apply(DAY, "C1")
    run("reverse", target=rows[-1][1], date=APRIL)
    before = deepcopy((rows, meta))
    with pytest.raises(HTTPException):
        apply(DAY, "C2")
    with pytest.raises(HTTPException):
        run("reverse", target=rows[0][1], date=DAY)
    assert before == (rows, meta)
    apply(APRIL, "C2")
    assert sum(v[1] for v in meta["links"].values()) == 22000


def test_source_evidence():
    seed = [
        [],
        {},
        {},
        dict.fromkeys("4510 6605005 2720005".split()),
        {"Fornitore": {"1": "A", "2": "A"}},
        ["6605005"],
    ]
    rows, meta = [], {}
    xml = dict(
        type="TD01",
        party="A",
        total=13420,
        seller="IT001",
        buyer="IT003",
        number="X",
        date=DAY,
        due=DAY,
        detail=[dict(rate="22", base=11000, description="test", line="1")],
        items=[dict(rate="22", base=11000, tax=2420)],
    )
    data = dict(
        date=DAY,
        due=DAY,
        side="purchase",
        number="X",
        party="1",
        note="a",
        items=[dict(rate="22", base=11000, code="6605005")],
        xml=xml,
    )

    def save(**change):
        operate(seed, rows, meta, "invoice", dict(data, **change))

    with pytest.raises(HTTPException):
        save(items=[dict(rate="10", base=12200, code="6605005")])
    save()
    with pytest.raises(HTTPException):
        save(party="2")
    save(party="2", xml=dict(xml, seller="IT002"))
    assert rows[0][11]["source"] == xml
    assert rows[1][4] == 11000 and rows[2][4] == 2420


def test_workspace_receipts(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from modules.hosted_services import orbita

    monkeypatch.setattr(orbita, "ROOT", tmp_path)
    seed = tmp_path / "galactic.json"
    seed.write_text(json.dumps([[], {}, {}, {"1": "a", "2": "b"}, {}, []]))
    app = FastAPI()
    app.include_router(orbita.router)
    app.dependency_overrides[orbita.require_authenticated_user] = (
        lambda: SimpleNamespace(email=orbita.ADMIN)
    )
    client = TestClient(
        app, headers={"origin": "https://mparanza.com", "x-orbita": "1"}
    )

    def send(revision, action, data, key):
        return client.post(
            "/orbita/state",
            json=dict(
                workspace=1, revision=revision, action=action, data=data, event_id=key
            ),
        )

    draft = [DAY, [["1", "a", 10], ["2", "b", -10]]]
    first = send(0, "draft", draft, "A").json()
    assert send(0, "draft", draft, "A").json()["revision"] == 1
    assert send(1, "draft", draft, "A").json()["revision"] == 1
    assert send(1, "discard", first["rows"][0][1], "A").status_code == 409
    assert send(0, "draft", draft, "B").status_code == 409
    assert send(1, "discard", first["rows"][0][1], "B").status_code == 200
    second = send(2, "draft", draft, "C").json()
    assert first["rows"][0][1] != second["rows"][0][1]
    review = client.get("/orbita/reconciliation/2032").json()
    assert review["revision"] == 3 and not review["blocked"]
    assert client.get("/orbita/reconciliation/2032").json() == review
    seed.write_text(seed.read_text().replace('"a"', '"changed"'))
    assert send(3, "draft", draft, "D").status_code == 409


def test_report_cutoff():
    import subprocess
    from pathlib import Path

    script = Path("static/js/orbita-books.js").read_text()
    subprocess.run(
        [
            "node",
            "-e",
            script
            + """
const assert=require('node:assert/strict')
const local=[['2032-03-01','FV1','2310','',100,'',900000,'Fattura','','',true,{}],
 ['2032-04-01','INC1','2310','',-100,'',900001,'Pagamento','','',true,{invoice:'900000'}],
 ['2032-05-01','ST1','2310','',100,'',900002,'Storno','','',true,{reverses:'INC1'}]]
const books={links:{}},all=()=>local
assert.equal(atDate('2032-03-31').residual(local[0]),100)
assert.equal(atDate('2032-04-30').residual(local[0]),0)
assert.equal(atDate('2032-05-01').residual(local[0]),100)
""",
        ],
        check=True,
    )


def test_reconciliation_exceptions(ledger):
    from modules.hosted_services.orbita_books import reconcile

    run, rows, meta, cash = ledger
    run("import", lines=[[DAY, "a", cash]])
    run("close", year=2031)
    with pytest.raises(HTTPException):
        run("close", year=2032)
    run("split", pos=0, parts=[dict(invoice="900000", value=11000)])
    original = deepcopy((rows, meta))
    report = reconcile([], rows, meta, 2032)
    assert report["exceptions"] == []
    assert report["parties"][0]["applied"] == 11000
    assert (rows, meta) == original
    for code, kind in [
        ("2310", "unattributed"),
        ("2720005", "vat"),
        ("1610015", "asset"),
    ]:
        rows.append(
            [DAY, "LAB1", code, "manual", 2200, "", 999999, "manual", "", "", True]
        )
        assert any(
            e["type"] == kind and e["difference"] == 2200
            for e in reconcile([], rows, meta, 2032)["exceptions"]
        )
        rows.pop()
    run("close", year=2032)


def test_bank_identity(ledger):
    run, rows, meta, cash = ledger
    line = [DAY, "same", cash]
    run("import", lines=[line, line], ids=["one", "two"])
    run("import", lines=[line], ids=["one"])
    assert len(meta["bank"]) == 2
    with pytest.raises(HTTPException):
        run("import", lines=[[DAY, "change", cash]], ids=["one"])
    with pytest.raises(HTTPException):
        run("import", lines=[line], ids=["one"], account="other")


def test_xml_group_rounding_and_split():
    chart = dict.fromkeys("4510 6605005 6605006 2720005".split())
    seed = [[], {}, {}, chart, {"Fornitore": {"1": "A"}}, ["6605005", "6605006"]]
    rows, meta = [], {}
    details = [
        dict(rate="22", base=1002, line=str(i), description="part") for i in range(3)
    ]
    xml = dict(
        type="TD01",
        party="A",
        seller="IT001",
        buyer="IT002",
        date=DAY,
        due=DAY,
        number="1",
        total=3667,
        items=[dict(base=3006, tax=661, rate="22")],
        detail=details,
    )
    items = [
        dict(rate="22", base=1002, code=c) for c in ["6605005", "6605006", "6605005"]
    ]
    operate(
        seed,
        rows,
        meta,
        "invoice",
        dict(
            date=DAY,
            due=DAY,
            side="purchase",
            party="1",
            number="1",
            note="a",
            items=items,
            xml=xml,
        ),
    )
    assert sum(r[4] for r in rows if r[2] == "2720005") == 661
    assert rows[3][2] == "6605006"
    for r in rows:
        r[10] = True
    assert reconcile([], rows, meta, int(DAY[:4]))["vat"]["2720005"]["register"] == 661
    for i in (1, 3, 5):
        operate(
            seed,
            rows,
            meta,
            "credit",
            dict(
                invoice="900000",
                line=str(900000 + i),
                number="N" + str(i),
                base=1002,
                date=DAY,
                note="return",
            ),
        )
    assert sum(r[4] for r in rows if r[2] == "2720005") == 0
    assert not reconcile([], rows, meta, int(DAY[:4]))["blocked"]


def test_supplier_batch():
    seed = [
        [],
        {},
        {},
        dict.fromkeys("4510 6605005 2720005 3205001".split()),
        {"Fornitore": {"1": "A", "2": "B"}},
        ["6605005"],
    ]
    rows, meta = [], {}

    def call(action, **data):
        operate(seed, rows, meta, action, data)

    for party in ("1", "2"):
        call(
            "invoice",
            date=DAY,
            due=DAY,
            number=party,
            party=party,
            side="purchase",
            note="a",
            items=[dict(code="6605005", rate="22", base=10000)],
        )
        for r in rows:
            r[10] = True
    call("import", lines=[[DAY, "batch", -24400]])
    parts = [dict(invoice=ref, value=12200) for ref in ["900000", "900003"]]
    with pytest.raises(HTTPException):
        call("split", pos=0, batch=True, parts=parts[:1])
    call("split", pos=0, batch=True, parts=parts)
    assert [r[9] for r in rows[-2:]] == ["1", "2"]
    call("unmatch", pos=0)
    call("reverse", target="REG900006", date=DAY)
    assert not meta["links"]


def test_retained_backup(tmp_path):
    import json
    import sqlite3
    from concurrent.futures import ThreadPoolExecutor

    from modules.hosted_services import orbita
    from modules.hosted_services.orbita_local import execute, snapshot

    root = tmp_path / "source"
    root.mkdir()
    seed = [[], {}, {}, {"1": "a", "2": "b"}, {}, [], {"retained": True}]
    (root / "galactic.json").write_text(json.dumps(seed))
    with orbita.connect(root) as db:
        db.execute(
            "INSERT INTO members(id,email,role,active) VALUES(2,'test@example.org','reviewer',1)"
        )
    draft = [DAY, [["1", "a", 10], ["2", "b", -10]]]
    cmd = dict(workspace=1, revision=0, event_id="A", action="draft", data=draft)
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: execute(root, orbita.ADMIN, cmd), range(2)))
    assert [r["revision"] for r in results] == [1, 1]
    with pytest.raises(HTTPException):
        execute(root, orbita.ADMIN, dict(cmd, action="reset", revision=1, event_id="B"))
    with pytest.raises(HTTPException):
        execute(root, "test@example.org", dict(cmd, workspace=2))
    for dest in (tmp_path / "backup", tmp_path / "restore"):
        snapshot(root, dest)
        assert execute(dest, orbita.ADMIN, cmd)["rows"] == results[0]["rows"]
        with sqlite3.connect(dest / "state.sqlite3") as db:
            assert db.execute("select count(*) from workspace_events").fetchone() == (
                1,
            )
            assert db.execute("select role from members where id=2").fetchone() == (
                "reviewer",
            )
        root = dest


def test_recorded_instruction(ledger):
    run, rows, meta, cash = ledger
    run("import", lines=[[DAY, "instruction", 15000 if cash > 0 else -15000]])
    parts = [dict(invoice="900000", value=8800), dict(invoice="900003", value=6200)]
    instruction = dict(reference="letter-1", parts=parts)
    swapped = [dict(parts[0], value=6200), dict(parts[1], value=8800)]
    with pytest.raises(HTTPException):
        run("split", pos=0, parts=swapped, instruction=instruction)
    run("split", pos=0, parts=parts, instruction=instruction)
    assert rows[-1][11]["instruction"] == instruction


def test_xml_retained_identity():
    profile = dict(retained=True, company="IT003", suppliers={"1": "IT001"})
    seed = [
        [],
        {},
        {},
        dict.fromkeys("4510 6605005 2720005".split()),
        {"Fornitore": {"1": "A"}},
        ["6605005"],
        profile,
    ]
    rows, meta = [], {}
    xml = dict(
        type="TD01",
        party="A",
        seller="IT001",
        buyer="IT003",
        date=DAY,
        due=DAY,
        number="1",
        total=12200,
        items=[dict(base=10000, tax=2200, rate="22")],
        detail=[dict(rate="22", base=10000, line="1", description="part")],
    )
    data = dict(
        date=DAY,
        due=DAY,
        number="1",
        party="1",
        side="purchase",
        note="a",
        items=[dict(code="6605005", rate="22", base=10000)],
    )
    for change in (dict(buyer="IT004"), dict(seller="IT002")):
        with pytest.raises(HTTPException):
            operate(seed, rows, meta, "invoice", dict(data, xml=dict(xml, **change)))
    operate(seed, rows, meta, "invoice", dict(data, xml=xml))
    assert rows[0][11]["validation"] == "mapping-checked"


def test_dated_cash_and_invalid_links(ledger):
    from modules.hosted_services.orbita_books import reconcile

    run, rows, meta, cash = ledger
    run("pay", invoice="900000", date=DAY, value=11000)
    meta["bank"] = [["2033-01-01", "timing", cash]]
    meta["matches"] = {"0": "900006"}
    result = reconcile([], rows, meta, 2032)
    assert result["exceptions"][0]["resolution"] == "timing"
    assert not result["blocked"]
    meta["links"]["900007"] = ["900003", 11000]
    assert reconcile([], rows, meta, 2032)["blocked"]


def test_reconciliation_duplicate_copy(ledger):
    from modules.hosted_services.orbita_books import reconcile

    run, rows, meta, cash = ledger
    run("import", lines=[[DAY, "bank", cash]])
    run("split", pos=0, parts=[dict(invoice="900000", value=11000)])
    copy = deepcopy(rows[-2:])
    for r in copy:
        r[1] = "REG900008"
        r[6] += 2
    rows.extend(copy)
    meta["links"]["900009"] = ["900000", 11000]
    run("close", year=2031)
    with pytest.raises(HTTPException):
        run("close", year=2032, exercise=True, reason="exercise")
    assert any(
        e["type"] == "duplicate_cash"
        for e in reconcile([], rows, meta, 2032)["exceptions"]
    )


def test_missing_evidence_and_overallocation(ledger):
    from modules.hosted_services.orbita_books import reconcile

    run, rows, meta, cash = ledger
    run("pay", invoice="900000", date=DAY, value=22000)
    run("pay", invoice="900003", date=DAY, value=1000)
    del meta["links"]["900007"]
    meta["links"]["invalid"] = ["900000", 10]
    meta["bank"] = [[DAY, "wrong", 50]]
    meta["matches"] = {"0": "900006"}
    issues = reconcile([], rows, meta, 2032)["exceptions"]
    assert {"missing_link", "allocation", "bank_amount"} <= {e["type"] for e in issues}
    meta["links"]["900007"] = ["900000", 22000]
    meta["links"]["900009"] = ["900000", 1000]
    rows[-1][11]["invoice"] = "900000"
    issues = reconcile([], rows, meta, 2032)["exceptions"]
    assert any(e["type"] == "allocation" and e["difference"] == 1000 for e in issues)


def test_explicit_unapplied_and_opening():
    from modules.hosted_services.orbita_books import reconcile

    history = [
        [DAY, "H", "2310", "receipt", -100, "", 1, "Pagamento", "1", ""],
        [DAY, "H", "1510015", "asset", 100, "", 2, "Opening", "", ""],
    ]
    report = reconcile(history, [], {}, 2032)
    assert report["parties"][0]["unapplied"] == -100
    assert report["parties"][0]["difference"] == 0
    assert report["exceptions"][0]["type"] == "asset_opening"
    assert report["assets"]["1510015"]["net"] == 100


def test_switched_reallocation_respects_cash_reversal_date(ledger):
    run, rows, meta, cash = ledger
    run("import", lines=[[DAY, "statement", cash]])
    run("split", pos=0, parts=[dict(invoice="900000", value=11000)])
    run("unmatch", pos=0)
    run("reverse", target="REG900006", date=APRIL)
    run("split", pos=0, parts=[dict(invoice="900003", value=11000)])
    assert rows[-1][0] == APRIL
    assert sum(r[4] for r in rows if r[2] == "3205001" and r[0] < APRIL) == cash
