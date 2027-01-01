"""Exercise real offline transactions on disposable copies of Napoli."""

from __future__ import annotations
from pathlib import Path
import csv, shutil, sys, tempfile, unittest
from decimal import Decimal

import banca
from fastapi import HTTPException

__all__ = ["TestBank"]


def batch(k):
    with Path("Fonti", k + ".csv").open() as f:
        lines = [
            [
                r["id"],
                r["data"],
                r["causale"],
                int(100 * Decimal(r["euro"].replace(",", "."))),
            ]
            for r in csv.DictReader(f, delimiter=";")
        ]
    a, b = {"B1": (30738799, 28097248), "B2": (12487954, 12984454)}[k]
    return dict(
        start="2032-07-01",
        end="2032-07-07",
        currency="EUR",
        opening=a,
        closing=b,
        lines=lines,
    )


class TestBank(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "book"
        shutil.copytree(
            "Inizio", self.root, ignore=shutil.ignore_patterns("manifest.json")
        )
        self.rev = 675

    def send(self, action, k="B1", **d):
        result = banca.execute(
            self.root,
            self.rev,
            "test-" + str(self.rev),
            action,
            dict(account=k, source="docs", reason="check", site="HQ", **d),
        )
        self.rev = result["revision"]
        return result["books"]

    def reject(self, *args, **kw):
        before = banca.state(self.root)
        with self.assertRaises(HTTPException):
            self.send(*args, **kw)
        self.assertEqual(before, banca.state(self.root))

    def load(self, k="B1"):
        self.send("bank_import", k, **batch(k))

    def test_control(self):
        self.load()
        self.load("B2")
        self.send("bank_match", ids=["001"], refs=["923950"])
        self.send("bank_match", "B2", ids=["001"], refs=["923951"])
        self.send("bank_match", "B2", ids=["002", "003"], refs=["923953"])
        self.send(
            "bank_post",
            ids=["002"],
            parts=[
                ["RT01-2032-06-29#2032-06-29", 294458],
                ["RT01-2032-06-30#2032-06-30", 255291],
            ],
            offsets=[["FI", 3300]],
        )
        self.send("bank_post", ids=["003"], offsets=[["FI", 1500]])
        self.send(
            "bank_post",
            ids=["004"],
            parts=[["stock/L70", 2086500], ["stock/L71", 500000]],
        )
        self.send("bank_post", ids=["005"], parts=[["stock/L72", 100000]])
        self.send("bank_post", "B2", ids=["004"], parts=[["F03-NAV-3206-06", 92235]])
        m = self.send("bank_return", "B2", ids=["005"], target=self.rev)
        s = banca.state(self.root)
        self.assertTrue(banca.bank.report(m, s["rows"], "B1")["complete"])
        self.assertTrue(banca.bank.report(m, s["rows"], "B2")["complete"])
        self.assertEqual(m["outstanding"]["F03-NAV-3206-06"]["remaining"], -92235)
        self.assertEqual(m["outstanding"]["stock/L71"]["remaining"], -1250050)
        self.assertIn("LAB923950", banca.bank.statement(m, s["rows"]))

    def test_unknown_bank(self):
        self.reject("bank_import", "3205001", **batch("B1"))

    def test_legacy_default_on_napoli(self):
        self.reject("import", "3205001", lines=[["2032-07-01", "demo", -10000]])

    def test_duplicate_import(self):
        self.load()
        self.reject("bank_import", **batch("B1"))

    def test_unknown_opening(self):
        self.reject("bank_import", **dict(batch("B1"), opening=1))

    def test_wrong_end(self):
        self.reject("bank_import", **dict(batch("B1"), closing=1))

    def test_bank_scope(self):
        self.load()
        self.reject("bank_match", ids=["001"], refs=["923951"])

    def test_duplicate_match(self):
        self.load()
        self.send("bank_match", ids=["001"], refs=["923950"])
        self.reject("bank_match", ids=["001"], refs=["923950"])

    def test_unmatch_and_relink(self):
        self.load()
        self.send("bank_match", ids=["001"], refs=["923950"])
        self.send("bank_unmatch", target=self.rev)
        self.send("bank_match", ids=["001"], refs=["923950"])
        s = banca.state(self.root)
        self.assertEqual(len(s["rows"]), 23954)

    def test_unexplained_fee(self):
        self.load()
        self.reject(
            "bank_post",
            ids=["002"],
            parts=[
                ["RT01-2032-06-29#2032-06-29", 294458],
                ["RT01-2032-06-30#2032-06-30", 255291],
            ],
        )

    def test_payment_before_invoice(self):
        self.load()
        self.reject("bank_post", ids=["001"], parts=[["stock/L71", 500000]])

    def test_excess_allocation(self):
        self.load()
        self.reject("bank_post", ids=["004"], parts=[["stock/L70", 2586500]])

    def test_float_rejected(self):
        self.reject("bank_import", **dict(batch("B1"), opening=30738799.0))

    def test_duplicate_identifier(self):
        data = batch("B1")
        data["lines"][1][0] = "001"
        self.reject("bank_import", **data)

    def test_open_group_despite_balanced_cash(self):
        self.load("B2")
        s = banca.state(self.root)
        r = banca.bank.report(s["books"], s["rows"], "B2")
        self.assertEqual(r["balance_gap"], "0.00")
        self.assertFalse(r["complete"])
        self.assertEqual(r["candidates"]["001"], ["923951"])

    def test_same_event_replayed(self):
        self.load()
        before = banca.state(self.root)
        self.rev = 675
        self.load()
        self.assertEqual(banca.state(self.root), before)

    def test_stale_revision(self):
        self.load()
        with self.assertRaises(HTTPException):
            banca.execute(
                self.root,
                675,
                "new-event",
                "bank_import",
                dict(account="B2", source="docs", **batch("B2")),
            )

    def test_wrong_return(self):
        self.load("B2")
        self.send("bank_post", "B2", ids=["004"], parts=[["F03-NAV-3206-06", 92235]])
        self.reject("bank_return", "B2", ids=["001"], target=self.rev)

    def test_disallow_unmatch_post(self):
        self.load()
        self.send("bank_post", ids=["003"], offsets=[["FI", 1500]])
        self.reject("bank_unmatch", target=self.rev)

    def test_later_evidence(self):
        self.load("B2")
        self.send(
            "bank_import",
            "B2",
            start="2032-07-08",
            end="2032-07-08",
            opening=12984454,
            closing=12984454,
            currency="EUR",
            lines=[],
        )
        s = banca.state(self.root)
        self.assertEqual(
            banca.bank.report(s["books"], s["rows"], "B2", "2032-07-07")["cutoff"],
            "2032-07-07",
        )


if __name__ == "__main__":
    unittest.main()
