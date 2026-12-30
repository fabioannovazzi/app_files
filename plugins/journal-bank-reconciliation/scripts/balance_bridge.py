"""Source-bound balance mapping and exact cutoff arithmetic; no matching decisions."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Mapping, Sequence

from bank_first import build_balance_bridge

__all__ = ["read_balance_evidence", "build_balance_bridge"]


def read_balance_evidence(
    path: Path | None,
    roots: Mapping[str, Path],
    rows: Mapping[str, Sequence[Mapping[str, Any]]],
) -> dict[str, Any]:
    """Replay reviewed PDF balance/date quotes against the actual input bytes.

    Mapping a quoted number to a closing balance remains an explicit agent or
    professional decision, just like input column mapping. Never guess from
    the final transaction date or an arbitrary excluded monetary column.
    """
    if path is None:
        return {
            "missing": [
                "Saldo banca datato e saldo partitario alla stessa data: mappatura delle fonti assente."
            ]
        }
    import pdfplumber
    from vera_assurance import parse_localized_decimal

    data = json.loads(path.read_text(encoding="utf-8"))
    if (
        not isinstance(data, dict)
        or data.get("schema_version") != "journal_bank.balance_evidence.v1"
    ):
        raise ValueError("Unknown balance evidence schema")
    result: dict[str, Any] = {
        "missing": [],
        "mapping_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    for side in ("bank", "journal"):
        item = data.get(side)
        if not item:
            result["missing"].append(
                f"{side}: saldo di chiusura datato e fonte mancanti."
            )
            continue
        fields = (
            "role",
            "reviewed_by",
            "source_file",
            "source_sha256",
            "quote",
            "amount_text",
            "date_text",
            "date_format",
            "currency",
            "entity_ref",
        )
        if not isinstance(item, dict) or any(
            not isinstance(item.get(k), str) or not item[k] for k in fields
        ):
            raise ValueError("Balance mapping needs nonempty source fields")
        if type(item.get("page")) is not int or type(item.get("cash_sign")) is not int:
            raise ValueError("Balance page and cash sign must be integers")
        if item.get("role") != "closing_balance" or item.get("reviewed_by") not in {
            "agent",
            "professional",
        }:
            raise ValueError("Balance role needs an attributed source mapping")
        # Only the original input population may supply a balance, not arbitrary files.
        files = {str(r["source_file"]) for r in rows[side]}
        if (
            item["source_file"] not in files
            or Path(item["source_file"]).name != item["source_file"]
        ):
            raise ValueError("Balance source is outside this population")
        root = roots["source_" + side]
        source = root if root.is_file() else root / item["source_file"]
        if (
            source.suffix.lower() != ".pdf"
            or hashlib.sha256(source.read_bytes()).hexdigest() != item["source_sha256"]
        ):
            raise ValueError("Balance PDF changed or is unsupported")
        with pdfplumber.open(source) as pdf:
            page = int(item["page"])
            if not 1 <= page <= len(pdf.pages):
                raise ValueError("Balance page is outside the source")
            text = " ".join((pdf.pages[page - 1].extract_text() or "").split())
        quote = " ".join(item["quote"].split())
        if (
            not quote
            or quote not in text
            or not re.search(
                r"(?<![\d.,])" + re.escape(item["amount_text"]) + r"(?![\d.,])", quote
            )
            or item["date_text"] not in quote
        ):
            raise ValueError("Balance amount/date quote does not replay")
        if item["date_format"] not in {
            "%Y-%m-%d",
            "%d/%m/%Y",
            "%d/%m/%y",
            "%d.%m.%Y",
            "%d.%m.%y",
        }:
            raise ValueError("Balance date convention is unsupported")
        as_of = (
            datetime.strptime(item["date_text"], item["date_format"]).date().isoformat()
        )
        amount = parse_localized_decimal(item["amount_text"])
        if item.get("cash_sign") not in (-1, 1) or amount is None:
            raise ValueError("Balance cash sign is missing")
        amount *= item["cash_sign"]
        if not amount.is_finite() or amount != amount.quantize(Decimal(".01")):
            raise ValueError("Balance must use exact cents")
        result[side] = {
            "date": as_of,
            "amount": str(amount),
            "currency": item["currency"],
            "entity_ref": item["entity_ref"],
            "evidence": dict(item),
        }
    return result
