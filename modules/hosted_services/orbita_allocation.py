"""Convert signed bank movements and invoice balances to an exact allocation."""

from __future__ import annotations

from modules.recon_core.money import format_cents
from modules.recon_core.relationships import (
    RelationshipContractError,
    build_allocation_ledger,
)

__all__ = ["covers_payment"]


def _decimal(value: int) -> str:
    """Represent integer cents as canonical decimal euros."""
    return format_cents(value).rstrip("0").rstrip(".")


def covers_payment(bank_value: int, parts: list[tuple[int, int]]) -> bool:
    """Require full cash allocation while allowing partially paid invoices."""
    base = dict(currency="EUR", unit="EUR")
    scope = dict(base, entity_ref="company", party_ref=None)
    targets = []
    allocations = []
    for i, (remaining, applied) in enumerate(parts):
        targets.append(dict(scope, record_id=f"t{i}", amount=_decimal(remaining)))
        allocations.append(
            dict(
                base,
                allocation_id=f"a{i}",
                source_record_ref="cash",
                target_record_ref=f"t{i}",
                amount=_decimal(applied),
                evidence_refs=[f"part{i}"],
            )
        )
    try:
        ledger = build_allocation_ledger(
            ledger_id="payment",
            policy=dict(
                relationship_shape="one_to_many",
                require_same_currency=True,
                require_same_unit=True,
                require_same_entity=True,
                require_same_party=False,
                allow_evidence_reuse=False,
                tolerance="0",
            ),
            source_records=[
                dict(scope, record_id="cash", amount=_decimal(abs(bank_value)))
            ],
            target_records=targets,
            allocations=allocations,
        )
    except RelationshipContractError:
        return False
    return ledger["source_residuals"][0]["residual"] == "0"
