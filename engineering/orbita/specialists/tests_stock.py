"""Exercise the inventory math and the real retained-ledger adapter."""

from __future__ import annotations
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil, sqlite3, unittest, sys
from contextlib import closing

import studio
from modules.hosted_services import orbita_stock as engine
from fastapi import HTTPException

__all__ = ["TestMath", "TestBook"]


def data():
    return dict(
        opening=[["A", "X", "g", 100, 100], ["B", "X", "g", 100, 200]],
        recipes={"P": {"X": 2}},
        moves=[
            ["m", "transfer", "A", "X", 10, "B"],
            ["s", "sales", "B", "P", 5, ""],
            ["w", "waste", "B", "X", 2, ""],
            ["p", "staff", "A", "P", 1, ""],
        ],
        counts=[["A", "X", 88], ["B", "X", 98]],
    )


class TestMath(unittest.TestCase):
    def setUp(self):
        self.d = data()

    def test_transfer(self):
        a, b = engine.calculate(self.d, [])["cells"]
        self.assertEqual(
            (a["gap"], b["gap"], a["closing"], b["closing"]), (0, 0, 132, 147)
        )

    def test_separate_costs(self):
        a, b = engine.calculate(self.d, [])["cells"]
        self.assertEqual((a["staff_cost"], b["waste_cost"], b["sold_cost"]), (3, 3, 15))

    def test_missing_count(self):
        self.d["counts"].pop()
        self.assertRaises(HTTPException, engine.calculate, self.d, [])

    def test_duplicate_move(self):
        self.d["moves"].append(self.d["moves"][0])
        self.assertRaises(HTTPException, engine.calculate, self.d, [])

    def test_inconsistent_units(self):
        self.d["opening"][0][2] = "kg"
        self.assertRaises(HTTPException, engine.calculate, self.d, [])

    def test_overage(self):
        self.d["counts"][0][-1] = 90
        self.assertEqual(engine.calculate(self.d, [])["cells"][0]["variance"], -3)

    def test_zero(self):
        self.d["counts"][1][-1] = 0
        self.assertEqual(engine.calculate(self.d, [])["cells"][1]["variance"], 147)

    def test_fractional_rounding(self):
        self.d["opening"][1][-1] = 201
        result = engine.calculate(self.d, [])["sites"]
        self.assertEqual(sum(s["closing"] + s["usage"] for s in result.values()), 301)

    def test_zero_pool(self):
        self.d["opening"].append(["A", "Y", "pz", 0, 0])
        self.d["counts"].append(["A", "Y", 0])
        self.assertEqual(engine.calculate(self.d, [])["cells"][2]["closing"], 0)


class TestBook(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        studio.root = Path(tmp.name)
        self.root = studio.root / "libri"
        source = (
            Path("Giugno") if Path("Giugno").exists() else Path("../cespiti/Giugno")
        )
        shutil.copytree(
            source, self.root, ignore=shutil.ignore_patterns("manifest.json")
        )
        with closing(sqlite3.connect(self.root / "state.sqlite3")) as db:
            self.actor = db.execute("select email from members where id=1").fetchone()[
                0
            ]
        self.d = dict(
            date="2032-07-31",
            source="<test>",
            reason="reconciliation",
            opening=[
                [s, "X", "pz", 100, c]
                for s, c in [("NAV", 2295000), ("ISO", 1690000), ("POR", 1140000)]
            ],
            moves=[],
            counts=[[s, "X", 100] for s in ["NAV", "ISO", "POR"]],
            recipes={},
            accounts=dict(staff_cost="PE", waste_cost="SE", variance="MA"),
        )
        self.bill = dict(
            date="2032-07-01",
            source="bill",
            ref="A1",
            site="NAV",
            counter="DF",
            lines=[["X", 100, 75000]],
        )
        self.rebate = dict(
            self.bill, invoice="A1", ref="R1", counter="DE", lines=[["X", 0, 4000]]
        )

    def send(self, op, d):
        rev = studio.stato()["revision"]
        return studio.orbita_local.execute(
            self.root,
            self.actor,
            dict(
                workspace=1,
                revision=rev,
                event_id="inventory-" + str(rev),
                action="stock_" + op,
                data=d,
            ),
        )

    def test_bad_opening(self):
        self.d["opening"][0][-1] += 1
        self.assertRaises(HTTPException, self.send, "close", self.d)

    def test_review(self):
        self.assertEqual(len(self.send("review", self.d)["rows"]), 23910)

    def test_reclose(self):
        self.send("invoice", self.bill)
        before = self.send("close", self.d)
        self.assertEqual(self.send("close", self.d)["rows"], before["rows"])

    def test_duplicate_invoice(self):
        self.send("invoice", self.bill)
        self.assertRaises(HTTPException, self.send, "invoice", self.bill)
        self.assertEqual(studio.stato()["revision"], 653)

    def test_rebate_limit(self):
        self.send("invoice", self.bill)
        self.assertRaises(
            HTTPException,
            self.send,
            "rebate",
            dict(self.rebate, lines=[["X", 0, 75001]]),
        )

    def test_rebate_delta(self):
        self.send("invoice", self.bill)
        self.send("close", self.d)
        result = self.send("rebate", self.rebate)
        self.assertTrue(result["books"]["stock"]["periods"]["2032-07"]["pending"])
        new = self.send("close", self.d)
        self.assertEqual(
            sum(r[4] for r in new["rows"][len(result["rows"]) :] if r[2] == "MG"), -3000
        )

    def test_no_missing_parent(self):
        self.assertRaises(HTTPException, self.send, "rebate", self.rebate)

    def test_no_negative_theory(self):
        self.d["moves"] = [["A", "waste", "NAV", "X", 101, ""]]
        self.assertRaises(HTTPException, self.send, "close", self.d)

    def test_html(self):
        meta = self.send("review", self.d)["books"]
        self.assertIn("&lt;test&gt;", engine.statement(meta, "2032-07"))

    def test_roll_forward(self):
        result = self.send("close", self.d)
        self.d["opening"] = [
            [c["site"], "X", "pz", 100, c["closing"]]
            for c in result["books"]["stock"]["periods"]["2032-07"]["posted"]["result"][
                "cells"
            ]
        ]
        self.d["date"] = "2032-08-31"
        self.assertIn(
            "2032-08", self.send("close", self.d)["books"]["stock"]["periods"]
        )


if __name__ == "__main__":
    unittest.main()
