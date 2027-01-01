"""Local FatturaPA evidence. Registration is intentionally unavailable over HTTP."""

import hashlib
import json
import re
from datetime import date, timedelta
from decimal import Decimal

from defusedxml import ElementTree as ET
from fastapi import HTTPException

from .orbita_books import roles, day, require, xml_identity, xml_origin


def digest(value):
    return hashlib.sha256(value).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def parse(raw, sale):
    require(isinstance(raw, bytes) and len(raw) <= 2_000_000)
    try:
        content = raw.decode("utf-8-sig")
        require(not re.search(r"<!DOCTYPE|<!ENTITY|\x00", content, re.I))
        root = ET.fromstring(content, forbid_dtd=True)
        for node in root.iter():
            node.tag = node.tag.split("}")[-1]
        require(root.tag == "FatturaElettronica")

        def one(parent, key):
            found = list(parent.iter(key))
            require(len(found) == 1, f"Controlla {key}")
            return found[0]

        def field(parent, key):
            node = one(parent, key)
            require(not len(node) and (node.text or "").strip())
            return node.text.strip()

        def cents(parent, key):
            value = field(parent, key)
            require(re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2}0*)?", value))
            return int(Decimal(value) * 100)

        def rate(row):
            match = re.fullmatch(r"(4|5|10|22)(?:\.0+)?", field(row, "AliquotaIVA"))
            require(match)
            return match[1]

        header = one(root, "FatturaElettronicaHeader")
        body = one(root, "FatturaElettronicaBody")

        def identity(role):
            vat = one(role, "IdFiscaleIVA")
            return (field(vat, "IdPaese") + field(vat, "IdCodice")).upper()

        seller = one(header, "CedentePrestatore")
        buyer = one(header, "CessionarioCommittente")
        entity = one(buyer if sale else seller, "Anagrafica")
        party = (
            field(entity, "Denominazione")
            if entity.find(".//Denominazione") is not None
            else field(entity, "Nome") + " " + field(entity, "Cognome")
        )
        general = one(body, "DatiGeneraliDocumento")
        require(
            field(general, "Divisa") == "EUR"
            and general.find(".//ScontoMaggiorazione") is None
        )
        for key in (
            "DatiRitenuta",
            "DatiBollo",
            "DatiCassaPrevidenziale",
            "Arrotondamento",
            "Natura",
            "SpeseAccessorie",
        ):
            require(body.find(".//" + key) is None)
        require(all((x.text or "").strip() == "I" for x in body.iter("EsigibilitaIVA")))
        when = day(field(general, "Data"))
        number = field(general, "Numero")
        total = cents(general, "ImportoTotaleDocumento")
        goods = one(body, "DatiBeniServizi")
        detail = [
            dict(
                line=field(x, "NumeroLinea"),
                description=field(x, "Descrizione"),
                rate=rate(x),
                base=cents(x, "PrezzoTotale"),
            )
            for x in goods.iter("DettaglioLinee")
        ]
        groups = [
            dict(
                rate=rate(x),
                base=cents(x, "ImponibileImporto"),
                tax=cents(x, "Imposta"),
            )
            for x in goods.iter("DatiRiepilogo")
        ]
        require(sum(g["base"] + g["tax"] for g in groups) == total)
        if body.find(".//DettaglioPagamento") is not None:
            require(cents(one(body, "DettaglioPagamento"), "ImportoPagamento") == total)
        explicit = body.find(".//DataScadenzaPagamento") is not None
        due = day(field(body, "DataScadenzaPagamento")) if explicit else when
        terms = dict(basis="explicit" if explicit else "proposed", days=0, start=when)
        if body.find(".//GiorniTerminiPagamento") is not None:
            days = field(body, "GiorniTerminiPagamento")
            require(re.fullmatch("[0-9]{1,4}", days))
            start = day(field(body, "DataRiferimentoTerminiPagamento"))
            terms = dict(basis="relative", days=int(days), start=start)
            calculated = (
                date.fromisoformat(start) + timedelta(days=int(days))
            ).isoformat()
            require(not explicit or due == calculated)
            due = calculated
        source = dict(
            seller=identity(seller),
            buyer=identity(buyer),
            party=party,
            type=field(general, "TipoDocumento"),
            number=number,
            date=when,
            total=total,
            items=groups,
            detail=detail,
            terms=terms,
            due=due,
        )
        xml_origin(source, detail, total, number, when, [])
        return source
    except (ValueError, OverflowError, ET.ParseError) as exc:
        raise HTTPException(422, "XML non valido") from exc


def verify(db, uid, source, sale, offline):
    declared = canonical(source)
    row = db.execute(
        "SELECT digest FROM xml_registry WHERE workspace=? AND sale=? AND declaration=?",
        (uid, sale, declared),
    ).fetchone()
    require(row, "Registra prima l’originale XML nella copia locale")
    if offline:
        require(
            db.execute(
                "SELECT 1 FROM sqlite_master WHERE name='local_originals'"
            ).fetchone(),
            "Ripristina gli originali XML locali",
        )
        raw = db.execute(
            "SELECT original FROM local_originals WHERE digest=?", row
        ).fetchone()
        require(
            raw
            and digest(raw[0]) == row[0]
            and canonical(parse(raw[0], sale)) == declared,
            "Originale non verificato",
        )
    return row[0]


