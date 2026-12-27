"""Retained-book date and evidence boundaries, deterministic synthetic cases."""

import json

import pytest
from fastapi import HTTPException
from test_orbita_1285 import purchase, snapshot, variant
from test_orbita_followup import DEC, JAN, doc, original, seed

from modules.hosted_services import orbita
from modules.hosted_services import orbita_local as local
from modules.hosted_services.orbita_books import reconcile

FEB = "2032-02-28"
LEAP = "2032-02-29"
MAR = "2032-03-01"
APR = "2032-04-30"


class Book:
    def __init__(self, root, seed):
        self.root = root
        root.mkdir()
        (root / "galactic.json").write_text(json.dumps(seed))
        orbita.connect(root).close()
        self.commands = []

    def replay(self, n, **changes):
        return local.execute(self.root, orbita.ADMIN, dict(self.commands[n], **changes))

    def send(self, action, **data):
        n = len(self.commands)
        cmd = dict(
            workspace=1,
            revision=n,
            event_id=f"entry-{n}",
            action=action,
            data=data.get("voucher", data),
        )
        self.state = local.execute(self.root, orbita.ADMIN, cmd)
        self.commands.append(cmd)
        return self.state["rows"]

    def restore(self):
        dest = self.root.with_name(self.root.name + "-copy")
        local.snapshot(self.root, dest)
        self.root = dest
        assert self.replay(0) == self.state

    def post(self, data):
        rows = self.send("invoice", **data)
        self.send("post", voucher=rows[-1][1])

    def balance(self, code, day=APR):
        return sum(
            r[4] for r in self.state["rows"] if r[10] and r[0] <= day and r[2] == code
        )

    def credit(self, date, base):
        return self.send(
            "credit",
            invoice="900000",
            line="900001",
            date=date,
            base=base,
            note="return",
            number=date,
        )[-1][1]


@pytest.fixture
def book(tmp_path, seed):
    return Book(tmp_path / "book", seed)


@pytest.mark.parametrize(
    "side,account,vat,sign",
    [("sale", "2310", "5205045", 1), ("purchase", "4510", "2720005", -1)],
)
@pytest.mark.parametrize("end", [APR, MAR])
def test_credit_interval(book, side, account, vat, sign, end):
    book.post(doc(side, JAN, code="5805005" if sign == 1 else "6605005", base=10000))
    a = book.credit(FEB, 1002)
    b = book.credit(LEAP, 1002)
    book.send("reverse", target=b, date=APR)
    book.restore()
    assert book.balance(account, FEB) == sign * 10978
    assert book.balance(account, LEAP) == sign * 9755
    assert book.balance(vat, LEAP) == -sign * 1759
    if end == MAR:
        before = snapshot(book.root)
        with pytest.raises(HTTPException, match="IVA"):
            book.send("reverse", target=a, date=end)
        assert snapshot(book.root) == before
    book.send("reverse", target=a, date=APR)
    book.restore()
    assert book.balance(account) == sign * 12200
    assert book.balance(vat) == -sign * 2200


def split(pos, *amounts, start=0):
    parts = [
        dict(invoice=str(900000 + 3 * i), value=v) for i, v in enumerate(amounts, start)
    ]
    return dict(
        pos=pos, parts=parts, instruction=dict(reference=f"TX{pos}", parts=parts)
    )


