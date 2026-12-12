"""Check the public withdrawal of the anonymization connectors across Vera hosts."""

from __future__ import annotations

import json
from pathlib import Path
from zipfile import ZipFile

import pytest
from bs4 import BeautifulSoup

__all__: list[str] = []

ROOT = Path(__file__).resolve().parents[2]
GUIDE = "skills/vera/references/optional-integrations.md"
DOWNLOAD = (
    ROOT / "static/shared/vera-integrazioni/downloads/anonymization-connectors.zip"
)


@pytest.mark.parametrize(
    "path,prefix",
    [
        ("plugin_packages/vera/vera-plugin.zip", "vera-codex-plugin/plugins/vera/"),
        ("plugin_packages/vera/vera-chatgpt-upload.zip", ""),
        ("static/shared/vera/downloads/vera-cowork-plugin.zip", ""),
        ("static/shared/vera/downloads/vera-antigravity-plugin.zip", "vera/"),
    ],
)
def test_vera_host_zip_includes_optional_guidance_without_installing_engines(
    path, prefix
):
    with ZipFile(ROOT / path) as archive:
        installed_guide = (
            GUIDE.replace("skills/", "skills/mparanza-") if "cowork" in path else GUIDE
        )
        guide = archive.read(prefix + installed_guide).decode()
        installed_skill = "mparanza-vera" if "cowork" in path else "vera"
        skill = archive.read(prefix + f"skills/{installed_skill}/SKILL.md").decode()
        names = archive.namelist()
    assert "anonymization-connectors.zip" not in guide + skill
    assert "optional-integrations.md" in skill
    assert "No Second Brain installer" in guide
    assert not any("mparanza_privacy_filter" in name for name in names)


def test_retired_connectors_are_absent_from_public_distribution():
    assert not DOWNLOAD.exists()
    assert not DOWNLOAD.with_suffix(".json").exists()
    for engine in ("rizzo", "pii-shield", "lethe"):
        assert not (DOWNLOAD.parent.parent / engine / "index.html").exists()


@pytest.mark.parametrize("lang", ["it", "en", "fr", "de", "es"])
def test_remaining_integration_guides_and_model_data_section(lang):
    page = (ROOT / "static/shared/vera-integrazioni/index.html").read_text()
    start = page.index("{", page.index("const copy ="))
    copy, _ = json.JSONDecoder().raw_decode(page[start:])
    soup = BeautifulSoup(page, "html.parser")
    assert "anonymization-connectors.zip" not in page
    assert all(
        element["data-i18n"] in copy[lang] for element in soup.select("[data-i18n]")
    )
    for guide in ("onepassword", "services"):
        assert soup.select_one(f'a[href^="{guide}/index.html"]')
    for host in ("codex", "claude", "antigravity"):
        assert soup.select_one(f"section#{host}")
    assert soup.select("main > section")[-1].get("id") == "model-data"
