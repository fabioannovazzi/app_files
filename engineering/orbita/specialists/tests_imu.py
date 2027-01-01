from init import init, studio
from modules.hosted_services import orbita_imu as imu
import unittest, tempfile
from pathlib import Path
from fastapi import HTTPException
from datetime import date

P = dict(
    municipality="F205",
    id="p1",
    address="test & <shop>",
    parcel="1.2.3",
    site="X",
    category="C/1",
    use="direct_commercial",
    income_cents=1000000,
    share_bp=10000,
    acquired="2022-01-01",
    source="atto",
)
K = dict(municipality="F205", year=2032)
R = dict(
    **K,
    previous_ppm=10000,
    current_ppm=10000,
    status="simulation",
    minimum_cents=1200,
    previous_source="precedente",
    current_source="corrente",
    basis="test",
)
T = dict(
    **K,
    amount=100000,
    bank="B1",
    date="2032-06-16",
    part="advance",
    source="F24",
    bank_id="bank1",
)


class TestIMU(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        init(Path(tmp.name) / "libri")
        for code, kind in [("IMU", "CE"), ("DIMU", "SP")]:
            self.send(
                "account",
                dict(code=code, name=code, reason="tributo", **{"class": kind}),
            )
        self.send("imu_property", P)
        self.send("imu_rule", R)
        self.send("imu_assess", K)

    def send(self, a, d):
        rev = studio.stato()["revision"]
        return studio.esegui(rev, "t" + str(rev), a, d)

    def test_year(self):
        self.assertEqual(imu.calculate_imu([P], R)["annual"], 577500)

    def test_disposal(self):
        self.assertEqual(
            imu.calculate_imu([{**P, "transferred": "2032-04-16"}], R)["details"][0][
                "months"
            ],
            [1, 2, 3],
        )

    def test_equal_buyer(self):
        self.assertEqual(
            imu.calculate_imu([{**P, "acquired": "2032-04-16"}], R)["details"][0][
                "months"
            ],
            list(range(4, 13)),
        )

    def test_leap(self):
        self.assertEqual(
            imu.months({**P, "acquired": "2032-02-15"}, 2032), list(range(2, 13))
        )

    def test_share_rounding(self):
        r = imu.calculate_imu([{**P, "share_bp": 5000}], R)
        self.assertEqual((r["advance"], r["balance"]), (144400, 144400))

    def test_multiple(self):
        other = {**P, "id": "p2", "parcel": "2", "share_bp": 5000}
        self.assertEqual(
            imu.calculate_imu([{**P, "share_bp": 5000}, other], R)["annual"], 577500
        )

    def test_min(self):
        self.assertEqual(
            imu.calculate_imu([{**P, "income_cents": 500}], R)["annual"], 0
        )

    def test_unsupported(self):
        with self.assertRaises(HTTPException):
            self.send("imu_property", {**P, "category": "D/8"})

    def test_duplicate(self):
        with self.assertRaises(HTTPException):
            self.send("imu_property", {**P, "id": "p2"})

    def test_accrual(self):
        self.send("imu_accrue", {**K, "through": 6})
        self.send("imu_accrue", {**K, "through": 6})
        self.assertEqual(len(studio.stato()["rows"]), 16)

    def test_update(self):
        self.send("imu_accrue", {**K, "through": 6})
        self.send("imu_rule", {**R, "current_ppm": 9000})
        with self.assertRaises(HTTPException):
            self.send("imu_payment", T)
        self.send("imu_assess", K)
        self.send("imu_accrue", {**K, "through": 12})
        self.assertEqual(
            sum(x[4] for x in studio.stato()["rows"] if x[2] == "IMU"), 519800
        )

    def test_retry(self):
        a = self.send("imu_payment", T)
        b = studio.esegui(6, "t6", "imu_payment", T)
        self.assertEqual(a, b)
        with self.assertRaises(HTTPException):
            self.send("imu_payment", T)
        self.assertEqual(a, studio.stato())

    def test_over(self):
        with self.assertRaises(HTTPException):
            self.send("imu_payment", {**T, "amount": 300000})

    def test_void(self):
        r = self.send("imu_payment", T)
        v = r["rows"][-1][1]
        d = dict(
            **K,
            bank="B1",
            bank_id="reversed",
            date="2032-06-17",
            target=v,
            source="storno",
        )
        self.send("imu_void", d)
        with self.assertRaises(HTTPException):
            self.send("imu_void", {**d, "bank_id": "dup"})
        self.assertEqual(sum(x[4] for x in studio.stato()["rows"] if x[2] == "B1"), 0)

    def test_html(self):
        self.send("imu_payment", T)
        out = studio.prospetto("F205", 2032)
        self.assertIn("&lt;shop&gt;", out)
        self.assertIn("bank1", out)

    def test_full(self):
        self.send("imu_accrue", {**K, "through": 12})
        self.send("imu_payment", T)
        self.send("imu_payment", {**T, "bank_id": "2", "amount": 188800})
        self.send(
            "imu_payment",
            {
                **T,
                "bank_id": "3",
                "date": "2032-12-16",
                "amount": 288700,
                "part": "balance",
            },
        )
        self.assertEqual(sum(x[4] for x in studio.stato()["rows"] if x[2] == "DIMU"), 0)

    def test_adopt(self):
        lines = [["IMU", "X | IMU costo", 48125], ["DIMU", "X | IMU costo", -48125]]
        r = self.send("journal", dict(entries=[dict(date="2032-01-31", lines=lines)]))
        with self.assertRaises(HTTPException):
            self.send("imu_accrue", {**K, "through": 1})
        with self.assertRaises(HTTPException):
            self.send(
                "imu_accrue", {**K, "through": 1, "existing": {"2032-01-31": "bad"}}
            )
        r2 = self.send(
            "imu_accrue",
            {**K, "through": 1, "existing": {"2032-01-31": r["rows"][-1][1]}},
        )
        self.assertEqual(r["rows"], r2["rows"])

    def test_guard(self):
        r = self.send("imu_payment", T)
        with self.assertRaises(HTTPException):
            self.send(
                "reverse",
                dict(target=r["rows"][-1][1], date="2032-06-17", reason="test"),
            )

    def test_version(self):
        self.send("imu_property", {**P, "income_cents": 900000})
        with self.assertRaises(HTTPException):
            studio.prospetto("F205", 2032)
        r = self.send("imu_assess", K)
        a = r["books"]["imu"]["periods"]["F205/2032"]["assessments"]
        self.assertEqual([x["calculation"]["annual"] for x in a], [577500, 519800])

    def test_closed(self):
        older = {**K, "year": 2031}
        self.send("imu_rule", {**R, **older})
        self.send("imu_assess", older)
        with self.assertRaises(HTTPException):
            self.send("imu_accrue", {**older, "through": 1})

    def test_partial_ownership(self):
        a = imu.calculate_imu([{**P, "acquired": "2032-07-01", "share_bp": 5000}], R)
        self.assertEqual((a["advance"], a["annual"]), (0, 144400))

    def test_weekend(self):
        self.assertEqual(imu.due(2030, 6), "2030-06-17")

    def test_minimum_threshold(self):
        with self.assertRaises(HTTPException):
            self.send("imu_rule", {**R, "minimum_cents": -1})

    def test_bad_input(self):
        with self.assertRaises(HTTPException):
            self.send("imu_property", {**P, "share_bp": 0})

    def test_void_duplicate_rollback(self):
        self.send("imu_payment", T)
        before = studio.stato()
        with self.assertRaises(HTTPException):
            self.send(
                "imu_void",
                dict(
                    **K,
                    bank="B1",
                    bank_id="2",
                    date="2032-06-18",
                    target="unknown",
                    source="banca",
                ),
            )
        self.assertEqual(studio.stato(), before)


if __name__ == "__main__":
    unittest.main()
