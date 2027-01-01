"""A ledger residual alone never authorises a reminder."""

import pytest
from fastapi import HTTPException
from modules.hosted_services import orbita_local as local


@pytest.fixture
def call(tmp_path):
    actor = "owner@example.org"
    local.initialize(tmp_path, actor)

    def invoke(tool, **kwargs):
        return local.call(tmp_path, actor, tool, dict(company="atlas", **kwargs))

    invoke(
        "create_company",
        name="Atlas",
        first_year=2044,
        accounts={"AR": "Due", "S": "Sales"},
        income=["S"],
    )
    invoke(
        "define_evidence",
        effective="2044-12-01",
        streams={"bank": "payment", "stock": "operations"},
    )
    invoke(
        "add_document",
        document_id="sale",
        title="Sale",
        date="2044-12-01",
        content="Invoice EUR 10",
    )
    invoke(
        "record_document",
        document_id="sale",
        revision=0,
        action="post",
        reason="Confirmed sale",
        lines=[dict(account="AR", cents=1000), dict(account="S", cents=-1000)],
    )
    invoke(
        "register_receivable",
        document_id="sale",
        due="2044-12-10",
        account="AR",
        cents=1000,
    )
    return invoke


def cover(call, key, start, end, stream="bank"):
    call("add_document", document_id=key, title="Report", date=end, content=key)
    call("cover_document", document_id=key, start=start, end=end, stream=stream)


def verify(call, scope="payment", conclusion="verified"):
    check = call("check_evidence", period="2044-12")[scope]
    call(
        "review_evidence",
        period="2044-12",
        scope=scope,
        conclusion=conclusion,
        reason="Checked original statements",
        fingerprint=check["fingerprint"],
    )


def test_gap_and_receipts(call):
    def reminder():
        return call("prepare_reminder", document_id="sale", as_of="2044-12-31")

    cover(call, "first", "2044-12-01", "2044-12-11")
    cover(call, "last", "2044-12-13", "2044-12-31")
    assert call("check_evidence", period="2044-12")["payment"]["gaps"] == [
        ["bank", "2044-12-12", "2044-12-12"]
    ]
    assert reminder()["status"] == "hold"
    with pytest.raises(HTTPException):
        verify(call)
    cover(call, "middle", "2044-12-12", "2044-12-12")
    assert reminder()["status"] == "hold"
    verify(call)
    assert reminder()["status"] == "draft"
    assert (
        call("prepare_reminder", document_id="sale", as_of="2044-12-10")["status"]
        == "not_due"
    )
    for revision, amount in [(1, 200), (2, 800)]:
        call(
            "post_journal_entry",
            revision=revision,
            event_id="payment-" + str(revision),
            date="2044-12-22",
            description="Payment",
            lines=[
                dict(account="BANK", cents=amount),
                dict(account="AR", cents=-amount),
            ],
        )
        if revision == 1:
            assert reminder()["status"] == "hold"
            verify(call)
            assert reminder()["ledger_cents"] == 800
    assert reminder()["status"] == "settled"
    assert "draft" not in reminder()


def test_annual_guard(call):
    def close():
        call(
            "execute_accounting",
            revision=1,
            event_id="finish",
            action="close",
            data={"year": 2044},
        )

    cover(call, "statement", "2044-12-01", "2044-12-31")
    verify(call)
    with pytest.raises(HTTPException, match="Evidence"):
        close()
    with pytest.raises(HTTPException):
        verify(call, "all")
    cover(call, "inventory", "2044-12-01", "2044-12-31", "stock")
    with pytest.raises(HTTPException):
        verify(call, "all")
    verify(call)
    verify(call, "all")
    verify(call, "payment", "unresolved")
    with pytest.raises(HTTPException, match="Evidence"):
        close()
    verify(call)
    verify(call, "all")
    close()


def test_provenance(call):
    with pytest.raises(HTTPException):
        call(
            "cover_document",
            document_id="absent",
            start="2044-12-01",
            end="2044-12-31",
            stream="bank",
        )
    with pytest.raises(HTTPException):
        call("define_evidence", effective="2044-12-01", streams={"bank": "payment"})
    with pytest.raises(HTTPException):
        call(
            "register_receivable",
            document_id="sale",
            account="AR",
            cents=1000,
            due="2044-12-09",
        )


