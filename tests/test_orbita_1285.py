"""Synthetic post-1285 regression cases."""

import json
from contextlib import closing
from copy import deepcopy

import pytest
from fastapi import HTTPException
from test_orbita_followup import DEC, JAN, doc, ledger, original, seed

from modules.hosted_services import orbita
from modules.hosted_services import orbita_books as books
from modules.hosted_services import orbita_local as local
from modules.hosted_services import orbita_xml


@pytest.mark.parametrize("first", [True, False])
def test_normalized_bank(ledger, first):
    run, rows, meta = ledger
    a = [JAN, "Single receipt", 12200]
    b = [JAN, "SINGLE  receipt", 12200]
    tagged = dict(ids=["A"])
    run("import", lines=[a], **(tagged if first else {}))
    other = {} if first else tagged
    before = deepcopy(meta)
    with pytest.raises(HTTPException, match="verificare"):
        run("import", lines=[b], **other)
    assert meta == before
    run(
        "import",
        lines=[b],
        resolutions={"0": dict(pos=0, choice="same", reference="statement")},
        **other,
    )
    run("import", lines=[a if first else b], **tagged)
    assert meta["bank"] == [a] and meta["bank_reviews"][0]["line"] == b
    assert meta["bank_ids"] == {"A": 0}


def test_multiple_candidates(ledger):
    run, rows, meta = ledger
    a = [JAN, "Single receipt", 12200]
    b = [JAN, "Single   RECEIPT", 12200]
    run("import", lines=[a, a], ids=["A", "B"])
    before = deepcopy(meta)
    with pytest.raises(HTTPException, match="verificare"):
        run("import", lines=[[JAN, "new", 100], b])
    assert meta == before
    run(
        "import",
        lines=[b],
        resolutions={"0": dict(pos=1, choice="same", reference="B")},
    )
    assert meta["bank_reviews"][0]["target"] == 1


@pytest.fixture
def send(seed, tmp_path):
    (tmp_path / "galactic.json").write_text(json.dumps(seed))
    orbita.connect(tmp_path).close()

    def command(rev, action, data):
        return local.execute(
            tmp_path,
            orbita.ADMIN,
            dict(
                revision=rev, workspace=1, event_id=str(rev), action=action, data=data
            ),
        )

    return command


def snapshot(root):
    with closing(orbita.connect(root)) as db:
        return [
            db.execute("SELECT * FROM " + table).fetchall()
            for table in ("state", "books", "workspace_events")
        ]


@pytest.mark.parametrize("kind", books.ACCRUALS)
def test_cancel_interval(send, tmp_path, kind):
    send(
        0,
        "adjust",
        dict(
            kind=kind,
            start="2031-12-01",
            end="2032-01-31",
            total=20000,
            code="6605005",
            note="test",
        ),
    )
    send(1, "release", dict(target="AS900000"))
    send(2, "reverse", dict(target="GI900002", date="2032-04-15"))
    before = snapshot(tmp_path)
    with pytest.raises(HTTPException, match="collegat"):
        send(3, "reverse", dict(target="AS900000", date=DEC))
    assert snapshot(tmp_path) == before
    assert send(3, "release", dict(target="AS900000"))["rows"][-1][0] == "2032-04-15"


def test_same_day(ledger):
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
    run("reverse", target="GI900002", date="2032-01-01")
    run("reverse", target="AS900000", date=DEC)
    run("close", year=2031)
    run("close", year=2032)


def variant():
    return (
        original()
        .replace(b">22</", b">10</")
        .replace(b">10</Prezzo", b">22</Prezzo")
        .replace(b">110</", b">122</")
        .replace(b">24.20</", b">12.20</")
    )


def purchase(src):
    return dict(
        doc(
            "purchase",
            base=src["items"][0]["base"],
            rate=src["items"][0]["rate"],
            code="6605005",
        ),
        xml=src,
    )


