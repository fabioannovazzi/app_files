"""Check a booked VAT purchase against a private fixture on a disposable copy."""

import shutil
import sys
import tempfile
from pathlib import Path

from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from modules.hosted_services import orbita, orbita_grants as auth, orbita_play as play


def run():
    archive = (
        Path.home() / "Library/Application Support/OrbitaFactory/napoli-grant-d1d16f3"
    )
    with tempfile.TemporaryDirectory() as tmp:
        orbita.ROOT = Path(tmp) / "books"
        shutil.copytree(archive / "x2/books", orbita.ROOT)

        def call(tool, **args):
            with auth.session(True) as db:
                return play.run(
                    db, "replay@example.org", tool, dict(company="napoli", **args)
                )

        def journal():
            with auth.session() as db:
                return play.snapshot(db, 2, "napoli")["full_rows"]

        before = journal()
        rev = call("get_ledger")["revision"]
        card = dict(
            id="P84",
            name="Linea P84",
            site="NAV",
            service="2032-12-01",
            cost=6000000,
            residual=0,
            life=60,
            account="IM",
            fund="FA",
            expense="AM",
        )
        base = dict(
            asset=card, source="N701 N702", reason="Reconcile original purchase"
        )
        try:
            call(
                "execute_accounting",
                action="fa_buy",
                revision=rev,
                event_id="duplicate",
                data=dict(base, date=card["service"], counter="DF", line="1000170"),
            )
        except HTTPException as exc:
            assert "fa_attach" in exc.detail
        else:
            raise AssertionError("A booked acquisition was posted twice")
        data = dict(
            base,
            date="2032-12-31",
            purchases=[dict(line="1000170", amount=card["cost"])],
            charges=[dict(expense_line="1000177", fund_line="1000178", amount=100000)],
            financing=[dict(kind="grant", voucher="LAB1000179")],
        )
        request = dict(action="fa_attach", revision=rev, event_id="attach", data=data)
        assert call("execute_accounting", **request)["entries"] == []
        assert call("execute_accounting", **request)["replayed"]
        assert journal() == before
        with auth.session() as db:
            a = play.snapshot(db, 2, "napoli")["meta"]["fixed"]["items"]["P84"]
            assert a["accumulated"] == 100000
            assert a["financing"] == data["financing"]
        print("Asset register reconciled without a journal change")


if __name__ == "__main__":
    run()
