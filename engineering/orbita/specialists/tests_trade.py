"""Exercise original XML, open items and bank settlement on one disposable ledger."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi import HTTPException
from init import init, studio
from modules.trade.invoice_checks import read_invoice


class TestTrade(TestCase):
    def test_payment(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "libri"
            init(root)

            def send(action, **data):
                rev = studio.stato()["revision"]
                return studio.esegui(rev, f"{action}-{rev}", action, data)

            for code, kind in [("DF", "SP"), ("IA", "SP"), ("MA", "CE")]:
                send(
                    "account",
                    code=code,
                    name=code,
                    reason="trade test",
                    **{"class": kind},
                )
            raw = Path("sample.xml").read_bytes()
            buyer = read_invoice(raw)["buyer"]
            doc = studio.orbita_local.register_trade(
                root, "studio@example.invalid", raw, buyer
            )
            args = dict(site="HQ", reason="sample", source="sample.xml")
            purchase = dict(digest=doc["sha256"], buyer=buyer, account="MA", **args)
            invoice = send("trade_invoice", **purchase)
            key = "xml/" + doc["sha256"]
            self.assertEqual(invoice["books"]["outstanding"][key]["remaining"], -122000)
            with self.assertRaises(HTTPException):
                send("trade_invoice", **purchase)
            self.assertEqual(invoice, studio.stato())
            send(
                "bank_import",
                account="B1",
                start="2032-08-01",
                end="2032-08-31",
                currency="EUR",
                opening=0,
                closing=-122000,
                lines=[["op1", "2032-08-25", "saldo", -122000]],
                source="statement",
            )
            payment = dict(account="B1", id="op1", party=doc["party"], **args)
            before = studio.stato()
            with self.assertRaises(HTTPException):
                send("trade_payment", parts=[[key, 121999]], **payment)
            self.assertEqual(before, studio.stato())
            result = send("trade_payment", parts=[[key, 122000]], **payment)
            self.assertEqual(result["books"]["outstanding"][key]["remaining"], 0)
            self.assertEqual(len(result["books"]["trade"]["payments"]), 1)
            self.assertEqual(sum(r[4] for r in result["rows"]), 0)
