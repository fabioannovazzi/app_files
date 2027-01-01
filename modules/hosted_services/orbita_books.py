"""Simulation-only double entry, settlement and bank workflow. Amounts are cents."""

from copy import deepcopy
from datetime import date, timedelta
from .orbita_periods import bounds, fiscal

from fastapi import HTTPException

from .orbita_allocation import covers_payment

# Six-element exercise seeds predate the company registry.
LEGACY_FIRST_YEAR = 2031
ASSETS = "1510005 1510010 1510015 1515005 1520005 1520010".split()
ACCRUALS = {
    "Rateo attivo": "3305005",
    "Rateo passivo": "5505005",
    "Risconto attivo": "3310005",
    "Risconto passivo": "5510005",
}
BANK = "3205001"
SALES = "2310"
PURCHASES = "4510"


def require(ok, message="Dati non validi"):
    if not ok:
        raise HTTPException(422, message)


def text(value, length=150):
    require(isinstance(value, str) and 0 < len(value.strip()) <= length)
    return value.strip()


def day(value):
    require(isinstance(value, str) and len(value) == 10)
    try:
        result = date.fromisoformat(value)
    except ValueError as exc:
        raise HTTPException(422, "Data non valida") from exc
    require(result.isoformat() == value)
    return value


def amount(value):
    require(type(value) is int and 0 < value < 10**12, "Importo non valido")
    return value


def writable(meta, when):
    year = int(day(when)[:4])
    if meta.get("ledger"):
        first = meta["ledger"]["first_year"]
        year = fiscal(meta["ledger"], when)
        require(
            year == first + len(meta.get("closed", []))
            and str(year) not in meta.get("annual", {}),
            "Esercizio chiuso o non disponibile",
        )
        return
    first = meta.get("first_year", LEGACY_FIRST_YEAR)
    require(
        first <= year <= max([first + 1] + [x + 1 for x in meta.get("closed", [])])
        and year not in meta.get("closed", []),
        "Esercizio chiuso o non disponibile",
    )