@pytest.mark.parametrize("late", [True, False])
def test_conflict(send, tmp_path, late):
    first = local.register_xml(tmp_path, orbita.ADMIN, original())
    if late:
        send(0, "invoice", purchase(first))
        send(1, "post", "FA900000")
    other = local.register_xml(tmp_path, orbita.ADMIN, variant())
    before = snapshot(tmp_path)
    with pytest.raises(HTTPException, match="XML"):
        if late:
            send(2, "close", dict(year=2031))
        else:
            send(0, "invoice", purchase(other))
    assert snapshot(tmp_path) == before


def read_meta(root):
    with closing(orbita.connect(root)) as db:
        return orbita.read_books(db, 1)


def decision(root, raw):
    (case,) = read_meta(root)["xml_cases"]
    return dict(
        versions=case["versions"],
        selected=orbita_xml.digest(raw),
        reason="supplier confirmation 22",
    )


@pytest.mark.parametrize("choose_other", [True, False])
def test_resolve_and_recheck(send, tmp_path, choose_other):
    first = local.register_xml(tmp_path, orbita.ADMIN, original())
    alternate = local.register_xml(tmp_path, orbita.ADMIN, variant())
    selected = alternate if choose_other else first
    rejected = first if choose_other else alternate
    pick = decision(tmp_path, variant() if choose_other else original())
    for bad in (
        dict(pick, reason=" "),
        dict(pick, versions=[]),
        dict(pick, selected="unknown"),
    ):
        with pytest.raises(HTTPException, match="XML"):
            send(0, "resolve_xml", bad)
    result = send(0, "resolve_xml", pick)
    assert send(0, "resolve_xml", pick) == result
    with pytest.raises(HTTPException, match="conflitto"):
        send(1, "invoice", purchase(rejected))
    send(1, "invoice", purchase(selected))
    state = send(2, "post", "FA900000")
    assert state["rows"][2][4] == (1220 if choose_other else 2420)
    assert send(3, "close", dict(year=2031))["books"]["closed"] == [2031]
    local.register_xml(
        tmp_path, orbita.ADMIN, original().replace(b">asset<", b">revised<")
    )
    assert read_meta(tmp_path)["xml_cases"][0]["selected"] is None
    with pytest.raises(HTTPException, match="XML"):
        send(4, "close", dict(year=2032))


def test_conflict_between_review_and_post(send, tmp_path):
    src = local.register_xml(tmp_path, orbita.ADMIN, original())
    send(0, "invoice", purchase(src))
    local.register_xml(tmp_path, orbita.ADMIN, variant())
    with pytest.raises(HTTPException, match="conflitto"):
        send(1, "post", "FA900000")
    send(1, "resolve_xml", decision(tmp_path, original()))
    assert send(2, "post", "FA900000")["rows"][2][4] == 2420


def test_correct_posted_version(send, tmp_path):
    old = local.register_xml(tmp_path, orbita.ADMIN, variant())
    send(0, "invoice", purchase(old))
    posted = send(1, "post", "FA900000")
    new = local.register_xml(tmp_path, orbita.ADMIN, original())
    pick = decision(tmp_path, original())
    with pytest.raises(HTTPException, match="storna"):
        send(2, "resolve_xml", pick)
    send(2, "reverse", dict(target="FA900000", date=DEC))
    send(3, "resolve_xml", pick)
    draft = send(4, "invoice", purchase(new))
    send(5, "post", draft["rows"][-1][1])
    result = send(6, "close", dict(year=2031))
    assert result["rows"][:3] == posted["rows"]
    assert result["books"]["xml_decisions"][0]["reason"] == pick["reason"]
    assert sum(row[4] for row in result["rows"] if row[2] == "2720005") == 2420


def test_csv_projection():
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
const a=['2032-01-02','Bonifico A',12200], b=[a[0],' BONIFICO  a ',12200]
for(const same of [true,false]){
 const found=[]
 statementReviews({},[a,b,a],(i,n,v,choices)=>{
  found.push([i,choices.map(x=>x[0])])
  if(same)return 0
 })
 assert.deepEqual(found,[[1,[0]],[2,same?[0]:[0,1]]])
}
statementReviews({},[[...a,'A'],[...b,'B']],()=>assert.fail('distinct IDs'))
""",
        ],
        check=True,
    )
