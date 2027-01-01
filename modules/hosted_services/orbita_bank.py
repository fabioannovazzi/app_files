"""Bank-specific, append-only reconciliation for local retained ledgers."""

from __future__ import annotations
from datetime import date, timedelta
from html import escape
import json
from typing import Any
from modules.recon_core.bridge import build_balance_bridge, _money
from modules.recon_core.relationships import build_allocation_ledger
from .orbita_books import writable, day
from .orbita_history import require

__all__ = ["ACTIONS", "apply", "report", "statement"]
ACTIONS = {"bank_import", "bank_match", "bank_unmatch", "bank_post", "bank_return"}
D = dict[str, Any]


def amount(v: int) -> int:
    require(type(v) is int and abs(v) < 10**14, "Centesimi interi")
    return v


def label(x: str) -> str:
    require(
        isinstance(x, str) and x.strip() == x and 0 < len(x) <= 300,
        "Identificativo o fonte",
    )
    return x


def posted(rows: list, account: str) -> list:
    return [
        r
        for r in rows
        if r[2] == account and r[10] and not r[3].endswith(" | SP | Chiusura")
    ]


def balance(meta: D, rows: list, account: str, cut: str) -> int:
    """Use the previous carry exactly once and include posted activity through cutoff."""
    if meta.get("ledger", {}).get("managed"):
        from .orbita_periods import fiscal, carry

        cfg = meta["ledger"]
        year = fiscal(cfg, cut)
        return carry(cfg, set(), rows, year)[account] + sum(
            r[4]
            for r in posted(rows, account)
            if fiscal(cfg, r[0]) == year and r[0] <= cut and r[7] != "CHIUSURA"
        )
    year = cut[:4]
    opening = sum(
        x[2]
        for x in meta.get("annual", {}).get(str(int(year) - 1), {}).get("carry", [])
        if x[1] == account
    )
    return opening + sum(r[4] for r in posted(rows, account) if year <= r[0] <= cut)


def canonical(cents: int) -> str:
    return _money(cents).rstrip("0").rstrip(".")


def allocation(bank: str, items: D, parts: list, total: int) -> D:
    """Use surrogate IDs, never raw invoice keys, and convert cents only at the boundary."""
    base = dict(currency="EUR", unit="EUR")
    scope = dict(base, entity_ref=bank, party_ref=None)
    targets = []
    links = []
    ids = {}
    for i, (key, value) in enumerate(parts):
        rid = "t" + str(i)
        ids[rid] = key
        targets.append(
            dict(scope, record_id=rid, amount=canonical(abs(items[key]["remaining"])))
        )
        links.append(
            dict(
                base,
                allocation_id="a" + str(i),
                source_record_ref="cash",
                target_record_ref=rid,
                amount=canonical(value),
                evidence_refs=["part" + str(i)],
            )
        )
    policy = dict(
        relationship_shape="one_to_many",
        require_same_currency=True,
        require_same_unit=True,
        require_same_entity=True,
        require_same_party=False,
        allow_evidence_reuse=False,
        tolerance="0",
    )
    ledger = build_allocation_ledger(
        ledger_id="gross",
        policy=policy,
        source_records=[dict(scope, record_id="cash", amount=canonical(total))],
        target_records=targets,
        allocations=links,
    )
    return dict(ids=ids, ledger=ledger)


def active(book: D) -> list:
    return [
        g
        for g in book["groups"]
        if g["kind"] != "bank_unmatch" and g["revision"] not in book["void"]
    ]


