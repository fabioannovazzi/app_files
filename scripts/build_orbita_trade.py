"""Copy the two dependency-light accounting libraries into standalone Orbita."""

from __future__ import annotations

import argparse
from pathlib import Path

__all__ = ["install"]
ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    "plugins/invoice-xml/scripts/invoice_checks.py",
    "plugins/invoice-xml/scripts/invoice_schema.py",
    "plugins/invoice-xml/references/xsd/sources.json",
    "plugins/invoice-xml/references/xsd/Schema_VFPR12_v1.2.3.xsd",
    "plugins/invoice-xml/references/xsd/xmldsig-core-schema.xsd",
    "plugins/open-item-reconciliation/scripts/open_item_core.py",
)


def install(runtime: Path, check: bool = False) -> None:
    """Build or check byte identity with the sources used by Vera."""
    if runtime.resolve() == ROOT:
        raise ValueError("Use a standalone runtime directory")
    dest = runtime / "modules/trade"
    if not check:
        dest.mkdir(parents=True, exist_ok=True)
    for path in ("modules/trade/__init__.py", "modules/trade/ledger.py", *SOURCES):
        file = ROOT / path
        target = (
            dest / file.name
            if file.suffix == ".py"
            else dest.parent / "references/xsd" / file.name
        )
        if check:
            if not target.is_file() or target.read_bytes() != file.read_bytes():
                raise ValueError(f"Stale module {target}")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(file.read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("runtime", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    install(args.runtime, args.check)
