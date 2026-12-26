"""Synthetic local regressions for the seven post-1284 findings."""

import json
from copy import deepcopy

import pytest
from fastapi import HTTPException

from modules.hosted_services import orbita
from modules.hosted_services import orbita_books as books
from modules.hosted_services import orbita_local as local
from modules.hosted_services import orbita_xml

DEC = "2031-12-31"
JAN = "2032-01-02"
VAT = [p + s for p in ("272000", "520504") for s in "5678"]


@pytest.fixture
def seed():
    chart = dict.fromkeys(
        [
            "2310",
            "4510",
            "3205001",
            "5805005",
            "6605005",
            "1510015",
            *VAT,
            *books.ACCRUALS.values(),
        ],
        "test",
    )
    return [
        [],
        chart,
        {},
        chart,
        {"Cliente": {"1": "C"}, "Fornitore": {"1": "A", "2": "B"}},
        ["5805005", "6605005"],
        {
            "retained": True,
            "company": "IT003",
            "suppliers": {"1": "IT001", "2": "IT002"},
        },
    ]


def doc(side="sale", date=DEC, rate="22", code="5805005", base=20000):
    return dict(
        date=date,
        due=date,
        side=side,
        party="1",
        number="A",
        note="item",
        items=[dict(code=code, base=base, rate=rate)],
    )


@pytest.fixture
def ledger(seed):
    rows, meta = [], {}

    def run(action, **data):
        books.operate(seed, rows, meta, action, data)
        for r in rows:
            r[10] = True

    return run, rows, meta


@pytest.mark.parametrize("side,sign", [("sale", 1), ("purchase", -1)])
def test_locked_cash(ledger, side, sign):
    run, rows, meta = ledger
    run("invoice", **doc(side))
    run("pay", invoice="900000", date=DEC, value=12200)
    run("import", lines=[[JAN, "bank", sign * 12200]])
    run("match", pos=0, ref="900003")
    run("unmatch", pos=0)
    run("match", pos=0, ref="900003")
    run("close", year=2031)
    before = deepcopy(meta)
    with pytest.raises(HTTPException):
        run("unmatch", pos=0)
    assert meta == before
    meta["matches"].clear()
    with pytest.raises(HTTPException):
        run("close", year=2032, exercise=True, reason="bad")
    assert books.locked_exceptions([], rows, meta)[0]["period"] == 2031


@pytest.mark.parametrize("kind", books.ACCRUALS)
def test_release_date(ledger, kind):
    run, rows, meta = ledger
    run(
        "adjust",
        kind=kind,
        start="2031-12-01",
        end="2032-01-31",
        total=20000,
        code="6605005",
        note="test",
    )
    run("release", target="AS900000")
    run("reverse", target="GI900002", date="2032-04-15")
    run("release", target="AS900000")
    assert rows[-1][0] == "2032-04-15"
    with pytest.raises(HTTPException):
        run("release", target="AS900000")
    run("reverse", target=rows[-1][1], date="2032-04-15")
    run("release", target="AS900000")
    run("close", year=2031)
    run("close", year=2032)
    with pytest.raises(HTTPException):
        run("reverse", target=rows[-1][1], date="2032-05-01")


@pytest.mark.parametrize("code", VAT)
def test_reserved_base(ledger, code):
    run, rows, meta = ledger
    with pytest.raises(HTTPException):
        run("invoice", **doc(code=code, rate="0"))
    assert not rows and not meta


@pytest.mark.parametrize("rate", ["0", "22", "UE22"])
def test_independent_vat(ledger, rate):
    run, rows, meta = ledger
    run("invoice", **doc("sale" if rate == "0" else "purchase", rate=rate, base=11000))

    def report():
        return books.reconcile([], rows, meta, 2031)

    assert not report()["blocked"]
    if rate != "0":
        assert (
            report()["vat"]["2720007" if rate == "UE22" else "2720005"]["register"]
            == 2420
        )
    rows[1][2] = "2720006"
    assert report()["blocked"]
    assert report()["vat"]["2720006"]["register"] == 0


def test_bridge(ledger):
    run, rows, meta = ledger
    run("close", year=2031)
    run("invoice", **doc(date="2032-12-31"))
    run("pay", invoice="900000", date="2032-12-31", value=12200)
    run("import", lines=[["2033-01-02", "bank", 12200]])
    with pytest.raises(HTTPException):
        run("pay", invoice="900000", date="2033-01-02", value=1)
    run("match", pos=0, ref="900003")
    run("close", year=2032)
    assert meta["closed"] == [2031, 2032]