def apply(
    seed: list,
    rows: list,
    meta: D,
    action: str,
    d: D,
    floor: int,
    append: Any,
    actor: str,
    revision: int,
) -> None:
    """Validate the full relation inside the same transaction as its journal entry."""
    from . import orbita_continuity as engine

    account = d["account"]
    require(
        account in meta["ledger"]["banks"] and account in seed[3],
        "Banca non configurata",
    )
    state = meta.setdefault("cashbook", dict(accounts={}, protected={}))
    book = state["accounts"].setdefault(
        account, dict(lines={}, statements=[], groups=[], void=[])
    )
    lines = book["lines"]
    source = label(d["source"])
    common = dict(actor=actor, revision=revision, source=source)
    if action == "bank_import":
        start, stop = day(d["start"]), day(d["end"])
        relationship = meta.get("bank_relationships", {}).get(account)
        if relationship and not book["statements"]:
            require(
                start == relationship["opened"],
                "First statement must start at account opening",
            )
        require(start <= stop and d["currency"] == "EUR", "Periodo o valuta")
        writable(meta, start)
        writable(meta, stop)
        opening = amount(d["opening"])
        closing = amount(d["closing"])
        if book["statements"]:
            last = book["statements"][-1]
            require(
                date.fromisoformat(start)
                == date.fromisoformat(last["end"]) + timedelta(days=1)
                and last["closing"] == opening,
                "Estratti non consecutivi o già acquisiti",
            )
        else:
            prior = (date.fromisoformat(start) - timedelta(days=1)).isoformat()
            require(
                opening == balance(meta, rows, account, prior),
                "Saldo iniziale non riconciliato",
            )
        running = opening
        for key, dt, desc, v in d["lines"]:
            require(
                label(key) not in lines and start <= day(dt) <= stop and amount(v) != 0,
                "Riga duplicata, nulla o fuori intervallo",
            )
            lines[key] = dict(
                date=dt, description=label(desc), amount=v, revision=revision
            )
            running += v
        require(running == closing, "Saldo finale non quadrato")
        book["statements"].append(
            dict(common, start=start, end=stop, opening=opening, closing=closing)
        )
        return
    reason = label(d["reason"])
    groups = active(book)
    lookup = {str(r[6]): r for r in posted(rows, account)}
    if action == "bank_unmatch":
        target = d["target"]
        g = next((x for x in groups if x["revision"] == target), None)
        require(
            g and g["kind"] == "bank_match",
            "Scollegare solo abbinamenti senza scritture",
        )
        for k in g["ids"]:
            writable(meta, lines[k]["date"])
        for k in g["refs"]:
            writable(meta, lookup[k][0])
        book["void"].append(target)
        book["groups"].append(dict(common, kind=action, target=target, reason=reason))
        return
    ids = d["ids"]
    require(
        isinstance(ids, list)
        and ids
        and len(set(ids)) == len(ids)
        and not set(ids).intersection(i for g in groups for i in g["ids"]),
        "Righe già riconciliate o duplicate",
    )
    for k in ids:
        writable(meta, lines[k]["date"])
    v = sum(lines[k]["amount"] for k in ids)
    require(all(lines[k]["amount"] * v > 0 for k in ids), "Segni opposti")
    row = lines[ids[0]]
    dt = row["date"]
    event = dict(common, ids=ids, kind=action, reason=reason)
    if action == "bank_match":
        refs = d["refs"]
        require(
            isinstance(refs, list)
            and refs
            and len(set(refs)) == len(refs)
            and not set(refs).intersection(i for g in groups for i in g["refs"]),
            "Riga giornale già collegata",
        )
        require(
            sum(lookup[k][4] for k in refs) == v
            and all(lookup[k][4] * v > 0 for k in refs),
            "Importi non coerenti",
        )
        for k in refs:
            writable(meta, lookup[k][0])
            require(
                lookup[k][0] >= book["statements"][0]["start"],
                "Prima del saldo iniziale",
            )
            state["protected"][lookup[k][1]] = revision
    else:
        require(len(ids) == 1, "Registrare una riga per volta")
        items = meta.get("outstanding", {})
        note = label(d["site"]) + " | " + account + " " + ids[0] + " " + reason
        parts = []
        if action == "bank_return":
            orig = next((x for x in groups if x["revision"] == d["target"]), None)
            require(
                orig
                and orig["kind"] == "bank_post"
                and not any(x.get("target") == orig["revision"] for x in groups),
                "Regolamento assente o già stornato",
            )
            prior = lines[orig["ids"][0]]
            require(
                dt >= prior["date"] and prior["amount"] == -v,
                "Storno integrale di segno opposto",
            )
            entries = [[r[2], note, -r[4]] for r in rows if r[1] == orig["voucher"]]
            for key, value in orig["parts"]:
                item = items[key]
                item["remaining"] += value if item["amount"] > 0 else -value
                require(
                    abs(item["remaining"]) <= abs(item["amount"]),
                    "Ripristino eccedente",
                )
            event["target"] = orig["revision"]
        else:
            parts = d.get("parts", [])
            require(len({k for k, _ in parts}) == len(parts), "Partita duplicata")
            entries = [[account, note, v]]
            for k, value in parts:
                item = items[k]
                require(
                    amount(value) > 0
                    and item["remaining"] * v > 0
                    and item["date"] <= dt,
                    "Partita incompatibile",
                )
                entries.append([item["code"], note, -value if v > 0 else value])
            for code, value in d.get("offsets", []):
                require(
                    code in seed[5] and amount(value) != 0, "Contropartita economica"
                )
                entries.append([code, note, value])
            require(
                sum(x[2] for x in entries) == 0,
                "Netto, commissioni e partite non quadrano",
            )
            if parts:
                event["allocation"] = allocation(
                    account, items, parts, sum(x[1] for x in parts)
                )
        n = len(rows)
        engine.apply(
            seed,
            rows,
            meta,
            "journal",
            dict(entries=[dict(date=dt, lines=entries, source=source, parts=parts)]),
            floor,
            append,
            actor,
            revision,
        )
        refs = [str(r[6]) for r in rows[n:] if r[2] == account]
        require(len(refs) == 1, "Contropartita bancaria non valida")
        event.update(voucher=rows[n][1], parts=parts)
        state["protected"][rows[n][1]] = revision
    book["groups"].append(dict(event, refs=refs))