def xml_origin(xml, items, total, number, when, rows):
    require(isinstance(xml, dict) and xml.get("type") in ("TD01", "TD24"))
    require(amount(xml.get("total")) == total, "Totale XML non coincidente")
    origin = {"xml": text(xml.get("party"), 180), "type": xml["type"]}
    if set(xml) == {"party", "type", "total"}:
        # Existing simulator callers can still preview incomplete drafts.
        return dict(origin, validation="incomplete")
    require(
        set(xml)
        <= {
            "seller",
            "buyer",
            "party",
            "type",
            "total",
            "number",
            "date",
            "due",
            "items",
            "detail",
            "terms",
        }
    )
    require(xml.get("date") == when and xml.get("number") == number)
    require(day(xml.get("due")) >= when)
    seller, buyer = (text(xml.get(k), 40).upper() for k in ("seller", "buyer"))
    require(seller != buyer and seller.isalnum() and buyer.isalnum())
    detail, groups = xml.get("detail"), xml.get("items")
    require(isinstance(detail, list) and 1 <= len(detail) <= 500)
    require(isinstance(groups, list) and 1 <= len(groups) <= 20)
    totals = {}
    seen = set()
    for line in detail:
        require(
            isinstance(line, dict)
            and set(line) == {"rate", "base", "description", "line"}
        )
        key = text(line.get("line"), 20)
        require(key not in seen)
        seen.add(key)
        text(line.get("description"), 1000)
        rate = line.get("rate")
        require(rate in ("4", "5", "10", "22"))
        totals[rate] = totals.get(rate, 0) + amount(line.get("base"))
    rates = set()
    for group in groups:
        require(isinstance(group, dict) and set(group) == {"rate", "base", "tax"})
        rate = group.get("rate")
        base = amount(group.get("base"))
        require(isinstance(rate, str) and rate in totals and rate not in rates)
        rates.add(rate)
        require(group.get("tax") == (base * int(rate) + 50) // 100)
        totals[rate] -= base
    booked = [(i["rate"], i["base"]) for i in items]
    require(
        any(
            booked == [(i["rate"], i["base"]) for i in source_lines]
            for source_lines in (detail, groups)
        ),
        "Riepilogo XML modificato",
    )
    require(not any(totals.values()), "Dettaglio XML non coincidente")
    terms = xml.get("terms")
    if terms is not None:
        require(isinstance(terms, dict) and set(terms) == {"basis", "days", "start"})
        require(terms["basis"] in ("explicit", "relative", "proposed"))
        require(type(terms["days"]) is int and 0 <= terms["days"] <= 9999)
        start = date.fromisoformat(day(terms["start"]))
        if terms["basis"] == "relative":
            require((date.fromisoformat(xml["due"]) - start).days == terms["days"])
    source = dict(xml, seller=seller, buyer=buyer)
    for row in rows:
        if len(row) <= 11:
            continue
        old = row[11].get("source")
        if (
            old
            and old["seller"] == seller
            and old["date"][:4] == when[:4]
            and old["number"].casefold() == number.casefold()
        ):
            raise HTTPException(
                422,
                ("XML già acquisito" if old == source else "Documento XML in conflitto")
                + " · "
                + row[1],
            )
    return dict(origin, source=deepcopy(source), validation="client-declared")


VAT = {prefix + str(i) for prefix in ("272000", "520504") for i in range(5, 9)}
FUNDS = {"16" + code[2:] for code in ASSETS}


def roles(cfg):
    mapping = cfg.get("mappings", {})
    return (
        mapping.get("customer", SALES),
        mapping.get("supplier", PURCHASES),
        cfg.get("banks", [BANK])[0],
        {
            mapping.get(k, d)
            for k, d in (
                ("input_vat", "2720005"),
                ("output_vat", "5205045"),
                ("reverse_input", "2720007"),
                ("reverse_output", "5205047"),
            )
        }
        | (set() if cfg.get("managed") else VAT),
    )


def tax_register(active, flag, cfg=None):
    """Compare each local voucher separately, retaining legacy opening balances."""
    cfg = cfg or {}
    SALES, PURCHASES, BANK, VAT = roles(cfg)
    mapping = cfg.get("mappings", {})
    register, groups, offsets, credited = {}, {}, {}, {}
    for r in active:
        groups.setdefault((len(r) <= 10, r[1]), []).append(r)
    for (_, voucher), lines in groups.items():
        actual, expected, prefixes = {}, {}, {}
        head = lines[0]
        info = head[11] if len(head) > 11 else {}
        booked = []
        for row in lines:
            code, value, tag, ref = row[2], row[4], row[5], str(row[6])
            if code in VAT:
                actual[code] = actual.get(code, 0) + value
                if len(row) <= 10:
                    flag("vat_opening", [voucher, ref], value, "unverified")
                continue
            if (
                len(row) <= 10
                or code in (SALES, PURCHASES)
                or not row[7].startswith(("Fattura", "Nota di credito"))
            ):
                continue
            reverse = tag == "A612"
            sale = head[2] == SALES
            if not (
                reverse
                and not sale
                or tag
                in [
                    ("V" if sale else "A") + t
                    for t in ("000", "004", "005", "010", "022")
                ]
            ):
                flag("vat_mismatch", [voucher, ref], value)
                continue
            rate = 22 if reverse else int(tag[1:])
            base = abs(value)
            booked.append((str(rate), base))
            start = 0
            if "xml" in info:
                start = prefixes.get(rate, 0)
                prefixes[rate] = start + base
                if info.get("tax_offsets", {}).get(ref) != start:
                    flag("vat_offset", [voucher, ref], base)
            if "credit" in info:
                original = info["line"]
                start = offsets.get(original, 0) + credited.get(original, 0)
                credited[original] = credited.get(original, 0) + base
            offsets[ref] = start
            tax = ((start + base) * rate + 50) // 100 - (start * rate + 50) // 100
            key = (
                mapping.get("reverse_input", "2720007")
                if reverse
                else (
                    mapping.get("output_vat", "5205045")
                    if sale
                    else mapping.get("input_vat", "2720005")
                )
            )
            expected[key] = expected.get(key, 0) + (tax if value > 0 else -tax)
            if reverse:
                expected[mapping.get("reverse_output", "5205047")] = (
                    expected.get(mapping.get("reverse_output", "5205047"), 0) - tax
                )
        source = info.get("source")
        if source:
            try:
                xml_origin(
                    source,
                    [dict(rate=rate, base=base) for rate, base in booked],
                    abs(head[4]),
                    info.get("number"),
                    info.get("document_date", head[0]),
                    [],
                )
            except (HTTPException, KeyError, TypeError, ValueError):
                flag("vat_source", [voucher], head[4])
        for code in sorted(actual.keys() | expected.keys()):
            v = register.setdefault(code, dict(ledger=0, register=0))
            v["ledger"] += actual.get(code, 0)
            v["register"] += expected.get(code, 0)
            v["difference"] = v["ledger"] - v["register"]
            diff = actual.get(code, 0) - expected.get(code, 0)
            if diff and len(head) > 10:
                flag("vat_mismatch", [voucher, code], diff)
    return register


def credit_interval_errors(journal, ends, only_line=None, cfg=None):
    SALES, PURCHASES, BANK, VAT = roles(cfg or {})
    """Check dated credit VAT, including intervals erased by later reversals."""
    offsets, heads = {}, {}
    credits: dict[str, list[list]] = {}
    for row in journal:
        if len(row) <= 11:
            continue
        info = row[11]
        source = info.get("line")
        if not source or not info.get("credit"):
            ref = str(row[6])
            offsets[ref] = info.get("tax_offsets", {}).get(ref, 0)
            continue
        if only_line is not None and source != only_line:
            continue
        if row[2] in (SALES, PURCHASES):
            heads[row[1]] = row
        elif row[2] not in VAT:
            credits.setdefault(source, []).append(row)

    for source, notes in credits.items():
        notes.sort(key=lambda row: (row[0], row[6]))
        # Older books assigned rounding cents in entry order. Inspect the
        # original posting dates as well as every cancellation, grouping
        # same-day changes so an empty interval cannot trigger a hold.
        dates = {r[0] for r in notes}
        dates.update(ends[r[1]] for r in notes if r[1] in ends)
        for when in sorted(dates):
            prefix = offsets.get(source, 0)
            mismatch = False
            for row in notes:
                start, voucher, _, _, amount, tag = row[:6]
                if start > when:
                    break
                if voucher in ends and ends[voucher] <= when:
                    continue
                if voucher not in heads:
                    continue
                rate = int(tag[1:])
                before = (prefix * rate + 50) // 100
                prefix += abs(amount)
                expected = (prefix * rate + 50) // 100 - before
                actual = abs(heads[voucher][4]) - abs(amount)
                if actual != expected:
                    yield [voucher, source, when], actual - expected
                    mismatch = True
                    break
            if mismatch:
                break


def issuer(profile, code):
    """Exact mapped VAT identities survive changes of local supplier code."""
    vat = (profile or {}).get("suppliers", {}).get(code)
    return ("vat", vat.strip().upper()) if vat and vat.strip() else ("local", code)


def distant_match(a, b):
    return a[:4] == b[:4] and abs(int(a[5:7]) - int(b[5:7])) > 1


def reconcile(history, rows, meta, year, profile=None):
    """Read-only cut-off controls. All signed differences are ledger cents."""
    cutoff = f"{year}-12-31"
    journal = [r for r in history + rows if r[0] <= cutoff and (len(r) <= 10 or r[10])]

    def info(r):
        return r[11] if len(r) > 11 else {}

    cancelled = {info(r)["reverses"] for r in journal if "reverses" in info(r)}
    active = [
        r for r in journal if r[1] not in cancelled and not info(r).get("reverses")
    ]
    index = {str(r[6]): r for r in active}
    matches = meta.get("matches", {})
    links = dict(meta.get("links", {}))
    for row in rows:
        if row[0] > cutoff:
            links.update(info(row).get("removed", {}))
    bank = meta.get("bank", [])
    exceptions, parties, sources = [], {}, {}
    released = {info(r).get("release") for r in active}
    matched = set()
    applied = {}
    for payment, (target, value) in links.items():
        if payment not in index and not any(
            str(r[6]) == payment and r[0] > cutoff for r in history + rows
        ):
            flag_refs = [payment, target]
            exceptions.append(
                dict(
                    type="allocation",
                    period=year,
                    references=flag_refs,
                    difference=value,
                    resolution="open",
                    blocks=True,
                )
            )

    def flag(kind, refs, diff, status="open"):
        exceptions.append(
            dict(
                type=kind,
                period=year,
                references=refs,
                difference=diff,
                resolution=status,
                blocks=status == "open",
            )
        )

    # Check retained pre-upgrade rows too. At a year-end cutoff a reversal
    # can hide a nonempty overlap earlier in that same year.
    ends = {info(r)["reverses"]: r[0] for r in journal if "reverses" in info(r)}
    for refs, diff in credit_interval_errors(journal, ends):
        flag("credit_vat_interval", refs, diff)
    cash = {str(r[6]): r for r in journal if r[2] == BANK}
    for pos, refs in meta.get("statement_history", {}).items():
        # Treat each former posting as [posting, reversal). Include the
        # current assignment once, even after an unmatch and exact rematch.
        spans = []
        current = matches.get(pos)
        for ref in set(refs) | {current}:
            row = cash.get(ref)
            if not row or (ref != current and row[1] not in ends):
                continue
            start = max(row[0], f"{year}-01-01")
            end = ends.get(row[1], "9999-12-31")
            if start < end:
                spans.append((start, end, ref))
        latest, earlier = "", ""
        for start, end, ref in sorted(spans):
            if start < latest:
                flag("duplicate_cash", [pos, earlier, ref], cash[ref][4])
            if end > latest:
                latest, earlier = end, ref

    until = {}
    for r in sorted(
        (r for r in journal if r[2] == PURCHASES and info(r).get("number")),
        key=lambda r: r[0],
    ):
        detail = info(r)
        key = (
            issuer(profile, r[9]),
            detail.get("document_date", r[0])[:4],
            detail["number"].strip().casefold(),
        )
        start = max(r[0], str(year) + "-01-01")
        end = ends.get(r[1], "9999-12-31")
        if end <= start:
            continue
        if key in until and until[key][0] > start:
            flag("duplicate_supplier_document", [until[key][1], r[1]], r[4])
        until[key] = max(until.get(key, ("", "")), (end, r[1]))

    for i, (when, _, value) in enumerate(bank):
        ref = matches.get(str(i))
        line = index.get(ref)
        if when > cutoff:
            if line and line[2] == BANK and line[4] == value and ref not in matched:
                flag("timing", [i, ref], -value, "timing")
                matched.add(ref)
            continue
        if not line or line[2] != BANK or ref in matched:
            flag("statement", [i, ref], value)
        else:
            matched.add(ref)
            if when.startswith(str(year)) and distant_match(line[0], when):
                justified = meta.get("match_reasons", {}).get(str(i))
                flag(
                    "bank_timing",
                    [i, ref, line[0], when],
                    value if line[0] < when else -value,
                    "timing" if justified else "open",
                )
            if line[4] != value:
                flag("bank_amount", [i, ref], value - line[4])
    for r in active:
        day_, voucher, code, _, value = r[:5]
        ref = str(r[6])
        detail = info(r)
        if code == BANK:
            if ref not in matched and day_.startswith(str(year)):
                flag("cash", [ref], -value)
            if "statement" in detail:
                pos = str(detail["statement"])
                sources.setdefault(pos, []).append(ref)
                if matches.get(pos) not in (None, ref):
                    flag("source_mismatch", [pos, ref], value)
        if code in (SALES, PURCHASES):
            party = r[8 if code == SALES else 9]
            if not party:
                flag("unattributed", [ref], value)
                continue
            key = (code, party)
            p = parties.setdefault(
                key,
                dict(
                    account=code,
                    party=party,
                    balance=0,
                    invoices=0,
                    applied=0,
                    unapplied=0,
                ),
            )
            p["balance"] += value
            if r[7].startswith("Fattura"):
                p["invoices"] += value
            elif ref in links:
                target, amount_ = links[ref]
                inv = index.get(target)
                evidence = (
                    detail.get("invoice")
                    or detail.get("credit")
                    or detail.get("allocations", {}).get(ref)
                )
                if (
                    (evidence and evidence != target)
                    or not inv
                    or inv[2] != code
                    or inv[8:10] != r[8:10]
                    or not inv[7].startswith("Fattura")
                    or amount_ != abs(value)
                ):
                    flag("allocation", [ref, target], value)
                else:
                    p["applied"] += amount_
                    applied[target] = applied.get(target, 0) + amount_
                    if applied[target] > abs(inv[4]):
                        flag("allocation", [ref, target], applied[target] - abs(inv[4]))
            elif (
                r[7].startswith("Pagamento")
                and not detail.get("invoice")
                and "statement" not in detail
            ):
                p["unapplied"] += value
            else:
                flag("missing_link", [ref], value)
        if (
            code in ACCRUALS.values()
            and len(r) > 10
            and not (detail.get("kind") or detail.get("release"))
        ):
            flag("manual_adjustment", [ref, code], value)
        if code in VAT and not r[7].startswith(("Fattura", "Nota di credito")):
            flag("vat", [ref, code], value)
        if code in FUNDS and (
            not detail.get("asset")
            or detail["asset"] not in index
            or index[detail["asset"]][2] != "15" + code[2:]
        ):
            flag("asset", [ref, code], value)
        if code in ASSETS and (len(r) <= 10 or value < 0):
            flag("asset_opening", [ref, code], value)
        if (
            detail.get("kind")
            and code in ACCRUALS.values()
            and day_[:4] < str(year)
            and voucher not in released
        ):
            flag("release", [voucher], value)
    for pos, refs in sources.items():
        if not pos.isdecimal() or int(pos) >= len(bank):
            flag("source_mismatch", [pos, *refs], sum(index[k][4] for k in refs))
        elif len(refs) > 1:
            flag(
                "duplicate_cash",
                [pos, *refs],
                sum(index[k][4] for k in refs) - bank[int(pos)][2],
            )
    for p in parties.values():
        p["open"] = p["invoices"] + (-1 if p["account"] == SALES else 1) * p["applied"]
        p["difference"] = p["balance"] - p["open"] - p["unapplied"]
        if p["difference"]:
            flag("party", [p["account"], p["party"]], p["difference"])
    for case in meta.get("xml_cases", []):
        if case.get("pending") and int(case["identity"][2]) <= year:
            flag("xml_pending", [*case["identity"], case["selected"]], 0)
        if not case["selected"] and int(case["identity"][2]) <= year:
            flag(
                "xml_conflict",
                [*case["identity"], *case["versions"], *case["vouchers"]],
                0,
            )
    vat = tax_register(active, flag)
    assets = {}
    for r in active:
        code, value = r[2], r[4]
        if code in ASSETS or code in FUNDS:
            a = assets.setdefault(
                "15" + code[2:], dict(cost=0, accumulated=0, linked=0)
            )
            a["cost" if code in ASSETS else "accumulated"] += value
            if code in FUNDS and info(r).get("asset") in index:
                a["linked"] += value
            a["net"] = a["cost"] + a["accumulated"]
            a["difference"] = a["accumulated"] - a["linked"]
    return dict(
        period=year,
        vat=vat,
        assets=assets,
        parties=list(parties.values()),
        exceptions=exceptions,
        blocked=any(e["blocks"] for e in exceptions),
    )


def locked_exceptions(history, rows, meta, profile=None):
    """Inspect prior closes without editing links or choosing a correction."""
    return [
        issue
        for year in meta.get("closed", [])
        for issue in reconcile(history, rows, meta, year, profile)["exceptions"]
        if issue["blocks"]
    ]


def xml_identity(source):
    return (
        source["seller"].upper(),
        source["buyer"].upper(),
        source["date"][:4],
        source["number"].strip().casefold(),
    )


def statement_key(line):
    # Only for suggesting candidates. IDs still bind to the exact accepted record.
    return (line[0], " ".join(line[1].lower().split()), line[2])


def staging(meta, when):
    if meta.get("ledger") or not meta.get("closed"):
        return False
    return when.startswith(f'{meta["closed"][-1]+2}-01-')


def operate(seed, rows, meta, action, data, *, floor=899999):
    # Ledger rows are append-only. Publish staged changes only after validation.
    staged = rows.copy()
    state = deepcopy(meta)
    _operate(seed, staged, state, action, data, floor=floor)
    if (
        meta.get("closed")
        and action != "reopen"
        and not meta.get("ledger", {}).get("managed")
    ):
        profile = seed[6] if len(seed) > 6 else {}
        old = locked_exceptions(seed[0], rows, meta, profile)
        for issue in locked_exceptions(
            seed[0], staged, {**state, "closed": meta.get("closed", [])}, profile
        ):
            require(
                issue in old
                and (
                    action != "close"
                    or any(
                        x["report"]["period"] == issue["period"]
                        and issue in x["report"]["exceptions"]
                        for x in meta.get("exercise_closes", [])
                    )
                ),
                "Riconciliazione di esercizio chiuso da verificare",
            )
    rows[:] = staged
    meta.clear()
    meta.update(state)


def _operate(seed, rows, meta, action, data, *, floor=899999):
    cfg = meta.get("ledger", {})
    SALES, PURCHASES, BANK, VAT = roles(cfg)
    mapping = cfg.get("mappings", {})
    if cfg and BANK not in cfg["banks"]:
        require(
            action not in {"import", "match", "unmatch"},
            "Usare bank_import e bank_match con il conto aziendale",
        )
    history, _, _, chart, people, _ = seed[:6]
    closed = meta.setdefault("closed", [])
    bank = meta.setdefault("bank", [])
    links = meta.setdefault("links", {})
    matches = meta.setdefault("matches", {})
    require(isinstance(data, dict))
    active = history + [r for r in rows if r[10]]
    index = {str(r[6]): r for r in active}
    reversed_ids = {
        r[11]["reverses"]: r[0] for r in rows if len(r) > 11 and "reverses" in r[11]
    }
    serial = max([floor] + [r[6] for r in rows]) + 1

    profile_data = seed[6] if len(seed) > 6 else {}

    def check_statement_reversal(ids, when, start):
        # An unmatch removes the association, not the original bank posting.
        # Test the proposed interval against any reassignment already in force.
        if start == when:
            return
        for pos, refs in meta.get("statement_history", {}).items():
            if ids.isdisjoint(refs):
                continue
            for ref in refs:
                prior = index.get(ref)
                if prior and ref not in ids and prior[1] in reversed_ids:
                    require(
                        max(start, prior[0]) >= min(when, reversed_ids[prior[1]]),
                        "Movimenti bancari sovrapposti per lo stesso estratto conto",
                    )
            other = index.get(matches.get(pos))
            if other and str(other[6]) not in ids:
                require(
                    other[0] >= when,
                    "Storno successivo al nuovo abbinamento bancario: rimuovi prima la riassegnazione",
                )

    def available_from(pos):
        # Preserve the source across unmatching, including pay-then-match routes.
        refs = meta.get("statement_history", {}).get(str(pos), [])
        return max(
            (
                reversed_ids[r[1]]
                for r in active
                if r[2] == BANK
                and r[1] in reversed_ids
                and (str(r[6]) in refs or len(r) > 11 and r[11].get("statement") == pos)
            ),
            default="",
        )

    def check_capacity(invoice, when, value):
        # Current links have no end date. Each reversal archives its removed
        # links and ends their effect on the same day, independent of entry order.
        events = {when: value}
        ident = str(invoice[6])

        def interval(ref, link, end=None):
            if link[0] != ident or end and end <= when:
                return
            start = max(when, index[ref][0])
            events[start] = events.get(start, 0) + link[1]
            if end:
                events[end] = events.get(end, 0) - link[1]

        for ref, link in links.items():
            interval(ref, link)
        seen = set()
        for row in rows:
            if len(row) > 11 and row[1] not in seen and row[11].get("removed"):
                seen.add(row[1])
                for ref, link in row[11]["removed"].items():
                    interval(ref, link, row[0])
        applied = 0
        for day_ in sorted(events):
            applied += events[day_]
            require(
                applied <= abs(invoice[4]), "Importo superiore al residuo al " + day_
            )

    def check_date(invoice, when):
        # Current links reserve all later live amounts. Do not spend capacity
        # released by a cancellation that is still in the future.
        for r in rows:
            if len(r) <= 11 or reversed_ids.get(r[1], "") <= when:
                continue
            info = r[11]
            if action == "credit" and info.get("credit") and reversed_ids[r[1]] == r[0]:
                # A credit and its same-day cancellation occupy no dated capacity.
                continue
            dependent = (
                str(invoice[6]) in (info.get("invoice"), info.get("credit"))
                or str(invoice[6]) in info.get("allocations", {}).values()
                or ("statement" in info and r[3].startswith(invoice[1] + " · "))
            )
            require(not dependent, "Operazione precedente allo storno collegato")

    def write(when, prefix, title, lines, info, posted=True):
        writable(meta, when)
        require(
            (
                meta.get("ledger")
                or action in ("reverse", "release")
                or len(rows) + len(lines) <= 10000
            )
            and sum(x[1] for x in lines) == 0,
            "Scrittura non bilanciata o limite raggiunto",
        )
        for i, (code, value, note, vat, customer, supplier) in enumerate(lines):
            require(
                code in chart and type(value) is int and abs(value) < 10**13,
                "Conto o importo non valido",
            )
            rows.append(
                [
                    when,
                    f"{prefix}{serial}",
                    code,
                    note,
                    value,
                    vat,
                    serial + i,
                    title,
                    customer,
                    supplier,
                    posted,
                    info,
                ]
            )

    if action == "invoice":
        when = day(data.get("date"))
        due = day(data.get("due"))
        require(due >= when, "Scadenza precedente alla fattura")
        side = data.get("side")
        require(side in ("sale", "purchase"))
        sale = side == "sale"
        party = text(data.get("party"), 30)
        require(
            party in people["Cliente" if sale else "Fornitore"], "Anagrafica non valida"
        )
        number = text(data.get("number"), 40)
        note = text(data.get("note"))
        require(isinstance(data.get("items"), list) and 1 <= len(data["items"]) <= 20)
        sign = 1 if sale else -1
        account = SALES if sale else PURCHASES
        # A reviewed replacement keeps the original voucher and its reversal.
        source = data.get("xml")
        replaced = {
            voucher
            for c in meta.get("xml_cases", [])
            if c["selected"]
            and isinstance(source, dict)
            and all(
                isinstance(source.get(field), str)
                for field in ("seller", "buyer", "date", "number")
            )
            and c["identity"] == list(xml_identity(source))
            for voucher, entry in c["vouchers"].items()
            if entry["reversed"] and voucher in reversed_ids
        }
        previous = [r for r in rows if r[1] not in replaced]
        for r in previous:
            if (
                r[2] == account
                and len(r) > 11
                and r[11].get("document_date", r[0])[:4] == when[:4]
                and r[11].get("number", "").casefold() == number.casefold()
            ):
                require(
                    not sale
                    and issuer(profile_data, r[9]) != issuer(profile_data, party),
                    "Numero documento già utilizzato",
                )
        lines = []
        total = 0
        offsets = {}
        prefixes = {}
        for item in data["items"]:
            require(isinstance(item, dict))
            code = text(item.get("code"))
            require(
                code in chart
                and code not in VAT
                and code not in (SALES, PURCHASES, BANK),
                "Contropartita non valida",
            )
            base = amount(item.get("base"))
            rate = item.get("rate")
            require(rate in ("0", "4", "5", "10", "22", "UE22"))
            reverse = rate == "UE22"
            require(not reverse or not sale)
            tax = (base * (22 if reverse else int(rate)) + 50) // 100
            if "xml" in data and not reverse:
                offset = prefixes.get(rate, 0)
                offsets[str(serial + 1 + len(lines))] = offset
                tax = ((offset + base) * int(rate) + 50) // 100 - (
                    offset * int(rate) + 50
                ) // 100
                prefixes[rate] = offset + base
            vat = "A612" if reverse else ("V" if sale else "A") + rate.zfill(3)
            total += base + (0 if reverse else tax)
            lines.append((code, -sign * base, note, vat, "", ""))
            if tax:
                lines.append(
                    (
                        (
                            mapping.get("reverse_input", "2720007")
                            if reverse
                            else (
                                mapping.get("output_vat", "5205045")
                                if sale
                                else mapping.get("input_vat", "2720005")
                            )
                        ),
                        -sign * tax,
                        note,
                        vat,
                        "",
                        "",
                    )
                )
                if reverse:
                    lines.append(
                        (
                            mapping.get("reverse_output", "5205047"),
                            -tax,
                            note,
                            vat,
                            "",
                            "",
                        )
                    )
        require(total < 10**12)
        origin = {}
        if "xml" in data:
            origin = xml_origin(
                data["xml"], data["items"], total, number, when, previous
            )
            origin["tax_offsets"] = offsets
            origin["posting_lines"] = {ref: i for i, ref in enumerate(offsets)}
            if origin.get("source", {}).get("terms", {}).get("basis") in (
                "explicit",
                "relative",
            ):
                require(
                    due == origin["source"]["due"],
                    "Scadenza diversa da quella del documento",
                )
            if len(seed) > 6 and seed[6].get("retained"):
                profile = seed[6]
                source = origin.get("source", {})
                own, other = ("seller", "buyer") if sale else ("buyer", "seller")
                mapping = profile.get("customers" if sale else "suppliers", {})
                require(
                    source.get(own)
                    and source[own] == profile.get("company")
                    and source.get(other) == mapping.get(party),
                    "Identità XML non verificata per questa azienda e anagrafica",
                )
                origin["validation"] = "mapping-checked"
        lines.insert(
            0,
            (
                account,
                sign * total,
                note,
                "",
                party if sale else "",
                "" if sale else party,
            ),
        )
        if replaced:
            origin["document_date"] = when
            origin["replaces"] = sorted(replaced)
            when = max(when, *(reversed_ids[v] for v in replaced))
        write(
            when,
            "FV" if sale else "FA",
            "Fattura di vendita" if sale else "Fattura di acquisto",
            lines,
            {"number": number, "due": due, **origin},
            False,
        )
    elif action in ("pay", "allocate"):
        ident = text(data.get("invoice"))
        inv = index.get(ident)
        require(inv and inv[7].startswith("Fattura") and inv[2] in (SALES, PURCHASES))
        require(inv[1] not in reversed_ids)
        sign = 1 if inv[2] == SALES else -1
        outstanding = sign * inv[4] - sum(v[1] for v in links.values() if v[0] == ident)
        if action == "allocate":
            ref = text(data.get("payment"))
            payment = index.get(ref)
            require(
                payment
                and ref.isdecimal()
                and int(ref) < 900000
                and payment[7].startswith("Pagamento")
                and payment[2] == inv[2]
                and payment[8:10] == inv[8:10]
                and ref not in links
                and payment[0] >= inv[0],
                "Pagamento incompatibile",
            )
            value = amount(-sign * payment[4])
            writable(meta, payment[0])
        else:
            value = amount(data.get("value"))
            when = day(data.get("date"))
            require(when >= inv[0], "Data precedente al documento")
            note = ("Incasso " if sign == 1 else "Pagamento ") + inv[1] + " · " + inv[3]
            ref = str(serial + 1)
            write(
                when,
                "INC" if sign == 1 else "PAG",
                "Pagamento cliente" if sign == 1 else "Pagamento fornitore",
                [
                    (BANK, sign * value, note, "", "", ""),
                    (inv[2], -sign * value, note, "", inv[8], inv[9]),
                ],
                {"invoice": ident},
            )
        check_capacity(inv, payment[0] if action == "allocate" else when, value)
        require(value <= outstanding, "Importo superiore al residuo")
        links[ref] = [ident, value]
    elif action == "credit":
        ident = text(data.get("invoice"))
        inv = index.get(ident)
        source = text(data.get("line"))
        line = index.get(source)
        require(
            inv
            and len(inv) > 11
            and inv[7].startswith("Fattura")
            and inv[2] in (SALES, PURCHASES)
            and inv[1] not in reversed_ids
        )
        require(
            line
            and line[1] == inv[1]
            and line[2] in seed[5]
            and line[5]
            in [
                prefix + rate
                for prefix in ("A", "V")
                for rate in ("000", "004", "005", "010", "022")
            ],
            "Riga non rettificabile",
        )
        when = day(data.get("date"))
        require(when >= inv[0])
        number = text(data.get("number"), 40)
        note = text(data.get("note"))
        base = amount(data.get("base"))
        replay = []
        for prior_head in rows:
            if len(prior_head) <= 11 or prior_head[2] != inv[2]:
                continue
            info = prior_head[11]
            if (
                info.get("document_date", prior_head[0])[:4] != when[:4]
                or (
                    inv[2] == PURCHASES
                    and issuer(profile_data, prior_head[9])
                    != issuer(profile_data, inv[9])
                )
                or info.get("number", "").casefold() != number.casefold()
            ):
                continue
            # Preserve the original identity and base. Only the rounded share
            # of tax can change when the same credit is entered in date order.
            require(
                info.get("credit") == ident
                and info.get("line") == source
                and info["number"] == number
                and prior_head[0] == when == reversed_ids.get(prior_head[1])
                and any(
                    r[1] == prior_head[1] and r[2] == line[2] and abs(r[4]) == base
                    for r in rows
                ),
                "Numero documento già utilizzato",
            )
            replay.append(prior_head[1])
        check_date(inv, when)
        notes = sorted(
            (
                r
                for r in rows
                if len(r) > 11
                and r[11].get("line") == source
                and r[2] == line[2]
                and r[1] not in reversed_ids
            ),
            key=lambda r: (r[0], r[6]),
        )
        used = sum(abs(r[4]) for r in notes)
        require(base + used <= abs(line[4]), "Imponibile superiore alla riga residua")
        rate = int(line[5][1:])
        offset = inv[11].get("tax_offsets", {}).get(source, 0)
        # Only accept a late note if each already posted note keeps its
        # chronological share of the rounded tax, including at interim cutoffs.
        prefix = offset

        def rounded(n):
            return (n * rate + 50) // 100

        for prior in notes:
            end = prefix + abs(prior[4])
            if prior[0] > when:
                require(
                    rounded(end + base) - rounded(prefix + base)
                    == rounded(end) - rounded(prefix),
                    "Verifica IVA: registra le note in ordine cronologico",
                )
            prefix = end
        used += offset
        tax = ((used + base) * rate + 50) // 100 - (used * rate + 50) // 100
        gross = base + tax
        require(
            gross <= abs(inv[4]) - sum(v[1] for v in links.values() if v[0] == ident),
            "Nota superiore al residuo della fattura",
        )
        sign = 1 if inv[2] == SALES else -1
        lines = [
            (inv[2], -sign * gross, note, "", inv[8], inv[9]),
            (line[2], sign * base, note, line[5], "", ""),
        ]
        if tax:
            lines.append(
                (
                    (
                        mapping.get("output_vat", "5205045")
                        if sign == 1
                        else mapping.get("input_vat", "2720005")
                    ),
                    sign * tax,
                    note,
                    line[5],
                    "",
                    "",
                )
            )
        write(
            when,
            "NC",
            "Nota di credito",
            lines,
            dict(
                number=number,
                line=source,
                credit=ident,
                original=inv[1],
                **({"replaces": replay} if replay else {}),
            ),
        )
        links[str(serial)] = [ident, gross]
    elif action == "split":
        pos = data.get("pos")
        require(
            type(pos) is int and 0 <= pos < len(bank) and str(pos) not in matches,
            "Movimento già abbinato o mancante",
        )
        when, note, bank_value = bank[pos]
        writable(meta, when)
        when = max(when, available_from(pos))
        for row in active:
            if row[2] == BANK and len(row) > 11 and row[11].get("statement") == pos:
                if row[1] not in reversed_ids:
                    raise HTTPException(409, f"Movimento già registrato in {row[1]}")
                # Reallocation cannot precede the cancellation of the original cash.
                when = max(when, reversed_ids[row[1]])
        parts = data.get("parts")
        require(isinstance(parts, list) and 1 <= len(parts) <= 50)
        if len(seed) > 6 and seed[6].get("retained"):
            require("instruction" in data, "Indica il riferimento dell’istruzione")
        if "instruction" in data:
            instruction = data["instruction"]
            require(
                isinstance(instruction, dict)
                and text(instruction.get("reference"))
                and instruction.get("parts") == parts
                and all(
                    isinstance(x, dict) and type(x.get("value")) is int
                    for x in instruction["parts"]
                ),
                "Ripartizione diversa dalle istruzioni",
            )
        account = SALES if bank_value > 0 else PURCHASES
        sign = 1 if bank_value > 0 else -1
        lines = [(BANK, bank_value, note, "", "", "")]
        payment_parts = []
        seen = set()
        party = None
        for part in parts:
            require(isinstance(part, dict))
            ident = text(part.get("invoice"))
            inv = index.get(ident)
            require(
                inv
                and inv[7].startswith("Fattura")
                and inv[2] == account
                and inv[0] <= when
                and inv[1] not in reversed_ids
                and ident not in seen,
                "Fattura incompatibile",
            )
            seen.add(ident)
            require(
                party is None
                or party == inv[8:10]
                or (bank_value < 0 and data.get("batch") is True),
                "Seleziona una sola anagrafica",
            )
            party = inv[8:10]
            value = amount(part.get("value"))
            remaining = sign * inv[4] - sum(
                v[1] for v in links.values() if v[0] == ident
            )
            payment_parts.append((remaining, value))
            require(
                value <= remaining,
                "Importo superiore al residuo",
            )
            check_capacity(inv, when, value)
            links[str(serial + len(lines))] = [ident, value]
            lines.append(
                (account, -sign * value, inv[1] + " · " + note, "", inv[8], inv[9])
            )
        require(
            covers_payment(bank_value, payment_parts),
            "La somma deve coincidere con il movimento bancario",
        )
        write(
            when,
            "REG",
            "Pagamento da estratto",
            lines,
            {
                "statement": pos,
                "instruction": deepcopy(data.get("instruction")),
                "allocations": {
                    str(serial + i): part["invoice"].strip()
                    for i, part in enumerate(parts, 1)
                },
            },
        )
        matches[str(pos)] = str(serial)
    elif action == "depreciate":
        source = text(data.get("source"))
        asset = index.get(source)
        require(
            asset
            and len(asset) > 10
            and asset[4] > 0
            and source not in meta.get("fixed", {}).get("allocated", {})
            and asset[2] in ASSETS
            and asset[1] not in reversed_ids
            and asset[7] in ("Prima nota di prova", "Fattura di acquisto"),
            "Cespite non disponibile",
        )
        when = day(data.get("date"))
        require(when >= asset[0] and when.endswith("-12-31"))
        existing = [
            r
            for r in rows
            if len(r) > 11
            and r[11].get("asset") == source
            and r[1] not in reversed_ids
            and r[4] > 0
        ]
        require(
            all(r[0] < when for r in existing),
            "Quota già registrata o esercizio successivo già elaborato",
        )
        value = amount(data.get("value"))
        require(
            value <= asset[4] - sum(r[4] for r in existing),
            "Quota superiore al valore residuo",
        )
        suffix = asset[2][2:]
        note = f"Ammortamento {asset[1]} · {asset[3]}"
        write(
            when,
            "AM",
            "Ammortamento",
            [
                ("75" + suffix, value, note, "", "", ""),
                ("16" + suffix, -value, note, "", "", ""),
            ],
            {"asset": source},
        )
    elif action == "adjust":
        start, end = day(data.get("start")), day(data.get("end"))
        cfg = meta.get("ledger", {})
        cutoff = bounds(cfg, fiscal(cfg, start))[1]
        require(
            start <= cutoff < end and fiscal(cfg, end) == fiscal(cfg, start) + 1,
            "Indica due esercizi consecutivi",
        )
        kind = text(data.get("kind"))
        require(kind in ACCRUALS)
        code = text(data.get("code"))
        require(code in seed[5], "Scegli un conto economico")
        total = amount(data.get("total"))
        note = text(data.get("note"))
        require(
            not any(
                len(r) > 11
                and r[11].get("kind") == kind
                and r[11]["start"] == start
                and r[11]["end"] == end
                and r[2] == code
                and r[3] == note
                and r[1] not in reversed_ids
                for r in rows
            ),
            "Assestamento già presente",
        )
        span = (date.fromisoformat(end) - date.fromisoformat(start)).days + 1
        tail = (date.fromisoformat(end) - date.fromisoformat(cutoff)).days
        days = tail if kind.startswith("Risconto") else span - tail
        value = amount((total * days + span // 2) // span)
        balance = cfg.get("mappings", {}).get(kind, ACCRUALS[kind])
        signed = value if kind.endswith("attivo") else -value
        write(
            cutoff,
            "AS",
            kind,
            [(balance, signed, note, "", "", ""), (code, -signed, note, "", "", "")],
            dict(kind=kind, start=start, end=end, total=total, days=days, span=span),
        )
    elif action == "release":
        ref = text(data.get("target"))
        pair = [
            r
            for r in rows
            if r[1] == ref and r[10] and len(r) > 11 and r[11].get("kind")
        ]
        require(
            len(pair) == 2
            and ref not in reversed_ids
            and not any(
                len(r) > 11 and r[11].get("release") == ref and r[1] not in reversed_ids
                for r in rows
            ),
            "Assestamento non disponibile",
        )
        effective = max(
            [(date.fromisoformat(pair[0][0]) + timedelta(days=1)).isoformat()]
            + [
                reversed_ids[r[1]]
                for r in rows
                if len(r) > 11 and r[11].get("release") == ref and r[1] in reversed_ids
            ]
        )
        require(data.get("date", effective) == effective, "Data di giroconto cambiata")
        write(
            effective,
            "GI",
            "Giroconto",
            [(r[2], -r[4], f"Giroconto {ref} · {r[3]}", "", "", "") for r in pair],
            {"release": ref},
        )
    elif action == "unlink":
        ref = text(data.get("payment"))
        require(ref in links and int(ref) < 900000)
        writable(meta, index[ref][0])
        del links[ref]
    elif action == "reverse":
        target = text(data.get("target"))
        group = [r for r in rows if r[1] == target and r[10]]
        require(
            group
            and not any(len(r) > 11 and r[11].get("reverses") == target for r in rows),
            "Registrazione già stornata",
        )
        require(not group[0][7].startswith("Storno"))
        if len(group[0]) > 11 and "line" in group[0][11]:
            require(
                not any(
                    len(r) > 11
                    and r[11].get("line") == group[0][11]["line"]
                    and r[1] not in reversed_ids
                    and r[1] != target
                    and r[6] > group[0][6]
                    for r in rows
                ),
                "Storna prima le note successive della stessa riga",
            )
        ids = {str(r[6]) for r in group}
        when = day(data.get("date"))
        # A dependent is effective on [posting, reversal). A same-day
        # cancellation has an empty interval even if both dates are later.
        require(
            not any(
                len(r) > 11
                and (r[11].get("asset") in ids or r[11].get("release") == target)
                and (r[1] not in reversed_ids or reversed_ids[r[1]] > max(when, r[0]))
                for r in rows
            ),
            "Storna prima i movimenti collegati",
        )
        if len(group[0]) > 11 and group[0][11].get("credit"):
            errors = credit_interval_errors(
                active, {**reversed_ids, target: when}, group[0][11]["line"], cfg
            )
            require(
                next(errors, None) is None,
                "Verifica IVA: storno precedente a una nota collegata ancora efficace",
            )
        check_statement_reversal(ids, when, group[0][0])
        check_date(group[0], when)
        writable(meta, group[0][0])
        require(
            fiscal(meta.get("ledger", {}), when)
            == fiscal(meta.get("ledger", {}), group[0][0]),
            "Storna nello stesso esercizio",
        )
        require(when >= group[0][0])
        if len(group[0]) > 11 and "opening_item" in group[0][11]:
            origin, item, settled = group[0][11]["opening_item"]
            meta["settlements"][origin][item] -= settled
        removed = {ref: links[ref] for ref in ids if ref in links}
        for r in group:
            require(
                str(r[6]) not in matches.values(),
                "Rimuovi prima l’abbinamento bancario",
            )
            require(
                not any(v[0] == str(r[6]) for v in links.values()),
                "Storna prima i pagamenti collegati",
            )
            links.pop(str(r[6]), None)
        write(
            when,
            "ST",
            "Storno · " + group[0][7],
            [
                (r[2], -r[4], "Storno " + target + " · " + r[3], r[5], r[8], r[9])
                for r in group
            ],
            {"reverses": target, "removed": removed},
        )
    elif action == "import":
        incoming = data.get("lines")
        require(isinstance(incoming, list) and 1 <= len(incoming) <= 2000)
        require(data.get("account", BANK) == BANK)
        identifiers = data.get("ids")
        require(
            identifiers is None
            or isinstance(identifiers, list)
            and len(identifiers) == len(incoming)
        )
        reviews = data.get("resolutions", {})
        require(isinstance(reviews, dict))
        positions = meta.get("bank_ids", {})
        tagged = set(positions.values())
        known = {}
        for pos, line in enumerate(bank):
            known.setdefault(statement_key(line), []).append(pos)
        for i, line in enumerate(incoming):
            require(isinstance(line, list) and len(line) == 3 and type(line[2]) is int)
            if not staging(meta, day(line[0])):
                writable(meta, line[0])
            text(line[1], 300)
            require(len(line[1]) <= 300)
            checked = tuple(line)
            amount(abs(line[2]))
            identity = None
            if identifiers is not None and identifiers[i] is not None:
                identity = text(identifiers[i], 128)
                positions = meta.setdefault("bank_ids", {})
                if identity in positions:
                    accepted = meta.get("bank_id_lines", {}).get(
                        identity, bank[positions[identity]]
                    )
                    require(
                        tuple(accepted) == checked,
                        "Riferimento bancario in conflitto",
                    )
                    continue
            candidates = [
                pos
                for pos in known.get(statement_key(checked), [])
                if not identity or pos not in tagged
            ]
            target = len(bank)
            if candidates:
                decision = reviews.get(str(i))
                require(
                    isinstance(decision, dict)
                    and type(decision.get("pos")) is int
                    and decision["pos"] in candidates
                    and decision.get("choice") in ("same", "distinct"),
                    f"Riga {i+1} da verificare con i movimenti {candidates}",
                )
                if decision["choice"] == "same":
                    target = decision["pos"]
                meta.setdefault("bank_reviews", []).append(
                    dict(
                        pos=decision["pos"],
                        choice=decision["choice"],
                        reference=text(decision.get("reference"), 128),
                        line=list(checked),
                        bank_id=identity,
                        target=target,
                    )
                )
            if identity:
                if target < len(bank) and tuple(bank[target]) != checked:
                    meta.setdefault("bank_id_lines", {})[identity] = list(checked)
                positions[identity] = target
                tagged.add(target)
            if target < len(bank):
                continue
            known.setdefault(statement_key(checked), []).append(target)
            require(len(bank) < 10000)
            bank.append(list(checked))
    elif action in ("match", "unmatch"):
        pos = data.get("pos")
        require(type(pos) is int and 0 <= pos < len(bank))
        when, _, value = bank[pos]
        if not staging(meta, when):
            writable(meta, when)
        if action == "match":
            ref = text(data.get("ref"))
            r = index.get(ref)
            require(
                r
                and r[2] == BANK
                and r[4] == value
                and (
                    r[0][:4] == when[:4]
                    or (
                        r[0][5:7] == "12"
                        and when[5:7] == "01"
                        and int(when[:4]) == int(r[0][:4]) + 1
                    )
                )
                and r[1] not in reversed_ids
                and "reverses" not in (r[11] if len(r) > 11 else {})
                and (len(r) <= 11 or r[11].get("statement", pos) == pos)
                and not any(
                    x[2] == BANK
                    and len(x) > 11
                    and x[11].get("statement") == pos
                    and x[1] not in reversed_ids
                    and str(x[6]) != ref
                    for x in active
                )
                and ref not in matches.values()
                and str(pos) not in matches,
                "Movimenti incompatibili o già abbinati",
            )
            require(
                r[0] >= available_from(pos),
                "Pagamento precedente allo storno del movimento bancario",
            )
            if staging(meta, when):
                require(r[0].startswith(f"{int(when[:4])-1}-12-"))
            if distant_match(r[0], when):
                require(data.get("reason"), "Indica il motivo dello scarto tra le date")
                meta.setdefault("match_reasons", {})[str(pos)] = text(
                    data["reason"], 500
                )
            matches[str(pos)] = ref
        else:
            require(str(pos) in matches)
            linked = index.get(matches[str(pos)])
            require(
                linked and int(linked[0][:4]) not in closed,
                "Riapri prima l’esercizio del pagamento",
            )
            history_refs = meta.setdefault("statement_history", {}).setdefault(
                str(pos), []
            )
            if matches[str(pos)] not in history_refs:
                history_refs.append(matches[str(pos)])
            meta.get("match_reasons", {}).pop(str(pos), None)
            del matches[str(pos)]
    elif action in ("close", "reopen"):
        year = data.get("year")
        first = meta.get("ledger", {}).get(
            "first_year", meta.get("first_year", LEGACY_FIRST_YEAR)
        )
        require(type(year) is int and first <= year <= 9998)
        if action == "close":
            require(year == first + len(closed), "Chiudi prima l’esercizio precedente")
            require(
                not any(not r[10] and fiscal(cfg, r[0]) == year for r in rows),
                "Contabilizza o elimina le bozze",
            )
            require(
                not sum(r[4] for r in active if fiscal(cfg, r[0]) == year),
                "Esercizio non bilanciato",
            )
            if meta.get("ledger", {}).get("managed"):
                from .orbita_registry import closing_checks

                report = closing_checks(meta, rows, year)
                require(
                    not report["blocked"],
                    "Verificare chiusura: " + ", ".join(report["exceptions"]),
                )
                closed.append(year)
                return
            report = reconcile(history, rows, meta, year, profile_data)
            if report["blocked"]:
                require(
                    not any(x["type"] == "xml_pending" for x in report["exceptions"]),
                    "Chiusura sospesa: registrazione XML da completare o escludere",
                )
                require(
                    not any(x["type"] == "xml_conflict" for x in report["exceptions"]),
                    "Chiusura sospesa: versioni XML in conflitto",
                )
                require(
                    not any(
                        e["type"]
                        in (
                            "duplicate_cash",
                            "credit_vat_interval",
                            "duplicate_supplier_document",
                            "allocation",
                            "source_mismatch",
                            "bank_amount",
                        )
                        for e in report["exceptions"]
                    ),
                    "Risolvi prima le incongruenze nei collegamenti",
                )
                require(
                    data.get("exercise") is True and text(data.get("reason"), 500),
                    "Chiusura sospesa: "
                    + ", ".join(
                        sorted({e["type"] for e in report["exceptions"] if e["blocks"]})
                    ),
                )
                meta.setdefault("exercise_closes", []).append(
                    dict(report=report, reason=data["reason"])
                )
            closed.append(year)
        else:
            require(
                closed and closed[-1] == year, "Riapri prima l’ultimo esercizio chiuso"
            )
            neutral = {r[1] for r in rows if reversed_ids.get(r[1]) == r[0]}
            require(
                not any(
                    fiscal(meta.get("ledger", {}), r[0]) > year
                    and not (
                        len(r) > 10
                        and (
                            r[1] in neutral
                            or len(r) > 11
                            and r[11].get("reverses") in neutral
                        )
                    )
                    for r in rows
                    + [
                        b
                        for b in bank
                        if meta.get("ledger")
                        or (year > first and not b[0].startswith(f"{year+1}-01-"))
                    ]
                ),
                "Sono presenti dati nel nuovo esercizio",
            )
            if cfg.get("managed"):
                require(
                    not any(
                        fiscal(cfg, line["date"]) > year
                        for book in meta.get("cashbook", {})
                        .get("accounts", {})
                        .values()
                        for line in book["lines"].values()
                    ),
                    "Movimenti bancari nel nuovo esercizio",
                )
            closed.pop()
    else:
        raise HTTPException(422)
