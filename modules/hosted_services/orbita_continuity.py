"""Company-specific accounts, documented judgments, open items and payments."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from . import orbita_imu, orbita_assets, orbita_stock, orbita_bank
from .orbita_books import day, writable
from .orbita_periods import fiscal
from .orbita_history import require

__all__ = ["apply", "chart", "guard", "ACTIONS"]
ACTIONS = (
    {"trade_invoice", "trade_payment", "account", "case", "link", "journal"}
    | orbita_imu.ACTIONS
    | orbita_assets.ACTIONS
    | orbita_stock.ACTIONS
    | orbita_bank.ACTIONS
)


def label(value: str) -> str:
    require(
        isinstance(value, str) and 0 < len(value.strip()) <= 1000, "Testo obbligatorio"
    )
    return value.strip()


def chart(seed: list, meta: dict) -> None:
    """Overlay changes on a freshly decoded seed, leaving historical hashes intact."""
    if meta.get("bank_relationships"):
        cfg = meta["ledger"]
        meta["ledger"] = dict(
            cfg, banks=list(dict.fromkeys([*cfg["banks"], *meta["bank_relationships"]]))
        )
    for code, spec in meta.get("accounts", {}).items():
        seed[1][code] = spec["name"]
        if spec["active"]:
            seed[3][code] = spec["name"]
        else:
            seed[3].pop(code, None)
        if spec["class"] == "CE" and code not in seed[5]:
            seed[5].append(code)


def guard(meta: dict, target: str) -> None:
    require(
        target not in meta.get("cashbook", {}).get("protected", {}),
        "Rettificare dalla banca",
    )
    require(
        target not in meta.get("stock", {}).get("vouchers", {}),
        "Rettificare dal magazzino",
    )
    require(
        target not in meta.get("fixed", {}).get("vouchers", {}),
        "Rettificare dal registro cespiti",
    )
    require(
        target not in meta.get("imu", {}).get("vouchers", {}), "Usare rettifica IMU"
    )
    require(
        target not in meta.get("links_by_voucher", {}),
        "Storno con partite collegate: rettificare prima le partite",
    )


def apply(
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
    """Validate against the posted journal inside Orbita's existing write transaction."""
    if action in ("trade_invoice", "trade_payment"):
        from .orbita_trade import apply_trade

        return apply_trade(
            seed, rows, meta, action, data, floor, append, actor, revision
        )
    if action in orbita_bank.ACTIONS:
        orbita_bank.apply(
            seed, rows, meta, action, data, floor, append, actor, revision
        )
        return
    if action in orbita_stock.ACTIONS:
        orbita_stock.apply(
            seed, rows, meta, action, data, floor, append, actor, revision
        )
        return
    if action in orbita_assets.ACTIONS:
        orbita_assets.apply(
            seed, rows, meta, action, data, floor, append, actor, revision
        )
        return
    if action in orbita_imu.ACTIONS:
        orbita_imu.apply(seed, rows, meta, action, data, floor, append, actor, revision)
        return
    if action == "account":
        code = label(data["code"])
        require(
            re.fullmatch("[A-Z0-9][A-Z0-9_]{0,19}", code) is not None, "Codice conto"
        )
        accounts = meta.setdefault("accounts", {})
        old = accounts.get(code)
        if not old and code in seed[1] and meta["ledger"].get("managed"):
            old = {"class": "CE" if code in seed[5] else "SP"}
        require(old or code not in seed[1], "Codice già utilizzato")
        kind = data["class"]
        require(
            kind in ("SP", "CE") and (not old or old["class"] == kind),
            "Classe non modificabile",
        )
        active = data.get("active", True)
        if not active:
            cfg = meta["ledger"]
            require(
                code
                not in [cfg["result"], *cfg["banks"], *cfg.get("mappings", {}).values()]
                and not sum(r[4] for r in rows if r[2] == code and r[10]),
                "Conto collegato o con saldo aperto",
            )
        require(
            type(active) is bool
            and (
                active
                or old
                and not any(r[2] == code and not r[10] for r in rows)
                and not any(
                    i["code"] == code and i["remaining"]
                    for i in meta.get("outstanding", {}).values()
                )
            ),
            "Bozze o partite aperte",
        )
        if "bank_relationship" in data:
            meta.setdefault("bank_relationships", {})[code] = data["bank_relationship"]
        accounts[code] = dict(
            name=label(data["name"]),
            active=active,
            reason=label(data["reason"]),
            revision=revision,
            **{"class": kind},
        )
        return
    if action == "case":
        key = label(data["id"])
        state = data["status"]
        require(state in ("open", "decision", "resolved"), "Stato non valido")
        history = meta.setdefault("cases", {}).setdefault(key, [])
        require(
            state != "resolved" or history and history[-1]["status"] == "open",
            "Questione non aperta",
        )
        refs = data.get("vouchers", [])
        require(
            isinstance(refs, list) and set(refs) <= {r[1] for r in rows if r[10]},
            "Protocollo non registrato",
        )
        history.append(
            dict(
                status=state,
                owner=label(data["owner"]),
                text=label(data["text"]),
                source=label(data["source"]),
                date=day(data["date"]),
                vouchers=refs,
                actor=actor,
                revision=revision,
            )
        )
        return
    index = {}
    reversed_ids = set()
    for row in rows:
        if row[10]:
            index.setdefault(row[1], []).append(row)
        if len(row) > 11 and row[11].get("reverses"):
            reversed_ids.add(row[11]["reverses"])
    tracker = meta.setdefault("outstanding", {})
    links = meta.setdefault("links_by_voucher", {})
    for entry in data["entries"]:
        if action == "journal":
            writable(meta, entry["date"])
            voucher = []
            append(voucher, [entry["date"], entry["lines"]], seed[3], floor)
            floor = voucher[-1][6]
            for row in voucher:
                row[10] = True
            if data.get("rent"):
                voucher[0].append({"rent": data["rent"]})
            rows.extend(voucher)
            ref = voucher[0][1]
            index[ref] = voucher
        else:
            ref = entry["voucher"]
            voucher = index[ref]
            writable(meta, voucher[0][0])
            require(
                ref not in reversed_ids
                and len(voucher[0]) == 11
                and not voucher[0][7].startswith("Storno"),
                f"Operazione non disponibile {ref} {len(voucher[0])}",
            )
        if not entry.get("parts") and not entry.get("open"):
            require(action == "journal", "Partite mancanti")
            continue
        require(ref not in links, "Protocollo già collegato")
        when = voucher[0][0]
        available = Counter()
        for r in voucher:
            available[r[2]] += r[4]

        def consume(code: str, value: int) -> None:
            require(
                type(value) is int
                and value * available[code] > 0
                and abs(value) <= abs(available[code]),
                "Quota non coperta dal protocollo",
            )
            available[code] -= value

        for key, amount in entry.get("parts", []):
            require(type(amount) is int and amount > 0, "Quota non valida")
            if key.startswith("annual/"):
                _, year, position = key.split("/")
                require(
                    str(int(position)) == position
                    and int(position) >= 0
                    and int(year) + 1 == fiscal(meta["ledger"], when),
                    "Indice o esercizio non valido",
                )
                code, site, desc, due, bank, value = meta["annual"][year]["items"][
                    int(position)
                ]
                paid = meta.setdefault("settlements", {}).setdefault(year, {})
                require(
                    paid.get(position, 0) + amount <= abs(value), "Partita già regolata"
                )
                paid[position] = paid.get(position, 0) + amount
                if any(r[2] in meta["ledger"]["banks"] for r in voucher):
                    require(
                        any(r[2] == bank for r in voucher), "Conto bancario diverso"
                    )
            else:
                item = tracker[key]
                code = item["code"]
                value = item["remaining"]
                require(
                    item["date"] <= when and abs(value) >= amount,
                    "Data o residuo non valido",
                )
                item["remaining"] += -amount if value > 0 else amount
            consume(code, -amount if value > 0 else amount)
        for key, code, value, due in entry.get("open", []):
            require(
                key == label(key)
                and key not in tracker
                and not key.startswith("annual/"),
                "Identificativo già utilizzato",
            )
            consume(code, value)
            tracker[key] = dict(
                code=code,
                amount=value,
                remaining=value,
                date=when,
                due=day(due) if due else None,
                voucher=ref,
            )
        links[ref] = dict(
            source=label(entry["source"]),
            date=when,
            parts=entry.get("parts", []),
            opened=entry.get("open", []),
        )
