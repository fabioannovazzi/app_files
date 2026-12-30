"""Bundle the shared reconciliation sources using Orbita's historical wire contract."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

__all__ = ["install", "sources"]

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "plugins/_shared/vendor/modules/vera_assurance"
FILES = ("money.py", "relationships.py", "serialization.py")
INIT = b'"""Standalone bank reconciliation calculations."""\n\nALLOCATION_SCHEMA = "recon.allocation_ledger.v1"\n'
BRIDGE = b'''"""Compatibility exports for existing Orbita clients."""
from .money import cents, format_cents as _money
from .relationships import build_balance_bridge

__all__ = ["cents", "_money", "build_balance_bridge"]
'''


def sources() -> dict[str, bytes]:
    """Keep the monetary, allocation and bridge implementations byte-identical."""
    result = {name: (CORE / name).read_bytes() for name in FILES}
    return {**result, "__init__.py": INIT, "bridge.py": BRIDGE}


def install(runtime: Path, *, check: bool = False) -> dict[str, str]:
    """Materialize the same package in any standalone Orbita runtime, or check drift."""
    target = runtime / "modules/recon_core"
    data = sources()
    if not check:
        target.mkdir(parents=True, exist_ok=True)
    stale = []
    for name, content in data.items():
        path = target / name
        if path.is_file() and path.read_bytes() == content:
            continue
        if check:
            stale.append(name)
        else:
            tmp = path.with_suffix(".py.new")
            tmp.write_bytes(content)
            tmp.replace(path)
    if stale:
        raise ValueError(f"Orbita reconciliation files out of date: {stale}")
    return {k: hashlib.sha256(v).hexdigest() for k, v in data.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runtime", type=Path)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    install(options.runtime, check=options.check)
