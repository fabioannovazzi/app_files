"""Monthly straight-line asset register for retained Orbita ledgers."""

from __future__ import annotations

import calendar
import json
from collections import Counter
from datetime import date
from html import escape
from typing import Any

from .orbita_books import day, writable
from .orbita_periods import bounds, fiscal
from .orbita_history import require

__all__ = ["ACTIONS", "apply", "schedule", "statement"]
ACTIONS = {
    "fa_attach",
    "fa_open",
    "fa_buy",
    "fa_charge",
    "fa_estimate",
    "fa_correct",
    "fa_sell",
}
Record = dict[str, Any]


def month(day: str) -> int:
    """Index the calendar month."""
    d = date.fromisoformat(day)
    return d.year * 12 + d.month - 1


def end(index: int) -> str:
    """Return the last day of an indexed month."""
    y, m = divmod(index, 12)
    return date(y, m + 1, calendar.monthrange(y, m + 1)[1]).isoformat()


def number(value: int, low: int = 0, high: int = 10**12 - 1) -> int:
    require(type(value) is int and low <= value <= high, "Importo o durata non validi")
    return value


def plan(start: int, cost: int, accumulated: int, life: int, residual: int) -> Record:
    """Anchor a new schedule at its opening carrying amount."""
    number(cost, 1)
    number(accumulated, 0, cost)
    number(residual, 0, cost - accumulated)
    number(life, 0 if cost == accumulated + residual else 1, 1200)
    return dict(
        start=start, cost=cost, opening=accumulated, life=life, residual=residual
    )


def schedule(p: Record) -> list[Record]:
    """Round cumulative depreciation half up in cents to avoid drift."""
    base = p["cost"] - p["opening"] - p["residual"]
    n = p["life"]
    previous = p["opening"]
    result = []
    for i in range(1, n + 1):
        total = p["opening"] + (2 * base * i + n) // (2 * n)
        result.append(
            dict(
                date=end(p["start"] + i - 1),
                amount=total - previous,
                fund=total,
                net=p["cost"] - total,
            )
        )
        previous = total
    return result


def _attach(register, rows, asset, data, revision):
    """Allocate existing journal lines. No journal writer is available here."""
    posted = [r for r in rows if r[10]]
    reversed_ids = {
        r[11]["reverses"]
        for r in posted
        if len(r) > 11 and isinstance(r[11], dict) and r[11].get("reverses")
    }
    by_line = {}
    by_voucher = {}
    for r in posted:
        key = str(r[6])
        by_line[key] = r if key not in by_line else None
        by_voucher.setdefault(r[1], []).append(r)
    allocations = register.setdefault("allocated", {})
    refs = register["vouchers"]
    # Several cards can share an allocated voucher, never a voucher generated
    # by fa_buy, fa_charge, disposal or opening import.
    linked = register.setdefault("linked", {})

    def voucher(ref):
        group = by_voucher.get(ref, [])
        require(
            group
            and ref not in reversed_ids
            and all(
                r[0] <= data["date"]
                and not (
                    len(r) > 11 and isinstance(r[11], dict) and r[11].get("reverses")
                )
                for r in group
            ),
            "Protocollo assente, futuro o stornato",
        )
        return group

    def take(line, code, amount):
        key = str(line)
        r = by_line.get(key)
        require(
            r and r[2] == code and r[4] * amount > 0,
            "Riga non univoca, conto o segno errato",
        )
        ref = r[1]
        voucher(ref)
        require(ref not in refs or ref in linked, "Protocollo già gestito dal registro")
        used = allocations.get(key, 0) + abs(amount)
        require(used <= abs(r[4]), "Importo già allocato o eccedente")
        allocations[key] = used
        linked[ref] = True
        refs.setdefault(ref, revision)
        if ref not in asset["refs"]:
            asset["refs"].append(ref)
        return r

    purchases = data["purchases"]
    require(isinstance(purchases, list) and purchases, "Indicare le righe di acquisto")
    cost = 0
    for part in purchases:
        amount = number(part["amount"], 1)
        r = take(part["line"], asset["account"], amount)
        require(r[0] <= asset["service"], "Acquisto successivo all'entrata in funzione")
        cost += amount
    require(cost == asset["cost"], "Costo non riconciliato")
    asset["purchases"] = purchases

    # Each allocation consumes both sides of an existing charge. A single
    # batch may cover several assets, but no cent may be assigned twice.
    charges = data["charges"]
    require(isinstance(charges, list), "Indicare le quote già registrate")
    actual = Counter()
    for part in charges:
        value = number(part["amount"], 1)
        dr = take(part["expense_line"], asset["expense"], value)
        cr = take(part["fund_line"], asset["fund"], -value)
        require(
            dr[:2] == cr[:2] and dr[0] >= asset["service"], "Quota non riconciliata"
        )
        actual[month(dr[0])] += value
    cutoff = month(data["date"])
    if data["date"] != end(cutoff):
        cutoff -= 1
    expected = {
        month(x["date"]): x["amount"]
        for x in schedule(asset["plans"][0])
        if x["date"] <= data["date"] and x["amount"]
    }
    require(
        dict(actual) == expected,
        "Quote contabilizzate diverse dal piano fino alla data indicata",
    )
    asset.update(charges=charges, through=cutoff, accumulated=sum(actual.values()))
    funding = data.get("financing", [])
    require(isinstance(funding, list), "Elenco finanziamenti non valido")
    for item in funding:
        require(
            isinstance(item["kind"], str) and item["kind"].strip(),
            "Specificare il finanziamento",
        )
        voucher(item["voucher"])
    asset["financing"] = funding


