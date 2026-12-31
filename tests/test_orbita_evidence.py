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
