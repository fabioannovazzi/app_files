"""Read-only projections of a single authenticated snapshot. Signed integer cents."""

import json
import re
from html import unescape
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlencode

from .orbita_play import reference
from .orbita_periods import bounds, fiscal
from .orbita_balances import project, income_accounts

VIEWS = dict(
    bilancio="Bilancio di verifica",
    sp="Stato patrimoniale",
    ce="Conto economico",
    storia="La storia",
    contratti="Contratti",
    richieste="Richieste e decisioni",
    operazioni="Le operazioni",
    giornale="Libro giornale",
    mastrini="Mastrini",
    conti="Piano dei conti",
    partite="Partite aperte",
    iva="Registri IVA",
)
INPUT = {"IA", "2720005", "2720006", "2720007", "2720008"}
OUTPUT = {"IS", "5205045", "5205046", "5205047", "5205048"}
PARTIES = {
    "DF": "Fornitori",
    "4510": "Fornitori",
    "2310": "Clienti",
    "PO": "Crediti POS",
    "DL": "Crediti piattaforme",
}


def presentation(code, value, view, company):
    """Management statement groups. Contra accounts retain their sign."""
    if view == "ce":
        revenue = (
            code == "RI"
            if company == "napoli"
            else code.startswith(("58", "60", "64", "80", "87"))
        )
        return ("Ricavi e proventi", -value) if revenue else ("Costi e oneri", value)
    if code in {"CS", "UT", "RPN", "RS"} or code.startswith("35"):
        return "Patrimonio netto", -value
    if code in {"FA", "FAM"} or code.startswith("16"):
        return "Attività", value
    return ("Attività", value) if value > 0 else ("Passività", -value)


def amount(v):
    if v is None:
        return "—"
    return (
        ("−" if v < 0 else "")
        + f"{abs(v)//100:,}".replace(",", ".")
        + f",{abs(v)%100:02}"
    )


def date(d):
    return "/".join(d.split("-")[::-1]) if d else "—"


@lru_cache(maxsize=1)
def historical():
    return json.loads(Path(__file__).with_name("napoli_links.json").read_bytes())


@lru_cache(maxsize=1)
def published():
    """Index only the static, published examples, never execute embedded JS."""
    path = (
        Path(__file__).resolve().parents[2]
        / "static/shared/vera/galactic-apple-factory/index.html"
    )
    if not path.is_file():
        return {}, []
    html = path.read_text()
    try:
        records = json.JSONDecoder().raw_decode(html.split("const records=", 1)[1])[0]
        amounts = {
            key: sorted((k, dr - cr) for k, dr, cr, *_ in lines)
            for key, _, _, lines in records
        }
    except (ValueError, IndexError, TypeError):
        return {}, []
    episodes = []
    for block in html.split('<details class="episode" id="')[1:]:
        slug = block.split('"', 1)[0]
        block = block.split('<details class="topic"', 1)[0].split("</section>", 1)[0]
        match = re.search(r"<summary>(.*?)</summary>\s*<p>(.*?)</p>", block, re.S)
        if not match or not re.fullmatch(r"[a-zA-Z0-9_-]+", slug):
            continue
        title, text = [
            unescape(re.sub("<[^>]+>", " ", x)).strip() for x in match.groups()
        ]
        keys = [
            y + "-" + k
            for numbers, y in re.findall(
                'data-set="([^"]+)" data-year="([0-9]{4})"', block
            )
            for k in numbers.split(",")
        ]
        episodes.append((slug, title, text, keys))
    return amounts, episodes


def stories(groups):
    amounts, episodes = published()
    refs = {}
    for ref, g in groups.items():
        key = ref[:4] + "-" + str(g[0][1])
        if amounts.get(key) == sorted((r[2], r[4]) for r in g):
            refs[key] = ref
    by_ref = defaultdict(list)
    for slug, title, text, keys in episodes:
        matches = list(dict.fromkeys(refs[k] for k in keys if k in refs))
        for ref in matches:
            by_ref[ref].append(dict(slug=slug, title=title, text=text, refs=matches))
    return by_ref


def party(s, r):
    if len(r) > 9 and isinstance(s["people"], dict):
        return (
            s["people"].get("Cliente", {}).get(str(r[8]))
            or s["people"].get("Fornitore", {}).get(str(r[9]))
            or ""
        )
    return ""