def apply(
    seed: list,
    rows: list,
    meta: Record,
    action: str,
    d: Record,
    floor: int,
    append: Any,
    actor: str,
    revision: int,
) -> None:
    """Run within Orbita's revision-checked transaction."""
    register = meta.setdefault("fixed", {"items": {}, "vouchers": {}, "events": []})
    items, refs = register["items"], register["vouchers"]
    dt = d["date"]
    writable(meta, dt)
    cursor = month(dt)
    for field in ("source", "reason"):
        require(isinstance(d[field], str) and d[field].strip(), field)
    event = dict(
        date=dt, revision=revision, actor=actor, action=action, inputs=d, lines=[]
    )
    register["events"].append(event)

    def post(
        a: Record, day: str, title: str, amounts: list, existing: str = ""
    ) -> None:
        nonlocal floor
        writable(meta, day)
        note = f"{a['site']} | {a['id']} | {title}"
        lines = [[k, note, v] for k, v in amounts if v]
        if not lines:
            return
        if existing:
            ref = existing
            match = [r for r in rows if r[1] == ref]
            require(
                ref not in refs
                and len(match) == 2
                and all(
                    r[10] and r[0] == day and r[3].startswith(a["site"] + " |")
                    for r in match
                )
                and sorted((r[2], r[4]) for r in match) == sorted(amounts),
                "Quota non riconciliata",
            )
            require(
                not any(
                    len(r) > 11
                    and isinstance(r[11], dict)
                    and r[11].get("reverses") == ref
                    for r in rows
                ),
                "Protocollo stornato",
            )
        else:
            batch: list = []
            append(batch, [day, lines], seed[3], floor)
            for r in batch:
                r[10] = True
            rows.extend(batch)
            floor, ref = batch[-1][6], batch[0][1]
        refs[ref] = revision
        event["lines"].append(dict(date=day, voucher=ref, amounts=amounts, title=title))
        a["refs"].append(ref)

    def create(spec: Record, start: int, opening: int) -> Record:
        key = spec["id"]
        day(spec["service"])
        require(
            all(
                isinstance(spec[k], str) and spec[k].strip()
                for k in ("id", "name", "site")
            ),
            "Identificare cespite, descrizione e sede",
        )
        require(
            key not in items,
            "Cespite duplicato",
        )
        codes = [spec[k] for k in ("account", "fund", "expense")]
        require(
            len(set(codes)) == 3
            and all(k in seed[3] for k in codes)
            and [k in seed[5] for k in codes] == [False, False, True],
            "Conti cespite",
        )
        p = plan(start, spec["cost"], opening, spec["life"], spec["residual"])
        require(
            not {"purchases", "charges", "financing"}.intersection(spec),
            "Usare i collegamenti del comando fa_attach",
        )
        a = dict(
            spec,
            plans=[p],
            accumulated=opening,
            through=start - 1,
            refs=[],
            last=dt,
            sold=None,
        )
        items[key] = a
        return a

    if action == "fa_open":
        cfg = meta.get("ledger", {})
        start = month(bounds(cfg, fiscal(cfg, dt))[0])
        require(
            dt == end(cursor)
            and d["assets"]
            and not any(e["action"] == "fa_open" for e in register["events"][:-1])
            and all(month(a["service"]) >= start for a in items.values()),
            "Apertura già acquisita o cespiti preesistenti",
        )
        closing = d["closing"]
        require(
            closing
            and closing not in refs
            and not any(
                len(r) > 11
                and isinstance(r[11], dict)
                and r[11].get("reverses") == closing
                for r in rows
            ),
            "Chiusura non disponibile",
        )
        actual: Counter = Counter()
        expected: Counter = Counter()
        groups: dict = {}
        for spec in d["assets"]:
            a = create(spec, start, spec["opening"])
            require(
                month(a["service"]) < start,
                "Entrata successiva all'apertura",
            )
            site = a["site"]
            expected[site, a["account"]] -= a["cost"]
            expected[site, a["fund"]] += a["opening"]
            part = sum(
                r["amount"] for r in schedule(a["plans"][0])[: cursor - start + 1]
            )
            a.update(through=cursor, accumulated=a["opening"] + part)
            if part:
                groups.setdefault((site, a["expense"], a["fund"]), []).append((a, part))
        for r in rows:
            if r[1] == closing and r[10] and r[0] == end(start - 1):
                actual[r[3].split(" |")[0], r[2]] += r[4]
        require(
            all(actual[k] == v for k, v in expected.items()),
            "Chiusura non riconciliata",
        )
        refs[closing] = revision
        register["opening_start"] = start
        for (site, expense, fund), parts in groups.items():
            total = sum(v for _, v in parts)
            ref = d["existing"][site + "/" + fund]
            require(bool(ref), "Protocollo obbligatorio")
            post(
                parts[0][0],
                dt,
                "Ripresa quote",
                [(expense, total), (fund, -total)],
                ref,
            )
            for a, _ in parts[1:]:
                a["refs"].append(ref)
        return

    if action == "fa_attach":
        spec = d["asset"]
        require(spec["service"] <= dt, "Cespite non ancora in funzione")
        require(
            month(spec["service"]) >= register.get("opening_start", 0),
            "Verificare la ripresa iniziale",
        )
        a = create(spec, month(spec["service"]), 0)
        _attach(register, rows, a, d, revision)
        return

    if action == "fa_buy":
        require(
            not any(str(r[6]) == str(d["line"]) for r in rows),
            "Riga contabile esistente. Utilizzare fa_attach senza ripetere l'acquisto",
        )
        a = create(d["asset"], month(d["asset"]["service"]), 0)
        require(
            a["service"] >= dt
            and d["counter"] not in seed[5]
            and d["counter"] not in (a["account"], a["fund"]),
            "Acquisto",
        )
        require(
            not any(
                e["action"] == "fa_buy" and e["inputs"]["line"] == d["line"]
                for e in register["events"][:-1]
            )
            and d["line"],
            "Riga già acquisita",
        )
        post(a, dt, "Acquisto", [(a["account"], a["cost"]), (d["counter"], -a["cost"])])
        return

    a = items[d["id"]]
    require(
        not a["sold"] and dt >= a["last"] and dt == end(cursor),
        "Data o cespite cessato",
    )
    p = a["plans"][-1]
    expense, fund = a["expense"], a["fund"]
    if action in ("fa_charge", "fa_sell"):
        require(cursor >= a["through"] and dt >= a["service"], "Periodo superato")
        for row in schedule(p):
            if a["through"] < month(row["date"]) <= cursor:
                v = row["amount"]
                post(a, row["date"], "Ammortamento", [(expense, v), (fund, -v)])
                a["accumulated"] += v
        a["through"] = cursor
        if action == "fa_sell":
            proceeds = number(d["proceeds"])
            delta = proceeds - a["cost"] + a["accumulated"]
            require(
                d["counter"] not in seed[5]
                and d["counter"] not in (a["account"], fund)
                and d["gain"] in seed[5]
                and d["loss"] in seed[5],
                "Conti cessione",
            )
            post(
                a,
                dt,
                "Cessione",
                [
                    (fund, a["accumulated"]),
                    (d["counter"], proceeds),
                    (a["account"], -a["cost"]),
                    (d["gain"] if delta >= 0 else d["loss"], -delta),
                ],
            )
            a["sold"] = dict(date=dt, proceeds=proceeds, result=delta)
    else:
        require(cursor == a["through"], "Completare prima le quote del mese")
        if action == "fa_estimate":
            new = plan(
                cursor + 1, a["cost"], a["accumulated"], d["life"], d["residual"]
            )
        else:
            require(
                action == "fa_correct"
                and cursor // 12 == p["start"] // 12
                and cursor >= p["start"],
                "Correzione limitata al piano corrente nell'esercizio aperto",
            )
            new = plan(p["start"], a["cost"], p["opening"], d["life"], d["residual"])
            target = p["opening"] + sum(
                x["amount"] for x in schedule(new)[: cursor - p["start"] + 1]
            )
            delta = target - a["accumulated"]
            post(a, dt, "Rettifica quote", [(expense, delta), (fund, -delta)])
            a["accumulated"] = target
        a["plans"].append(new)
        a.update(life=new["life"], residual=new["residual"])
    a["last"] = dt


