"""Monthly company weighted average. Evidence and classification come from the operator."""

from __future__ import annotations
import calendar
from collections import Counter, defaultdict
from datetime import date
from fractions import Fraction
from html import escape
import json, re
from typing import Any
from .orbita_books import writable
from .orbita_history import require

__all__ = ["ACTIONS", "calculate", "apply", "statement"]
ACTIONS = {"stock_invoice", "stock_rebate", "stock_review", "stock_close"}
D = dict[str, Any]


def num(v: int, low: int = 0) -> int:
    require(type(v) is int and low <= v < 10**12, "Quantità o centesimi non validi")
    return v


def tag(s: str) -> str:
    require(
        isinstance(s, str) and bool(re.fullmatch(r"[A-Za-z0-9_.-]{1,50}", s)),
        "Codice non valido",
    )
    return s


def rounded(x: Fraction) -> int:
    return (2 * x.numerator + x.denominator) // (2 * x.denominator)


def calculate(d: D, docs: list[D]) -> D:
    """Allocate rounded cumulative costs so every cent is conserved within a SKU."""
    cells = {}
    for site, sku, unit, q, c in d["opening"]:
        key = tag(site), tag(sku)
        require(
            key not in cells and (q or not c), "Apertura duplicata o priva di quantità"
        )
        cells[key] = dict(
            site=site,
            sku=sku,
            unit=tag(unit),
            start=num(q),
            opening=num(c),
            received=0,
            purchases=0,
            rebate=0,
            transfer=0,
            sales=0,
            staff=0,
            waste=0,
        )
    require(bool(cells), "Apertura mancante")
    for doc in docs:
        for sku, q, c in doc["lines"]:
            a = cells[doc["site"], sku]
            if doc["kind"] == "stock_invoice":
                a["received"] += num(q, 1)
                a["purchases"] += num(c, 1)
            else:
                a["rebate"] += num(c, 1)
    seen = set()
    for row in d["moves"]:
        ref, kind, site, item, q, other = row
        require(
            tag(ref) not in seen and kind in ("sales", "staff", "waste", "transfer"),
            "Movimento duplicato o causale",
        )
        seen.add(ref)
        num(q, 1)
        if kind in ("sales", "staff"):
            recipe = d["recipes"][item]
            require(bool(recipe), "Ricetta vuota")
            for sku, amount in recipe.items():
                cells[site, sku][kind] += num(amount, 1) * q
        elif kind == "transfer":
            require(site != other, "Giro interno")
            cells[site, item]["transfer"] -= q
            cells[other, item]["transfer"] += q
        else:
            cells[site, item]["waste"] += q
    for site, sku, q in d["counts"]:
        a = cells[site, sku]
        require("count" not in a, "Conta duplicata")
        a["count"] = num(q)
    groups = defaultdict(list)
    for key in sorted(cells):
        a = cells[key]
        require("count" in a, "Conta incompleta")
        a["expected"] = (
            a["start"]
            + a["received"]
            + a["transfer"]
            - a["sales"]
            - a["staff"]
            - a["waste"]
        )
        a["gap"] = a["count"] - a["expected"]
        groups[a["sku"]].append(a)
    for group in groups.values():
        require(len({a["unit"] for a in group}) == 1, "Unità incoerenti")
        units = sum(a["start"] + a["received"] for a in group)
        gross = sum(a["opening"] + a["purchases"] - a["rebate"] for a in group)
        require(
            gross >= 0 and (units or not any(a["count"] for a in group)),
            "Valore non determinabile",
        )
        price = Fraction(gross, units or 1)
        total = 0
        for key, out in (
            ("count", "closing"),
            ("sales", "sold_cost"),
            ("staff", "staff_cost"),
            ("waste", "waste_cost"),
            ("gap", "variance"),
        ):
            for a in group:
                a["pool"] = [gross, units]
                delta = a[key] * (-1 if key == "gap" else 1)
                a[out] = rounded((total + delta) * price) - rounded(total * price)
                total += delta
        require(total == units, "Quadratura quantità")
    totals = {}
    for a in cells.values():
        a["usage"] = a["sold_cost"] + a["staff_cost"] + a["waste_cost"] + a["variance"]
        a["allocation"] = (
            a["usage"] + a["closing"] - a["opening"] - a["purchases"] + a["rebate"]
        )
        t = totals.setdefault(a["site"], Counter())
        for k in (
            "opening",
            "purchases",
            "rebate",
            "closing",
            "usage",
            "allocation",
            "sold_cost",
            "staff_cost",
            "waste_cost",
            "variance",
        ):
            t[k] += a[k]
    require(sum(t["allocation"] for t in totals.values()) == 0, "Quadratura costi")
    return dict(cells=list(cells.values()), sites=dict(totals))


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
    """Post invoice, rebate or month-end deltas atomically with the stock version."""
    from . import orbita_continuity as engine

    mapping = meta["ledger"].get("mappings", {})
    stock_code = mapping.get("inventory", "MG")
    variation = mapping.get("variation", "VR")
    purchase = mapping.get("purchase", "AC")
    dt = d["date"]
    writable(meta, dt)
    when = date.fromisoformat(dt)
    period = dt[:7]
    state = meta.setdefault("stock", dict(periods={}, vouchers={}, documents={}))
    periods = state["periods"]
    require(not periods or period >= max(periods), "Esiste un periodo successivo")
    previous = max((k for k in periods if k < period), default=None)
    if previous:
        prev = periods[previous]
        require(
            prev.get("posted")
            and not prev["pending"]
            and date.fromisoformat(previous + "-01")
            .replace(day=calendar.monthrange(*map(int, previous.split("-")))[1])
            .toordinal()
            + 1
            == when.replace(day=1).toordinal(),
            "Periodo precedente non chiuso o non consecutivo",
        )
    p = periods.setdefault(period, dict(docs=[], versions=[], pending=True))
    require(isinstance(d["source"], str) and d["source"].strip(), "Fonte obbligatoria")

    def journal(entries: list) -> list:
        if not entries:
            return []
        n = len(rows)
        engine.apply(
            seed,
            rows,
            meta,
            "journal",
            {"entries": entries},
            floor,
            append,
            actor,
            revision,
        )
        refs = list(dict.fromkeys(r[1] for r in rows[n:]))
        state["vouchers"].update(dict.fromkeys(refs, period))
        return refs

    if action in ("stock_invoice", "stock_rebate"):
        ref = tag(d["ref"])
        site = tag(d["site"])
        require(
            ref not in state["documents"] and d["lines"], "Documento duplicato o vuoto"
        )
        account = d["counter"]
        require(
            account in seed[3] and account not in seed[5] and account != stock_code,
            "Contropartita patrimoniale",
        )
        rebate = action == "stock_rebate"
        if rebate:
            parent = (
                next(x for x in p["docs"] if x["ref"] == d["invoice"])
                if any(x["ref"] == d["invoice"] for x in p["docs"])
                else {}
            )
            require(
                parent
                and parent["kind"] == "stock_invoice"
                and parent["site"] == site
                and parent["date"] <= dt,
                "Fattura non coerente",
            )
        total = 0
        used = set()
        for sku, q, c in d["lines"]:
            require(tag(sku) not in used, "Aggregare per articolo")
            used.add(sku)
            if rebate:
                prior = sum(
                    v
                    for x in p["docs"]
                    if x.get("invoice") == parent["ref"]
                    for s, _, v in x["lines"]
                    if s == sku
                )
                require(
                    num(q) == 0
                    and prior + c <= sum(v for s, _, v in parent["lines"] if s == sku),
                    "Premio oltre acquisto",
                )
            else:
                num(q, 1)
            total += num(c, 1)
        value = -total if rebate else total
        note = f"{site} | {ref} | {d['source']}"
        entry = dict(
            date=dt,
            source=d["source"],
            lines=[[purchase, note, value], [account, note, -value]],
            open=[["stock/" + ref, account, -value, d.get("due")]],
        )
        refs = journal([entry])
        state["documents"][ref] = refs[0]
        p["docs"].append(
            dict(
                kind=action,
                site=site,
                ref=ref,
                invoice=d["invoice"] if rebate else None,
                date=dt,
                lines=d["lines"],
                source=d["source"],
                voucher=refs[0],
                revision=revision,
                actor=actor,
            )
        )
        p["pending"] = True
        return
    require(
        when.day == calendar.monthrange(when.year, when.month)[1]
        and d["reason"].strip(),
        "Fine mese e motivazione richieste",
    )
    calc = calculate(d, p["docs"])
    if previous:
        require(
            sorted(d["opening"])
            == sorted(
                [
                    [x["site"], x["sku"], x["unit"], x["count"], x["closing"]]
                    for x in prev["posted"]["result"]["cells"]
                ]
            ),
            "Riporto non coerente",
        )
    old = p.get("posted", {}).get("result", {}).get("sites", {})
    if p["versions"]:
        require(
            sorted(d["opening"]) == sorted(p["versions"][0]["input"]["opening"]),
            "Apertura già acquisita",
        )
    ledger = Counter()
    purchases = Counter()
    year = when.year
    for r in rows:
        if not r[10]:
            continue
        site = r[3].split(" |")[0]
        if r[2] == stock_code:
            if r[0] == f"{year-1}-12-31" and " | SP | " in r[3]:
                ledger[site] -= r[4]
            if str(year) <= r[0] <= dt:
                ledger[site] += r[4]
        if r[2] == purchase and r[0][:7] == period:
            purchases[site] += r[4]
    require(
        ledger
        == Counter(
            {
                s: old.get(s, t).get("closing", 0) if s in old else t["opening"]
                for s, t in calc["sites"].items()
            }
        ),
        "MG diverso dai libri",
    )
    require(
        purchases
        == Counter({s: t["purchases"] - t["rebate"] for s, t in calc["sites"].items()}),
        "AC diverso dai documenti",
    )
    entries = []
    if action == "stock_close":
        require(
            all(a["expected"] >= 0 for a in calc["cells"]), "Giacenza teorica negativa"
        )
        codes = d["accounts"]
        if old:
            require(codes == p["posted"]["input"]["accounts"], "Conti già movimentati")
        allocation = []
        for site, t in calc["sites"].items():
            before = old.get(site, Counter())
            note = f"{site} | Magazzino {period} | {revision}"
            lines = []
            change = t["closing"] - before.get("closing", t["opening"])
            if change:
                lines.append([stock_code, note, change])
            for key in ("staff_cost", "waste_cost", "variance"):
                code = codes[key]
                require(
                    code in seed[5] and code not in (purchase, variation),
                    "Conto economico distinto",
                )
                amount = t[key] - before.get(key, 0)
                if amount:
                    lines.append([code, note, amount])
            net = sum(x[2] for x in lines)
            if net:
                lines.append([variation, note, -net])
            if lines:
                entries.append(dict(date=dt, lines=lines))
            delta = t["allocation"] - before.get("allocation", 0)
            if delta:
                allocation.append([variation, note + " | Riparto CMP", delta])
        if allocation:
            entries.append(dict(date=dt, lines=allocation))
    version = dict(
        input=d,
        result=calc,
        action=action,
        revision=revision,
        actor=actor,
        vouchers=journal(entries),
        docs=[x["ref"] for x in p["docs"]],
    )
    p["versions"].append(version)
    p["pending"] = action != "stock_close"
    if not p["pending"]:
        p["posted"] = version