def test_withdrawn(call):
    cover(call, "stmt", "2044-12-01", "2044-12-31")
    verify(call)
    call("withdraw_coverage", document_id="stmt", reason="Wrong account")
    assert not call("check_evidence", period="2044-12")["payment"]["ready"]
    assert call("get_evidence_history")["items"][-1]["action"] == "withdraw_coverage"


def test_shared_account(tmp_path):
    actor = "owner@example.org"
    local.initialize(tmp_path, actor)

    def run(tool, **kw):
        return local.call(tmp_path, actor, tool, dict(company="textile", **kw))

    run(
        "create_company",
        name="Textile",
        first_year=2044,
        accounts={"AR": "Customers", "S": "Sales"},
        income=["S"],
    )
    run("define_evidence", effective="2044-12-01", streams={"bank": "payment"})
    for i in [0, 1]:
        doc = "bill" + str(i)
        run("add_document", document_id=doc, title=doc, date="2044-12-01", content=doc)
        run(
            "execute_accounting",
            action="journal",
            document_id=doc,
            revision=i,
            event_id="post-bill" + str(i),
            data={
                "entries": [
                    dict(
                        date="2044-12-01",
                        lines=[["AR", doc, 1000], ["S", doc, -1000]],
                        open=[[doc, "AR", 1000, "2044-12-02"]],
                        source=doc,
                    )
                ]
            },
        )
        run(
            "register_receivable",
            document_id=doc,
            due="2044-12-02",
            account="AR",
            item_id=doc,
            cents=1000,
        )
    run(
        "execute_accounting",
        action="journal",
        revision=2,
        event_id="allocate-bill",
        data={
            "entries": [
                dict(
                    date="2044-12-10",
                    lines=[["BANK", "paid", 400], ["AR", "paid", -400]],
                    parts=[["bill0", 400]],
                    source="transfer",
                )
            ]
        },
    )
    cover(run, "statement", "2044-12-01", "2044-12-31")
    verify(run)
    for doc, cents in [("bill0", 600), ("bill1", 1000)]:
        assert (
            run("prepare_reminder", document_id=doc, as_of="2044-12-31")["ledger_cents"]
            == cents
        )


IBAN = "IT60X0542811101000000123456"


def detect(call, doc="credit", stamp="2044-12-14", text=None):
    return call(
        "add_document",
        document_id=doc,
        date=stamp,
        title="Advice",
        content=text or "Transfer to " + IBAN,
    )


def resolution(call):
    register = call("get_bank_relationships")
    item = register["items"][0]
    return dict(
        iban=item["iban"],
        revision=register["revision"],
        fingerprint=item["fingerprint"],
        document_id=next(iter(item["documents"])),
        reason="Confirmed from original",
        event_id="confirmed-1",
        decision="confirm",
        code="B2",
        name="Branch",
        opened="2044-12-12",
    )


def test_previous_decision_reconsidered(call):
    cover(call, "stmt", "2044-12-01", "2044-12-31")
    cover(call, "inventory", "2044-12-01", "2044-12-31", "stock")
    verify(call)
    verify(call, "all")

    def attempt():
        return call("prepare_reminder", document_id="sale", as_of="2044-12-31")

    assert attempt()["status"] == "draft"
    assert detect(call)["ibans"] == [IBAN]
    assert detect(call)["replayed"]
    current = call("get_bank_relationships")
    assert current["items"][0]["status"] == "pending"
    assert {x["kind"] for x in current["reconsider"]} == {"review", "reminder"}
    assert attempt()["status"] == "hold"
    with pytest.raises(HTTPException, match="Missing evidence"):
        verify(call)
    with pytest.raises(HTTPException, match="Evidence"):
        call(
            "execute_accounting",
            revision=1,
            event_id="close-2044",
            action="close",
            data={"year": 2044},
        )
    args = resolution(call)
    detect(call, "opening", text="<IBAN>it60 x054 2811 1010 0000 0123 456</IBAN>")
    with pytest.raises(HTTPException, match="Refresh"):
        call("resolve_bank_relationship", **args)
    args = resolution(call)
    assert len(call("get_bank_relationships")["items"]) == 1
    assert call("resolve_bank_relationship", **args)["revision"] == 2
    assert call("resolve_bank_relationship", **args)["replayed"]
    assert call("get_ledger")["profile"]["banks"] == ["BANK", "B2"]
    assert call("check_evidence", period="2044-12")["payment"]["gaps"] == [
        ["B2", "2044-12-12", "2044-12-31"]
    ]
    assert "B2" not in call("check_evidence", period="2044-11")["all"]["streams"]
    assert ["B2", "2045-01-01", "2045-01-31"] in call(
        "check_evidence", period="2045-01"
    )["all"]["gaps"]
    with pytest.raises(HTTPException):
        call(
            "manage_account",
            code="B2",
            name="Branch",
            category="SP",
            active=False,
            reason="Delete",
            revision=2,
            event_id="disable-bank",
        )
    with pytest.raises(HTTPException):
        call(
            "cover_document",
            document_id="sale",
            stream="B2",
            start="2044-12-12",
            end="2044-12-31",
        )
    detect(call, "second", "2044-12-31")
    call(
        "cover_document",
        document_id="second",
        stream="B2",
        start="2044-12-12",
        end="2044-12-31",
    )
    assert attempt()["status"] == "hold"
    verify(call)
    assert attempt()["status"] == "draft"


