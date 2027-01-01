"""Validated, atomic import of a company journal including formal closing entries."""

from __future__ import annotations

from collections import Counter
from datetime import date
from .orbita_periods import fiscal, bounds
from typing import Any

from fastapi import HTTPException

__all__ = ["configure", "import_year", "settle"]


def require(valid: bool, message: str) -> None:
    if not valid:
        raise HTTPException(422, message)


def configure(seed: list, metadata: dict) -> None:
    """Use only the seed bound to this workspace for the reporting profile."""
    if len(seed) < 7 or not seed[6].get("ledger"):
        return
    config = seed[6]["ledger"]
    require(isinstance(config, dict), "Profilo aziendale non valido")
    first = config.get("first_year")
    banks = config.get("banks")
    require(
        seed[6].get("retained") is True
        and type(first) is int
        and 1000 <= first <= 9998
        and isinstance(config.get("name"), str)
        and bool(config["name"].strip())
        and config.get("result") in seed[3]
        and config["result"] not in seed[5]
        and isinstance(banks, list)
        and bool(banks)
        and all(k in seed[3] and k not in seed[5] for k in banks)
        and all(k in seed[3] and k not in banks for k in config.get("controls", []))
        and len(set(banks)) == len(banks),
        "Profilo aziendale non valido",
    )
    metadata["ledger"] = config


def import_year(
    seed: list, rows: list, meta: dict, data: dict, floor: int, append: Any
) -> None:
    """Prepare a complete year in memory. Publish only after all ledgers agree."""
    cfg = meta["ledger"]
    year = data["year"]
    require(
        type(year) is int
        and year == cfg["first_year"] + len(meta.get("closed", []))
        and not any(fiscal(cfg, r[0]) >= year for r in rows + seed[0]),
        "Esercizio già presente o fuori sequenza",
    )
    first_day, last_day = bounds(cfg, year)
    phases = ["APERTURA", "GESTIONE", "EPILOGO", "RISULTATO", "CHIUSURA"]
    prior = meta.get("annual", {}).get(str(year - 1))
    require(year == cfg["first_year"] or prior is not None, "Manca il riporto")
    opening = Counter()
    balances = Counter()
    sites = Counter()
    preclose = Counter()
    seen = {r[1] for r in rows + seed[0]}
    stage = -1
    last = ""
    for voucher, phase, stamp, lines in data["journal"]:
        step = phases.index(phase)
        require(
            stage <= step <= stage + 1
            and stamp >= last
            and fiscal(cfg, date.fromisoformat(stamp).isoformat()) == year
            and (step != 0 or stamp == first_day)
            and (step < 2 or stamp == last_day),
            "Date o fasi non coerenti",
        )
        require(
            isinstance(voucher, str)
            and voucher.strip()
            and len(voucher) <= 100
            and voucher not in seen
            and not voucher.startswith("LAB"),
            "Protocollo duplicato o vuoto",
        )
        seen.add(voucher)
        stage, last = step, stamp
        draft = []
        append(draft, [stamp, lines], seed[3], floor)
        floor = draft[-1][6]
        for row in draft:
            row[1], row[7], row[10] = voucher, phase, True
            code, value = row[2], row[4]
            site = row[3].split(" | ", 1)[0]
            sites[site, code] += value
            if step == 0:
                opening[site, code] += value
            if step < 2:
                preclose[code] += value
            if step < 4:
                balances[code] += value
        rows.extend(draft)
    require(
        stage == 4
        and not any(sites.values())
        and not any(balances[k] for k in seed[5]),
        "Epilogo o chiusura incompleti",
    )
    if prior:
        require(
            Counter({(s, k): v for s, k, v in prior["carry"]}) == opening,
            "Apertura diversa dalla chiusura precedente",
        )
    carry = Counter()
    for row in reversed(rows):
        if row[7] != "CHIUSURA":
            break
        carry[row[3].split(" | ", 1)[0], row[2]] -= row[4]
    items = data.get("items", [])
    totals = Counter()
    keys = set()
    for item in items:
        code, site, ref, due, bank, value = item
        key = (code, site, ref)
        require(
            key not in keys
            and code in cfg.get("controls", [])
            and bank in cfg["banks"]
            and isinstance(due, str)
            and isinstance(site, str)
            and type(value) is int
            and value != 0
            and isinstance(ref, str)
            and bool(ref.strip()),
            "Partita non valida o duplicata",
        )
        keys.add(key)
        totals[code] += value
    require(
        all(totals[k] == balances[k] for k in cfg.get("controls", [])),
        "Partite diverse dai saldi",
    )
    require(
        all(
            preclose[k] == balances[k]
            for k in seed[3]
            if k not in seed[5] and k != cfg["result"]
        ),
        "Epilogo su conti patrimoniali errati",
    )
    require(
        balances[cfg["result"]]
        == preclose[cfg["result"]] + sum(preclose[k] for k in seed[5]),
        "Risultato errato",
    )
    meta.setdefault("annual", {})[str(year)] = {
        "carry": [[s, k, v] for (s, k), v in carry.items() if v],
        "items": items,
    }


def settle(
    seed: list, rows: list, meta: dict, data: dict, floor: int, append: Any
) -> None:
    """Clear an imported item against the bank, preserving its signed residual."""
    year = max(meta["annual"])
    stamp = data["date"]
    require(
        fiscal(meta["ledger"], stamp) == int(year) + 1 and int(year) in meta["closed"],
        "Esercizio di pagamento non disponibile",
    )
    item_id = data["item"]
    items = meta["annual"][year]["items"]
    require(type(item_id) is int and 0 <= item_id < len(items), "Partita sconosciuta")
    code, site, ref, _, bank, value = items[item_id]
    paid = meta.setdefault("settlements", {}).setdefault(year, {})
    key = str(item_id)
    amount = data["amount"]
    require(
        type(amount) is int and 0 < amount <= abs(value) - paid.get(key, 0),
        "Importo superiore al residuo",
    )
    # A replacement cannot precede the release of a prior allocation.
    prior = {
        r[1]
        for r in rows
        if len(r) > 11 and r[11].get("opening_item", [])[:2] == [year, key]
    }
    require(
        not any(
            len(r) > 11 and r[11].get("reverses") in prior and r[0] > stamp
            for r in rows
        ),
        "Pagamento precedente allo storno",
    )
    signed = amount if value > 0 else -amount
    note = site + " | " + ref + " | Regolamento"
    draft = []
    append(
        draft, [stamp, [[bank, note, signed], [code, note, -signed]]], seed[3], floor
    )
    for row in draft:
        row[10] = True
        row[7] = "Regolamento"
    draft[0].append({"opening_item": [year, key, amount]})
    rows.extend(draft)
    paid[key] = paid.get(key, 0) + amount