def statement(meta: Record, balances=None, company="", as_of="") -> str:
    """Produce a standalone reconciliation and versioned calculation statement."""
    reg = meta.get("fixed", {"items": {}, "events": []})

    def eur(v: int) -> str:
        return f"{v/100:,.2f}".translate(str.maketrans(",.", ".,"))

    def table(head: str, data: list) -> str:
        return (
            "<div><table><thead><tr>"
            + "".join("<th>" + escape(k) + "</th>" for k in head.split("|"))
            + "</tr></thead><tbody>"
            + "".join(
                "<tr>"
                + "".join("<td>" + escape(str(x)) + "</td>" for x in row)
                + "</tr>"
                for row in data
            )
            + "</tbody></table></div>"
        )

    out = [
        """<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Orbita · Registro cespiti</title><style>body{font:16px/1.55 system-ui;color:#15304a;margin:4% auto;width:92%;max-width:1120px}h1{font-size:clamp(28px,5vw,48px);letter-spacing:-.04em}h2{margin-top:2em}div{overflow:auto}table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}th,td{text-align:left;white-space:nowrap;padding:9px;border-bottom:1px solid #dae4eb}th,summary{color:#09588c}details{padding:12px 0;border-bottom:1px solid #dae4eb}summary{cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>
<body><b>ORBITA　 /　 CESPITI</b><h1>Registro dei cespiti</h1>"""
    ]
    if company:
        out.append(
            "<p>"
            + escape(company)
            + " · Ultimo movimento "
            + escape(as_of or "—")
            + "</p>"
        )
    active = [a for a in reg["items"].values() if not a["sold"]]
    cost = sum(a["cost"] for a in active)
    fund = sum(a["accumulated"] for a in active)
    out.append(
        f"<p>{len(active)} posizioni attive · Costo € {eur(cost)} · Fondo € {eur(fund)} · <b>Netto € {eur(cost-fund)}</b></p>"
    )
    out.append(
        table(
            "Codice|Bene|Quote fino al|Costo €|Fondo €|Netto €|Protocolli",
            [
                [
                    a["id"],
                    a["name"],
                    (
                        "Non ammortizzabile"
                        if not a["life"]
                        and not a["sold"]
                        and a["residual"] == a["cost"]
                        else (
                            end(a["through"])
                            if a["through"] >= month(a["service"])
                            else "Nessuna quota"
                        )
                    ),
                    eur(a["cost"]),
                    eur(a["accumulated"]),
                    eur(a["cost"] - a["accumulated"]),
                    ", ".join(a["refs"]),
                ]
                for a in active
            ],
        )
    )
    if balances is not None:
        totals = Counter()
        for a in active:
            totals[a["account"]] += a["cost"]
            totals[a["fund"]] -= a["accumulated"]
        if totals:
            out.append(
                "<h2>Raccordo con il giornale</h2><p>Conti delle schede attive. Lo scarto può includere beni privi di scheda.</p>"
            )
            out.append(
                table(
                    "Conto|Schede €|Saldo contabile €|Scarto €",
                    [
                        [
                            k,
                            eur(v),
                            eur(balances.get(k, 0)),
                            eur(balances.get(k, 0) - v),
                        ]
                        for k, v in sorted(totals.items())
                    ],
                )
            )
    for a in reg["items"].values():
        if a.get("purchases"):
            out.append("<h2>Collegamenti · " + escape(a["id"]) + "</h2>")
            out.append(
                table(
                    "Riga acquisto|Importo allocato €",
                    [[p["line"], eur(p["amount"])] for p in a["purchases"]],
                )
            )
            if a["charges"]:
                out.append(
                    table(
                        "Riga costo|Riga fondo|Quota €",
                        [
                            [p["expense_line"], p["fund_line"], eur(p["amount"])]
                            for p in a["charges"]
                        ],
                    )
                )
            if a["financing"]:
                out.append(
                    table(
                        "Finanziamento|Protocollo",
                        [[f["kind"], f["voucher"]] for f in a["financing"]],
                    )
                )
        if a["sold"]:
            s = a["sold"]
            out.append(
                f'<h2>Cessione · {escape(a["id"])}</h2><p>{escape(s["date"])} · Corrispettivo € {eur(s["proceeds"])} · Netto € {eur(a["cost"]-a["accumulated"])} · Risultato € {eur(s["result"])}</p>'
            )
    out.append("<h2>Decisioni e scritture</h2>")
    for e in reg["events"]:
        d = e["inputs"]
        out.append(
            "<p><b>"
            + escape(e["date"] + " · " + d["source"])
            + "</b><br>"
            + escape(d["reason"])
            + "</p>"
        )
        if e["lines"]:
            out.append(
                table(
                    "Data|Protocollo|Operazione|Dare €|Avere €",
                    [
                        [x["date"], x["voucher"], x["title"]]
                        + [
                            ", ".join(
                                k + " " + eur(abs(v))
                                for k, v in x["amounts"]
                                if v * sign > 0
                            )
                            for sign in (1, -1)
                        ]
                        for x in e["lines"]
                    ],
                )
            )
    out.append(
        "<h2>Piani di calcolo</h2><p>Ogni versione mostra la proiezione integrale alla data della decisione. Le versioni superate e i mesi successivi alla cessione non generano ulteriori scritture. Quota mensile per differenza tra cumulati arrotondati al centesimo.</p>"
    )
    for a in reg["items"].values():
        for i, p in enumerate(a["plans"], 1):
            out.append(
                f'<details><summary>{escape(a["id"])} · piano {i} · {p["life"]} mesi · residuo € {eur(p["residual"])}</summary>'
            )
            out.append(
                table(
                    "Fine mese|Quota €|Fondo €|Netto €",
                    [
                        [r["date"], eur(r["amount"]), eur(r["fund"]), eur(r["net"])]
                        for r in schedule(p)
                    ],
                )
                if p["life"]
                else "Nessuna quota"
            )
            out.append("</details>")
    return (
        "".join(out)
        + "<details><summary>Registro completo in centesimi</summary><pre>"
        + escape(json.dumps(reg, ensure_ascii=False, indent=2))
        + "</pre></details></body></html>"
    )
