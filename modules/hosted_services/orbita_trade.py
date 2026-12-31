"""Offline purchase registration and bank allocation inside the Orbita transaction."""

from __future__ import annotations

from typing import Any
from modules.trade.ledger import payment
from .orbita_books import writable
from .orbita_history import require

__all__ = ["apply_trade"]


def apply_trade(
    seed: list,
    rows: list,
    meta: dict,
    action: str,
    data: dict,
    floor: int,
    append: Any,
    actor: str,
    revision: int,
) -> None:
    """Post original-backed invoices and net payments with their supporting evidence."""
    from . import orbita_continuity as engine

    source = engine.label(data["source"])
    reason = engine.label(data["reason"])
    site = engine.label(data["site"])
    items = meta.setdefault("outstanding", {})
    trade = meta.setdefault("trade", dict(documents={}, payments={}))
    if action == "trade_invoice":
        doc = data["checked"]
        require(
            doc["buyer"] == data["buyer"]
            and doc["buyer"] == trade.setdefault("buyer", doc["buyer"]),
            "Acquirente errato",
        )
        identity = [
            doc["party"],
            doc["kind"],
            doc["document_date"][:4],
            doc["document_no"].strip().upper(),
        ]
        require(
            not any(d["identity"] == identity for d in trade["documents"].values()),
            "Documento già contabilizzato o variante da verificare",
        )
        mapping = meta["ledger"].get("mappings", {})
        supplier = mapping.get("supplier", "DF")
        tax = mapping.get("input_vat", "IA")
        cost = data["account"]
        require(cost in seed[5] and cost in seed[3], "Verificare conto economico")
        sign = -1 if doc["kind"] == "TD04" else 1
        when = doc["document_date"]
        key = "xml/" + doc["sha256"]
        note = site + " | " + doc["document_no"] + " " + reason
        lines = [
            [cost, note, sign * doc["base"]],
            [supplier, note, -sign * doc["total"]],
        ]
        if doc["tax"]:
            lines.append([tax, note, sign * doc["tax"]])
        entry = dict(
            date=when,
            lines=lines,
            source=source,
            open=[[key, supplier, -sign * doc["total"], doc["due"]]],
        )
        engine.apply(
            seed,
            rows,
            meta,
            "journal",
            dict(entries=[entry]),
            floor,
            append,
            actor,
            revision,
        )
        items[key].update(
            {k: doc[k] for k in ("party", "currency", "document_no", "document_date")}
        )
        trade["documents"][key] = dict(
            doc,
            identity=identity,
            source=source,
            reason=reason,
            actor=actor,
            revision=revision,
            voucher=rows[-1][1],
        )
        return
    account = data["account"]
    line = data["id"]
    b = meta["cashbook"]["accounts"][account]
    move = b["lines"][line]
    when = move["date"]
    writable(meta, when)
    parts = data["parts"]
    residual = payment(items, parts, when, move["amount"])
    require(
        all(
            k in trade["documents"] and items[k]["party"] == data["party"]
            for k in residual
        ),
        "Controparte non verificata",
    )
    note = site + " | " + line + " " + reason
    lines = [[account, note, move["amount"]]]
    for key, new in residual.items():
        item = items[key]
        lines.append([item["code"], note, new - item["remaining"]])
        item["remaining"] = new
    n = len(rows)
    engine.apply(
        seed,
        rows,
        meta,
        "journal",
        dict(entries=[dict(date=when, lines=lines)]),
        floor,
        append,
        actor,
        revision,
    )
    ref = rows[n][1]
    engine.apply(
        seed,
        rows,
        meta,
        "bank_match",
        dict(
            account=account,
            ids=[line],
            refs=[str(rows[n][6])],
            reason=reason,
            source=source,
        ),
        floor,
        append,
        actor,
        revision,
    )
    b["groups"][-1].update(kind="trade_payment", voucher=ref, parts=parts)
    meta["links_by_voucher"][ref] = dict(
        source=source, date=when, parts=parts, opened=[]
    )
    trade["payments"][ref] = dict(
        actor=actor,
        revision=revision,
        source=source,
        reason=reason,
        account=account,
        line=line,
        parts=parts,
        residual=residual,
    )