def original(seller="001"):
    def party(role, code):
        return f"<{role}><IdFiscaleIVA><IdPaese>IT</IdPaese><IdCodice>{code}</IdCodice></IdFiscaleIVA><Anagrafica><Denominazione>A</Denominazione></Anagrafica></{role}>"

    return f"""<FatturaElettronica><FatturaElettronicaHeader>
    {party("CedentePrestatore",seller)}{party("CessionarioCommittente","003")}
    </FatturaElettronicaHeader><FatturaElettronicaBody>
    <DatiGeneraliDocumento><TipoDocumento>TD01</TipoDocumento><Numero>A</Numero>
    <Divisa>EUR</Divisa><Data>{DEC}</Data><ImportoTotaleDocumento>134.20</ImportoTotaleDocumento></DatiGeneraliDocumento>
    <DatiBeniServizi><DettaglioLinee><NumeroLinea>1</NumeroLinea><Descrizione>asset</Descrizione><PrezzoTotale>100</PrezzoTotale><AliquotaIVA>22</AliquotaIVA></DettaglioLinee>
    <DettaglioLinee><NumeroLinea>2</NumeroLinea><Descrizione>item</Descrizione><PrezzoTotale>10</PrezzoTotale><AliquotaIVA>22</AliquotaIVA></DettaglioLinee>
    <DatiRiepilogo><AliquotaIVA>22</AliquotaIVA><ImponibileImporto>110</ImponibileImporto><Imposta>24.20</Imposta></DatiRiepilogo>
    </DatiBeniServizi></FatturaElettronicaBody></FatturaElettronica>""".encode()


def test_local_source(seed, tmp_path):
    root = tmp_path / "local"
    root.mkdir()
    (root / "galactic.json").write_text(json.dumps(seed))
    actor = orbita.ADMIN
    raw = original()
    source = local.register_xml(root, actor, raw)
    data = doc("purchase")
    data.update(
        xml=source,
        items=[
            dict(code="1510015", base=10000, rate="22"),
            dict(code="6605005", base=1000, rate="22"),
        ],
    )

    def send(rev, action, data):
        return local.execute(
            root,
            actor,
            dict(
                workspace=1, revision=rev, event_id=str(rev), action=action, data=data
            ),
        )

    fake = deepcopy(data)
    fake["xml"]["items"] = [dict(rate="10", base=12200, tax=1220)]
    for seq in (fake["items"], fake["xml"]["detail"]):
        for x, b in zip(seq, [10000, 2200]):
            x.update(base=b, rate="10")
    with pytest.raises(HTTPException):
        send(0, "invoice", fake)
    draft = send(0, "invoice", data)
    assert draft["rows"][0][11]["evidence"]
    copy = tmp_path / "restore"
    local.snapshot(root, copy)
    root = copy
    result = send(1, "post", "FA900000")
    assert [r[4] for r in result["rows"]] == [-13420, 10000, 2200, 1000, 220]
    assert send(1, "post", "FA900000") == result
    assert send(0, "invoice", data) == result
    data.update(party="2", xml=local.register_xml(root, actor, original("002")))
    send(2, "invoice", data)
    assert send(3, "post", "FA900005")["revision"] == 4
    with orbita.connect(root) as db:
        db.execute("UPDATE local_originals SET original=?", (b"invalid",))
    with pytest.raises(HTTPException):
        send(1, "post", "FA900000")


@pytest.mark.parametrize("reverse", [True, False])
def test_overlap(ledger, reverse):
    run, rows, meta = ledger
    line = [JAN, "abc", 100]
    tagged = dict(ids=["ABC"])
    run("import", lines=[line], **(tagged if reverse else {}))
    incoming = {} if reverse else tagged
    with pytest.raises(HTTPException):
        run("import", lines=[line], **incoming)
    run(
        "import",
        lines=[line],
        resolutions={"0": dict(pos=0, choice="same", reference="statement-1")},
        **incoming,
    )
    assert meta["bank"] == [line] and meta["bank_ids"] == {"ABC": 0}
    assert meta["bank_reviews"][0]["reference"] == "statement-1"


def test_retained_instructions(ledger):
    run, rows, meta = ledger
    run("invoice", **doc())
    run("import", lines=[[JAN, "bank", 12200]])
    parts = [dict(invoice="900000", value=12200)]
    with pytest.raises(HTTPException):
        run("split", pos=0, parts=parts)
    for ref, values in [(" ", parts), ("ref", [dict(invoice="900000", value=12199)])]:
        with pytest.raises(HTTPException):
            run(
                "split",
                pos=0,
                parts=parts,
                instruction=dict(reference=ref, parts=values),
            )
    run("split", pos=0, parts=parts, instruction=dict(reference="ref", parts=parts))
    assert rows[-1][11]["instruction"]["reference"] == "ref"


