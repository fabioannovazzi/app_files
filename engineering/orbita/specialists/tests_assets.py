"""Check the local adapter and schedule against independent amounts."""

from __future__ import annotations
import json, shutil, tempfile, unittest
from pathlib import Path
from run import execute, read, opening, orbita_assets
from fastapi import HTTPException

__all__ = ["TestRegister"]


class TestRegister(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "demo"
        shutil.copytree(
            "Giugno", self.root, ignore=shutil.ignore_patterns("manifest.json")
        )
        self.actions = json.loads(Path("azioni.json").read_text())

    def run_to(self, n):
        for action, d in self.actions[:n]:
            execute(self.root, action, d)
        return read(self.root)[2]["fixed"]["items"]["N70"]

    def reject(self, action, d):
        before = read(self.root)
        with self.assertRaises(HTTPException):
            execute(self.root, action, d)
        self.assertEqual(before, read(self.root))

    def test_rounding(self):
        p = orbita_assets.plan(24384, 101, 0, 3, 1)
        self.assertEqual([r["amount"] for r in orbita_assets.schedule(p)], [33, 34, 33])

    def test_land(self):
        land = read(self.root)[2]["fixed"]["items"]["NAV-TER"]
        self.assertEqual(orbita_assets.schedule(land["plans"][0]), [])

    def test_open(self):
        assets = read(self.root)[2]["fixed"]["items"].values()
        self.assertEqual(sum(a["accumulated"] - a["opening"] for a in assets), 8700000)
        self.assertEqual(sum(a["cost"] - a["accumulated"] for a in assets), 203600000)

    def test_second_import(self):
        self.reject("fa_open", opening())

    def test_duplicate_invoice_line(self):
        self.run_to(7)
        action, d = self.actions[6]
        d["asset"]["id"] = "different"
        self.reject(action, d)

    def test_duplicate_charge(self):
        self.run_to(8)
        rows = read(self.root)[1]
        execute(self.root, *self.actions[7])
        self.assertEqual(read(self.root)[1], rows)

    def test_deferred_start(self):
        self.actions[6][1]["asset"]["service"] = "2032-08-15"
        self.assertEqual(self.run_to(8)["accumulated"], 20000)

    def test_adjustment(self):
        self.run_to(8)
        prior = read(self.root)[1]
        execute(self.root, *self.actions[8])
        rows = read(self.root)[1]
        self.assertEqual(rows[:-2], prior)
        self.assertEqual([r[4] for r in rows[-2:]], [-10000, 10000])

    def test_estimate(self):
        a = self.run_to(10)
        self.assertEqual(a["accumulated"], 30000)
        self.assertEqual(orbita_assets.schedule(a["plans"][-1])[0]["amount"], 30000)

    def test_loss(self):
        self.assertEqual(self.run_to(11)["sold"]["result"], -10000)

    def test_gain(self):
        self.actions[-1][1]["proceeds"] = 1200000
        self.assertEqual(self.run_to(11)["sold"]["result"], 90000)
        self.assertEqual(read(self.root)[1][-1][2], "PLUS")

    def test_disposed(self):
        self.run_to(11)
        self.reject("fa_charge", dict(self.actions[7][1], date="2032-11-30"))

    def test_negative_life(self):
        self.run_to(8)
        self.reject("fa_correct", dict(self.actions[8][1], life=-1))

    def test_mismatched_fund(self):
        source = Path("Base") if Path("Base").exists() else Path("../imu/Libri")
        self.root = self.root.parent / "wrong"
        shutil.copytree(
            source, self.root, ignore=shutil.ignore_patterns("manifest.json")
        )
        d = opening()
        d["assets"][0]["opening"] += 1
        self.reject("fa_open", d)


if __name__ == "__main__":
    unittest.main()
