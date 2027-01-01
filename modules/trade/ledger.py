"""Offline evidence and signed allocations for a single Orbita workspace."""

from __future__ import annotations

from datetime import date
from hashlib import sha256
from sqlite3 import Connection
from typing import Any

from .invoice_checks import read_invoice
from .open_item_core import aging_bucket, candidates, settle

__all__ = ["prepare_xml", "retain", "original", "suggest", "aging", "payment"]
D = dict[str, Any]


def retain(db: Connection, uid: int, raw: bytes, buyer: str, mode: str) -> D:
    """Keep exact original bytes in a workspace-scoped, content-addressed register."""
    info = read_invoice(raw, mode)
    if info["buyer"] != buyer or info["party"] == buyer:
        raise ValueError("Wrong invoice party")
    db.execute(
        "CREATE TABLE IF NOT EXISTS trade_originals(workspace INTEGER NOT NULL,digest TEXT NOT NULL,original BLOB NOT NULL,PRIMARY KEY(workspace,digest))"
    )
    db.execute(
        "INSERT OR IGNORE INTO trade_originals VALUES(?,?,?)",
        (uid, info["sha256"], raw),
    )
    return original(db, uid, info["sha256"], mode)


def original(db: Connection, uid: int, digest: str, mode: str) -> D:
    """Recheck the digest and arithmetic at the point of use."""
    row = db.execute(
        "SELECT original FROM trade_originals WHERE workspace=? AND digest=?",
        (uid, digest),
    ).fetchone()
    if not row or sha256(row[0]).hexdigest() != digest:
        raise ValueError("Missing or changed original")
    return read_invoice(row[0], mode)


def suggest(items: D, payment: D) -> list[str]:
    """Present compatible references without deciding ambiguous identity."""
    return candidates(items, payment)


def aging(items: D, as_of: str) -> D:
    """Age current residuals by due date. Pass the ledger at the reporting cutoff."""
    cutoff = date.fromisoformat(as_of)
    return {
        k: dict(
            remaining=x["remaining"],
            bucket=aging_bucket(
                (cutoff - date.fromisoformat(x["due"])).days if x.get("due") else None
            ),
        )
        for k, x in items.items()
        if x["remaining"] and x["date"] <= as_of
    }


def payment(items: D, parts: list, when: str, total: int) -> D:
    """Reject cross-party or cross-currency netting before applying allocations."""
    residuals = settle(items, parts, when, total)
    scope = {
        (items[k].get("party"), items[k].get("currency"), items[k]["code"])
        for k in residuals
    }
    if len(scope) != 1 or any(not party or cur != "EUR" for party, cur, _ in scope):
        raise ValueError("Payment needs one identified EUR counterparty and account")
    return residuals


def prepare_xml(invoice: D, route: str, mode: str) -> bytes:
    """Serialize supplied fields and check the resulting draft offline. No transmission."""
    from .invoice_checks import check_invoice
    from .invoice_schema import InvoiceSchema

    schema = InvoiceSchema()
    payload = schema.serialize(invoice)
    issues = schema.errors(payload)
    if not issues:
        issues = check_invoice(invoice, route, mode)
    if issues:
        raise ValueError(" / ".join(issues))
    return payload
