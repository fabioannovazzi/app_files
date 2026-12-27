"""Retained simulator: source changes between commits, retries and correction."""

from copy import deepcopy

import pytest
from fastapi import HTTPException
from test_orbita_1285 import purchase, snapshot, variant
from test_orbita_1289 import APR, FEB, LEAP, MAR, book, split
from test_orbita_followup import DEC, JAN, doc, original, seed

from modules.hosted_services import orbita
from modules.hosted_services import orbita_local as local
from modules.hosted_services.orbita_books import reconcile


@pytest.mark.parametrize("event", [0, 1])
@pytest.mark.parametrize("conflict", [False, True])
def test_retry_after_registration(book, event, conflict):
    xml = local.register_xml(book.root, orbita.ADMIN, original())
    book.post(purchase(xml))
    second = local.register_xml(book.root, orbita.ADMIN, original("002"))
    book.post(dict(purchase(second), party="2"))
    if conflict:
        local.register_xml(book.root, orbita.ADMIN, variant())
    restored = book.root.with_name("restart")
    local.snapshot(book.root, restored)
    book.root = restored
    before = snapshot(restored)
    current = book.replay(event)
    assert current["revision"] == 4 and current["rows"] == book.state["rows"]
    assert book.balance("4510") == -26840 and book.balance("2720005") == 4840
    assert snapshot(restored) == before
    if conflict:
        assert current["books"]["xml_cases"][0]["selected"] is None
        with pytest.raises(HTTPException, match="XML"):
            book.send("close", year=2031)
        assert snapshot(restored) == before
    else:
        book.send("close", year=2031)


def test_changed_original_intent(book):
    xml = local.register_xml(book.root, orbita.ADMIN, original())
    book.post(purchase(xml))
    data = deepcopy(book.commands[0]["data"])
    data["xml"]["items"][0]["tax"] += 1
    before = snapshot(book.root)
    with pytest.raises(HTTPException) as exc:
        book.replay(0, data=data)
    assert exc.value.status_code == 409
    assert snapshot(book.root) == before


def test_crossed_splits(book):
    for n in ("A", "B"):
        book.post(dict(doc(date=JAN, base=5000), number=n))
    book.send(
        "import", lines=[[FEB, "batch", 6100], [LEAP, "batch", 6100]], ids=["X", "Y"]
    )
    before = snapshot(book.root)
    with pytest.raises(HTTPException, match="conflitto"):
        book.send("import", lines=[[FEB, "batch", 6101]], ids=["X"])
    assert snapshot(book.root) == before
    book.send("split", **split(1, 3000, 3100))
    old = book.send("split", **split(0, 3100, 3000))[-1][1]
    book.send("unmatch", pos=0)
    book.send("reverse", target=old, date="2032-03-31")
    book.restore()
    book.send("split", **split(0, 3100, 3000))
    book.restore()
    assert [book.balance("3205001", d) for d in (FEB, LEAP, MAR, APR)] == [
        6100,
        12200,
        12200,
        12200,
    ]
    assert book.balance("2310") == 0
    assert len(book.state["books"]["bank"]) == 2
    book.send("close", year=2031)
    book.send("close", year=2032)


@pytest.mark.parametrize(
    "side,code,party,sign",
    [("sale", "5805005", "2310", 1), ("purchase", "6605005", "4510", -1)],
)
@pytest.mark.parametrize("credit_first", [True, False])
def test_three_consumers(book, side, code, party, sign, credit_first):
    book.post(doc(side, JAN, code=code, base=10000))
    book.send("pay", invoice="900000", date=JAN, value=6100)
    book.send("import", lines=[[MAR, "balance", sign * 3050]], ids=["Z"])
    if credit_first:
        target = book.credit(FEB, 2500)
    book.send("split", **split(0, 3050))
    if not credit_first:
        with pytest.raises(HTTPException, match="residuo"):
            book.credit(FEB, 2501)
        target = book.credit(FEB, 2500)
    book.send("reverse", target=target, date=APR)
    book.restore()
    with pytest.raises(HTTPException, match="storno|residuo"):
        book.credit(LEAP, 2500)
    assert [book.balance(party, d) for d in (JAN, FEB, MAR, APR)] == [
        sign * 6100,
        sign * 3050,
        0,
        sign * 3050,
    ]
    book.credit(APR, 2500)
    assert book.balance(party) == 0
    assert book.balance("5205045" if sign == 1 else "2720005") == -sign * 1650


@pytest.mark.parametrize("reverse", [True, False])
def test_four_rates(book, reverse):
    schedule = [(13, "4"), (10, "5"), (5, "10"), (7, "22")]
    if reverse:
        schedule.reverse()
    items = [dict(code="5805005", base=v, rate=r) for v, r in schedule]
    book.post(dict(doc(date=JAN), items=items))
    assert book.balance("2310") == 40
    rows = book.state["rows"]
    assert {r[5]: r[4] for r in rows if r[2] == "5205045"} == {
        "V004": -1,
        "V005": -1,
        "V010": -1,
        "V022": -2,
    }
    line = next(str(r[6]) for r in rows if r[2] == "5805005" and r[5] == "V004")
    for day, base in [(FEB, 12), (LEAP, 1)]:
        book.send(
            "credit",
            invoice="900000",
            line=line,
            date=day,
            base=base,
            number=day,
            note="return",
        )
    book.restore()
    assert [book.balance("2310", d) for d in (FEB, LEAP)] == [28, 26]
    assert (
        reconcile([], book.state["rows"], book.state["books"], 2032)["vat"]["5205045"][
            "register"
        ]
        == -4
    )
    with pytest.raises(HTTPException, match="Imponibile"):
        book.send(
            "credit",
            invoice="900000",
            line=line,
            date=MAR,
            base=1,
            number="C",
            note="excess",
        )