def heading(s, group):
    r = group[0]
    p = next((party(s, x) for x in group if party(s, x)), "")
    return " · ".join(filter(None, [p, r[3].replace(" | ", " · ")]))


def topic(group):
    codes = {x[2] for x in group}
    text = group[0][3].lower()
    if any(
        i in text
        for i in (
            "apertura",
            "chiusura conti",
            "epilogo",
            "destinazione risultato",
            " | sp |",
            " | ut |",
        )
    ):
        return "Aperture e chiusure"
    if (
        codes & {"DP", "CC", "TF", "PE", "ON"}
        or "stipend" in text
        or any(c.startswith("72") for c in codes)
    ):
        return "Personale"
    if codes & {"IV", "TX", "DIMU", "IMU"} or "liquidazione iva" in text:
        return "IVA e imposte"
    if (
        codes & {"FA", "IM", "MG", "VR", "AM", "FAB", "RIS"}
        or "ammort" in text
        or any(c.startswith(("15", "16", "74")) for c in codes)
    ):
        return "Cespiti e competenza"
    if codes & (INPUT | OUTPUT | set(PARTIES)) or "fattura" in text:
        return "Acquisti e vendite"
    if codes & {"B1", "B2", "3205001", "M1", "M2"}:
        return "Banca e finanziamenti"
    return "Altre operazioni"


def tax(group, s, doc):
    codes = {r[2] for r in group}
    document = any(
        len(r) > 7 and ("Fattura" in str(r[7]) or "Nota di credito" in str(r[7]))
        for r in group
    )
    if not codes & (INPUT | OUTPUT) and not document:
        return
    if s["company"] == "galactic" and not document and not codes & {"4510", "2310"}:
        return
    text = group[0][3].lower()
    if not (codes & {"DF", "RI", "4510", "2310"}) and any(
        t in text
        for t in (
            "liquidaz",
            "apertura",
            "chiusura conti",
            " | sp |",
            "epilogo",
            "giroconto iva",
        )
    ):
        return
    if text.endswith((" | ap | apertura", " | sp | chiusura")):
        return
    purchase = "4510" in codes or "DF" in codes or bool(codes & INPUT)
    dr = sum(r[4] for r in group if r[2] in INPUT)
    cr = -sum(r[4] for r in group if r[2] in OUTPUT)
    base = doc.get("imponibile", doc.get("commissioni"))
    if base is None:
        if codes & {"2310", "DF", "4510"}:
            base = (1 if purchase else -1) * sum(
                r[4]
                for r in group
                if r[2] not in INPUT | OUTPUT | {"2310", "DF", "4510"}
            )
        elif "RI" in codes:
            base = -sum(r[4] for r in group if r[2] == "RI")
    kind = "Acquisti" if purchase else ("Corrispettivi" if "RI" in codes else "Vendite")
    keys = ", ".join(sorted({str(r[5]) for r in group if len(r) > 5 and r[5]}))
    return (
        kind,
        keys
        or (str(doc["aliquota_percento"]) + "%" if "aliquota_percento" in doc else ""),
        base,
        dr,
        cr,
    )


