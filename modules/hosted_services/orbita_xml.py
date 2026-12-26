"""Local FatturaPA evidence. Registration is intentionally unavailable over HTTP."""

import hashlib
import json
import re
from datetime import date, timedelta
from decimal import Decimal

from defusedxml import ElementTree as ET
from fastapi import HTTPException

from .orbita_books import day, require, xml_origin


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
