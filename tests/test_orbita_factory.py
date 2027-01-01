"""Release invariants. Each fault has a named regression test."""

from collections import Counter
from fastapi import HTTPException
import pytest
from modules.hosted_services import orbita, orbita_books, orbita_balances as balances


def test_journal_conserves_cents():
    rows = []
    with pytest.raises(HTTPException):
        orbita.append_draft(
            rows,
            ["2032-01-01", [["CA", "one", 300], ["MA", "two", -299]]],
            {"CA": "cash", "MA": "cost"},
        )
    assert rows == []


def test_closed_period_is_immutable():
    with pytest.raises(HTTPException):
        orbita_books.writable({"closed": [2031]}, "2031-12-31")


def test_identical_receipts_are_distinct():
    rows = [
        [d, n, k, "settlement", a]
        for n, d in [("A", "2031-12-22"), ("B", "2031-12-22"), ("C", "2031-12-23")]
        for k, a in [("B2", -7320000), ("DF", 7320000)]
    ]
    p = balances.project(
        dict(company="napoli", income=set(), rows=rows), "2031-12", "2031-12-22"
    )
    assert p.movements["B2"] == [0, 14640000]
    assert Counter(r[1] for r in p.lines) == {"A": 2, "B": 2}
    assert sum(p.balances.values()) == 0


def test_opening_across_years():
    rows = [
        ["2031-12-31", "A", k, "NAV | SP | Chiusura", v]
        for k, v in [("MG", -5100000), ("UT", 5100000)]
    ]
    p = balances.project(dict(company="napoli", income=set(), rows=rows), "2032")
    assert p.balances == {"MG": 5100000, "UT": -5100000}


def test_rent_acceptance_adapter(tmp_path, monkeypatch):
    from engineering.orbita.rent import exercise

    monkeypatch.setattr(orbita, "ROOT", tmp_path)
    exercise(
        lambda prompt, schema: dict(
            actions=["obligation", "payment"],
            number="TRN-501",
            evidence="Contratto e bonifico",
        )
    )


def test_coverage_requires_reconciliation(tmp_path):
    from modules.hosted_services import orbita_local

    actor = "factory@example.org"
    orbita_local.initialize(tmp_path, actor)

    def call(name, /, **args):
        return orbita_local.call(tmp_path, actor, name, dict(company="factory", **args))

    call("create_company", name="Test", first_year=2040)
    call("define_evidence", effective="2040-02-01", streams={"cash": "payment"})
    call(
        "add_document",
        document_id="stmt",
        date="2040-02-29",
        title="Cash",
        content="No receipts",
    )
    call(
        "cover_document",
        document_id="stmt",
        stream="cash",
        start="2040-02-01",
        end="2040-02-29",
    )
    review = call("check_evidence", period="2040-02")["payment"]
    assert review["complete"] and not review["ready"]


def test_unknown_iban_blocks_review(tmp_path):
    from modules.hosted_services import orbita_local

    actor = "factory@example.org"
    orbita_local.initialize(tmp_path, actor)

    def call(tool, **args):
        return orbita_local.call(tmp_path, actor, tool, dict(company="factory", **args))

    call("create_company", name="Factory", first_year=2044)
    call("define_evidence", effective="2044-02-01", streams={"BANK": "payment"})
    call(
        "add_document",
        document_id="stmt",
        date="2044-02-29",
        title="Statement",
        content="Transfer to IT60 X054 2811 1010 0000 0123 456",
    )
    call(
        "cover_document",
        document_id="stmt",
        stream="BANK",
        start="2044-02-01",
        end="2044-02-29",
    )
    check = call("check_evidence", period="2044-02")["payment"]
    assert not check["gaps"] and check["pending_ibans"]
    with pytest.raises(HTTPException, match="Missing evidence"):
        call(
            "review_evidence",
            period="2044-02",
            scope="payment",
            fingerprint=check["fingerprint"],
            conclusion="verified",
            reason="Checked only the configured bank",
        )


def test_reply_resumes_only_unblocked_work(tmp_path, monkeypatch):
    from modules.hosted_services import orbita_grants, orbita_work as work

    inbox = {"question": "ask"}
    monkeypatch.setattr(work, "tickets", lambda db, who: inbox)
    who = (1, "atlas")
    with orbita_grants.session(True, root=tmp_path) as db:
        for key, deps in [("check", []), ("finish", ["check"])]:
            item = work.Item(
                company="atlas",
                key=key,
                version=0,
                kind="task",
                title=key,
                note="Review evidence",
                status="waiting",
                ticket="question",
                depends_on=deps,
            )
            work.save(db, who, "test@example.org", item)

        def states():
            return {
                x["key"]: x["state"]
                for x in work.overview(db, who, "2045-01-01")["work"]
            }

        assert states() == {"finish": "blocked", "check": "waiting"}
        inbox["question"] = "reply"
        assert states() == {"finish": "blocked", "check": "resume"}


def test_reply_wakes_attention(tmp_path, monkeypatch):
    from modules.hosted_services import orbita_grants, orbita_work as work

    inbox = {"query": "ask"}
    monkeypatch.setattr(work, "tickets", lambda db, who: inbox)
    with orbita_grants.session(True, root=tmp_path) as db:
        assert not work.triage(db, 1, ["atlas"], "2045-01-01")["needs_ai"]
        inbox["query"] = "reply"
        assert work.triage(db, 1, ["atlas"], "2045-01-01")["needs_ai"]


def test_mathematical_agreement_cannot_replace_legal_review():
    from modules.hosted_services import orbita_calculations as register

    events = [
        dict(
            kind="record",
            data=dict(
                run_id="example",
                method="units",
                version="v1",
                origin="reported",
                effective="2032-01-31",
                jurisdiction="TEST",
                framework="Fixture",
                source_hash="example",
                digest="case",
            ),
        ),
        dict(
            kind="verify",
            data=dict(matches=True, suitability="appropriate", legal="uncertain"),
        ),
    ]
    assert not register.status(events)["eligible_for_this_case"]
    events[1]["data"]["legal"] = "supported"
    assert register.status(events)["eligible_for_this_case"]
