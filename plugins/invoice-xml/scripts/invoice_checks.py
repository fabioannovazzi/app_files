"""Local arithmetic and field consistency checks, distinct from SdI acceptance."""

from __future__ import annotations

import re
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import Any

__all__ = ["check_invoice", "read_invoice"]

CENT = Decimal("0.01")
ZERO = Decimal("0")

_FISCAL_CODE_ODD_VALUES = {
    character: value
    for character, value in zip(
        "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        (
            1,
            0,
            5,
            7,
            9,
            13,
            15,
            17,
            19,
            21,
            1,
            0,
            5,
            7,
            9,
            13,
            15,
            17,
            19,
            21,
            2,
            4,
            18,
            20,
            11,
            3,
            6,
            8,
            12,
            14,
            16,
            10,
            22,
            25,
            24,
            23,
        ),
        strict=True,
    )
}


def _valid_italian_numeric_code(value: str) -> bool:
    """Verify the statutory check digit for an 11-digit Italian fiscal ID."""
    if not re.fullmatch(r"\d{11}", value):
        return False
    total = sum(int(value[index]) for index in range(0, 10, 2))
    for index in range(1, 10, 2):
        doubled = int(value[index]) * 2
        total += doubled if doubled < 10 else doubled - 9
    return int(value[-1]) == (10 - total % 10) % 10


def _valid_italian_fiscal_code(value: str) -> bool:
    """Verify the fixed control character without inferring registry identity."""
    if re.fullmatch(r"\d{11}", value):
        return _valid_italian_numeric_code(value)
    if not re.fullmatch(r"[A-Z0-9]{15}[A-Z]", value):
        return False
    total = 0
    for index, character in enumerate(value[:15], start=1):
        total += (
            _FISCAL_CODE_ODD_VALUES[character]
            if index % 2
            else int(character) if character.isdigit() else ord(character) - ord("A")
        )
    return value[-1] == chr(ord("A") + total % 26)


def _check_italian_party_identity(
    party: dict[str, Any], label: str, issues: list[str]
) -> None:
    """Apply only mechanically verifiable fiscal-ID and local-coherence rules."""
    vat = party.get("IdFiscaleIVA")
    fiscal_code = party.get("CodiceFiscale")
    italian_vat = vat if isinstance(vat, dict) and vat.get("IdPaese") == "IT" else None
    if italian_vat is not None and not _valid_italian_numeric_code(
        italian_vat.get("IdCodice", "")
    ):
        issues.append(
            f"{label}: Italian VAT number has invalid structure or check digit"
        )
    if fiscal_code is not None and (
        not isinstance(fiscal_code, str) or not _valid_italian_fiscal_code(fiscal_code)
    ):
        issues.append(
            f"{label}: Italian fiscal code has invalid structure or check character"
        )


def _rows(value: Any) -> list[dict[str, Any]]:
    return value if isinstance(value, list) else [value]


def _amount(row: dict[str, Any], field: str, default: str | None = None) -> Decimal:
    value = row.get(field, default)
    if not isinstance(value, str):
        raise ValueError(f"Missing decimal {field}")
    try:
        amount = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid decimal {field}") from exc
    if not amount.is_finite():
        raise ValueError(f"Nonfinite decimal {field}")
    return amount


def _key(row: dict[str, Any]) -> tuple[Decimal, str]:
    return _amount(row, "AliquotaIVA"), row.get("Natura", "")


def _vat_consistency(
    row: dict[str, Any], label: str, issues: list[str], invoice_date: str
) -> None:
    rate, nature = _key(row)
    if (rate == ZERO) != bool(nature):
        issues.append(
            f"{label}: Natura is required at zero VAT and excluded at nonzero VAT"
        )
    if nature.startswith("N6") and row.get("EsigibilitaIVA") == "S":
        issues.append(f"{label}: reverse charge and split payment conflict")
    if invoice_date >= "2021-01-01" and nature in {"N2", "N3", "N6"}:
        issues.append(
            f"{label}: generic Natura {nature} is retired from 2021; review the specific code"
        )


