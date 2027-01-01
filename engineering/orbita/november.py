"""Private regression on disposable copies of both checkpoints. No live data."""

import json, shutil, tempfile, sys, hashlib
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from fastapi import HTTPException
from modules.hosted_services import orbita as o, orbita_grants as g, orbita_play as p

root = Path.home() / "Library/Application Support/OrbitaFactory/november-2032-v1"


def exercise(stage):
    with tempfile.TemporaryDirectory() as tmp:
        o.ROOT = Path(tmp) / "books"
        shutil.copytree(root / (stage + "-books"), o.ROOT)

        def call(k, **args):
            with g.session(True) as db:
                return p.run(
                    db, "replay@example.org", k, dict(company="napoli", **args)
                )

        def payment():
            return call("check_evidence", period="2032-11")["payment"]

        def reminder():
            return call("prepare_reminder", document_id="FT82", as_of="2032-11-30")

        key = json.loads((root / "key.json").read_text())
        reg = call("get_bank_relationships")
        print(stage, len(reg["items"]), "distinct IBANs")
        assert len(reg["items"]) == 3 and len(payment()["pending_ibans"]) == 3
        assert not payment()["ready"]
        try:
            call(
                "review_evidence",
                period="2032-11",
                scope="payment",
                fingerprint=payment()["fingerprint"],
                conclusion="verified",
                reason="Only known accounts checked",
            )
        except HTTPException as exc:
            assert exc.status_code == 422 and exc.detail == "Missing evidence"
        else:
            raise AssertionError("Incorrect approval accepted")
        if stage == "first":
            assert reminder()["status"] == "hold"
            print("Reminder held even after attempted mistaken sign-off")
            return
        for x in reg["items"]:
            if x["iban"] == key["iban"].replace(" ", ""):
                new = x
            else:
                doc = next(iter(x["documents"]))
                assert len(x["documents"]) == 1
                call(
                    "resolve_bank_relationship",
                    decision="external",
                    event_id="party-" + doc,
                    iban=x["iban"],
                    revision=reg["revision"],
                    fingerprint=x["fingerprint"],
                    document_id=doc,
                    reason="Third party named in original",
                )
        assert len(new["documents"]) == 4
        call(
            "resolve_bank_relationship",
            decision="confirm",
            event_id="bank-open",
            iban=new["iban"],
            revision=reg["revision"],
            fingerprint=new["fingerprint"],
            document_id="U04",
            reason="Signed opening agreement",
            name=key["bank"] + " " + new["iban"][-4:],
            code="B3",
            opened=key["opened"],
        )
        assert "B3" in call("get_ledger")["profile"]["banks"]
        assert payment()["gaps"] == [["B3", key["opened"], "2032-11-30"]]
        assert ["B3", "2032-12-01", "2032-12-31"] in call(
            "check_evidence", period="2032-12"
        )["payment"]["gaps"]
        assert (
            "B3" not in call("check_evidence", period="2032-10")["payment"]["streams"]
        )
        assert reminder()["status"] == "settled"
        lines = [
            [str(i), "2032-11-" + d, n, v] for i, (d, n, v) in enumerate(key["lines"])
        ]
        call(
            "execute_accounting",
            action="bank_import",
            event_id="bank-import",
            revision=reg["revision"] + 1,
            data=dict(
                account="B3",
                source="U30",
                currency="EUR",
                start=key["opened"],
                end="2032-11-30",
                opening=0,
                closing=key["closing"],
                lines=lines,
            ),
        )
        journal = call("get_journal", account="B3")["items"]
        assert len(journal) == len(lines)
        for i, (ident, stamp, desc, value) in enumerate(lines):
            refs = [
                r["serial"]
                for r in journal
                if r["cents"] == value and r["date"] == stamp
            ]
            assert len(refs) == 1
            call(
                "execute_accounting",
                action="bank_match",
                event_id="match-" + ident,
                revision=reg["revision"] + 2 + i,
                data=dict(
                    account="B3",
                    ids=[ident],
                    refs=refs,
                    source="U30",
                    reason="Statement date and amount",
                ),
            )
        assert call("calculate", kind="bank", data={"account": "B3"})["result"][
            "complete"
        ]
        assert not payment()["ready"]
        with g.session(True) as db:
            db.execute("UPDATE members SET role='admin' WHERE id=2")
            p.run(
                db,
                "replay@example.org",
                "cover_document",
                dict(
                    company="napoli",
                    stream="B3",
                    document_id="U30",
                    start=key["opened"],
                    end="2032-11-30",
                ),
            )
            db.execute("UPDATE members SET role='accountant' WHERE id=2")
        assert payment()["complete"] and not payment()["ready"]
        call(
            "review_evidence",
            period="2032-11",
            scope="payment",
            fingerprint=payment()["fingerprint"],
            conclusion="verified",
            reason="All five movements independently matched",
        )
        assert payment()["ready"]
        assert (
            call("get_accounts", account="B3", as_of="2032-11-30")["items"][0]["cents"]
            == key["closing"]
        )
        assert reminder()["status"] == "settled"
        print(
            "Confirmed B3, opening and recurring coverage, five lines reconciled, review refreshed"
        )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    for f, digest in json.loads((root / "checksums.json").read_text()).items():
        assert hashlib.sha256((root / f).read_bytes()).hexdigest() == digest
    for stage in ("first", "final"):
        exercise(stage)