def test_locked_sale_with_returns(book):
    book.post(doc(base=10000))
    book.send("close", year=2031)
    payment = book.send("pay", invoice="900000", date=JAN, value=3050)[-1][1]
    credit = book.credit(JAN, 7500)
    assert book.balance("2310", DEC) == 12200 and book.balance("2310", JAN) == 0
    with pytest.raises(HTTPException):
        book.send("reverse", target="FV900000", date=DEC)
    book.send("reverse", target=credit, date=JAN)
    book.send("reverse", target=payment, date=JAN)
    book.send("reopen", year=2031, reason="additional sale")
    book.post(dict(doc(base=5000), number="B"))
    book.send("close", year=2031)
    book.restore()
    assert book.balance("2310", DEC) == book.balance("2310", JAN) == 18300


def test_http_receipts_during_supplier_review(book, monkeypatch):
    from types import SimpleNamespace

    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from test_orbita_1285 import decision

    source = local.register_xml(book.root, orbita.ADMIN, variant())
    book.post(purchase(source))
    book.send("import", lines=[[JAN, "remittance", -13420]], ids=["SUP"])
    book.send("split", **split(0, 13420))
    book.restore()
    local.register_xml(book.root, orbita.ADMIN, original())
    before = snapshot(book.root)
    monkeypatch.setattr(orbita, "ROOT", book.root)
    app = FastAPI()
    app.include_router(orbita.router)
    app.dependency_overrides[orbita.require_authenticated_user] = (
        lambda: SimpleNamespace(email=orbita.ADMIN)
    )
    with TestClient(
        app, headers={"origin": "https://mparanza.com", "x-orbita": "1"}
    ) as client:
        for n in (1, 0):
            command = book.commands[n]
            response = client.post("/orbita/state", json=command)
            assert response.status_code == 200
            assert response.headers["X-Orbita-Applied-Revision"] == str(n + 1)
            state = response.json()
            assert state["revision"] == 4 and state["rows"] == book.state["rows"]
            assert state["books"]["xml_cases"][0]["selected"] is None
            for changes, code in [
                (dict(workspace=2), 403),
                (dict(event_id="fresh"), 409),
            ]:
                assert (
                    client.post(
                        "/orbita/state", json=dict(command, **changes)
                    ).status_code
                    == code
                )
    with pytest.raises(HTTPException, match="XML"):
        book.send("close", year=2031)
    assert snapshot(book.root) == before
    assert book.balance("4510", DEC) == -13420 and book.balance("4510", JAN) == 0
    assert book.balance("2720005") == 1220 and book.balance("3205001") == -13420
    book.send("resolve_xml", **decision(book.root, variant()))
    book.send("close", year=2031)
    book.send("close", year=2032)
    book.restore()
    assert book.state["books"]["closed"] == [2031, 2032]


def test_discarded_source_acknowledgement(book):
    from test_orbita_1285 import decision

    first = local.register_xml(book.root, orbita.ADMIN, variant())
    rows = book.send("invoice", **purchase(first))
    replacement = local.register_xml(book.root, orbita.ADMIN, original())
    with pytest.raises(HTTPException, match="XML"):
        book.send("post", voucher=rows[0][1])
    book.send("discard", voucher=rows[0][1])
    book.send("resolve_xml", **decision(book.root, original()))
    book.post(purchase(replacement))
    book.restore()
    assert book.balance("4510") == -13420 and book.balance("2720005") == 2420
    assert book.replay(0) == book.state
    with pytest.raises(HTTPException, match="conflitto"):
        book.send("invoice", **purchase(first))
    book.send("close", year=2031)


def test_final_cent_and_changed_instruction(book):
    items = [
        dict(code="5805005", base=10, rate="5"),
        dict(code="5805005", base=13, rate="4"),
    ]
    book.post(dict(doc(date=JAN), items=items))
    assert book.balance("2310") == 25
    old = book.credit(FEB, 9)
    assert book.balance("2310", FEB) == 16
    book.send("reverse", target=old, date=FEB)
    book.credit(FEB, 9)
    book.credit(LEAP, 1)
    assert book.balance("2310", LEAP) == 14
    book.send("import", lines=[[MAR, "final", 14]], ids=["final"])
    book.send("split", **split(0, 14))
    book.restore()
    bad = split(0, 14)
    bad["parts"] = [dict(invoice="900000", value=15)]
    before = snapshot(book.root)
    with pytest.raises(HTTPException) as exc:
        book.replay(-1, data=bad)
    assert exc.value.status_code == 409
    with pytest.raises(HTTPException, match="istruzioni") as exc:
        book.send("split", **bad)
    assert exc.value.status_code == 422
    assert snapshot(book.root) == before
    assert book.balance("2310") == 0 and book.balance("5205045") == -1
    book.send("close", year=2031)
    book.send("close", year=2032)


@pytest.mark.parametrize("event", [0, 1])
def test_dispute_never_hides_corrupt_original(book, event):
    source = local.register_xml(book.root, orbita.ADMIN, original())
    book.post(purchase(source))
    local.register_xml(book.root, orbita.ADMIN, variant())
    with orbita.connect(book.root) as db:
        db.execute("UPDATE local_originals SET original=?", (b"corrupt",))
    before = snapshot(book.root)
    with pytest.raises(HTTPException, match="Originale non verificato"):
        book.replay(event)
    assert snapshot(book.root) == before