def check_invoice(
    invoice: dict[str, Any], route: str, transmission_mode: str
) -> list[str]:
    """Check schema-valid fields without choosing tax codes or changing amounts.

    Decimal arithmetic is required for reproducible money. The cent tolerance is
    this workflow's reconciliation policy, not a claim to reproduce all SdI rules.
    Complex header adjustments are withheld until separately qualified; no fields
    are silently removed in order to make a document exportable.
    """
    issues: list[str] = []
    header = invoice["FatturaElettronicaHeader"]
    transmission = header["DatiTrasmissione"]
    transmitter = transmission["IdTrasmittente"]
    if transmitter["IdPaese"] == "IT" and not _valid_italian_fiscal_code(
        transmitter["IdCodice"]
    ):
        issues.append(
            "Transmitter: Italian fiscal identifier has invalid structure or check digit"
        )
    supplier = header["CedentePrestatore"]["DatiAnagrafici"]
    customer = header["CessionarioCommittente"]["DatiAnagrafici"]
    _check_italian_party_identity(supplier, "Supplier", issues)
    _check_italian_party_identity(customer, "Customer", issues)
    if transmission_mode not in {"supplier_direct", "intermediary"}:
        issues.append("Select supplier_direct or intermediary transmission mode")
    elif transmission_mode == "supplier_direct":
        supplier_vat = supplier["IdFiscaleIVA"]
        # A local equality check binds the reviewed transmitter to the supplier;
        # it does not establish the VAT/tax-code association in the tax registry.
        supplier_code = supplier.get("CodiceFiscale")
        expected = (
            {"IdPaese": "IT", "IdCodice": supplier_code}
            if supplier_vat["IdPaese"] == "IT" and supplier_code
            else supplier_vat
        )
        if transmitter != expected:
            issues.append(
                "Direct transmission requires IdTrasmittente to match the supplier fiscal identity"
            )
    if transmission["FormatoTrasmissione"] != "FPR12":
        issues.append("Only ordinary private-recipient FPR12 export is qualified")
    if len(transmission["CodiceDestinatario"]) != 7:
        issues.append("FPR12 requires a seven-character recipient code")
    if (
        transmission.get("PECDestinatario")
        and transmission["CodiceDestinatario"] != "0000000"
    ):
        issues.append("PEC routing requires recipient code 0000000")
    if route not in {"domestic", "foreign_integration"}:
        issues.append("Select and review domestic or foreign_integration preparation")
    bodies = _rows(invoice["FatturaElettronicaBody"])
    identities: set[tuple[str, str, str]] = set()
    with localcontext() as context:
        context.prec = 50
        for index, body in enumerate(bodies):
            label = f"Invoice body {index + 1}"
            general = body["DatiGenerali"]["DatiGeneraliDocumento"]
            document_type = general["TipoDocumento"]
            allowed = (
                {"TD17", "TD18", "TD19"}
                if route == "foreign_integration"
                else {
                    "TD01",
                    "TD02",
                    "TD03",
                    "TD04",
                    "TD05",
                    "TD06",
                    "TD24",
                    "TD25",
                    "TD26",
                }
            )
            if document_type not in allowed:
                issues.append(f"{label}: document type is outside the selected route")
            identity = (document_type, general["Data"], general["Numero"])
            if identity in identities:
                issues.append(f"{label}: duplicate invoice identity within the export")
            identities.add(identity)
            if route == "foreign_integration":
                if (
                    header["CedentePrestatore"]["DatiAnagrafici"]["IdFiscaleIVA"][
                        "IdPaese"
                    ]
                    == "IT"
                ):
                    issues.append(
                        f"{label}: foreign integration needs the supplier's foreign identifier"
                    )
                customer = header["CessionarioCommittente"]["DatiAnagrafici"]
                if customer.get("IdFiscaleIVA", {}).get("IdPaese") != "IT":
                    issues.append(
                        f"{label}: foreign integration requires the Italian customer's VAT identity"
                    )
                links = body["DatiGenerali"].get("DatiFattureCollegate", [])
                if not links or any(not row.get("Data") for row in _rows(links)):
                    issues.append(
                        f"{label}: record original invoice number and date separately"
                    )
            if general["Divisa"] != "EUR":
                issues.append(
                    f"{label}: this export profile requires reviewed EUR amounts and conversion evidence"
                )
            for special in ("DatiBollo", "ScontoMaggiorazione", "Art73"):
                if special in general:
                    issues.append(
                        f"{label}: {special} total reconciliation is not yet qualified; retained for review"
                    )
            lines = _rows(body["DatiBeniServizi"]["DettaglioLinee"])
            summaries = _rows(body["DatiBeniServizi"]["DatiRiepilogo"])
            line_numbers: set[int] = set()
            bases: dict[tuple[Decimal, str], Decimal] = defaultdict(lambda: ZERO)
            for line in lines:
                number = int(line["NumeroLinea"])
                if number in line_numbers:
                    issues.append(f"{label}: duplicate line number {number}")
                line_numbers.add(number)
                _vat_consistency(
                    line, f"{label}, line {number}", issues, general["Data"]
                )
                unit = _amount(line, "PrezzoUnitario")
                for adjustment in _rows(line.get("ScontoMaggiorazione", [])):
                    if "Importo" not in adjustment and "Percentuale" not in adjustment:
                        issues.append(
                            f"{label}, line {number}: discount/surcharge has no value"
                        )
                        continue
                    adjustment_amount = (
                        _amount(adjustment, "Importo")
                        if "Importo" in adjustment
                        else unit * _amount(adjustment, "Percentuale") / 100
                    )
                    unit += (
                        adjustment_amount
                        if adjustment["Tipo"] == "MG"
                        else -adjustment_amount
                    )
                expected = unit * _amount(line, "Quantita", "1")
                if abs(expected - _amount(line, "PrezzoTotale")) > CENT:
                    issues.append(
                        f"{label}, line {number}: quantity × adjusted unit price does not reconcile to line total"
                    )
                bases[_key(line)] += _amount(line, "PrezzoTotale")
                if line.get("Ritenuta") == "SI" and not general.get("DatiRitenuta"):
                    issues.append(
                        f"{label}, line {number}: withholding flagged without DatiRitenuta"
                    )
            for contribution in _rows(general.get("DatiCassaPrevidenziale", [])):
                _vat_consistency(
                    contribution,
                    f"{label}, pension contribution",
                    issues,
                    general["Data"],
                )
                bases[_key(contribution)] += _amount(
                    contribution, "ImportoContributoCassa"
                )
            summarized: dict[tuple[Decimal, str], Decimal] = defaultdict(lambda: ZERO)
            gross = ZERO
            for summary in summaries:
                _vat_consistency(
                    summary, f"{label}, VAT summary", issues, general["Data"]
                )
                taxable = _amount(summary, "ImponibileImporto")
                tax = _amount(summary, "Imposta")
                expected_tax = (
                    taxable * _amount(summary, "AliquotaIVA") / 100
                ).quantize(CENT, rounding=ROUND_HALF_UP)
                if abs(expected_tax - tax) > CENT:
                    issues.append(
                        f"{label}: VAT amount does not reconcile to taxable base × rate"
                    )
                summarized[_key(summary)] += taxable - _amount(
                    summary, "Arrotondamento", "0"
                )
                gross += taxable + tax
            if set(bases) != set(summarized):
                issues.append(
                    f"{label}: line/contribution VAT groups differ from summary groups"
                )
            for group in set(bases) | set(summarized):
                if abs(bases[group] - summarized[group]) > CENT:
                    issues.append(
                        f"{label}: taxable summary does not reconcile to lines and contributions for VAT group {group}"
                    )
            if "ImportoTotaleDocumento" not in general:
                issues.append(f"{label}: review and supply the document total")
            elif (
                abs(
                    gross
                    + _amount(general, "Arrotondamento", "0")
                    - _amount(general, "ImportoTotaleDocumento")
                )
                > CENT
            ):
                issues.append(
                    f"{label}: document total does not reconcile to taxable bases, VAT and rounding"
                )
    return issues


