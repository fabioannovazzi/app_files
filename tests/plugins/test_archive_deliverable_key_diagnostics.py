"""Invalid result keys remain rejected with a useful non-sensitive diagnostic."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("value", ["Report Title", "../escape", "A", "", "a" * 81])
def test_invalid_key_explains_contract_without_echoing_value(value):
    spec = importlib.util.spec_from_file_location(
        "key_diagnostics", ROOT / "plugins/studio-archive/scripts/deliverables.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    deliverables = module.Deliverables(SimpleNamespace(LedgerError=ValueError))

    with pytest.raises(ValueError, match="Deliverable key must start") as caught:
        deliverables.key(value)

    assert "final-report" in str(caught.value)
    assert "maximum 80 characters" in str(caught.value)


@pytest.mark.parametrize("value", ["final-report", "report-2026", "a" * 80])
def test_valid_key_is_preserved(value):
    spec = importlib.util.spec_from_file_location(
        "valid_key_diagnostics", ROOT / "plugins/studio-archive/scripts/deliverables.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    deliverables = module.Deliverables(SimpleNamespace(LedgerError=ValueError))

    assert deliverables.key(value) == value