def test_external_and_new_clue(call):
    detect(call)
    args = resolution(call)
    for field in ("name", "opened", "code"):
        del args[field]
    args.update(decision="external", reason="Named supplier billing account")
    call("resolve_bank_relationship", **args)
    assert not call("check_evidence", period="2044-12")["payment"]["pending_ibans"]
    detect(call, "later", "2045-01-05")
    assert call("check_evidence", period="2045-01")["payment"]["pending_ibans"] == [
        IBAN
    ]
    assert call("get_ledger")["profile"]["banks"] == ["BANK"]


def test_late_discovery_closed_books(call):
    cover(call, "stmt", "2044-12-01", "2044-12-31")
    cover(call, "stock", "2044-12-01", "2044-12-31", "stock")
    verify(call)
    verify(call, "all")
    call(
        "execute_accounting",
        revision=1,
        event_id="close-2044",
        action="close",
        data={"year": 2044},
    )
    detect(call, stamp="2045-01-03")
    assert call("check_evidence", period="2044-12")["all"]["ready"]
    call("resolve_bank_relationship", **resolution(call))
    assert not call("check_evidence", period="2044-12")["all"]["ready"]
    assert all(x["closed"] for x in call("get_bank_relationships")["reconsider"])
    assert call("get_ledger")["open_year"] == 2045


def test_candidates():
    from modules.hosted_services.orbita_relationships import extract

    assert extract("TR508 beneficiario Napoli 1926 IBAN finale 7431") == []
    assert set(extract(IBAN + " / GB82 WEST 1234 5698 7654 32 / " + IBAN.lower())) == {
        IBAN,
        "GB82WEST12345698765432",
    }


def test_factoring_challenges_collection_without_assuming_assignment(call):
    cover(call, "full", "2044-12-01", "2044-12-31")
    verify(call)

    def reminder():
        return call("prepare_reminder", document_id="sale", as_of="2044-12-31")

    def review(version, decision, reason, source=None):
        return call(
            "review_collection_scope",
            document_id="sale",
            version=version,
            decision=decision,
            reason=reason,
            source=source,
        )

    assert reminder()["status"] == "draft"
    call(
        "add_document",
        document_id="factor",
        title="Letter",
        date="2045-01-03",
        content="A factor may collect December invoices. List still pending.",
    )
    assert call("check_evidence", period="2044-12")["payment"]["ready"]
    review(0, "challenge", "Is this receivable assigned?", "factor")
    held = reminder()
    assert (
        held["status"] == "hold"
        and held["ledger_cents"] == 1000
        and "draft" not in held
    )
    assert call("get_evidence_history")["reconsider"][0]["collection_scope_changed"]
    end = call("get_agenda")["companies"][0]["through"]
    call("acknowledge_events", through=end)
    assert call("get_attention")["portfolio"][0]["collection_holds"] == ["sale"]
    for v, source in [(0, "factor"), (1, None), (1, "missing"), (1, "sale")]:
        with pytest.raises(HTTPException):
            review(v, "release", "Review outstanding", source)
    assert reminder()["status"] == "hold"
    call(
        "add_document",
        document_id="schedule",
        title="Final schedule",
        date="2045-01-05",
        content="December sale excluded from assignment. Seller retains collection.",
    )
    review(1, "release", "The schedule expressly excludes the invoice", "schedule")
    assert call("get_evidence_history")["reconsider"][0]["status"] == "withdrawn"
    assert call("get_agenda")["companies"][0]["collection_holds"] == []
    assert reminder()["status"] == "draft"
    assert call("get_evidence_history")["reconsider"] == []
