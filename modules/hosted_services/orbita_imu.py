"""Local IMU register and settlement journal. One municipality/year per assessment."""

from __future__ import annotations

import calendar
import re
from datetime import date, timedelta
from fractions import Fraction
from html import escape
from typing import Any

from .orbita_books import writable
from .orbita_history import require

__all__ = ["ACTIONS", "apply", "calculate_imu", "statement"]
ACTIONS = {
    "imu_property",
    "imu_rule",
    "imu_assess",
    "imu_accrue",
    "imu_payment",
    "imu_void",
}
VERSION = "IT-C1-direct/1.0"
Record = dict[str, Any]


def text(value: str) -> str:
    require(
        isinstance(value, str) and 0 < len(value.strip()) <= 300, "Testo IMU mancante"
    )
    return value.strip()


def integer(value: int, low: int, high: int) -> int:
    require(type(value) is int and low <= value <= high, "Intero IMU fuori intervallo")
    return value


def stamp(value: str) -> date:
    dt = date.fromisoformat(value)
    require(dt.isoformat() == value, "Data ISO richiesta")
    return dt


def code(value: str) -> str:
    require(bool(re.fullmatch("[A-Z][0-9]{3}", value)), "Codice comune")
    return value


def due(year: int, month: int) -> str:
    """Weekends only. Special statutory deferrals require separate review."""
    d = date(year, month, 16)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d.isoformat()


def rounded(amount: Fraction, unit: int = 1) -> int:
    """Half up on non-negative rational amounts expressed in cents."""
    return int(amount / unit + Fraction(1, 2)) * unit


def months(p: Record, year: int) -> list[int]:
    """Inclusive acquisition, exclusive transfer. Equal halves go to buyer."""
    start = stamp(p["acquired"])
    stop = stamp(p["transferred"]) if p.get("transferred") else date.max
    require(start < stop, "Intervallo di possesso")
    result = []
    for m in range(1, 13):
        days = calendar.monthrange(year, m)[1]
        first = date(year, m, 1)
        count = (min(stop, first + timedelta(days=days)) - max(start, first)).days
        if 2 * count > days or (
            2 * count == days
            and first <= start < stop
            and start.month == m
            and start.year == year
        ):
            result.append(m)
    return result


def validate(p: Record) -> None:
    require(
        p["category"] == "C/1" and p["use"] == "direct_commercial",
        "Solo C/1 commerciale diretto",
    )
    code(p["municipality"])
    for k in ("id", "site", "parcel", "source", "address"):
        text(p[k])
    require(bool(re.fullmatch("[A-Z0-9_-]{1,32}", p["site"])), "Sede")
    integer(p["income_cents"], 1, 10**11)
    integer(p["share_bp"], 1, 10000)
    months(p, stamp(p["acquired"]).year)


def rule_check(rule: Record) -> None:
    code(rule["municipality"])
    integer(rule["year"], 2021, 9998)
    require(rule["status"] in ("simulation", "verified"), "Qualifica aliquota")
    for prefix in ("previous", "current"):
        integer(rule[prefix + "_ppm"], 0, 11400)
        text(rule[prefix + "_source"])
    text(rule["basis"])
    integer(rule["minimum_cents"], 0, 1000000)


def calculate_imu(properties: list[Record], rule: Record) -> Record:
    """Compute aggregate municipal tax, immutable inputs and cumulative cents."""
    rule_check(rule)
    year = rule["year"]
    details = []
    parcels: set[str] = set()
    weights = [Fraction(0) for _ in range(12)]
    for p in properties:
        validate(p)
        if p["municipality"] != rule["municipality"]:
            continue
        active = months(p, year)
        if not active:
            continue
        parcel = p["parcel"].strip().upper()
        require(parcel not in parcels, "Identificativo catastale duplicato")
        parcels.add(parcel)
        base = Fraction(p["income_cents"] * 105 * 55, 100)
        annual_basis = base * Fraction(p["share_bp"], 10000)
        for m in active:
            weights[m - 1] += annual_basis / 12
        details.append(
            dict(
                property=p,
                months=active,
                base_cents=rounded(base),
                gross_cents=rounded(
                    annual_basis * len(active) * rule["current_ppm"] / 12000000
                ),
            )
        )
    require(bool(details), "Nessun immobile imponibile")
    gross = [v * rule["current_ppm"] / 1000000 for v in weights]
    advance = rounded(
        sum(weights[:6], Fraction(0)) * rule["previous_ppm"] / 1000000, 100
    )
    total = rounded(sum(gross, Fraction(0)), 100)
    if total < rule["minimum_cents"]:
        total = 0
    if advance * 2 < rule["minimum_cents"]:
        advance = 0
    cumulative = [
        rounded(sum(gross[:m], Fraction(0))) if total else 0 for m in range(1, 13)
    ]
    cumulative[11] = total
    return dict(
        version=VERSION,
        rule=rule,
        details=details,
        annual=total,
        advance=advance,
        balance=total - advance,
        cumulative=cumulative,
        code="3918",
        due=[due(year, 6), due(year, 12)],
    )


