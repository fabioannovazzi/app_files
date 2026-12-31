"""Portable accounting primitives and profile-specific openings."""

import subprocess
import sys
from pathlib import Path

from modules.hosted_services.orbita_balances import galactic_openings
from scripts import build_orbita_reconciliation as bank, build_orbita_trade as trade


def test_independent_distribution(tmp_path):
    for builder in (bank, trade):
        builder.install(tmp_path)
        builder.install(tmp_path, check=True)
    assert Path("modules/recon_core/bridge.py").read_bytes() == bank.BRIDGE
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            """
import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from modules.trade import ledger, open_item_core, invoice_checks, invoice_schema
from modules.recon_core import bridge, relationships
for module in (ledger, open_item_core, invoice_checks, invoice_schema, bridge, relationships):
    assert Path(module.__file__).resolve().is_relative_to(Path.cwd())
invoice_schema.InvoiceSchema()
assert bridge.cents("1.12")==112
assert open_item_core.aging_bucket(3)
assert not any(name.startswith("modules.hosted_services") for name in sys.modules)
""",
        ],
        cwd=tmp_path,
        check=True,
    )


def test_custom_result_and_explicit_reopening():
    seed = [
        [],
        {},
        {},
        {},
        {},
        ["expense"],
        {"ledger": {"first_year": 2040, "result": "earned"}},
    ]

    def row(year, account, value, phase="GESTIONE"):
        return [
            str(year) + "-01-01",
            "v",
            account,
            "note",
            value,
            None,
            0,
            phase,
            None,
            None,
            True,
        ]

    rows = [row(2040, "expense", 200), row(2040, "cash", -200)]
    assert galactic_openings(seed, rows)["2041"] == {"earned": 200, "cash": -200}
    rows.extend(
        [
            row(2040, "cash", 200, "CHIUSURA"),
            row(2040, "earned", -200, "CHIUSURA"),
            row(2041, "cash", -200, "APERTURA"),
            row(2041, "earned", 200, "APERTURA"),
        ]
    )
    result = galactic_openings(seed, rows)
    assert result["2041"] == {}
    assert result["2042"] == {"earned": 200, "cash": -200}