def read_invoice(raw: bytes, mode: str = "supplier_direct") -> dict[str, Any]:
    """Read one domestic EUR supplier invoice or credit, retaining source identity.

    This is a narrow inbound posting profile. It does not certify SdI acceptance.
    """
    from datetime import date
    from hashlib import sha256
    from defusedxml import ElementTree

    if not isinstance(raw, bytes) or len(raw) > 2_000_000:
        raise ValueError("Invalid invoice size")
    root = ElementTree.fromstring(raw, forbid_dtd=True)
    if (
        root.tag.split("}")[-1] != "FatturaElettronica"
        or root.get("versione") != "FPR12"
    ):
        raise ValueError("Expected FPR12")
    repeat = {"DettaglioLinee", "DatiRiepilogo", "ScontoMaggiorazione"}

    def unpack(node: Any, depth: int = 0) -> Any:
        if depth > 24:
            raise ValueError("Invoice nesting")
        if not len(node):
            return (node.text or "").strip()
        record: dict[str, Any] = {}
        for child in node:
            key = child.tag.split("}")[-1]
            value = unpack(child, depth + 1)
            if key in repeat:
                record.setdefault(key, []).append(value)
            elif key in record:
                raise ValueError(f"Repeated or multi-body field {key}")
            else:
                record[key] = value
        return record

    data = unpack(root)
    try:
        issues = check_invoice(data, "domestic", mode)
        if issues:
            raise ValueError(" / ".join(issues))
        header = data["FatturaElettronicaHeader"]
        supplier, buyer = [
            header[k]["DatiAnagrafici"]["IdFiscaleIVA"]
            for k in ("CedentePrestatore", "CessionarioCommittente")
        ]
        body = data["FatturaElettronicaBody"]
        general = body["DatiGenerali"]["DatiGeneraliDocumento"]
        kind = general["TipoDocumento"]
        number = general["Numero"]
        issued = date.fromisoformat(general["Data"])
        if (
            not number
            or kind not in ("TD01", "TD04", "TD24")
            or any(p["IdPaese"] != "IT" for p in (supplier, buyer))
        ):
            raise ValueError("Unsupported document identity")
        if any(
            k in general
            for k in ("DatiRitenuta", "DatiCassaPrevidenziale", "Arrotondamento")
        ):
            raise ValueError("Header adjustments require separate review")
        goods = body["DatiBeniServizi"]
        summaries = goods["DatiRiepilogo"]
        if any(
            r.get("EsigibilitaIVA", "I") != "I"
            or "Arrotondamento" in r
            or "SpeseAccessorie" in r
            for r in summaries
        ):
            raise ValueError("Unsupported VAT settlement")

        def cents(row: dict, field: str) -> int:
            value = _amount(row, field) * 100
            if value != value.to_integral_value() or value < 0 or value >= 10**12:
                raise ValueError("Expected nonnegative exact cents")
            return int(value)

        net = sum(cents(r, "ImponibileImporto") for r in summaries)
        tax = sum(cents(r, "Imposta") for r in summaries)
        total = cents(general, "ImportoTotaleDocumento")
        if (
            not net
            or net + tax != total
            or sum(cents(r, "PrezzoTotale") for r in goods["DettaglioLinee"]) != net
        ):
            raise ValueError("Exact posting totals do not balance")
        due = None
        if "DatiPagamento" in body:
            payment = body["DatiPagamento"]["DettaglioPagamento"]
            if cents(payment, "ImportoPagamento") != total:
                raise ValueError("Payment differs from invoice")
            if "DataScadenzaPagamento" in payment:
                due = date.fromisoformat(payment["DataScadenzaPagamento"]).isoformat()
        return dict(
            party=supplier["IdCodice"],
            buyer=buyer["IdCodice"],
            document_no=number,
            document_date=issued.isoformat(),
            kind=kind,
            base=net,
            tax=tax,
            total=total,
            due=due,
            currency="EUR",
            sha256=sha256(raw).hexdigest(),
            descriptions=[r["Descrizione"] for r in goods["DettaglioLinee"]],
        )
    except (KeyError, TypeError, AttributeError, InvalidOperation) as exc:
        raise ValueError("Incomplete invoice") from exc
