"""Simulation-only double entry, settlement and bank workflow. Amounts are cents."""

from datetime import date

from fastapi import HTTPException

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
    require(
        2031 <= year <= max([2032] + [x + 1 for x in meta.get("closed", [])])
        and year not in meta.get("closed", []),
        "Esercizio chiuso o non disponibile",
    )


def operate(seed, rows, meta, action, data):
    history, _, _, chart, people, _ = seed
    closed = meta.setdefault("closed", [])
    bank = meta.setdefault("bank", [])
    links = meta.setdefault("links", {})
    matches = meta.setdefault("matches", {})
    require(isinstance(data, dict))
    active = history + [r for r in rows if r[10]]
    index = {str(r[6]): r for r in active}
    reversed_ids = {
        r[11]["reverses"] for r in rows if len(r) > 11 and "reverses" in r[11]
    }
    serial = max([899999] + [r[6] for r in rows]) + 1

    def write(when, prefix, title, lines, info, posted=True):
        writable(meta, when)
        require(
            len(rows) + len(lines) <= 10000 and sum(x[1] for x in lines) == 0,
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
        for r in rows:
            if (
                r[2] == account
                and r[0][:4] == when[:4]
                and len(r) > 11
                and r[11].get("number", "").casefold() == number.casefold()
            ):
                require(not sale and r[9] != party, "Numero documento già utilizzato")
        lines = []
        total = 0
        for item in data["items"]:
            require(isinstance(item, dict))
            code = text(item.get("code"))
            require(
                code in chart
                and code
                not in (
                    SALES,
                    PURCHASES,
                    BANK,
                    "2720005",
                    "5205045",
                    "2720007",
                    "5205047",
                ),
                "Contropartita non valida",
            )
            base = amount(item.get("base"))
            rate = item.get("rate")
            require(rate in ("0", "4", "5", "10", "22", "UE22"))
            reverse = rate == "UE22"
            require(not reverse or not sale)
            tax = (base * (22 if reverse else int(rate)) + 50) // 100
            vat = "A612" if reverse else ("V" if sale else "A") + rate.zfill(3)
            total += base + (0 if reverse else tax)
            lines.append((code, -sign * base, note, vat, "", ""))
            if tax:
                lines.append(
                    (
                        "2720007" if reverse else ("5205045" if sale else "2720005"),
                        -sign * tax,
                        note,
                        vat,
                        "",
                        "",
                    )
                )
                if reverse:
                    lines.append(("5205047", -tax, note, vat, "", ""))
        require(total < 10**12)
        origin = {}
        if "xml" in data:
            xml = data["xml"]
            require(
                isinstance(xml, dict)
                and xml.get("type") in ("TD01", "TD24")
                and amount(xml.get("total")) == total,
                "Totale XML non coincidente",
            )
            origin = {"xml": text(xml.get("party"), 180), "type": xml["type"]}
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
        require(
            not any(
                len(r) > 11
                and r[0][:4] == when[:4]
                and r[2] == inv[2]
                and (inv[2] == SALES or r[9] == inv[9])
                and r[11].get("number", "").casefold() == number.casefold()
                for r in rows
            ),
            "Numero documento già utilizzato",
        )
        used = sum(
            abs(r[4])
            for r in rows
            if len(r) > 11
            and r[11].get("line") == source
            and r[2] == line[2]
            and r[1] not in reversed_ids
        )
        base = amount(data.get("base"))
        require(base + used <= abs(line[4]), "Imponibile superiore alla riga residua")
        rate = int(line[5][1:])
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
                    "5205045" if sign == 1 else "2720005",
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
            dict(number=number, line=source, credit=ident, original=inv[1]),
        )
        links[str(serial)] = [ident, gross]
    elif action == "split":
        pos = data.get("pos")
        require(
            type(pos) is int and 0 <= pos < len(bank) and str(pos) not in matches,
            "Movimento già abbinato o mancante",
        )
        when, note, bank_value = bank[pos]
        parts = data.get("parts")
        require(isinstance(parts, list) and 1 <= len(parts) <= 50)
        account = SALES if bank_value > 0 else PURCHASES
        sign = 1 if bank_value > 0 else -1
        lines = [(BANK, bank_value, note, "", "", "")]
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
                party is None or party == inv[8:10], "Seleziona una sola anagrafica"
            )
            party = inv[8:10]
            value = amount(part.get("value"))
            require(
                value
                <= sign * inv[4] - sum(v[1] for v in links.values() if v[0] == ident),
                "Importo superiore al residuo",
            )
            links[str(serial + len(lines))] = [ident, value]
            lines.append(
                (account, -sign * value, inv[1] + " · " + note, "", inv[8], inv[9])
            )
        require(
            sum(r[1] for r in lines) == 0,
            "La somma deve coincidere con il movimento bancario",
        )
        write(when, "REG", "Pagamento da estratto", lines, {"statement": pos})
        matches[str(pos)] = str(serial)
    elif action == "depreciate":
        source = text(data.get("source"))
        asset = index.get(source)
        require(
            asset
            and len(asset) > 10
            and asset[4] > 0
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
        cutoff = start[:4] + "-12-31"
        require(
            start <= cutoff < end
            and int(end[:4]) == int(start[:4]) + 1
            and int(start[:4]) <= 2032,
            "Indica due esercizi consecutivi, con inizio nel 2031 o 2032",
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
        balance = ACCRUALS[kind]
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
        write(
            str(int(pair[0][0][:4]) + 1) + "-01-01",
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
        require(
            not any(
                len(r) > 11
                and r[1] not in reversed_ids
                and (r[11].get("asset") in ids or r[11].get("release") == target)
                for r in rows
            ),
            "Storna prima i movimenti collegati",
        )
        when = day(data.get("date"))
        writable(meta, group[0][0])
        require(when[:4] == group[0][0][:4], "Storna nello stesso esercizio")
        require(when >= group[0][0])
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
            {"reverses": target},
        )
    elif action == "import":
        incoming = data.get("lines")
        require(
            isinstance(incoming, list)
            and 1 <= len(incoming) <= 2000
            and len(bank) + len(incoming) <= 10000
        )
        known = {tuple(line) for line in bank}
        for line in incoming:
            require(isinstance(line, list) and len(line) == 3 and type(line[2]) is int)
            writable(meta, line[0])
            checked = (line[0], text(line[1], 300), line[2])
            amount(abs(line[2]))
            require(
                checked not in known,
                "Movimento duplicato. Specifica un riferimento univoco.",
            )
            known.add(checked)
            bank.append(list(checked))
    elif action in ("match", "unmatch"):
        pos = data.get("pos")
        require(type(pos) is int and 0 <= pos < len(bank))
        when, _, value = bank[pos]
        writable(meta, when)
        if action == "match":
            ref = text(data.get("ref"))
            r = index.get(ref)
            require(
                r
                and r[2] == BANK
                and r[4] == value
                and r[0][:4] == when[:4]
                and ref not in matches.values()
                and str(pos) not in matches,
                "Movimenti incompatibili o già abbinati",
            )
            matches[str(pos)] = ref
        else:
            require(str(pos) in matches)
            del matches[str(pos)]
    elif action in ("close", "reopen"):
        year = data.get("year")
        require(type(year) is int and year in (2031, 2032))
        if action == "close":
            require(year == 2031 + len(closed), "Chiudi prima l’esercizio precedente")
            require(
                not any(not r[10] and r[0].startswith(str(year)) for r in rows),
                "Contabilizza o elimina le bozze",
            )
            require(
                not sum(r[4] for r in active if r[0].startswith(str(year))),
                "Esercizio non bilanciato",
            )
            closed.append(year)
        else:
            require(
                closed and closed[-1] == year, "Riapri prima l’ultimo esercizio chiuso"
            )
            require(
                not any(int(r[0][:4]) > max(year, 2032) for r in rows + bank),
                "Sono presenti dati nel nuovo esercizio",
            )
            closed.pop()
    else:
        raise HTTPException(422)