def apply(
    seed: list,
    rows: list,
    meta: Record,
    action: str,
    data: Record,
    floor: int,
    append: Any,
    actor: str,
    revision: int,
) -> None:
    """Called inside Orbita's offline workspace transaction."""
    mapping = meta["ledger"].get("mappings", {})
    expense = mapping.get("imu_cost", "IMU")
    payable = mapping.get("imu_payable", "DIMU")
    state = meta.setdefault(
        "imu", dict(properties={}, rules={}, periods={}, bank_refs={})
    )
    audit = dict(actor=actor, revision=revision)
    city = code(data["municipality"])
    if action == "imu_property":
        validate(data)
        pid = data["id"]
        history = state["properties"].setdefault(pid, [])
        require(
            not history
            or (history[-1]["municipality"], history[-1]["parcel"])
            == (city, data["parcel"]),
            "Identità immobile immutabile",
        )
        require(
            all(
                k == pid
                or (h[-1]["municipality"], h[-1]["parcel"].strip().upper())
                != (city, data["parcel"].strip().upper())
                for k, h in state["properties"].items()
            ),
            "Immobile già presente",
        )
        history.append({**data, **audit})
        return
    year = integer(data["year"], 2021, 9998)
    key = f"{city}/{year}"
    rules = state["rules"].setdefault(key, [])
    if action == "imu_rule":
        rule_check(data)
        rules.append({**data, **audit})
        return
    require(bool(rules), "Aliquote mancanti")
    period = state["periods"].setdefault(
        key, dict(assessments=[], entries=[], payments=[])
    )
    versions = period["assessments"]
    props = [h[-1] for h in state["properties"].values()]
    calculation = calculate_imu(props, rules[-1])
    if action == "imu_assess":
        versions.append(dict(calculation=calculation, **audit))
        return
    require(
        bool(versions) and versions[-1]["calculation"] == calculation,
        "Ricalcolare IMU dopo le variazioni",
    )
    audit["assessment"] = versions[-1]["revision"]
    require(
        expense in seed[5]
        and payable not in seed[5]
        and {expense, payable} <= set(seed[3]),
        "Configurare IMU CE e DIMU SP",
    )
    sites = {d["property"]["site"] for d in calculation["details"]}
    site = next(iter(sites)) if len(sites) == 1 else "HQ"
    existing = data.get("existing", {})
    require(isinstance(existing, dict), "Riferimenti contabili per data")
    adopted = set()

    def post(dt: str, dr: str, cr: str, value: int, description: str) -> str:
        nonlocal floor
        writable(meta, dt)
        note = f"{site} | IMU {key} {description}"
        if dt in existing:
            ref = existing[dt]
            matches = [row for row in rows if row[1] == ref]
            require(
                ref not in state.get("vouchers", {})
                and ref not in meta.get("links_by_voucher", {}),
                "Protocollo già utilizzato",
            )
            require(
                len(matches) == 2
                and all(
                    row[10] and row[0] == dt and row[3].startswith(site + " |")
                    for row in matches
                ),
                "Sede, data o stato non coerenti",
            )
            require(
                sorted((r[2], r[4]) for r in matches)
                == sorted([(dr, value), (cr, -value)]),
                "Scrittura diversa dal calcolo",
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
            adopted.add(dt)
            state.setdefault("vouchers", {})[ref] = key
            return ref
        require(
            not any(
                r[0] == dt
                and r[10]
                and r[2] == dr
                and r[4] == value
                and r[3].startswith(site + " |")
                and r[1] not in state.get("vouchers", {})
                for r in rows
            ),
            "Verificare possibile duplicato e indicare il protocollo esistente",
        )
        voucher: list = []
        append(voucher, [dt, [[dr, note, value], [cr, note, -value]]], seed[3], floor)
        for row in voucher:
            row[10] = True
        rows.extend(voucher)
        floor = voucher[-1][6]
        ref = voucher[0][1]
        state.setdefault("vouchers", {})[ref] = key
        return ref

    if action == "imu_accrue":
        end = integer(data["through"], 1, 12)
        entries = period["entries"]
        last = entries[-1]["month"] if entries else 0
        require(end >= last, "Periodo già superato")
        booked = sum(x["amount"] for x in entries)
        for m in range(max(1, last), end + 1):
            amount = calculation["cumulative"][m - 1] - booked
            if amount:
                dt = date(year, m, calendar.monthrange(year, m)[1]).isoformat()
                ref = post(dt, expense, payable, amount, f"competenza {m:02}")
                entries.append(
                    dict(month=m, date=dt, amount=amount, voucher=ref, **audit)
                )
                booked += amount
        require(adopted == set(existing), "Protocolli non utilizzati")
        return
    payments = period["payments"]
    dt = data["date"]
    require(stamp(dt).year >= year, "Data di versamento")
    bank = data["bank"]
    require(bank in meta["ledger"]["banks"], "Conto bancario")
    bank_id = text(data["bank_id"])
    unique = bank + "/" + bank_id
    require(unique not in state["bank_refs"], "Movimento già contabilizzato")
    source = text(data["source"])
    if action == "imu_void":
        old = next((x for x in payments if x["voucher"] == data["target"]), None)
        require(
            old is not None
            and old["amount"] > 0
            and old["bank"] == bank
            and dt >= old["date"]
            and not any(x.get("target") == old["voucher"] for x in payments),
            "Storno non disponibile",
        )
        value = -old["amount"]
        audit["target"] = old["voucher"]
        part = old["part"]
    else:
        part = data["part"]
        require(part in ("advance", "balance"), "Rata")
        value = integer(data["amount"], 1, 10**11)
        paid = sum(x["amount"] for x in payments)
        require(
            value + paid <= calculation["annual"]
            and (
                part != "advance"
                or value + sum(x["amount"] for x in payments if x["part"] == "advance")
                <= calculation["advance"]
            ),
            "Pagamento superiore al dovuto",
        )
    ref = post(dt, payable, bank, value, f"{part} 3918 {bank_id}")
    require(adopted == set(existing), "Protocollo non utilizzato")
    payments.append(
        dict(
            date=dt,
            part=part,
            amount=value,
            bank=bank,
            bank_id=bank_id,
            source=source,
            voucher=ref,
            **audit,
        )
    )
    state["bank_refs"][unique] = ref


def statement(meta: Record, city: str, year: int) -> str:
    """Self-contained HTML from persisted assessments, vouchers and inputs."""
    import json

    key = f"{code(city)}/{year}"
    state = meta["imu"]
    period = state["periods"][key]
    assessment = period["assessments"][-1]
    calc = assessment["calculation"]
    rule = calc["rule"]
    current = calculate_imu(
        [v[-1] for v in state["properties"].values()], state["rules"][key][-1]
    )
    require(current == calc, "Valutazione superata, ricalcolare")

    def eur(cents: int) -> str:
        return (
            ("−" if cents < 0 else "")
            + "€ "
            + format(abs(cents) // 100, ",").replace(",", ".")
            + f",{abs(cents)%100:02}"
        )

    def table(labels: str, values: list) -> str:
        return (
            "<div><table><tr>"
            + "".join("<th>" + escape(t) + "</th>" for t in labels.split("|"))
            + "</tr>"
            + "".join(
                "<tr>"
                + "".join("<td>" + escape(str(v)) + "</td>" for v in row)
                + "</tr>"
                for row in values
            )
            + "</table></div>"
        )

    paid = sum(p["amount"] for p in period["payments"])
    advance = sum(p["amount"] for p in period["payments"] if p["part"] == "advance")
    cost = sum(e["amount"] for e in period["entries"])
    title = escape(meta["ledger"]["name"])
    h = [
        '<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Orbita · IMU</title><style>body{font:16px/1.55 system-ui;color:#12324c;max-width:1060px;margin:3% auto;padding:18px}h1,h2{line-height:1.2}h2{font-size:20px;margin-top:32px}div{overflow:auto}table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:9px;border-bottom:1px solid #cedee8;font-variant-numeric:tabular-nums;white-space:nowrap}th,small{color:#12618b}p,pre{overflow-wrap:anywhere;white-space:pre-wrap}details{margin-top:20px}summary{cursor:pointer}@media print{body{font-size:10px}td,th{white-space:normal;padding:4px}}</style><body>',
        f'<small>ORBITA　 /　 {escape(VERSION)}　 /　 REV. {assessment["revision"]}</small><h1>{title} · IMU {year}</h1>',
        f"<p>Comune {escape(city)} · F24 3918 · "
        + (
            "Simulazione, nessun invio"
            if rule["status"] == "simulation"
            else "Aliquote dichiarate verificate dall’operatore"
        )
        + "</p>",
        "<h2>Registro immobili e calcolo</h2><p>Rendita × 1,05 × 55 × quota × mesi / 12 × aliquota. Arrotondamento in euro sul totale comunale. Quote mensili in centesimi con conguaglio finale.</p>",
    ]
    props = []
    for d in calc["details"]:
        p = d["property"]
        props.append(
            [
                p["id"],
                p["site"],
                p["category"],
                eur(p["income_cents"]),
                eur(d["base_cents"]),
                f'{p["share_bp"]/100:g}%',
                len(d["months"]),
                eur(d["gross_cents"]),
            ]
        )
        h.append(
            "<p>"
            + escape(
                f'{p["id"]} · {p["address"]} · {p["parcel"]} · dal {p["acquired"]} · {p["source"]}'
            )
            + "</p>"
        )
    h.append(
        table("Immobile|Sede|Cat.|Rendita|Base intera|Quota|Mesi|Imposta lorda", props)
    )
    h.append("<p>" + escape(rule["basis"]) + "</p>")
    for k, n in [("previous", "Acconto"), ("current", "Anno")]:
        h.append(
            f'<p>{n} · {rule[k+"_ppm"]/10000:g}% · {escape(rule[k+"_source"])}</p>'
        )
    h.append(
        table(
            "Scadenza|Rata|Previsto|Regolato|Differenza",
            [
                [
                    calc["due"][0],
                    "Acconto",
                    eur(calc["advance"]),
                    eur(advance),
                    eur(calc["advance"] - advance),
                ],
                [
                    calc["due"][1],
                    "Saldo",
                    eur(calc["balance"]),
                    eur(paid - advance),
                    eur(calc["balance"] - paid + advance),
                ],
            ],
        )
    )
    h.append(
        f'<p><b>IMU annua {eur(calc["annual"])} · Versamenti netti {eur(paid)} · Residuo annuo {eur(calc["annual"]-paid)}</b></p><p>Costo rilevato {eur(cost)} · Saldo contabile DIMU a debito {eur(cost-paid)}. Gli importi negativi richiedono verifica del credito.</p>'
    )
    h.append(
        "<h2>Movimenti di competenza</h2>"
        + table(
            "Data|Protocollo|Costo|Revisione",
            [
                [x["date"], x["voucher"], eur(x["amount"]), x["revision"]]
                for x in period["entries"]
            ],
        )
    )
    h.append(
        "<h2>Pagamenti e storni</h2>"
        + table(
            "Data|Protocollo|Conto|Movimento|Importo|Fonte",
            [
                [
                    x["date"],
                    x["voucher"],
                    x["bank"],
                    x["bank_id"],
                    eur(x["amount"]),
                    x["source"],
                ]
                for x in period["payments"]
            ],
        )
    )
    h.append(
        "<details><summary>Storico dei calcoli, operatori e fonti · importi in centesimi</summary><pre>"
        + escape(json.dumps(period, ensure_ascii=False, indent=2))
        + "</pre></details></body></html>"
    )
    return "".join(h)
