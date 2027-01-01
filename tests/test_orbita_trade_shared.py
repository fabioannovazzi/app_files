"""Evidence and allocation regressions for the portable trade modules."""

from __future__ import annotations

from pathlib import Path

import pytest

from modules.trade import invoice_checks, open_item_core
from modules.trade.ledger import aging, payment, suggest
from scripts import build_orbita_trade


def item(value: int, party: str = "P") -> dict:
    """An unpaid trade item with the same invoice number as other suppliers."""
    return dict(
        date="2032-08-02",
        document_no="84",
        document_date="2032-08-02",
        due="2032-08-28",
        code="DF",
        currency="EUR",
        party=party,
        remaining=value,
    )


def test_net_payment_preserves_partial_balance():
    items = {"a": item(-1200), "b": item(-500), "c": item(100)}
    assert payment(
        items, [["a", 1200], ["b", 300], ["c", 100]], "2032-08-10", -1400
    ) == {"a": 0, "b": -200, "c": 0}
    assert items["b"]["remaining"] == -500


@pytest.mark.parametrize(
    "parts,total",
    [
        ([["a", 1], ["a", 1]], -2),
        ([["a", True]], -1),
        ([["a", 201]], -201),
        ([["a", 100]], -99),
        ([["a", 100]], 100),
        ([["a", 1], ["b", 1]], -2),
        ([["unknown", 1]], -1),
    ],
)
def test_invalid_settlement_is_rejected(parts, total):
    with pytest.raises(ValueError):
        payment({"a": item(-200), "b": item(-100, "Q")}, parts, "2032-08-10", total)


def test_no_arbitrary_winner():
    items = {"a": item(-500), "b": item(-500), "c": item(-500, "Q"), "d": item(500)}
    assert suggest(items, dict(date="2032-08-10", amount=-500, party="P")) == ["a", "b"]


def test_preserves_year_and_rejects_wrong_period():
    assert not open_item_core.document_keys_match(
        item(-1), dict(document_no="84", document_date="2031-08-02")
    )
    with pytest.raises(ValueError):
        payment({"a": item(-1)}, [["a", 1]], "2032-08-01", -1)


def test_aging_preserves_signed_amount():
    assert aging({"a": item(-125)}, "2032-08-31") == {
        "a": {"bucket": "0-30", "remaining": -125}
    }


def test_standalone_modules_match_shared_sources(tmp_path: Path):
    build_orbita_trade.install(tmp_path)
    build_orbita_trade.install(tmp_path, check=True)
    root = tmp_path / "modules/trade"
    assert (root / "invoice_checks.py").read_bytes() == Path(
        invoice_checks.__file__
    ).read_bytes()
    assert (root / "open_item_core.py").read_bytes() == Path(
        open_item_core.__file__
    ).read_bytes()
    (root / "open_item_core.py").write_text("old")
    with pytest.raises(ValueError, match="Stale module"):
        build_orbita_trade.install(tmp_path, check=True)