def outstanding(s, groups, docs, cut, related=None):
    """Apply documented links only. Show unresolved differences against control accounts."""
    bynum = {g[0][1]: ref for ref, g in groups.items()}

    def connect(a, b):
        if related is not None and a in groups and b in groups and a != b:
            related[a].add(b)
            related[b].add(a)

    items = []
    if s["meta"].get("ledger", {}).get("managed") and not s["meta"]["ledger"].get(
        "template"
    ):
        for key, item in s["meta"].get("outstanding", {}).items():
            if item["date"] > cut:
                continue
            ref = bynum.get(item["voucher"])
            left = item["amount"]
            for voucher, link in s["meta"].get("links_by_voucher", {}).items():
                if link["date"] > cut:
                    continue
                for target, v in link.get("parts", []):
                    if target == key:
                        left += -v if item["amount"] > 0 else v
                        connect(ref, bynum.get(voucher))
            items.append(
                (
                    ref,
                    item["code"],
                    item.get("document_no", key),
                    item.get("due") or "",
                    item["amount"],
                    left,
                )
            )
        return items
    if s["company"] == "napoli":
        archive = historical()
        if archive["seed"] == s["seed"]:
            for num, code, v, due, no, parts, remaining in archive["items"]:
                ref = bynum.get(num)
                if not ref or ref[:10] > cut:
                    continue
                for n, _ in parts:
                    connect(ref, bynum.get(n))
                applied = sum(
                    a for n, a in parts if n in bynum and bynum[n][:10] <= cut
                )
                items.append(
                    [
                        ref,
                        code,
                        no or "",
                        due,
                        v,
                        (
                            remaining
                            if cut >= "2032-08-26"
                            else v - (1 if v > 0 else -1) * applied
                        ),
                    ]
                )
        # The first two years identify invoices and their payments by site and source.
        keyed = {}
        for r in sorted(s["rows"], key=lambda x: x[0]):
            d, n, k, t, v = r
            if d > cut or k not in ("DF", "DL", "PO") or len(t.split(" | ")) != 3:
                continue
            site, no, label = t.split(" | ")
            if no == "AP" and d == "2030-01-01":
                no = "AP29-" + k
            if (
                no in ("AP", "SP", "CE", "UT")
                or d[:4] > "2031"
                and label != "Regolamento"
            ):
                continue
            key = (site, no, k)
            if key in keyed:
                connect(keyed[key][0], reference(r))
                keyed[key][-1] += v
            elif d[:4] <= "2031":
                keyed[key] = [reference(r), k, no, None, v, v]
        if archive["seed"] == s["seed"] and cut >= "2032-08-26":
            keyed.clear()
        elif (
            archive["seed"] == s["seed"]
            and cut[:4] in ("2030", "2031")
            and cut.endswith("-12-31")
        ):
            carry = {}
            for y, site, no, k, due, v, _ in archive["carried"]:
                if y != cut[:4]:
                    continue
                key = (site, no, k)
                row = keyed.get(key)
                if row:
                    carry[key] = [row[0], k, no, due, v, v]
                elif k == "DL":
                    # Year-end statement identifies the batch, not a single sale.
                    carry[key] = ["", k, no, due, v, v]
            keyed = carry
        else:
            keyed = {k: v for k, v in keyed.items() if k[2] != "DL"}
            if archive["seed"] == s["seed"]:
                for year, site, no, k, due, value, parts in archive["carried"]:
                    item = keyed.get((site, no, k))
                    if item and item[-1] and k == "PO":
                        applied = sum(
                            v for n, v in parts if n in bynum and bynum[n][:10] <= cut
                        )
                        item[-1] -= applied
        items.extend(keyed.values())
        # Use explicit voucher links and respect the reporting cut-off.
        rent = {}
        for row in sorted(s["extra"], key=lambda r: r[0]):
            if row[0] > cut or len(row) < 12 or not row[10] or "rent" not in row[11]:
                continue
            meta = row[11]["rent"]
            ref = reference(row)
            bill = meta["settles"]
            if not bill:
                rent[ref] = [ref, "DF", meta["number"], meta["due"], row[4], row[4]]
            elif bill in rent:
                rent[bill][-1] += row[4]
                connect(bill, ref)
        items.extend(rent.values())
        for num, doc in docs.items():
            if doc["date"] > cut or num not in bynum:
                continue
            if "fornitore" in doc:
                items.append(
                    [
                        bynum[num],
                        "DF",
                        doc["numero"],
                        doc["scadenza"],
                        -doc["totale"],
                        -doc["totale"],
                    ]
                )
            if "chiusure" in doc:
                for code, field in (("PO", "pos"), ("DL", "delivery")):
                    value = doc["totali"][field]
                    items.append([bynum[num], code, doc["id"], None, value, value])
        for num, doc in docs.items():
            if doc["date"] <= cut and "canale" in doc:
                code = "PO" if doc["canale"] == "POS" else "DL"
                batch = [
                    i
                    for i in items
                    if i[1] == code and i[0][:7] == doc["date"][:7] and i[-1]
                ]
                if sum(i[-1] for i in batch) == doc["lordo"]:
                    for i in batch:
                        connect(i[0], bynum[num])
                        i[-1] = 0
            if doc["date"] > cut or not doc.get("fattura_saldata"):
                continue
            candidates = [
                i
                for i in items
                if i[1] == "DF"
                and i[2] == doc["fattura_saldata"]
                and i[-1]
                and i[0][:10] <= doc["date"]
            ]
            if any(groups[i[0]][0][1] in docs for i in candidates):
                candidates = [
                    i
                    for i in candidates
                    if docs.get(groups[i[0]][0][1], {}).get("fornitore", "?")
                    in doc["causale"]
                ]
            if len(candidates) != 1:
                continue
            bill = candidates[0]
            vendor = docs.get(groups[bill[0]][0][1], {}).get("fornitore")
            credits = [
                i
                for i in items
                if vendor
                and i[1] == "DF"
                and i[-1] > 0
                and i[2] in doc["causale"]
                and docs.get(groups[i[0]][0][1], {}).get("fornitore") == vendor
            ]
            if bill[-1] + sum(i[-1] for i in credits) == doc["movimento"]:
                for i in [bill] + credits:
                    connect(i[0], bynum[num])
                    i[-1] = 0
    else:
        rows = [
            r for r in s["full_rows"] if len(r) > 9 and r[0] <= cut and r[2] in PARTIES
        ]
        reversed_ids = {
            r[11]["reverses"]
            for r in s["extra"]
            if r[10] and r[0] <= cut and len(r) > 11 and "reverses" in r[11]
        }
        links = dict(s["meta"].get("links", {}))
        for r in s["extra"]:
            if len(r) > 11 and r[0] > cut:
                links.update(r[11].get("removed", {}))
        indexed = {str(r[6]): reference(r) for r in rows}
        paid = defaultdict(int)
        unassigned = []
        for r in rows:
            if r[1] in reversed_ids:
                continue
            info = r[11] if len(r) > 11 else {}
            target = (
                links.get(str(r[6]), [None])[0]
                or info.get("invoice")
                or info.get("credit")
                or info.get("allocations", {}).get(str(r[6]))
            )
            if info.get("reverses"):
                continue
            if target:
                paid[str(target)] += abs(r[4])
                connect(indexed.get(str(target)), reference(r))
            elif not str(r[7]).startswith("Fattura"):
                unassigned.append([reference(r), r[2], "Da abbinare", None, r[4], r[4]])
        for r in rows:
            if r[1] in reversed_ids or not str(r[7]).startswith("Fattura"):
                continue
            info = r[11] if len(r) > 11 else {}
            label = info.get("number", "")
            if len(r) <= 10:
                label = f"{label} · Da verificare" if label else "Da verificare"
            items.append(
                [
                    reference(r),
                    r[2],
                    label,
                    info.get("due"),
                    r[4],
                    r[4] - (1 if r[4] > 0 else -1) * paid[str(r[6])],
                ]
            )
        items.extend(unassigned)
    return [i for i in items if i[-1]]


