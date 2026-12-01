"""The introductory guide must launch the right host and reuse real courses."""

from __future__ import annotations

import json
from html.parser import HTMLParser
from pathlib import Path
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = "skills/learn-with-vera/references/"


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.links = []
        self.requests = {}
        self.current = None
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in {"a", "link", "script"}:
            self.links.append(attrs.get("href", attrs.get("src")))
        if tag == "textarea":
            self.current = attrs["id"]
            self.requests[self.current] = ""

    def handle_endtag(self, tag):
        if tag == "textarea":
            self.current = None

    def handle_data(self, data):
        if self.current:
            self.requests[self.current] += data


def test_introduction_links_resolve_and_preserve_exact_host_requests(
    tmp_path, monkeypatch
):
    monkeypatch.syspath_prepend(str(ROOT / "scripts/course_materials"))
    from get_started import render_introduction

    section = render_introduction(ROOT, tmp_path)
    copy = json.loads(
        (ROOT / "plugins/vera" / REFERENCE / "get-started.json").read_text()
    )
    pages = {link for link in Page(section).links if not link.startswith("#")}
    assert len(pages) == 5
    for link in pages:
        target = tmp_path / link
        language = target.parent.name
        page = Page(target.read_text())
        assert page.requests == {
            "course-start-request": copy[language]["codex_prompt"],
            "cowork-start-request": copy[language]["cowork_prompt"],
        }
        for asset in page.links:
            if asset.endswith((".css", ".js")):
                assert (target.parent / asset).resolve().parent == tmp_path.resolve()
    # This orientation must not become a fabricated executable workflow.
    catalog = json.loads((ROOT / "plugins/vera/assets/courses/index.json").read_text())
    assert "get-started" not in catalog["courses"]
    assert "journal-bank-reconciliation" in catalog["courses"]


@pytest.mark.parametrize("surface", ["plugin", "chatgpt-upload", "claude-plugin"])
def test_installed_introduction_references_are_complete(surface):
    prefix = "vera-codex-plugin/plugins/vera/" if surface == "plugin" else ""
    with ZipFile(ROOT / f"plugin_packages/vera/vera-{surface}.zip") as archive:
        for name in ("get-started.md", "get-started.json"):
            assert (
                archive.read(
                    prefix
                    + (
                        REFERENCE.replace("skills/", "skills/mparanza-")
                        if surface == "claude-plugin"
                        else REFERENCE
                    )
                    + name
                )
                == (ROOT / "plugins/vera" / REFERENCE / name).read_bytes()
            )
        skill_name = (
            "mparanza-learn-with-vera"
            if surface == "claude-plugin"
            else "learn-with-vera"
        )
        skill = archive.read(prefix + f"skills/{skill_name}/SKILL.md").decode()
        assert "references/get-started.md" in skill
        if surface == "claude-plugin":
            assert "written single-conversation contract" in skill
            assert prefix + "scripts/local_teaching.py" not in archive.namelist()


def test_setup_is_the_first_row_in_the_vera_course_table():
    catalogue = (ROOT / "static/shared/courses/index.html").read_text()
    vera = catalogue.split('id="vera"', 1)[1].split("</section>", 1)[0]
    first_row = vera.split("<tbody>", 1)[1].split("</tr>", 1)[0]
    assert first_row.startswith('<tr id="studio-archive-setup"')
    assert "Configura Studio Archive" in first_row
    course_links = [
        link for link in Page(first_row).links if link and "/course.html" in link
    ]
    assert (
        course_links[0]
        == "/static/shared/courses/vera/set-up-studio-archive/it/course.html"
    )
    course = ROOT / "static/shared/courses/vera/set-up-studio-archive/en/course.html"
    lesson = course.read_text()
    assert "<h1>Set up Studio Archive</h1>" in lesson
    assert "What Studio Archive is" in lesson
    assert "How it works" in lesson
    assert "Connect your own archive" in lesson
    assert "main folder that already contains our client folders" in lesson

    for link in Page(catalogue).links:
        if link and "get-started/" in link:
            assert (ROOT / link.lstrip("/")).is_file()


def test_native_archive_setup_is_first_and_exposes_the_read_only_lesson():
    import json
    import subprocess
    import sys

    command = [sys.executable, str(ROOT / "plugins/vera/scripts/local_courses.py")]
    catalogue = json.loads(subprocess.check_output([*command, "list"], text=True))
    setup, *prepared = catalogue
    assert setup["workflow"] == "set-up-studio-archive"
    assert setup["titles"]["it"] == "Configura Studio Archive"
    assert setup["execution"] == {"mode": "guided_archive_setup"}
    assert any(course["workflow"] == "studio-archive" for course in prepared)
    for language in setup["languages"]:
        shown = json.loads(
            subprocess.check_output(
                [
                    *command,
                    "show",
                    "--workflow",
                    setup["workflow"],
                    "--language",
                    language,
                ],
                text=True,
            )
        )
        assert shown["content"]["title"] == setup["titles"][language]
        assert shown["content"]["what_text"] and shown["content"]["how_text"]
        assert shown["files"] == []
    reference = (
        ROOT / "plugins/vera/skills/learn-with-vera/references/archive-setup-course.md"
    )
    plan = reference.read_text(encoding="utf-8")
    assert plan.index("End this turn") < plan.index("call `setup_studio_archive`")