@pytest.mark.parametrize("restart", [True, False])
def test_leap(book, restart):
    for i, base in enumerate([10000, 5000]):
        book.post(dict(doc(date=JAN, base=base), number=str(i)))
    lines = [[FEB, "joint", 10000], [LEAP, "A", 6200], [MAR, "B", 2100]]
    book.send("import", lines=lines, ids=["X", "Y", "Z"])
    book.send("split", **split(2, 2100, start=1))
    book.send("split", **split(1, 6200))
    before = snapshot(book.root)
    with pytest.raises(HTTPException, match="residuo|Ripartizione|Importo"):
        book.send("split", **split(0, 6001, 3999))
    assert snapshot(book.root) == before
    target = book.send("split", **split(0, 6000, 4000))[-1][1]
    if restart:
        book.restore()
    book.send("unmatch", pos=0)
    book.send("reverse", target=target, date=FEB)
    book.send("split", **split(0, 6000, 4000))
    book.restore()
    before = snapshot(book.root)
    for n in (7, 4, 6, 0):
        assert book.replay(n) == book.state
    for changes in (dict(data=split(0, 6001, 3999)), dict(event_id="fresh")):
        with pytest.raises(HTTPException) as err:
            book.replay(7, **changes)
        assert err.value.status_code == 409
    assert snapshot(book.root) == before
    assert len(before[2]) == 11
    meta = book.state["books"]
    assert meta["bank"] == lines
    dates = [JAN, FEB, LEAP, MAR]
    assert [book.balance("3205001", d) for d in dates] == [0, 10000, 16200, 18300]
    by_ref = {str(r[6]): r[0] for r in book.state["rows"]}
    for inv, gross, expected in [
        ("900000", 12200, [12200, 6200, 0, 0]),
        ("900003", 6100, [6100, 2100, 2100, 0]),
    ]:
        assert [
            gross
            - sum(
                v
                for k, (ref, v) in meta["links"].items()
                if ref == inv and by_ref[k] <= d
            )
            for d in dates
        ] == expected
    book.send("close", year=2031)
    book.send("close", year=2032)


def test_distinct(book):
    book.post(doc(date=JAN, base=10000))
    book.send("import", lines=[[FEB, "receipt", 6100]] * 2, ids=["1", "2"])
    book.send("pay", invoice="900000", date=FEB, value=6100)
    book.send("match", ref="900003", pos=1)
    book.send("split", **split(0, 6100))
    book.restore()
    assert book.balance("3205001") == 12200 and book.balance("2310") == 0


@pytest.mark.parametrize(
    "side,code,party,sign",
    [("sale", "5805005", "2310", 1), ("purchase", "6605005", "4510", -1)],
)
@pytest.mark.parametrize("late", [True, False])
def test_capacity(book, side, code, party, sign, late):
    book.post(doc(side, JAN, code=code, base=10000))
    book.send("pay", invoice="900000", date=JAN, value=6100)
    if late:
        old = book.credit(LEAP, 5000)
        book.send("reverse", target=old, date=APR)
        with pytest.raises(HTTPException, match="storno|residuo"):
            book.credit(FEB, 1)
    day = APR if late else FEB
    with pytest.raises(HTTPException, match="residuo"):
        book.credit(day, 5001)
    book.credit(day, 5000)
    if not late:
        with pytest.raises(HTTPException, match="residuo"):
            book.credit(LEAP, 1)
    book.restore()
    assert book.balance(party, JAN) == sign * 6100
    assert book.balance(party, LEAP) == book.balance(party, APR) == 0
    assert book.balance("5205045" if sign == 1 else "2720005") == -sign * 1100


@pytest.mark.parametrize("manual", [True, False])
def test_identity(tmp_path, seed, manual):
    seed[6]["suppliers"]["3"] = "IT001"
    seed[4]["Fornitore"]["3"] = "Alias"
    book = Book(tmp_path / "id", seed)
    data = doc("purchase", base=11000, code="6605005")
    if manual:
        book.post(data)
    source = local.register_xml(book.root, orbita.ADMIN, original())
    if not manual:
        book.post(purchase(source))
    with pytest.raises(HTTPException):
        book.send("invoice", **dict(purchase(source) if manual else data, party="3"))
    assert book.balance("4510") == -13420
    second = local.register_xml(book.root, orbita.ADMIN, original("002"))
    book.post(dict(purchase(second), party="2"))
    assert book.balance("4510") == -26840
    book.send("invoice", **dict(data, number="B"))
    assert not book.state["rows"][-1][10]
    local.register_xml(book.root, orbita.ADMIN, variant())
    book.send("post", voucher=book.state["rows"][-1][1])
    assert book.balance("4510") == -40260
    dest = tmp_path / "restore"
    local.snapshot(book.root, dest)
    book.root = dest
    assert len(local.xml_cases(dest, orbita.ADMIN)[0]["versions"]) == 2
    with pytest.raises(HTTPException, match="XML"):
        book.send("close", year=2031)


