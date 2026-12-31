"""Exact document keys, amount comparisons, aging and signed item settlement."""

from __future__ import annotations
import html
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Any

__all__ = [
    "clean_text",
    "parse_decimal",
    "validated_tolerance",
    "parse_date",
    "document_key",
    "amounts_equal",
    "sum_amounts",
    "resolved_document_key",
    "split_tokens",
    "document_key_aliases",
    "record_document_keys",
    "document_keys_match",
    "aging_bucket",
    "AGING_BUCKETS",
    "settle",
    "candidates",
]

AGING_BUCKETS = (
    ("not_due_or_future", None, -1),
    ("0-30", 0, 30),
    ("31-60", 31, 60),
    ("61-90", 61, 90),
    ("91-180", 91, 180),
    ("181-365", 181, 365),
    ("over_365", 366, None),
)


def clean_text(value: object) -> str:
    text = html.unescape(str(value if value is not None else "")).replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


def parse_decimal(value: object) -> Decimal | None:
    """Parse normalized decimal values without localization or float coercion."""

    if value is None or isinstance(value, (bool, float)):
        return None
    if isinstance(value, Decimal):
        return value if value.is_finite() else None
    if isinstance(value, int):
        return Decimal(value)
    if not isinstance(value, str):
        return None
    text = value.strip()
    if re.fullmatch(r"-?\d+(?:\.\d+)?", text) is None:
        return None
    parsed = Decimal(text)
    return parsed if parsed.is_finite() else None


def validated_tolerance(value: object = "0.01") -> Decimal:
    """Return an exact non-negative tolerance, preserving zero."""

    parsed = parse_decimal(value)
    if parsed is None or parsed < 0:
        raise ValueError("amount tolerance must be a non-negative canonical Decimal")
    return parsed


def parse_date(value: object) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = clean_text(value)
    if not text:
        return ""
    for pattern, order in [
        (r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", "ymd"),
        (r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", "dmy"),
    ]:
        match = re.search(pattern, text)
        if not match:
            continue
        a, b, c = match.groups()
        try:
            return (
                date(int(a), int(b), int(c)).isoformat()
                if order == "ymd"
                else date(int(c), int(b), int(a)).isoformat()
            )
        except ValueError:
            continue
    return ""


def document_key(document_no: object, document_date: object = "") -> str:
    raw_doc = clean_text(document_no).upper()
    suffix_year = re.fullmatch(r"0*(\d{1,7})[-/](\d{2}|20\d{2})", raw_doc)
    if suffix_year:
        year = suffix_year.group(2)
        return f"{int(suffix_year.group(1))}|{f'20{year}' if len(year) == 2 else year}"
    doc = re.sub(r"[^A-Z0-9]", "", raw_doc).lstrip("0")
    if not doc:
        return ""
    parsed_date = parse_date(document_date)
    year = parsed_date[:4] if parsed_date else ""
    # An undelimited invoice sequence is not a year (F001 does not mean 2001).
    return f"{doc}|{year}"


def amounts_equal(left: object, right: object, tolerance: object = "0.01") -> bool:
    left_amount = parse_decimal(left)
    right_amount = parse_decimal(right)
    allowed = validated_tolerance(tolerance)
    if left_amount is None or right_amount is None:
        return False
    return abs(left_amount - right_amount) <= allowed


def sum_amounts(values: list[object] | tuple[object, ...]) -> Decimal:
    total = Decimal("0.00")
    for value in values:
        parsed = parse_decimal(value)
        if parsed is not None:
            total += parsed
    return total.quantize(Decimal("0.01"))


def resolved_document_key(row: dict[str, Any]) -> str:
    explicit = clean_text(row.get("document_key"))
    if explicit:
        return explicit
    return document_key(row.get("document_no"), row.get("document_date"))


def split_tokens(value: object) -> list[str]:
    return [
        token.strip()
        for token in re.split(r"[;,\n]+", clean_text(value))
        if token.strip()
    ]


def document_key_aliases(key: str) -> set[str]:
    """Return conservative aliases for common accounting invoice formats.

    Example: an Italian ledger may show ``23FE01/001524`` while a payment
    schedule shows ``1524-23``. The canonical keys are different, but both carry
    invoice number 1524 and year 2023. The alias is only numeric+year; it does
    not collapse different years or arbitrary text identifiers.
    """

    value = clean_text(key).upper()
    if "|" not in value:
        return set()
    doc, year = value.split("|", 1)
    if not re.fullmatch(r"20\d{2}", year):
        return set()
    aliases: set[str] = set()
    match = re.fullmatch(r"0*(\d{1,7})([A-Z][A-Z0-9]{0,5})", doc)
    if match:
        aliases.add(f"{int(match.group(1))}|{year}")
    match = re.fullmatch(r"0*(\d{1,7})(\d{2})", doc)
    if match and f"20{match.group(2)}" == year:
        aliases.add(f"{int(match.group(1))}|{year}")
    return aliases


def record_document_keys(row: dict[str, Any]) -> set[str]:
    keys = {resolved_document_key(row)}
    for field in (
        "document_keys",
        "allocated_document_keys",
        "invoice_keys",
        "matched_document_keys",
    ):
        for token in split_tokens(row.get(field)):
            keys.add(token)
    keys.discard("")
    for key in list(keys):
        keys.update(document_key_aliases(key))
    return keys


def document_keys_match(
    left: dict[str, Any], right: dict[str, Any], require_both: bool = True
) -> bool:
    left_keys = record_document_keys(left)
    right_keys = record_document_keys(right)
    if not left_keys or not right_keys:
        return not require_both
    return bool(left_keys & right_keys)


def aging_bucket(age_days: int | None) -> str:
    if age_days is None:
        return "no_date"
    for label, minimum, maximum in AGING_BUCKETS:
        if minimum is None and age_days <= (maximum or age_days):
            return label
        if maximum is None and age_days >= (minimum or age_days):
            return label
        if (
            minimum is not None
            and maximum is not None
            and minimum <= age_days <= maximum
        ):
            return label
    return "no_date"


def candidates(open_items: dict[str, dict], payment: dict) -> list[str]:
    """Return every compatible item. Equal amounts alone never select a winner."""
    when = date.fromisoformat(payment["date"])
    cash = payment["amount"]
    if type(cash) is not int or not cash:
        raise ValueError("signed integer cents required")
    result = []
    for key, item in open_items.items():
        if date.fromisoformat(item["date"]) > when or item["remaining"] * cash <= 0:
            continue
        if any(
            payment.get(k) and payment[k] != item.get(k)
            for k in ("party", "currency", "code")
        ):
            continue
        if payment.get("document_no") and not document_keys_match(item, payment):
            continue
        if abs(item["remaining"]) >= abs(cash):
            result.append(key)
    return sorted(result)


def settle(
    items: dict[str, dict], parts: list, when: str, total: int
) -> dict[str, int]:
    """Check signed net cash and return new residuals without mutating the ledger."""
    if type(total) is not int or not parts:
        raise ValueError("missing allocation")
    result = {}
    net = 0
    for key, amount in parts:
        if key in result or key not in items or type(amount) is not int or amount <= 0:
            raise ValueError("unknown, duplicate or invalid allocation")
        item = items[key]
        balance = item["remaining"]
        if (
            type(balance) is not int
            or amount > abs(balance)
            or date.fromisoformat(when) < date.fromisoformat(item["date"])
        ):
            raise ValueError("overpayment or premature settlement")
        value = amount if balance > 0 else -amount
        result[key] = balance - value
        net += value
    if net != total:
        raise ValueError("payment does not reconcile")
    return result
