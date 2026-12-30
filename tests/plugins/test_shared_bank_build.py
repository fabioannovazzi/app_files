"""Regression for a single change reaching both standalone packages."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from scripts import build_codex_plugin_zip as vera
from scripts import build_orbita_reconciliation as orbita

__all__ = []


def test_shared_edit_reaches_both_builds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An old Orbita snapshot must be detected, then regenerated from Vera's source."""
    core = tmp_path / "modules/vera_assurance"
    shutil.copytree(orbita.CORE, core)
    monkeypatch.setattr(orbita, "CORE", core)
    runtime = tmp_path / "runtime"
    orbita.install(runtime)
    config = vera.VendorModuleConfig(core.parent, ["vera_assurance"], [])
    money = core / "money.py"
    changed = money.read_bytes() + b"\n# Regression marker\n"
    money.write_bytes(changed)

    with pytest.raises(ValueError, match="money.py"):
        orbita.install(runtime, check=True)
    orbita.install(runtime)
    entries = vera.shared_vendor_module_entries(config)

    assert entries["vera_assurance/money.py"].read_bytes() == changed
    assert (runtime / "modules/recon_core/money.py").read_bytes() == changed


@pytest.mark.parametrize(
    ("movement", "parts", "expected"),
    [
        (-100, [(120, 60), (40, 40)], True),
        (100, [(120, 60), (40, 39)], False),
        (-100, [(120, 61), (40, 40)], False),
        (100, [(59, 60), (50, 40)], False),
    ],
)
def test_orbita_standalone_payment_allocation(
    tmp_path: Path, movement: int, parts: list[tuple[int, int]], expected: bool
) -> None:
    """A partial invoice is valid only when every cent of the bank line is used."""
    import subprocess
    import sys

    orbita.install(tmp_path)
    adapter = orbita.ROOT / "modules/hosted_services/orbita_allocation.py"
    shutil.copyfile(adapter, tmp_path / "orbita_allocation.py")
    probe = (
        "import sys; sys.path.insert(0, '.'); "
        "from orbita_allocation import covers_payment; "
        f"assert covers_payment({movement}, {parts!r}) is {expected}"
    )
    subprocess.run([sys.executable, "-IBS", "-c", probe], cwd=tmp_path, check=True)