def workspace(s, notes, docs, view, year, month, account, voucher, q, page, kind, day):
    groups = defaultdict(list)
    for row in s["full_rows"]:
        groups[reference(row)].append(row)
    cfg = s["meta"].get("ledger", {})
    years = sorted({str(fiscal(cfg, k)) for k in groups}, reverse=True) or [
        str(cfg.get("first_year", 2032))
    ]
    if account and not year and re.fullmatch(r"[0-9]{4}-[0-9]{2}", q):
        year, month = str(fiscal(cfg, q)), q[5:]
    if voucher and not year:
        year = max(
            (str(fiscal(cfg, k)) for k, g in groups.items() if g[0][1] == voucher),
            default="",
        )
    if year not in years:
        year = years[0]
    if kind and view not in ("partite", "iva", "operazioni"):
        kind = ""
    month = month if month in [f"{i:02}" for i in range(1, 13)] else ""
    civil = str(
        int(year) + (1 if month and int(month) < cfg.get("start_month", 1) else 0)
    )
    period = civil + ("-" + month if month else "")
    first, cut = bounds(cfg, int(year))
    if month:
        first, cut = period + "-01", period + "-31"
    if voucher:
        view = "scrittura"
    elif account:
        view = "mastrini"
    elif view not in VIEWS:
        view = "giornale" if q else "bilancio"
    title = VIEWS.get(view, "Scrittura " + voucher)
    if view == "mastrini" and account:
        title = "Mastrino · " + account + " " + s["names"].get(account, "")

    def url(tab, **kwargs):
        return "?" + urlencode(
            {
                k: v
                for k, v in dict(
                    company=s["company"], view=tab, year=year, month=month
                ).items()
                if v
            }
            | kwargs
        )

    def entry(ref):
        d, n = ref.split("|", 1)
        return url("giornale", year=str(fiscal(cfg,d)), month="", voucher=n, day=d)

    income = income_accounts(s)
    projection = project(s, period)
    start, totals = projection.start, projection.movements
    names = dict(s["names"])
    for k in projection.balances:
        names.setdefault(k, "Risultati precedenti" if k == "3545090" else k)
    balances = {k: projection.balances.get(k, 0) for k in sorted(names)}
    ledger = []
    if account:
        running = start[account]
        for r in sorted(projection.lines, key=lambda row: row[0]):
            if r[2] == account:
                running += r[4]
                ledger.append((r, running))
    journal = []
    if voucher or view == "giornale":
        for r in sorted(s["rows"], key=lambda row: row[0]):
            d, n, k, t, v = r
            if not first <= d <= cut:
                continue
            if voucher and n == voucher and (not day or d == day):
                journal.append(r)
            elif (
                view == "giornale"
                and q.casefold() in f"{d} {n} {k} {t} {names.get(k,k)}".casefold()
            ):
                journal.append(r)
    result = -sum(v for k, v in balances.items() if k in income)
    rows = []
    filters = []
    stats = []
    hint = ""
    links = defaultdict(set)
    for ref, h in notes.items():
        for target in h[0]["related"]:
            if target in groups and ref in groups:
                links[ref].add(target)
                links[target].add(ref)
    if view in ("operazioni", "scrittura"):
        outstanding(s, groups, docs, "9999-12-31", links)
    examples = (
        stories(groups)
        if view in ("scrittura", "operazioni") and s["company"] == "galactic"
        else {}
    )

    def match(*fields):
        return q.casefold() in " ".join(map(str, fields)).casefold()

    def details(ref):
        group = groups[ref]
        doc = docs.get(group[0][1], {})
        history = notes.get(ref, [])
        note = history[0] if history else {}
        return dict(
            examples=examples.get(ref, []),
            ref=ref,
            lines=group,
            doc=doc,
            history=history,
            related=sorted(links[ref]),
            title=note.get("title") or doc.get("title") or heading(s, group),
            facts=note.get("facts") or doc.get("causale") or doc.get("descrizione"),
            rationale=note.get("rationale") or doc.get("decision", {}).get("reason"),
            follow=note.get("follow_up"),
            topic=topic(group),
            value=sum(max(r[4], 0) for r in group),
        )

    sections = {}
    if view in ("bilancio", "sp", "ce", "conti", "mastrini") and not account:
        for k, v in balances.items():
            if view == "ce" and k not in income or view == "sp" and k in income:
                continue
            if view not in ("conti", "mastrini") and not (
                v or start[k] or any(totals[k])
            ):
                continue
            if view in ("conti", "mastrini") and not match(k, names[k]):
                continue
            rows.append((k, "CE" if k in income else "SP", start[k], *totals[k], v))
        if view == "bilancio":
            stats = [
                ("Dare", sum(x[3] for x in rows)),
                ("Avere", sum(x[4] for x in rows)),
                ("Differenza saldi", sum(balances.values())),
            ]
        hint = "Saldi prima delle chiusure. Seleziona un conto per aprire il mastrino."
        if view in ("sp", "ce"):
            labels = (
                ["Attività", "Passività", "Patrimonio netto"]
                if view == "sp"
                else ["Ricavi e proventi", "Costi e oneri"]
            )
            sections = {label: [] for label in labels}
            for code, _, _, _, _, value in rows:
                if not value:
                    continue
                label, shown = presentation(code, value, view, s["company"])
                if s["meta"].get("ledger"):
                    if view == "ce":
                        label, shown = (
                            ("Ricavi e proventi", -value)
                            if value < 0
                            else ("Costi e oneri", value)
                        )
                    elif code == s["meta"]["ledger"]["result"]:
                        label, shown = "Patrimonio netto", -value
                    else:
                        label, shown = (
                            ("Attività", value) if value > 0 else ("Passività", -value)
                        )
                sections[label].append((code, shown))
            if view == "sp":
                sections["Patrimonio netto"].append(("", result))
            stats = [
                (label, sum(v for _, v in section))
                for label, section in sections.items()
            ]
            if view == "ce":
                stats.append(("Risultato", result))
            hint = "Prospetto gestionale progressivo prima delle chiusure. Seleziona un conto per aprire il mastrino."
    elif view == "mastrini":
        rows = ledger
        stats = [
            ("Saldo iniziale", start[account]),
            ("Dare", totals[account][0]),
            ("Avere", totals[account][1]),
            ("Saldo finale", balances.get(account, 0)),
        ]
        hint = "Importi con segno negativo in avere. Le scritture di chiusura sono nel libro giornale."
    elif view == "giornale":
        rows = list(reversed(journal))
        stats = [
            ("Dare", sum(max(r[4], 0) for r in rows)),
            ("Avere", sum(max(-r[4], 0) for r in rows)),
        ]
        hint = "Totali delle righe selezionate, incluse le chiusure. Apri un protocollo per la scrittura completa."
    elif view in ("storia", "contratti", "richieste"):
        pass
    elif view == "scrittura":
        rows = [details(ref) for ref in dict.fromkeys(reference(r) for r in journal)]
    elif view == "partite":
        items = outstanding(s, groups, docs, cut)
        parties = PARTIES.copy()
        if cfg:
            for item in items:
                parties.setdefault(item[1], names.get(item[1], item[1]))
        filters = list(dict.fromkeys(parties[k] for k in parties if k in names))
        for k, label in parties.items():
            if k not in names or kind and kind != label:
                continue
            residual = balances.get(k, 0)
            for ref, code, no, due, v, left in items:
                if code != k:
                    continue
                residual -= left
                text = (
                    heading(s, groups[ref])
                    if ref
                    else "Distinta piattaforma · riporto annuale"
                )
                if match(ref, no, text):
                    rows.append((ref, k, no, text, due, v, left))
            if residual and not q:
                rows.append(
                    (
                        "",
                        k,
                        "",
                        "Da riconciliare · saldo senza abbinamenti verificati",
                        None,
                        None,
                        residual,
                    )
                )
        stats = [
            (label, sum(r[-1] for r in rows if PARTIES[r[1]] == label))
            for label in filters
            if not kind or label == kind
        ]
        rows.sort(
            key=lambda row: (
                row[2] in ("Da abbinare", "Da verificare"),
                row[4] or "9999",
                row[0],
            )
        )
        hint = "Saldi netti a fine periodo, con segno negativo in avere. Le fatture storiche da verificare potrebbero essere già saldate. I pagamenti senza riferimento restano da abbinare."
    else:
        for ref, g in reversed(sorted(groups.items())):
            if not first <= ref[:10] <= cut:
                continue
            if view == "iva":
                info = tax(g, s, docs.get(g[0][1], {}))
                if not info:
                    continue
                label = info[0]
                text = heading(s, g)
                item = (ref, text, *info)
            else:
                item = details(ref)
                label = item["topic"]
                text = " ".join(
                    str(item[k]) for k in ("title", "facts", "rationale", "follow")
                )
                if q:
                    text += " " + " ".join(
                        x["title"] + " " + x["text"] for x in item["examples"]
                    )
            if label not in filters:
                filters.append(label)
            if (not kind or kind == label) and match(ref, text, *[r[2] for r in g]):
                rows.append(item)
        if view == "iva":
            stats = [
                ("IVA a credito", sum(x[-2] for x in rows)),
                ("IVA a debito", sum(x[-1] for x in rows)),
            ]
            hint = "Registri di simulazione ricostruiti dal giornale. Base contabile per protocollo, al netto delle rettifiche. Nessun invio fiscale."
        else:
            hint = "Apri un’operazione per vedere i conti movimentati, le motivazioni disponibili e i protocolli collegati."
    count = len(rows)
    size = 25 if view == "operazioni" else 50
    pages = (
        max(1, (count + size - 1) // size)
        if view in ("operazioni", "giornale", "mastrini", "partite", "iva", "conti")
        else 1
    )
    page = min(pages, max(1, page))

    def move(p):
        return url(view, account=account, q=q, page=p, kind=kind)

    previous = max((y for y in years if y < year), default="")
    opening_url = ""
    if account and start.get(account) and (previous or month):
        opening_url = url(
            "mastrini", year=year if month else previous, month="", account=account
        )
        if not month and account in ("UT", "3545090"):
            opening_url = url("ce", year=previous, month="")
    return dict(
        opening_url=opening_url,
        sections=sections,
        s=s,
        views=VIEWS,
        year=year,
        month=month,
        years=years,
        view=view,
        title=title,
        account=account,
        kind=kind,
        filters=sorted(filters),
        q=q,
        stats=stats,
        hint=hint,
        names=names,
        result=result,
        url=url,
        entry=entry,
        date=date,
        amount=amount,
        reference=reference,
        parties=PARTIES,
        rows=rows[(page - 1) * size : page * size] if pages > 1 else rows,
        page=page,
        pages=pages,
        move=move,
        count=count,
    )