def report(meta: D, rows: list, account: str, cut: str | None = None) -> D:
    """Recompute open lines, not just the difference between balances."""
    b = meta["cashbook"]["accounts"][account]
    snapshot = next(s for s in reversed(b["statements"]) if not cut or s["end"] == cut)
    start = b["statements"][0]["start"]
    cut = snapshot["end"]

    def tx(k, dt, v):
        return dict(
            transaction_id=k,
            transaction_date=dt,
            amount_signed=_money(v),
            currency="EUR",
            entity_ref=account,
        )

    bank = [tx(k, x["date"], x["amount"]) for k, x in b["lines"].items()]
    journal = [
        tx(str(r[6]), r[0], r[4]) for r in posted(rows, account) if r[0] >= start
    ]
    relations = [
        dict(
            bank_ids=g["ids"],
            journal_ids=g["refs"],
            allocation_state="reserved",
            bank_resolution={"status": "resolved"},
        )
        for g in active(b)
    ]

    def snap(v):
        return dict(date=cut, amount=_money(v), currency="EUR", entity_ref=account)

    result = build_balance_bridge(
        bank,
        journal,
        relations,
        dict(
            bank=snap(snapshot["closing"]),
            journal=snap(balance(meta, rows, account, cut)),
        ),
        {},
    )
    result["complete"] = (
        not result["bank_open_ids"]
        and not result["journal_open_ids"]
        and result["unexplained_difference"] == "0.00"
    )
    result["candidates"] = {
        k: [
            x["transaction_id"]
            for x in journal
            if x["transaction_id"] in result["journal_open_ids"]
            and x["amount_signed"] == _money(b["lines"][k]["amount"])
        ]
        for k in result["bank_open_ids"]
    }
    return result


def statement(meta: D, rows: list) -> str:
    """Standalone HTML audit trail, with source lines and active links."""
    out = [
        """<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Orbita · Riconciliazione</title><style>body{font:16px/1.55 system-ui;color:#163654;width:92%;max-width:1140px;margin:4% auto}h1{font-size:clamp(29px,5vw,48px);letter-spacing:-.04em}h2{margin-top:2em}b,summary{color:#07578b}div{overflow:auto}table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}th,td{padding:9px;text-align:left;border-bottom:1px solid #dae4eb}td:nth-child(4){white-space:nowrap;text-align:right}summary{cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere}details{padding:15px 0}</style><body><b>ORBITA　/　TESORERIA　/　SIMULAZIONE</b><h1>Riconciliazione bancaria</h1>"""
    ]
    ref = {str(r[6]): r[1] for r in rows}

    def eur(v):
        return f"{float(v):,.2f}".translate(str.maketrans(",.", ".,"))

    for k, b in meta["cashbook"]["accounts"].items():
        r = report(meta, rows, k)
        out.append(
            f'<h2>{escape(k)} · {r["cutoff"]} · '
            + ("Riconciliato" if r["complete"] else "Da verificare")
            + "</h2>"
        )
        out.append(
            f'<p>Estratto € {eur(r["bank_closing"])} · Contabilità € {eur(r["journal_closing"])} · Scarto € {eur(r["balance_gap"])} · Righe aperte banca {len(r["bank_open_ids"])} / giornale {len(r["journal_open_ids"])}</p>'
        )
        out.append(
            "<div><table><tr><th>Data</th><th>ID</th><th>Movimento</th><th>Euro</th><th>Protocollo</th><th>Motivo e fonte</th></tr>"
        )
        for key, x in b["lines"].items():
            g = next((g for g in active(b) if key in g["ids"]), None)
            values = [
                x["date"],
                key,
                x["description"],
                eur(x["amount"] / 100),
                ", ".join(ref[t] for t in g["refs"]) if g else "Aperto",
                g["reason"] + " · " + g["source"] if g else "",
            ]
            out.append(
                "<tr>" + "".join("<td>" + escape(s) + "</td>" for s in values) + "</tr>"
            )
        out.append(
            "</table></div><details><summary>Saldi, partite e storico</summary><pre>"
            + escape(json.dumps([r, b], ensure_ascii=False, indent=2))
            + "</pre></details>"
        )
    return "".join(out) + "</body></html>"