def fingerprint(lines):
    # The posted bit is the only allowed change after review.
    return digest(canonical([r[:10] + r[11:] for r in lines]).encode())


def manual_declaration(lines, profile, groups):
    """Compare the mapped invoice to original economic figures, independent of ledger codes."""
    head = lines[0]
    customer, _, _, VAT = roles(profile.get("ledger", {}))
    sale = head[2] == customer
    company = profile.get("company")
    other = profile.get("customers" if sale else "suppliers", {}).get(
        head[8 if sale else 9]
    )
    seller, buyer = (company, other) if sale else (other, company)
    key = (seller, buyer, head[0][:4], head[11]["number"].strip().casefold())
    if key not in groups:
        return key, None
    totals = {}
    for row in lines[1:]:
        rate = row[5][1:].lstrip("0") or "0"
        bucket = totals.setdefault(rate, [0, 0])
        bucket[int(row[2] in VAT)] += abs(row[4])
    for declaration in groups[key]:
        src = json.loads(declaration)
        if (
            "items" in src
            and src["date"] == head[0]
            and src["total"] == abs(head[4])
            and (
                src.get("terms", {}).get("basis") == "proposed"
                or src["due"] == head[11]["due"]
            )
            and totals == {g["rate"]: [g["base"], g["tax"]] for g in src["items"]}
        ):
            return key, declaration
    return key, canonical(
        dict(manual=head[1], date=head[0], total=head[4], groups=totals)
    )


def review_cases(db, uid, rows, metadata, profile=None):
    """Rebuild from originals and journal, including pre-registry entries."""
    groups = {}
    profile = profile or {}
    for declaration, sha, sale in db.execute(
        "SELECT declaration,digest,sale FROM xml_registry WHERE workspace=?", (uid,)
    ):
        source = json.loads(declaration)
        if (
            profile.get("company")
            and source["seller" if sale else "buyer"] != profile["company"]
        ):
            continue  # Quarantine foreign evidence without deleting the local file.
        groups.setdefault(xml_identity(source), {})[canonical(source)] = sha
    if not groups:
        return []
    reversed_ids = {
        r[11]["reverses"] for r in rows if len(r) > 11 and "reverses" in r[11]
    }
    entries = {}
    invoices = {}
    for row in rows:
        if len(row) > 11 and row[7].startswith("Fattura"):
            invoices.setdefault(row[1], []).append(row)
    for lines in invoices.values():
        row = lines[0]
        source = row[11].get("source")
        if source:
            key = xml_identity(source)
            declaration = canonical(source)
        else:
            key, declaration = manual_declaration(lines, profile, groups)
        if key not in groups:
            continue
        sha = groups[key].setdefault(
            declaration, "legacy-" + digest(declaration.encode())
        )
        entries.setdefault(key, {})[row[1]] = dict(
            version=sha, reversed=row[1] in reversed_ids, posted=row[10]
        )
    cases = []
    for key, versions in groups.items():
        if len(versions) < 2:
            continue
        refs = sorted(versions.values())
        vouchers = entries.get(key, {})
        selected = None
        excluded = False
        for decision in reversed(metadata.get("xml_decisions", [])):
            if decision["identity"] == list(key):
                if decision["versions"] == refs:
                    selected = decision["selected"]
                    excluded = decision.get("excluded", False)
                break
        if any(
            not v["reversed"] and v["version"] != selected for v in vouchers.values()
        ):
            selected = None
        pending = bool(
            selected
            and not excluded
            and not any(
                v["posted"] and not v["reversed"] and v["version"] == selected
                for v in vouchers.values()
            )
        )
        cases.append(
            dict(
                identity=list(key),
                versions=refs,
                vouchers=vouchers,
                selected=selected,
                pending=pending,
                excluded=excluded,
            )
        )
    return cases


def check_choice(metadata, sha):
    for case in metadata.get("xml_cases", []):
        if sha in case["versions"]:
            require(
                case["selected"] == sha and not case.get("excluded"),
                "Versioni XML in conflitto: verifica gli originali",
            )


def adjudicate(db, uid, metadata, data, actor):
    selected = data.get("selected")
    case = next(
        (c for c in metadata.get("xml_cases", []) if selected in c["versions"]), None
    )
    require(
        case
        and case["versions"] == data.get("versions")
        and data.get("reason", "").strip(),
        "Indica tutte le versioni XML e il motivo della scelta",
    )
    row = db.execute(
        "SELECT declaration,sale FROM xml_registry WHERE workspace=? AND digest=?",
        (uid, selected),
    ).fetchone()
    require(
        row and verify(db, uid, json.loads(row[0]), row[1], True) == selected,
        "Seleziona un originale XML registrato",
    )
    require(
        all(
            v["reversed"] or v["version"] == selected for v in case["vouchers"].values()
        ),
        "Elimina la bozza o storna prima la registrazione XML incompatibile",
    )
    exclude = data.get("exclude", False)
    require(
        type(exclude) is bool
        and (not exclude or all(v["reversed"] for v in case["vouchers"].values())),
        "Storna prima di escludere il documento XML",
    )
    case["excluded"] = exclude
    case["selected"] = selected
    metadata.setdefault("xml_decisions", []).append(
        dict(**case, actor=actor, reason=data["reason"].strip())
    )