@pytest.mark.parametrize("order", [(3, 3, 5), (5, 3, 3)])
def test_small(book, order):
    data = doc(date=JAN)
    data["items"] = [
        dict(code="5805005", base=v, rate="10" if v == 5 else "22") for v in order
    ]
    book.post(data)
    assert book.balance("2310") == 14
    assert book.balance("5205045") == -3
    rows = book.state["rows"]
    assert (
        reconcile([], rows, book.state["books"], 2032)["vat"]["5205045"]["register"]
        == -3
    )
    assert sorted((r[5], r[4]) for r in rows if r[2] == "5205045") == [
        ("V010", -1),
        ("V022", -1),
        ("V022", -1),
    ]
    with pytest.raises(HTTPException):
        local.register_xml(
            book.root, orbita.ADMIN, original().replace(b"134.20", b"134.21")
        )


def test_locked(book):
    book.post(doc(base=10000))
    book.send("close", year=2031)
    book.send("import", lines=[[JAN, "new year", 12200]], ids=["T"])
    book.send("pay", invoice="900000", date=JAN, value=12200)
    book.send("match", pos=0, ref="900003")
    before = snapshot(book.root)
    with pytest.raises(HTTPException):
        book.send("invoice", **dict(doc(), number="B"))
    assert snapshot(book.root) == before
    assert book.balance("2310", DEC) == 12200
    book.send("unmatch", pos=0)
    book.send("reverse", target="INC900003", date=JAN)
    book.send("reopen", year=2031, reason="missing sale")
    book.post(dict(doc(base=5000), number="B"))
    book.send("close", year=2031)
    book.restore()
    assert book.balance("2310", DEC) == 18300
    assert book.state["books"]["closed"] == [2031]


@pytest.mark.parametrize("first", [1003, 1000])
def test_month_boundary(book, first):
    book.post(doc(date=JAN, rate="10", base=10000))
    a = book.credit("2032-01-31", first)
    b = book.credit("2032-02-01", 1003)
    book.send("reverse", target=b, date=MAR)
    if first == 1003:
        with pytest.raises(HTTPException, match="IVA"):
            book.send("reverse", target=a, date="2032-02-01")
        rows = book.send("reverse", target=a, date=MAR)
        for row in rows:
            if row[11].get("reverses") == a:
                row[0] = "2032-02-01"
        issues = reconcile([], rows, book.state["books"], 2032)["exceptions"]
        assert any(
            e["type"] == "credit_vat_interval"
            and e["blocks"]
            and e["references"] == [b, "900001", "2032-02-01"]
            and e["difference"] == 1
            for e in issues
        )
    else:
        book.send("reverse", target=a, date="2032-02-01")
        book.restore()
        assert book.balance("2310", FEB) == 9897
        assert book.balance("5205045", FEB) == -900
        assert book.balance("2310", MAR) == 11000


def test_tax_tail(book):
    data = doc(date=JAN, base=3)
    data["items"].append(dict(code="5805005", base=5, rate="10"))
    book.post(data)
    book.credit(FEB, 2)
    assert book.balance("2310") == 8
    assert book.balance("5205045") == -2
    book.credit(LEAP, 1)
    book.restore()
    assert book.balance("2310") == 6
    assert book.balance("5205045") == -1
    assert (
        reconcile([], book.state["rows"], book.state["books"], 2032)["vat"]["5205045"][
            "register"
        ]
        == -1
    )