def test_overlap_distinct_and_conflicts(ledger):
    run, rows, meta = ledger
    line = [JAN, "abc", 100]
    run("import", lines=[line])
    for bad in (
        dict(pos=9, choice="same", reference="A"),
        dict(pos=0, choice="same", reference=" "),
    ):
        with pytest.raises(HTTPException):
            run("import", lines=[line], ids=["A"], resolutions={"0": bad})
    run(
        "import",
        lines=[line],
        ids=["A"],
        resolutions={"0": dict(pos=0, choice="distinct", reference="bank slip")},
    )
    run("import", lines=[line], ids=["A"])
    assert len(meta["bank"]) == 2
    with pytest.raises(HTTPException):
        run("import", lines=[[JAN, "changed", 100]], ids=["A"])
    run(
        "import",
        lines=[line],
        ids=["B"],
        resolutions={"0": dict(pos=0, choice="same", reference="statement")},
    )
    assert meta["bank_ids"] == {"A": 1, "B": 0}


def test_independent_workspaces(seed, tmp_path):
    (tmp_path / "galactic.json").write_text(json.dumps(seed))
    other = "other@example.invalid"
    with orbita.connect(tmp_path) as db:
        db.execute("INSERT INTO members VALUES(2,?,'accountant',1,NULL)", (other,))
        db.execute("INSERT INTO state VALUES(2,0,'[]')")
    for uid, actor in enumerate([orbita.ADMIN, other], 1):
        line = [JAN, "abc", 100 * uid]
        result = local.execute(
            tmp_path,
            actor,
            dict(
                event_id="bank",
                revision=0,
                workspace=uid,
                action="import",
                data=dict(lines=[line], ids=["A"]),
            ),
        )
        assert result["books"]["bank"] == [line]


def test_reversal_order_and_preview(ledger):
    run, rows, meta = ledger
    run(
        "adjust",
        kind="Risconto attivo",
        start="2031-12-01",
        end="2032-01-31",
        total=20000,
        code="6605005",
        note="test",
    )
    run("release", target="AS900000")
    with pytest.raises(HTTPException):
        run("reverse", target="AS900000", date=DEC)
    run("reverse", target="GI900002", date="2032-04-15")
    with pytest.raises(HTTPException):
        run("release", target="AS900000", date="2032-01-01")
    run("release", target="AS900000", date="2032-04-15")
    with pytest.raises(HTTPException):
        run("reverse", target=rows[-1][1], date="2032-04-14")


def test_source_changed_before_post(seed, tmp_path):
    (tmp_path / "galactic.json").write_text(json.dumps(seed))
    source = local.register_xml(tmp_path, orbita.ADMIN, original())
    data = dict(doc("purchase", base=11000), xml=source)

    def send(revision, action, data):
        return local.execute(
            tmp_path,
            orbita.ADMIN,
            dict(
                workspace=1,
                revision=revision,
                event_id=str(revision),
                action=action,
                data=data,
            ),
        )

    draft = send(0, "invoice", data)
    rows = draft["rows"]
    rows[1][4] += 1200
    rows[2][4] -= 1200
    with orbita.connect(tmp_path) as db:
        db.execute("UPDATE state SET payload=? WHERE id=1", (json.dumps(rows),))
    with pytest.raises(HTTPException):
        send(1, "post", "FA900000")
    with orbita.connect(tmp_path) as db:
        assert db.execute("SELECT revision FROM state").fetchone() == (1,)
        assert db.execute("SELECT count(*) FROM workspace_events").fetchone() == (1,)
    with pytest.raises(HTTPException):
        local.register_xml(tmp_path, orbita.ADMIN, b"<!DOCTYPE x>" + original())


def test_vat_source_and_credit(ledger):
    run, rows, meta = ledger
    source = orbita_xml.parse(original(), False)
    run("invoice", **dict(doc("purchase", base=11000), xml=source))

    def vat():
        return books.reconcile([], rows, meta, 2031)

    assert vat()["vat"]["2720005"]["register"] == 2420
    run(
        "credit",
        invoice="900000",
        line="900001",
        number="N",
        base=1000,
        date=DEC,
        note="return",
    )
    assert not vat()["blocked"] and vat()["vat"]["2720005"]["register"] == 2200
    run("reverse", target=rows[-1][1], date=DEC)
    assert not vat()["blocked"] and vat()["vat"]["2720005"]["register"] == 2420
    rows[0][11]["source"]["items"][0]["tax"] = 1220
    before = deepcopy(rows)
    assert any(x["type"] == "vat_source" for x in vat()["exceptions"])
    assert rows == before
