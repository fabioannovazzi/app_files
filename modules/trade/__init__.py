"""Resolve shared source modules in development and packaged files in Orbita."""

from __future__ import annotations

from pathlib import Path

__all__ = ["invoice_checks", "open_item_core"]
if not (Path(__file__).parent / "invoice_checks.py").is_file():
    for component in ("invoice-xml", "open-item-reconciliation"):
        __path__.append(
            str(Path(__file__).resolve().parents[2] / "plugins" / component / "scripts")
        )