def test_xml_payment_close(book, tmp_path):
    source = local.register_xml(book.root, orbita.ADMIN, original())
    book.post(purchase(source))
    book.send("close", year=2031)
    book.send("import", lines=[[JAN, "supplier", -13420]], ids=["P"])
    book.send("split", **split(0, 13420))
    book.restore()
    assert book.balance("4510", DEC) == -13420
    assert book.balance("4510", JAN) == 0
    assert book.balance("3205001", JAN) == -13420
    local.register_xml(book.root, orbita.ADMIN, variant())
    assert local.xml_cases(book.root, orbita.ADMIN)[0]["selected"] is None
    with pytest.raises(HTTPException, match="XML"):
        book.send("close", year=2032)


def test_retry_reference(tmp_path, seed):
    ref, other = [Book(tmp_path / n, seed) for n in ("ref", "other")]
    ref.post(doc(date=JAN, base=10000))
    ref.send("pay", invoice="900000", date=FEB, value=6100)
    ref.send("pay", invoice="900000", date=LEAP, value=6100)
    other.post(doc(date=JAN, base=10000))
    other.send("pay", invoice="900000", date=FEB, value=6100)
    other.restore()
    other.send("pay", invoice="900000", date=LEAP, value=6100)
    before = snapshot(other.root)
    with pytest.raises(HTTPException) as error:
        other.replay(2, data=dict(other.commands[2]["data"], value=6101))
    assert error.value.status_code == 409
    assert snapshot(other.root) == before
    for n in (2, 1, 3, 0):
        assert other.replay(n) == ref.state
    assert other.balance("2310") == 0


def test_split_replaced(book):
    for i in ("A", "B"):
        book.post(dict(doc(date=JAN, base=5000), number=i))
    book.send("import", lines=[[FEB, "both", 12200]], ids=["S"])
    target = book.send("split", **split(0, 6100, 6100))[-1][1]
    book.send("unmatch", pos=0)
    book.send("reverse", target=target, date=MAR)
    book.send("split", **split(0, 6100, 6100))
    book.restore()
    assert [book.balance("3205001", d) for d in (JAN, FEB, LEAP, MAR)] == [
        0,
        12200,
        12200,
        12200,
    ]
    assert book.balance("2310", MAR) == 0
    assert len(book.state["books"]["bank"]) == 1


def test_reordered_stable_credits(book):
    book.post(doc(date=JAN, base=10000))
    book.credit(MAR, 1002)
    book.credit(FEB, 1000)
    book.restore()
    assert book.balance("2310", FEB) == 10980
    assert book.balance("2310", MAR) == 9758
    assert book.balance("5205045", MAR) == -1760
    book.send("close", year=2031)
    book.send("close", year=2032)


@pytest.mark.parametrize("backdated", [False, True])
def test_legacy_credit_before_first_cancellation(book, seed, backdated):
    """Older books assigned rounding cents by entry order even for late documents."""
    from modules.hosted_services.orbita_books import operate

    book.post(doc(date=JAN, base=10000))
    first = book.credit(FEB, 1002)
    second = book.credit(LEAP, 1002)
    book.send("reverse", target=second, date=APR)
    rows = book.send("reverse", target=first, date=APR)
    meta = book.state["books"]
    if backdated:
        # Recreate the pre-1287 entry order. Both April reversals net to zero.
        for row in rows:
            if row[1] == second:
                row[0] = "2032-02-27"
    operate(seed, rows, meta, "close", {"year": 2031})
    if not backdated:
        operate(seed, rows, meta, "close", {"year": 2032})
        assert meta["closed"] == [2031, 2032]
        return
    assert book.balance("2310", "2032-02-27") == 10977
    assert book.balance("2310", APR) == 12200
    report = reconcile([], rows, meta, 2032)
    assert any(
        issue["type"] == "credit_vat_interval"
        and issue["references"] == [second, "900001", "2032-02-27"]
        and issue["difference"] == 1
        and issue["blocks"]
        for issue in report["exceptions"]
    )
    with pytest.raises(HTTPException, match="incongruenze"):
        operate(
            seed,
            rows,
            meta,
            "close",
            {"year": 2032, "exercise": True, "reason": "review"},
        )
    assert meta["closed"] == [2031]
