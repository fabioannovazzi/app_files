import pytest
from fastapi import HTTPException
from test_orbita_1285 import snapshot
from test_orbita_1289 import book
from test_orbita_followup import JAN, doc, seed

from modules.hosted_services.orbita_books import reconcile


@pytest.mark.parametrize("late", [False, True])
def test_first_rollover(book, late):
    book.post(doc(base=10000))
    book.send("close", year=2031)
    book.send("pay", invoice="900000", date=JAN, value=12200)
    if late:
        book.send("reverse", target="INC900003", date="2032-12-31")
    before = snapshot(book.root)
    with pytest.raises(HTTPException):
        book.send("reopen", year=2031, reason="review")
    assert snapshot(book.root) == before


@pytest.mark.parametrize("early", [False, True])
def test_distant_match(book, early):
    book.post(doc(base=10000))
    book.send("close", year=2031)
    pay, bank = sorted([JAN, "2032-12-31"], reverse=not early)
    book.send("pay", invoice="900000", date=pay, value=12200)
    book.send("import", lines=[[bank, "transfer", 12200]], ids=["A"])
    before = snapshot(book.root)
    with pytest.raises(HTTPException):
        book.send("match", pos=0, ref="900003")
    assert snapshot(book.root) == before
    book.send("match", pos=0, ref="900003", reason="Verified transfer A")
    book.restore()
    meta = book.state["books"]
    rows = book.state["rows"]
    assert meta["match_reasons"]["0"] == "Verified transfer A"
    assert not reconcile([], rows, meta, 2032)["blocked"]
    legacy = dict(meta, match_reasons={})
    assert reconcile([], rows, legacy, 2032)["blocked"]
    book.send("unmatch", pos=0)
    assert not book.state["books"]["match_reasons"]