def statement(meta: D, period: str) -> str:
    """Portable reconciliation with raw sources, formulas and entry references."""
    p = meta["stock"]["periods"][period]
    v = p["versions"][-1]
    calc = v["result"]

    def money(x: int) -> str:
        return f"{x/100:,.2f}".translate(str.maketrans(",.", ".,"))

    def table(labels: str, rows: list) -> str:
        return (
            "<div><table><tr>"
            + "".join("<th>" + escape(s) + "</th>" for s in labels.split("|"))
            + "</tr>"
            + "".join(
                "<tr>"
                + "".join("<td>" + escape(str(s)) + "</td>" for s in row)
                + "</tr>"
                for row in rows
            )
            + "</table></div>"
        )

    head = """<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Orbita · Magazzino</title><style>body{font:16px/1.55 system-ui;color:#193652;width:94%;max-width:1260px;margin:4% auto}h1{font-size:clamp(30px,5vw,50px);letter-spacing:-.04em}h2{margin-top:2em}b,summary{color:#09588c}div{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}th,td{padding:9px;white-space:nowrap;text-align:right;border-bottom:1px solid #dae4eb}th:first-child,td:first-child{text-align:left}pre{white-space:pre-wrap;overflow-wrap:anywhere}summary{cursor:pointer}</style><body><b>ORBITA　 /　 MAGAZZINO　 /　 SIMULAZIONE</b>"""
    out = [
        head,
        f"<h1>Magazzino · {escape(period)}</h1>",
        f"<p>Revisione {v['revision']} · "
        + (
            "Provvisorio, verificare aggiornamenti"
            if p["pending"]
            else "Contabilizzato"
        )
        + "</p>",
        escape(v["input"]["reason"]),
    ]
    keys = "opening purchases rebate allocation closing usage sold_cost staff_cost waste_cost variance".split()
    sites = calc["sites"]
    total = {k: sum(t[k] for t in sites.values()) for k in keys}
    out.append(
        table(
            "Euro|Apertura|Acquisti|Premi|Riparto|Finali|Consumi|Venduto|Personale|Scarti|Ammanco (+)",
            [
                [s] + [money(t[k]) for k in keys]
                for s, t in [*sites.items(), ("Totale", total)]
            ],
        )
    )
    out.append(
        "<p>Consumi = apertura + acquisti − premi + riparto − finali. Il riparto compensa i trasferimenti e le differenze di prezzo tra sedi. Il venduto segue le ricette. Le altre causali restano separate.</p><h2>Controllo delle quantità</h2>"
    )
    out.append(
        table(
            "Sede|Articolo|Unità|Iniziali|Ricevuti|Trasferimenti|Ricette|Pasti|Scarti|Teorici|Contati|Differenza|Finali €|Ammanco €",
            [
                [
                    a[k]
                    for k in "site sku unit start received transfer sales staff waste expected count gap".split()
                ]
                + [money(a["closing"]), money(a["variance"])]
                for a in calc["cells"]
            ],
        )
    )
    out.append(
        "<h2>Costo medio ponderato aziendale</h2><p>Valore iniziale e acquisti netti divisi per le quantità disponibili. Arrotondamento al centesimo sui cumulati, con riparto per sede in ordine di codice.</p>"
    )
    pools = {a["sku"]: (a["unit"], *a["pool"]) for a in calc["cells"]}
    out.append(
        table(
            "Articolo|Valore €|Quantità|Unità|€/unità",
            [
                [s, money(x), q, u, f"{x/100/q:.8f}" if q else "—"]
                for s, (u, x, q) in pools.items()
            ],
        )
    )
    out.append("<h2>Documenti e revisioni</h2>")
    out.append(
        table(
            "Data|Documento|Sede|Fonte|Protocollo",
            [
                [d["date"], d["ref"], d["site"], d["source"], d["voucher"]]
                for d in p["docs"]
            ],
        )
    )
    for x in p["versions"]:
        out.append(
            "<p><b>"
            + str(x["revision"])
            + " · "
            + escape(x["action"])
            + "</b> "
            + escape(x["input"]["reason"])
            + "<br>"
            + escape(", ".join(x["vouchers"]))
            + "</p>"
        )
    return (
        "".join(out)
        + "<details><summary>Fonti, calcoli e versioni in centesimi</summary><pre>"
        + escape(json.dumps(p, ensure_ascii=False, indent=2))
        + "</pre></details></body></html>"
    )
