"""Resolve the shared sources in checkout. Standalone builds bundle them locally."""

from __future__ import annotations

from pathlib import Path

__all__ = ["ALLOCATION_SCHEMA"]
ALLOCATION_SCHEMA = "recon.allocation_ledger.v1"
__path__.append(
    str(
        Path(__file__).resolve().parents[2]
        / "plugins/_shared/vendor/modules/vera_assurance"
    )
)
