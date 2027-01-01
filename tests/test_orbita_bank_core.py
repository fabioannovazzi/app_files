"""Input formats, ambiguity, isolated controls and signed euro conversion."""

from __future__ import annotations
from decimal import Decimal
import unittest

from modules.recon_core.money import (
    parse_localized_decimal as parse,
    difference_within_tolerance,
)
from modules.recon_core.bridge import cents, build_balance_bridge
from modules.recon_core.serialization import canonical_json_sha256

__all__ = ["TestAmounts"]


class TestAmounts(unittest.TestCase):
    def test_separators(self):
        for raw, exact in [
            ("1.234,56", "1234.56"),
            ("1,234.56", "1234.56"),
            ("1'234.56", "1234.56"),
            ("1 234,56", "1234.56"),
            ("€ 12,36", "12.36"),
            ("123", "123"),
            ("1.234.567", "1234567"),
            ("(34,50)", "-34.50"),
        ]:
            with self.subTest(raw=raw):
                self.assertEqual(parse(raw), Decimal(exact))

    def test_roles(self):
        self.assertEqual(parse("1.234", thousands_separator="."), 1234)
        self.assertEqual(parse("1.234", decimal_separator="."), Decimal("1.234"))

    def test_bad_roles(self):
        with self.assertRaises(ValueError):
            parse("1,23", decimal_separator=",", thousands_separator=",")

    def test_bad_source(self):
        for raw in [
            "1.234",
            "2,3,4",
            "-+7",
            "12x",
            "(-12)",
            "12 34,78",
            "1 234.567,89",
            "",
            False,
            1.2,
            Decimal("NaN"),
        ]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse(raw)

    def test_tolerance(self):
        self.assertEqual(
            difference_within_tolerance(Decimal("3.01"), Decimal("3"), Decimal(".01")),
            (Decimal(".01"), True),
        )

    def test_no_sub_cents(self):
        for v in ["1.009", "bad", True]:
            with self.assertRaises(ValueError):
                cents(v)

    def test_invalid_evidence(self):
        for v in [1.1, Decimal("1"), {1: 1}, set()]:
            with self.assertRaises(ValueError):
                canonical_json_sha256(v)

    def test_missing(self):
        self.assertEqual(
            build_balance_bridge([], [], [], {}, {})["status"], "unavailable"
        )
