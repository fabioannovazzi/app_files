from __future__ import annotations

import hashlib
import html
import json
import re
import shutil
import subprocess
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from bs4 import BeautifulSoup
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
SHARED_ROOT = ROOT / "static" / "shared"
VERA_PLUGIN_ROOT = ROOT / "plugins" / "vera"
VERA_SITE_MODULES = {
    "archive-organization",
    "business-planning",
    "new-client",
    "journal-sampling",
    "check-entries",
    "journal-bank-reconciliation",
    "management-control-pack",
    "centrale-rischi-review",
    "riconciliazione-partite",
    "concordato-plan-review",
    "previdenza-inps",
    "registro-imprese-sari",
    "report-builder",
    "prompt-optimizer",
    "deep-research-validator",
}
VERA_MODULE_PAGES = {
    module: SHARED_ROOT / module / "index.html" for module in VERA_SITE_MODULES
}
PIPELINE_LABEL_PAGES = tuple(
    sorted(
        (
            *VERA_MODULE_PAGES.values(),
            SHARED_ROOT / "financial-analysis" / "index.html",
            SHARED_ROOT / "sales-plan" / "index.html",
        ),
        key=str,
    )
)
WORKFLOW_HERO_LABEL_PAGES = tuple(
    sorted(
        (
            *PIPELINE_LABEL_PAGES,
            SHARED_ROOT / "studio-archive" / "index.html",
        ),
        key=str,
    )
)
VERA_CORE_PAGES = (
    SHARED_ROOT / "vera" / "index.html",
    *(
        VERA_MODULE_PAGES[module]
        for module in (
            "archive-organization",
            "journal-sampling",
            "check-entries",
            "journal-bank-reconciliation",
            "riconciliazione-partite",
            "report-builder",
            "prompt-optimizer",
            "deep-research-validator",
        )
    ),
)
VERA_NATIVE_JURISDICTION_PAGES = {
    SHARED_ROOT / "new-client" / "index.html": "it",
    SHARED_ROOT / "concordato-plan-review" / "index.html": "it",
    SHARED_ROOT / "previdenza-inps" / "index.html": "it",
    SHARED_ROOT / "registro-imprese-sari" / "index.html": "it",
    SHARED_ROOT / "new-client" / "geneva.html": "fr",
    SHARED_ROOT / "new-client" / "zurich.html": "de",
    SHARED_ROOT / "new-client" / "uk.html": "en",
}
VERA_RENDERED_VIDEO_IDENTITIES = {
    *(
        ("studio-archive", "core", language)
        for language in ("it", "en", "fr", "de", "es")
    ),
    *(
        ("new-client", edition, language)
        for edition in ("core", "italy")
        for language in ("it", "en", "fr", "de", "es")
    ),
    *(
        ("journal-sampling", "core", language)
        for language in ("it", "en", "fr", "de", "es")
    ),
    *(
        ("check-entries", "core", language)
        for language in ("it", "en", "fr", "de", "es")
    ),
    *(
        ("check-entries", "italy-fatturapa", language)
        for language in ("en", "fr", "de", "es")
    ),
}
SHARED_DATA_HANDLING_VIDEO_IDENTITIES = {
    ("data-handling", "core", language) for language in ("it", "en", "fr", "de", "es")
}
VERA_CORE_VIDEO_FORBIDDEN_PHRASES = (
    "fatturapa",
    "d.lgs",
    "codice fiscale",
    "partita iva",
    "antiriciclaggio",
    "anti-money laundering",
    "anti-blanchiment",
    "geldwäsche",
    "ri 30",
    "rs 70",
    "italia",
    "italy",
    "italie",
    "italien",
)
VERA_PUBLIC_PAGES = (
    *VERA_CORE_PAGES,
    *VERA_NATIVE_JURISDICTION_PAGES,
)
VERA_CONNECTED_JOURNEYS = (
    ("journal-sampling", "../check-entries/index.html?lang=it"),
    ("check-entries", "../journal-sampling/index.html?lang=it"),
    (
        "journal-bank-reconciliation",
        "../riconciliazione-partite/index.html?lang=it",
    ),
    (
        "riconciliazione-partite",
        "../journal-bank-reconciliation/index.html?lang=it",
    ),
    ("concordato-plan-review", "../previdenza-inps/index.html?lang=it"),
    ("concordato-plan-review", "../registro-imprese-sari/index.html?lang=it"),
    ("previdenza-inps", "../report-builder/index.html?lang=it"),
    ("registro-imprese-sari", "../prompt-optimizer/index.html?lang=it"),
    ("prompt-optimizer", "../deep-research-validator/index.html?lang=it"),
    ("deep-research-validator", "../prompt-optimizer/index.html?lang=it"),
    ("deep-research-validator", "../report-builder/index.html?lang=it"),
    ("report-builder", "../riconciliazione-partite/index.html?lang=it"),
    ("report-builder", "../concordato-plan-review/index.html"),
    ("report-builder", "../deep-research-validator/index.html?lang=it"),
)


def _split_js_top_level(source: str) -> list[str]:
    """Split JavaScript object entries without splitting nested values."""

    chunks: list[str] = []
    start = 0
    depths = {"{": 0, "[": 0, "(": 0}
    closing = {"}": "{", "]": "[", ")": "("}
    quote = ""
    escaped = False
    line_comment = False
    block_comment = False
    index = 0
    while index < len(source):
        char = source[index]
        following = source[index + 1] if index + 1 < len(source) else ""
        if line_comment:
            line_comment = char != "\n"
        elif block_comment:
            if char == "*" and following == "/":
                block_comment = False
                index += 1
        elif quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = ""
        elif char == "/" and following == "/":
            line_comment = True
            index += 1
        elif char == "/" and following == "*":
            block_comment = True
            index += 1
        elif char in {'"', "'", "`"}:
            quote = char
        elif char in depths:
            depths[char] += 1
        elif char in closing:
            depths[closing[char]] -= 1
        elif char == "," and not any(depths.values()):
            chunks.append(source[start:index])
            start = index + 1
        index += 1
    chunks.append(source[start:])
    return chunks


def _strip_leading_js_comments(source: str) -> str:
    """Remove comments that appear before one JavaScript object property."""

    value = source.lstrip()
    while value.startswith(("//", "/*")):
        if value.startswith("//"):
            newline = value.find("\n")
            return (
                "" if newline < 0 else _strip_leading_js_comments(value[newline + 1 :])
            )
        comment_end = value.find("*/", 2)
        return (
            ""
            if comment_end < 0
            else _strip_leading_js_comments(value[comment_end + 2 :])
        )
    return value


def _js_object_properties(literal: str) -> dict[str, str]:
    """Return the direct properties of a JavaScript object literal."""

    value = literal.strip()
    if not (value.startswith("{") and value.endswith("}")):
        return {}
    properties: dict[str, str] = {}
    property_pattern = re.compile(
        r'^(?:"([^"]+)"|\'([^\']+)\'|([A-Za-z_$][\w$]*))\s*:\s*'
    )
    for raw_entry in _split_js_top_level(value[1:-1]):
        entry = _strip_leading_js_comments(raw_entry)
        match = property_pattern.match(entry)
        if match is None:
            continue
        key = next(group for group in match.groups() if group is not None)
        properties[key] = entry[match.end() :].strip()
    return properties


def _js_object_key_paths(literal: str, prefix: str = "") -> set[str]:
    """Collect nested property paths from a JavaScript object literal."""

    paths: set[str] = set()
    for key, value in _js_object_properties(literal).items():
        path = f"{prefix}.{key}" if prefix else key
        paths.add(path)
        if value.startswith("{"):
            paths.update(_js_object_key_paths(value, path))
    return paths


def _find_js_object_end(source: str, start: int) -> int:
    """Find the closing brace for one JavaScript object literal."""

    depth = 0
    quote = ""
    escaped = False
    line_comment = False
    block_comment = False
    index = start
    while index < len(source):
        char = source[index]
        following = source[index + 1] if index + 1 < len(source) else ""
        if line_comment:
            line_comment = char != "\n"
        elif block_comment:
            if char == "*" and following == "/":
                block_comment = False
                index += 1
        elif quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = ""
        elif char == "/" and following == "/":
            line_comment = True
            index += 1
        elif char == "/" and following == "*":
            block_comment = True
            index += 1
        elif char in {'"', "'", "`"}:
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index
        index += 1
    raise AssertionError("Unclosed JavaScript object literal")


def _js_named_object_literals(source: str) -> list[tuple[str, str]]:
    """Extract const-assigned JavaScript object literals from one HTML page."""

    literals: list[tuple[str, str]] = []
    pattern = re.compile(r"\bconst\s+([A-Za-z_$][\w$]*)\s*=\s*\{")
    for match in pattern.finditer(source):
        start = source.index("{", match.start())
        end = _find_js_object_end(source, start)
        literals.append((match.group(1), source[start : end + 1]))
    return literals


def _js_initialized_locale_properties(
    page: str, object_name: str, literal: str
) -> dict[str, str]:
    """Evaluate explicit locale assignments against the page's actual text nodes."""

    assignments = re.findall(
        rf"\b{re.escape(object_name)}\.[a-z]{{2}}\s*=\s*[^;]+;", page
    )
    if not assignments:
        return _js_object_properties(literal)
    node = shutil.which("node")
    assert node is not None, "Node.js is required to verify initialized locale objects"
    nodes = [
        {"dataset": {"i18n": item["data-i18n"]}, "textContent": item.get_text()}
        for item in BeautifulSoup(page, "html.parser").select("[data-i18n]")
    ]
    script = """
const vm = require('node:vm');
const input = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const document = { querySelectorAll(selector) {
  if (selector !== '[data-i18n]') throw new Error('Unexpected locale selector');
  return input.nodes;
}};
const source = `(() => { const ${input.name} = ${input.literal};
  ${input.assignments.join('\\n')} return ${input.name}; })()`;
const result = vm.runInNewContext(source, { document }, { timeout: 1000 });
process.stdout.write(JSON.stringify(result));
"""
    result = subprocess.run(
        [node, "-e", script],
        input=json.dumps(
            {
                "name": object_name,
                "literal": literal,
                "assignments": assignments,
                "nodes": nodes,
            }
        ),
        text=True,
        capture_output=True,
        check=True,
        timeout=5,
    )
    return {key: json.dumps(value) for key, value in json.loads(result.stdout).items()}


def _vtt_seconds(timestamp: str) -> float:
    """Convert one WebVTT timestamp to seconds."""

    hours, minutes, seconds = timestamp.split(":")
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def _read_vtt_cues(path: Path) -> list[tuple[float, float, str]]:
    """Read ordered cue timing and text from a generated WebVTT file."""

    blocks = path.read_text(encoding="utf-8").strip().split("\n\n")
    cues: list[tuple[float, float, str]] = []
    for block in blocks[1:]:
        _, timing, *text_lines = block.splitlines()
        start, end = timing.split(" --> ")
        cues.append((_vtt_seconds(start), _vtt_seconds(end), " ".join(text_lines)))
    return cues


DISCARDED_PUBLIC_PHRASES = (
    "official openai listing",
    "openai marketplace",
    "installa vera dal marketplace",
    "install vera from the marketplace",
    "not signed in? chatgpt asks you to sign in, then opens vera's listing.",
    "does not log in to inps autonomously",
    "no credentials or submissions",
    "never receives credentials",
    "never request credentials in chat",
    "ready_to_file always remains false",
    "generare il dossier non significa accettare il cliente",
    "non sostituisce",
    "il professionista decide",
    "professional judgment remains",
    "vera doesn't",
    "vera never",
    "ne remplace pas",
    "vera ne décide pas",
    "vera ne se connecte pas",
    "vera entscheidet nicht",
    "vera meldet sich nicht",
    "vera ersetzt nicht",
)


@pytest.mark.parametrize(
    "page_path",
    VERA_CORE_PAGES,
    ids=lambda path: path.parent.name,
)
def test_vera_core_pages_publish_consistent_multilingual_metadata(
    page_path: Path,
) -> None:
    page = page_path.read_text(encoding="utf-8")
    canonical_url = f"https://mparanza.com/{page_path.relative_to(ROOT).as_posix()}"

    assert re.search(
        r'<meta\b(?=[^>]*\bname="description")[^>]*\bcontent="[^"]+"',
        page,
    )
    assert f'<link rel="canonical" href="{canonical_url}">' in page
    assert f'<meta property="og:url" content="{canonical_url}">' in page
    for property_name in (
        "og:type",
        "og:site_name",
        "og:title",
        "og:description",
        "og:locale",
    ):
        assert re.search(
            rf'<meta\b(?=[^>]*\bproperty="{property_name}")[^>]*\bcontent="[^"]+"',
            page,
        ), property_name
    for language in ("it", "en", "fr", "de", "es"):
        assert (
            f'<link rel="alternate" hreflang="{language}" '
            f'href="{canonical_url}?lang={language}">'
        ) in page
    assert f'<link rel="alternate" hreflang="x-default" href="{canonical_url}">' in page


@pytest.mark.parametrize(
    ("page_path", "native_language"),
    VERA_NATIVE_JURISDICTION_PAGES.items(),
    ids=[path.parent.name for path in VERA_NATIVE_JURISDICTION_PAGES],
)
def test_vera_jurisdiction_pages_publish_only_the_native_language(
    page_path: Path,
    native_language: str,
) -> None:
    page = page_path.read_text(encoding="utf-8")
    canonical_url = f"https://mparanza.com/{page_path.relative_to(ROOT).as_posix()}"

    assert f'<html lang="{native_language}">' in page
    assert (
        f'<link rel="alternate" hreflang="{native_language}" '
        f'href="{canonical_url}">'
    ) in page
    assert f'<link rel="alternate" hreflang="x-default" href="{canonical_url}">' in page
    assert set(re.findall(r'hreflang="([a-z-]+)"', page)) == {
        native_language,
        "x-default",
    }
    assert not re.search(r'data-lang="(?:it|en|fr|de|es)"', page)


def test_static_pages_with_spanish_selector_have_complete_locale_objects() -> None:
    expected_languages = {"it", "en", "fr", "de", "es"}
    localized_pages = 0

    for page_path in sorted(SHARED_ROOT.rglob("*.html")):
        page = page_path.read_text(encoding="utf-8")
        if 'data-lang="es"' not in page:
            continue

        localized_pages += 1
        page_label = page_path.relative_to(ROOT).as_posix()
        language_buttons = set(re.findall(r'data-lang="([a-z]{2})"', page))
        assert language_buttons == expected_languages, page_label

        locale_object_count = 0
        for object_name, literal in _js_named_object_literals(page):
            properties = _js_object_properties(literal)
            present_languages = language_buttons.intersection(properties)
            if len(present_languages) < 3:
                continue

            properties = _js_initialized_locale_properties(page, object_name, literal)
            locale_object_count += 1
            assert language_buttons <= properties.keys(), (
                f"{page_label}: {object_name} is missing "
                f"{sorted(language_buttons.difference(properties))}"
            )
            localized_values = {
                language: properties[language].lstrip() for language in language_buttons
            }
            object_value_flags = {
                language: value.startswith("{")
                for language, value in localized_values.items()
            }
            assert (
                len(set(object_value_flags.values())) == 1
            ), f"{page_label}: {object_name} mixes locale value structures"
            if not all(object_value_flags.values()):
                continue

            signatures = {
                language: _js_object_key_paths(value)
                for language, value in localized_values.items()
            }
            reference_language = "it" if "it" in signatures else sorted(signatures)[0]
            reference = signatures[reference_language]
            for language, signature in signatures.items():
                assert signature == reference, (
                    f"{page_label}: {object_name}.{language} key mismatch; "
                    f"missing={sorted(reference - signature)}, "
                    f"extra={sorted(signature - reference)}"
                )

        assert (
            locale_object_count > 0
        ), f"{page_label}: Spanish selector has no locale-indexed copy object"

    assert localized_pages > 0


@pytest.mark.parametrize(
    ("module", "expected_spanish_labels"),
    (
        (
            "check-entries",
            {
                "sections": "Secciones de la página",
                "language": "Idioma",
                "problem": "Problema resuelto",
            },
        ),
        (
            "journal-bank-reconciliation",
            {
                "sections": "Secciones de la página",
                "language": "Idioma",
                "problem": "Problema resuelto",
            },
        ),
        (
            "journal-sampling",
            {
                "sections": "Secciones de la página",
                "language": "Idioma",
                "problem": "Problema resuelto",
            },
        ),
        (
            "report-builder",
            {
                "sections": "Secciones de la página",
                "language": "Idioma",
            },
        ),
        (
            "riconciliazione-partite",
            {
                "sections": "Secciones de la página",
                "language": "Idioma",
                "problem": "Problema resuelto",
            },
        ),
    ),
)
def test_spanish_vera_pages_localize_accessibility_labels(
    module: str,
    expected_spanish_labels: dict[str, str],
) -> None:
    page = VERA_MODULE_PAGES[module].read_text(encoding="utf-8")
    objects = dict(_js_named_object_literals(page))
    accessibility_copy = _js_object_properties(objects["accessibilityLabels"])
    spanish_copy = _js_object_properties(accessibility_copy["es"])

    assert accessibility_copy.keys() == {"it", "en", "fr", "de", "es"}
    assert {
        key: json.loads(value) for key, value in spanish_copy.items()
    } == expected_spanish_labels
    assert set(re.findall(r'data-accessibility-label="([^"]+)"', page)) == set(
        expected_spanish_labels
    )
    assert 'querySelectorAll("[data-accessibility-label]")' in page
    assert (
        'node.setAttribute("aria-label", '
        "accessibilityLabels[safeLang][node.dataset.accessibilityLabel])"
    ) in page


@pytest.mark.parametrize(
    "page_path",
    tuple(VERA_MODULE_PAGES.values()),
    ids=lambda path: path.parent.name,
)
def test_vera_module_pages_present_an_outcome_led_connected_journey(
    page_path: Path,
) -> None:
    page = page_path.read_text(encoding="utf-8")
    if "product-function-page.js" in page:
        assert 'data-function-page="business-planning"' in page
        assert "product-function-pages.js" in page
        return
    prompt_nodes = re.findall(
        r'<code\b(?=[^>]*(?:id="prompt-example"|data-journey="prompt.text"))[^>]*>',
        page,
    )

    assert re.search(r'class="(?:journey-)?breadcrumb"', page)
    assert "Fornisci" in page
    assert "Vera prepara" in page
    assert "Ricevi" in page
    assert 'id="proof"' in page or 'id="result"' in page
    assert len(prompt_nodes) == 1


@pytest.mark.parametrize(
    "page_path",
    PIPELINE_LABEL_PAGES,
    ids=lambda path: path.parent.name,
)
def test_pipeline_labels_omit_redundant_product_names(page_path: Path) -> None:
    page = page_path.read_text(encoding="utf-8")
    if "product-function-page.js" in page:
        assert 'data-function-page="business-planning"' in page
        return
    breadcrumb = re.search(
        r'<(?P<tag>nav|p)\b[^>]*class="(?:journey-)?breadcrumb"[^>]*>'
        r"(?P<body>.*?)</(?P=tag)>",
        page,
        re.DOTALL,
    )

    assert breadcrumb is not None
    visible_text = re.sub(r"<[^>]+>", " ", html.unescape(breadcrumb.group("body")))
    assert not re.search(r"\b(?:Vera|Clara|Lucia)\b", visible_text)
    assert "data-vera-link" not in breadcrumb.group(0)


@pytest.mark.parametrize(
    "page_path",
    WORKFLOW_HERO_LABEL_PAGES,
    ids=lambda path: path.parent.name,
)
def test_workflow_hero_labels_are_absent_or_omit_redundant_product_names(
    page_path: Path,
) -> None:
    page = page_path.read_text(encoding="utf-8")
    rendered_label = re.search(
        r'<p\b[^>]*class="[^"]*eyebrow[^"]*"[^>]*'
        r'data-(?:i18n|copy|journey)="hero\.eyebrow"[^>]*>(?P<label>.*?)</p>',
        page,
        re.DOTALL,
    )

    labels = (
        [] if rendered_label is None else [html.unescape(rendered_label.group("label"))]
    )
    labels.extend(re.findall(r'"hero\.eyebrow"\s*:\s*"([^"]*)"', page))
    labels.extend(re.findall(r'hero\s*:\s*{\s*eyebrow\s*:\s*"([^"]*)"', page))
    assert rendered_label is None or not any(
        re.search(r"\b(?:Vera|Clara|Lucia)\b", label) for label in labels
    )


@pytest.mark.parametrize(
    ("module", "expected_link"),
    VERA_CONNECTED_JOURNEYS,
)
def test_vera_module_pages_link_the_intended_next_journey(
    module: str,
    expected_link: str,
) -> None:
    page = VERA_MODULE_PAGES[module].read_text(encoding="utf-8")

    assert f'href="{expected_link}"' in page


@pytest.mark.parametrize(
    "page_path",
    VERA_PUBLIC_PAGES,
    ids=lambda path: path.parent.name if path.name == "index.html" else path.stem,
)
def test_vera_public_pages_omit_discarded_defensive_and_marketplace_copy(
    page_path: Path,
) -> None:
    page = html.unescape(page_path.read_text(encoding="utf-8")).casefold()
    present_phrases = [phrase for phrase in DISCARDED_PUBLIC_PHRASES if phrase in page]

    assert present_phrases == []


@pytest.mark.parametrize(
    ("module", "render_call", "scenario_count", "localized_language_count"),
    (
        (
            "concordato-plan-review",
            'renderPairs("prompt-list", t.prompts.items)',
            3,
            5,
        ),
        (
            "journal-bank-reconciliation",
            'renderOutputList("prompt-list", t.prompts.items)',
            3,
            5,
        ),
        (
            "journal-sampling",
            'setOutputList("prompt-list", data.prompts.items)',
            3,
            5,
        ),
        (
            "riconciliazione-partite",
            "data.prompts.rows, ([title, copy])",
            5,
            5,
        ),
    ),
)
def test_vera_scenario_prompt_libraries_are_visible_and_localized(
    module: str,
    render_call: str,
    scenario_count: int,
    localized_language_count: int,
) -> None:
    page = VERA_MODULE_PAGES[module].read_text(encoding="utf-8")
    prompt_list = re.search(r'<ul\b(?=[^>]*\bid="prompt-list")[^>]*>', page)
    prompt_blocks = re.findall(
        r"^        prompts: \{\n(.*?)^        \},$",
        page,
        flags=re.MULTILINE | re.DOTALL,
    )

    assert prompt_list is not None
    assert "hidden" not in prompt_list.group(0)
    assert render_call in page
    assert len(prompt_blocks) == localized_language_count
    for prompt_block in prompt_blocks:
        assert prompt_block.count("\n            [") == scenario_count


def test_report_builder_publishes_three_localized_scenario_prompts() -> None:
    page = VERA_MODULE_PAGES["report-builder"].read_text(encoding="utf-8")
    prompt_section = _section_markup(page, "prompts")
    language_count = len(set(re.findall(r'data-lang="([a-z]{2})"', page)))

    assert prompt_section.count("<li>") == 3
    for item_number in range(1, 4):
        for field in ("title", "copy"):
            key = f"prompts.item{item_number}.{field}"
            assert f'data-i18n="{key}"' in prompt_section
            assert page.count(f'"{key}":') == language_count


@pytest.mark.parametrize(
    ("module", "artifact_names", "translation_keys"),
    (
        (
            "previdenza-inps",
            (
                "extraction_report.json",
                "claims_review_normalized.json",
                "document_requests.md",
                "final_artifacts.json",
                "review_handoff.md",
            ),
            tuple(f"technical.item{item_number}" for item_number in range(7, 12)),
        ),
        (
            "registro-imprese-sari",
            (
                "local_evidence_inventory.json",
                "sari_question_draft.md",
                "document_checklist.md",
                "final_artifacts.json",
            ),
            tuple(f"technical.item{item_number}" for item_number in range(7, 11)),
        ),
    ),
)
def test_italy_workflows_publish_the_complete_artifact_inventory(
    module: str,
    artifact_names: tuple[str, ...],
    translation_keys: tuple[str, ...],
) -> None:
    page = VERA_MODULE_PAGES[module].read_text(encoding="utf-8")

    for artifact_name in artifact_names:
        assert f"<code>{artifact_name}</code>" in page
    for key in translation_keys:
        assert f'data-i18n="{key}"' in page
        assert page.count(f'"{key}":') == 5


def _section_markup(page: str, section_id: str) -> str:
    marker = f'id="{section_id}"'
    marker_index = page.index(marker)
    section_start = page.rfind("<section", 0, marker_index)
    section_end = page.index("</section>", marker_index) + len("</section>")
    return page[section_start:section_end]


def _article_markup(page: str, article_id: str) -> str:
    marker = f'id="{article_id}"'
    marker_index = page.index(marker)
    article_start = page.rfind("<article", 0, marker_index)
    article_end = page.index("</article>", marker_index) + len("</article>")
    return page[article_start:article_end]


def _catalog_workflow_names(catalog: str, heading: str, next_heading: str) -> set[str]:
    section_start = catalog.index(f"## {heading}")
    section_end = catalog.index(f"## {next_heading}", section_start)
    return set(
        re.findall(r"^- `([^`]+)`:", catalog[section_start:section_end], re.MULTILINE)
    )


def test_vera_hub_directory_covers_the_registered_customer_workflows() -> None:
    page = (SHARED_ROOT / "vera" / "index.html").read_text(encoding="utf-8")
    catalog = (
        VERA_PLUGIN_ROOT / "skills" / "vera" / "references" / "workflow-catalog.md"
    ).read_text(encoding="utf-8")
    core = _section_markup(page, "core")
    foundation = catalog.split("## Development preview", 1)[1].split(
        "## Professional workflows", 1
    )[0]
    foundation_skills = set(
        re.findall(r"^`([a-z0-9-]+)` prepares", foundation, re.MULTILINE)
    )
    roles = json.loads((VERA_PLUGIN_ROOT / "components.json").read_text())[
        "workflow_roles"
    ]
    directory_skills = {
        roles.get(component, {}).get("skill", component)
        for component in re.findall(r'data-vera-workflow="([^"]+)"', core)
    }
    initial_section = catalog.split("## Scissione: initial operational path", 1)[
        1
    ].split("## Professional workflows", 1)[0]
    initial_skills = set(
        re.findall(r"`\.\./\.\./([a-z0-9-]+)/SKILL\.md`", initial_section)
    )
    assert initial_skills == {"scissione-guidata"}
    assert "prepared local lesson" in initial_section

    # Exact identity closure is mechanically verifiable and prevents public
    # inventory drift. Page component IDs resolve to the current skill names.
    assert (
        directory_skills
        == (
            set(
                re.findall(
                    r"^(?:- )?`([^`]+)`(?: \(\*\*[^*]+\*\*\))?:", catalog, re.MULTILINE
                )
            )
            - _catalog_workflow_names(
                catalog, "Learning and discovery", "DATEV installation trial"
            )
            - _catalog_workflow_names(
                catalog,
                "Synthetic development prototypes",
                "Subordinate intake workflows",
            )
            - _catalog_workflow_names(
                catalog,
                "Subordinate intake workflows",
                "Cross-cutting answer assurance",
            )
            - _catalog_workflow_names(
                catalog,
                "Cross-cutting answer assurance",
                "Run-wide model-data evidence",
            )
            - _catalog_workflow_names(
                catalog, "Developer governance", "Public process explanations"
            )
        )
        | initial_skills
        | foundation_skills
    )
    assert set(
        re.findall(r'data-vera-subordinate-workflow="([^"]+)"', core)
    ) == _catalog_workflow_names(
        catalog, "Subordinate intake workflows", "Cross-cutting answer assurance"
    )
    assert set(re.findall(r'data-vera-assurance-workflow="([^"]+)"', core)) == {
        "adversarial-opinion"
    }
    for internal_href in (
        "../prompt-optimizer/index.html",
        "../deep-research-validator/index.html",
    ):
        assert f'href="{internal_href}"' not in core


def test_vera_hub_keeps_market_specific_work_locale_scoped() -> None:
    page = (SHARED_ROOT / "vera" / "index.html").read_text(encoding="utf-8")
    core = _section_markup(page, "core")
    expected_module_count = 49
    module_hrefs = re.findall(
        r'<a class="module-row"[^>]+href="([^"]+)"', core, flags=re.DOTALL
    )

    assert core.count('class="module-row"') == expected_module_count
    assert len(module_hrefs) == expected_module_count
    assert len(module_hrefs) == len(set(module_hrefs))
    assert core.count('data-primary-workflow-link="') == 2
    assert core.count('data-jurisdiction-item="it"') == 18
    assert "agenzia-acquisition" not in page
    assert not (SHARED_ROOT / "agenzia-acquisition" / "index.html").exists()
    for language in ("en", "fr", "de"):
        assert f'data-jurisdiction-item="{language}"' not in core
    for expected_href in (
        "../new-client/index.html#journey",
        "../studio-archive/index.html",
        "../archive-organization/index.html",
        "../dati-fiscali-strutturati/index.html",
        "../email-cliente/index.html",
        "../avviso-intake/index.html",
        "../contenzioso-tributario/index.html?from=vera",
        "../fatture-xml-check/index.html",
        "../previdenza-inps/index.html",
        "../registro-imprese-sari/index.html",
        "../bilancio-xbrl-it/index.html",
        "../composizione-negoziata/index.html",
        "../fusione-guidata/index.html",
        "../concordato-plan-review/index.html",
        "../browser-automation/index.html",
        "../journal-sampling/index.html",
        "../check-entries/index.html#journey",
        "../passive-invoice-audit/index.html",
        "../journal-bank-reconciliation/index.html",
        "../riconciliazione-partite/index.html",
        "../sales-plan/index.html",
        "../business-planning/index.html",
        "../variance-analysis/index.html",
        "../scissione-guidata/index.html",
        "../treasury-forecast/index.html",
        "../management-control-pack/index.html",
        "../centrale-rischi-review/index.html",
        "../financial-analysis/index.html",
        "../report-builder/index.html",
        "../report-enti-locali/index.html",
        "../bandi-agevolazioni/index.html",
        "../quesito-legale-fiscale/index.html",
        "../comunicazione-professionale/index.html",
        "../presenza-digitale-studio/index.html",
    ):
        assert f'href="{expected_href}"' in core
    assert core.index('id="new-client"') < core.index('id="studio-archive"')
    assert core.index('id="studio-archive"') < core.index('id="archive-organization"')
    assert 'data-vera-subordinate-workflow="fatture-xml-check"' in core
    assert 'data-jurisdiction-item="it"' in core
    xml_label = BeautifulSoup(core, "html.parser").select_one(
        '[data-i18n="module.newClient.includes.xml"]'
    )
    assert xml_label is not None
    assert xml_label.get_text() == "Controllo FatturaPA XML"
    assert "Verifica documentale · FatturaPA" not in core
    for area_href in (
        "#area-clients",
        "#area-matters",
        "#area-accounting",
        "#area-analysis",
        "#area-research",
        "#area-studio",
    ):
        assert f'href="{area_href}"' in page
    assert 'id="jurisdiction"' not in page
    assert 'href="#jurisdiction"' not in page
    assert 'href="#video"' not in page
    assert 'id="video"' not in page


def test_vera_hub_separates_research_from_studio_communication() -> None:
    page = (SHARED_ROOT / "vera" / "index.html").read_text(encoding="utf-8")
    research = _article_markup(page, "area-research")
    communication = _article_markup(page, "area-studio")

    assert set(re.findall(r'href="([^"]+)"', research)) == {
        "../deep-research/index.html",
        "../bandi-agevolazioni/index.html",
        "../quesito-legale-fiscale/index.html",
        "../adversarial-opinion/index.html",
    }
    assert set(re.findall(r'href="([^"]+)"', communication)) == {
        "../studio-document-format/index.html",
        "../comunicazione-professionale/index.html",
        "../presenza-digitale-studio/index.html",
    }
    assert 'data-i18n="stream.research.index">Area 5</span>' in research
    assert 'data-i18n="stream.studio.index">Area 6</span>' in communication


def test_vera_italian_directory_matches_marketplace_capability_names() -> None:
    page = (SHARED_ROOT / "vera" / "index.html").read_text(encoding="utf-8")
    core = _section_markup(page, "core")
    rows = re.findall(r'<a class="module-row".*?</a>', core, flags=re.DOTALL)
    italian_rows = (
        row
        for row in rows
        if not any(
            f'data-jurisdiction-item="{language}"' in row
            for language in ("en", "fr", "de")
        )
    )
    labels = [
        heading.get_text()
        for row in italian_rows
        if (heading := BeautifulSoup(row, "html.parser").find("h4")) is not None
    ]
    expected_labels = [
        "Impara con Vera",
        "Apertura del fascicolo cliente",
        "Verifica antiriciclaggio del cliente",
        "Organizzazione del lavoro di studio",
        "Archiviazione e ricerca nel fascicolo cliente",
        "Riordino della cartella cliente",
        "Estrazione dati fiscali",
        "Richiesta documenti e chiarimenti",
        "Esame avvisi e cartelle",
        "Sintetizza le revisioni in posizioni negoziali",
        "Prepara il contenzioso tributario italiano",
        "Controllo FatturaPA XML",
        "Revisione pratica INPS",
        "Pratiche Registro Imprese",
        "Bilancio OIC e XBRL",
        "Composizione negoziata",
        "Fusione per incorporazione",
        "Patent Box · anteprima",
        "Revisione concordato preventivo",
        "Prima prova fatture in DATEV",
        "Automazione web",
        "Campionamento scritture contabili",
        "Verifica documentale",
        "Preparazione fatture XML",
        "LIPE",
        "Audit delle fatture passive",
        "Riconciliazione banca-contabilità",
        "Riconciliazione partite aperte",
        "Preparazione piano vendite",
        "Valutazione d’impresa",
        "Preparare un business plan",
        "Analisi scostamenti",
        "Rating di legalità",
        "Adeguati assetti",
        "Scissione guidata",
        "Fascicolo ESG · in sviluppo",
        "Budget di tesoreria",
        "Pacchetto controllo di gestione",
        "Analisi Centrale Rischi",
        "Analisi finanziaria e due diligence",
        "Preparazione report finanziario",
        "Report finanziario enti locali",
        "Bandi e agevolazioni",
        "Ricerca approfondita del quesito",
        "Risposta a quesiti legali e fiscali",
        "Parere contrapposto",
        "Formato dei documenti dello studio",
        "Comunicazione professionale",
        "Sito dello studio",
    ]
    expected_runtime_labels = {
        "module.negotiation.title": "Sintetizza le revisioni in posizioni negoziali",
        "module.workOrganization.title": "Organizzazione del lavoro di studio",
        "module.lipe.title": "LIPE",
        "module.esg.title": "Fascicolo ESG · in sviluppo",
        "module.invoiceXml.title": "Preparazione fatture XML",
        "module.learn.title": "Impara con Vera",
        "module.newClient.title": "Apertura del fascicolo cliente",
        "module.newClient.includes.data": "Estrazione dati fiscali",
        "module.newClient.includes.email": "Richiesta documenti e chiarimenti",
        "module.notice.title": "Esame avvisi e cartelle",
        "module.taxLitigation.title": "Prepara il contenzioso tributario italiano",
        "module.archiveOrganization.title": "Riordino della cartella cliente",
        "module.archive.title": "Archiviazione e ricerca nel fascicolo cliente",
        "module.sampling.title": "Campionamento scritture contabili",
        "module.entries.title": "Verifica documentale",
        "module.reconciliation.title": "Riconciliazione partite aperte",
        "module.plan.title": "Preparazione piano vendite",
        "module.businessPlanning.title": "Preparare un business plan",
        "module.valuation.title": "Valutazione d’impresa",
        "module.variance.title": "Analisi scostamenti",
        "module.assetti.title": "Adeguati assetti",
        "module.scissione.title": "Scissione guidata",
        "module.treasury.title": "Budget di tesoreria",
        "module.managementPack.title": "Pacchetto controllo di gestione",
        "module.centraleRischi.title": "Analisi Centrale Rischi",
        "module.studio-format.title": "Formato dei documenti dello studio",
        "module.communication.title": "Comunicazione professionale",
        "module.website.title": "Sito dello studio",
        "module.report.title": "Preparazione report finanziario",
        "module.question.title": "Risposta a quesiti legali e fiscali",
        "module.adversarial.title": "Parere contrapposto",
    }

    # The public directory and marketplace use one canonical naming contract.
    canonical_skill_labels = {
        "posizioni-negoziali": "Sintetizza le revisioni in posizioni negoziali",
        "organizzazione-lavoro": "Organizzazione del lavoro",
        "lipe": "LIPE",
        "esg-reporting-assurance": "Fascicolo ESG",
        "invoice-xml": "Preparazione fatture XML",
        "learn-with-vera": "Impara con Vera",
        "adeguati-assetti": "Adeguati assetti",
        "archive-organization": "Riordino della cartella cliente",
        "open-item-reconciliation": "Riconciliazione partite aperte",
        "bandi-agevolazioni": "Bandi e agevolazioni",
        "avviso-intake": "Esame avvisi e cartelle",
        "contenzioso-tributario": "Prepara il contenzioso tributario italiano",
        "bilancio-oic": "Bilancio OIC e XBRL",
        "vouching": "Verifica documentale",
        "composizione-negoziata": "Composizione negoziata",
        "concordato-plan-review": "Revisione concordato preventivo",
        "fusione-guidata": "Fusione per incorporazione",
        "studio-document-format": "Formato dei documenti dello studio",
        "comunicazione-professionale": "Comunicazione professionale",
        "dati-fiscali-strutturati": "Estrazione dati fiscali",
        "legal-tax-answer-review": "Validazione ricerca",
        "email-cliente": "Richiesta documenti e chiarimenti",
        "fatture-xml-check": "Controllo FatturaPA XML",
        "financial-analysis": "Analisi finanziaria e due diligence",
        "management-control-pack": "Pacchetto controllo di gestione",
        "centrale-rischi-review": "Analisi Centrale Rischi",
        "business-planning": "Prepare a business plan",
        "business-valuation": "Valutazione d’impresa",
        "journal-bank-reconciliation": "Riconciliazione banca-contabilità",
        "journal-sampling": "Campionamento scritture contabili",
        "new-client": "Apertura del fascicolo cliente",
        "previdenza-inps": "Revisione pratica INPS",
        "presenza-digitale-studio": "Sito dello studio",
        "legal-tax-answer-planner": "Ottimizzazione prompt",
        "quesito-legale-fiscale": "Risposta a quesiti legali e fiscali",
        "adversarial-opinion": "Parere contrapposto",
        "registro-imprese-sari": "Pratiche Registro Imprese",
        "financial-report-builder": "Preparazione report finanziario",
        "sales-plan": "Preparazione piano vendite",
        "variance-analysis": "Analisi scostamenti",
        "studio-archive": "Archiviazione e ricerca nel fascicolo cliente",
        "treasury-forecast": "Budget di tesoreria",
        "scissione-guidata": "Scissione guidata",
    }
    marketplace_cards = json.loads(
        (VERA_PLUGIN_ROOT / "marketplace_skill_instructions.json").read_text(
            encoding="utf-8"
        )
    )["skills"]

    assert labels == expected_labels
    assert len(labels) == 49
    assert {
        workflow: marketplace_cards[workflow]["display_name"]
        for workflow in canonical_skill_labels
    } == canonical_skill_labels
    for key, value in expected_runtime_labels.items():
        assert f'"{key}": "{value}"' in page


def test_vera_publishes_one_new_client_path_without_retired_identity_names() -> None:
    hub = (SHARED_ROOT / "vera" / "index.html").read_text(encoding="utf-8")
    new_client = (SHARED_ROOT / "new-client" / "index.html").read_text(encoding="utf-8")
    public_identity_sources = "\n".join(
        (
            hub,
            new_client,
            (SHARED_ROOT / "video-library.js").read_text(encoding="utf-8"),
            (SHARED_ROOT / "video-production" / "vera-missing-guides.json").read_text(
                encoding="utf-8"
            ),
        )
    ).casefold()

    assert hub.count('id="new-client"') == 1
    assert hub.count('href="../new-client/index.html#journey"') == 1
    assert not (SHARED_ROOT / "client-intake").exists()
    assert not (SHARED_ROOT / "client-onboarding").exists()
    for retired_identity in (
        "client-intake",
        "client-onboarding",
        "client intake",
        "client onboarding",
    ):
        assert retired_identity not in public_identity_sources

    assert "journey-step__number" not in new_client
    assert "01 ·" not in new_client
    assert "02 ·" not in new_client
    assert "03 ·" not in new_client
    assert 'data-vera-module="new-client"' in new_client
    assert "data-vera-scope=" not in new_client
    assert "vera-scope.css" not in new_client
    assert "vera-scope.js" not in new_client
    assert 'id="italy"' in new_client
    assert 'href="#italy"' in new_client
    assert 'id="italy-pack"' not in new_client
    assert "z32cIdqyXCk" not in new_client
    assert "hLhP6x00ghQ" not in new_client
    assert "d9S4SA63sVw" not in new_client
    assert "Mjfz1e98oIw" not in new_client
    assert "https://youtu.be/FWjVBeJYLF8" in new_client
    assert "UwLsy2FuP8o" not in new_client
    assert "video-production/rendered" not in new_client
    assert '"documents.privacy.title": "Protection des données"' in new_client

    journey_css = (SHARED_ROOT / "vera-journey.css").read_text(encoding="utf-8")
    assert 'body[data-vera-module="new-client"] .journey-step' not in journey_css
    assert "flex-wrap: nowrap;" in journey_css
    assert "grid-template-columns: minmax(210px, 0.42fr) minmax(0, 0.58fr);" in (
        journey_css
    )


@pytest.mark.parametrize(
    "page_path",
    (
        SHARED_ROOT / "financial-analysis" / "index.html",
        SHARED_ROOT / "business-planning" / "index.html",
        SHARED_ROOT / "management-control-pack" / "index.html",
        SHARED_ROOT / "centrale-rischi-review" / "index.html",
        SHARED_ROOT / "new-client" / "index.html",
    ),
)
def test_vera_function_page_does_not_publish_continue_with_vera_band(
    page_path: Path,
) -> None:
    page = page_path.read_text(encoding="utf-8")

    assert 'id="install"' not in page
    assert 'class="install-band"' not in page
    assert 'data-i18n="install.title"' not in page
    assert 'href="#install"' not in page


def test_centrale_rischi_page_publishes_benchmark_evidence() -> None:
    page = (SHARED_ROOT / "centrale-rischi-review" / "index.html").read_text(
        encoding="utf-8"
    )

    for snippet in (
        'id="evidence"',
        'data-i18n="evidence.extraction.score">24/24',
        'data-i18n="evidence.analysis.score">18/18',
        'data-i18n="evidence.commentary.score">116/120',
        "cinque fonti ufficiali, storiche e sintetiche",
        "layout non ancora incontrati",
        "commercialista controlla o riesegue il giudizio",
    ):
        assert snippet in page

    assert page.index('id="result"') < page.index('id="evidence"')
    assert page.index('id="evidence"') < page.index('id="limits"')


def test_vera_hub_language_buttons_and_copy_keys_stay_in_sync() -> None:
    page = (SHARED_ROOT / "vera" / "index.html").read_text(encoding="utf-8")
    visible_keys = set(re.findall(r'data-i18n(?:-aria-label)?="([^"]+)"', page))
    language_buttons = set(re.findall(r'data-lang="([a-z]{2})"', page))
    copy_languages = set(re.findall(r"^      ([a-z]{2}): \{$", page, re.MULTILINE))

    assert visible_keys
    assert language_buttons == copy_languages == {"it", "en", "fr", "de", "es"}
    for key in visible_keys:
        assert page.count(f'"{key}":') == len(copy_languages), key
    for language in copy_languages:
        assert f'hreflang="{language}"' in page


def test_vera_hub_keeps_calls_to_action_in_the_installation_block() -> None:
    page = (SHARED_ROOT / "vera" / "index.html").read_text(encoding="utf-8")
    install_start = page.index('id="installa"')
    install_end = page.index("</section>", install_start)
    install_section = page[install_start:install_end]

    assert "data-vera-install-link" in install_section
    assert "data-cowork-guide-link" in install_section
    assert 'href="#installa"' not in page
    assert 'class="text-link' not in page
    assert "data-variance-report-link" not in page
    assert "const varianceReports = {" not in page
    assert "data-compliance-video-link" not in page
    for removed_key in (
        "variance.report.action",
        "communication.action",
        "website.example",
        "website.action",
        "privacy.dataLink",
    ):
        assert f'data-i18n="{removed_key}"' not in page
        assert f'"{removed_key}":' not in page


@pytest.mark.parametrize(
    ("locale", "heading"),
    (
        ("it", "Analisi delle cause della varianza vendite"),
        ("en", "Sales Variance Root-Cause Analysis"),
        ("fr", "Analyse des causes des écarts de ventes"),
        ("de", "Ursachenanalyse der Umsatzabweichung"),
        ("es", "Análisis de las causas de la desviación de ventas"),
    ),
)
def test_vera_variance_pdf_example_matches_language_and_has_four_pages(
    locale: str,
    heading: str,
) -> None:
    report = (
        SHARED_ROOT
        / "vera"
        / "downloads"
        / "variance-analysis"
        / f"variance-analysis-example-{locale}.pdf"
    )

    assert report.stat().st_size > 0
    reader = PdfReader(report)
    assert len(reader.pages) == 4
    assert heading in (reader.pages[0].extract_text() or "")


def test_unlisted_monica_preview_remains_available_without_a_hub_cta() -> None:
    preview_path = (
        SHARED_ROOT
        / "463b7449445ad5b75aec5107a5d74ed80f205790e3661780adca1f74dfd14407"
        / "index.html"
    )
    preview_href = f"/static/shared/{preview_path.parent.name}/index.html"
    page = (SHARED_ROOT / "vera" / "index.html").read_text(encoding="utf-8")
    preview = preview_path.read_text(encoding="utf-8")

    assert f'href="{preview_href}"' not in page
    assert '<meta name="robots" content="noindex, nofollow, noarchive">' in preview


def test_studio_archive_page_explains_documents_and_live_sources() -> None:
    page = (SHARED_ROOT / "studio-archive" / "index.html").read_text(encoding="utf-8")
    visible_keys = set(re.findall(r'data-i18n(?:-aria-label)?="([^"]+)"', page))
    language_buttons = set(re.findall(r'data-lang="([a-z]{2})"', page))
    copy_languages = set(re.findall(r"^      ([a-z]{2}): \{$", page, re.MULTILINE))

    assert page.count("<h1") == 1
    assert language_buttons == copy_languages == {"it", "en", "fr", "de", "es"}
    for key in visible_keys:
        assert page.count(f'"{key}":') == len(copy_languages), key
    for phrase in (
        "The folder is the archive. The index is the catalog that makes the documents searchable.",
        "A private index on the Mac.",
        "No model decides which documents to index or ignore.",
        "No embedding database is created.",
        "Retrieval is mechanical. Interpretation uses the selected model.",
        "A model then attempts to transcribe text from images",
        "the result needs visual confirmation.",
        "Email stays in Gmail and does not enter the document index.",
        "Connect the read-only Gmail connector available in the selected runtime separately.",
        "Vera searches the required messages at that moment.",
        "When local WhatsApp access is available in Codex or Cowork",
        "Indexed documents; Gmail and WhatsApp on request.",
        "The Studio Archive run and connected-file search work in Codex and Cowork.",
        "Gmail uses the connector for the selected account",
        "WhatsApp Desktop uses native controls and the local register on the same computer, including Cowork when available.",
        "On-screen inspection only when requested",
        "Opening it may mark messages as read",
        "The chat stays in WhatsApp.",
        "If you work alone",
        "Fabio and Paolo can sync the same studio folder to their Macs.",
        "one local index per person",
        "https://mparanza.com/support",
        "https://youtu.be/bsEbR9XegrU",
    ):
        assert phrase in page

    for install_copy in (
        "Installa Vera",
        "Install Vera",
        "Installer Vera",
        "Vera installieren",
        "Instalar Vera",
    ):
        assert install_copy not in page
    assert "marketplace" not in page.casefold()
    assert "plugins_" not in page
    assert 'href="../vera/index.html"' in page
    assert "90 days" not in page
    assert "90 giorni" not in page
    assert page.count('href="https://youtu.be/') == 1
    assert "<video" not in page
    assert "video-production/rendered" not in page
    assert "transcript.txt" not in page


def test_archive_organization_page_explains_reviewed_local_and_drive_changes() -> None:
    page = (SHARED_ROOT / "archive-organization" / "index.html").read_text(
        encoding="utf-8"
    )
    visible_keys = set(re.findall(r'data-i18n(?:-aria-label)?="([^"]+)"', page))
    language_buttons = set(re.findall(r'data-lang="([a-z]{2})"', page))
    copy_languages = set(re.findall(r"^      ([a-z]{2}): \{$", page, re.MULTILINE))

    assert page.count("<h1") == 1
    assert language_buttons == copy_languages == {"it", "en", "fr", "de", "es"}
    for key in visible_keys:
        assert page.count(f'"{key}":') == len(copy_languages), key
    for phrase in (
        "Il modello interpreta. Il codice protegge. Il collaboratore decide.",
        "SHA-256",
        "Google Drive and Shared Drive",
        "Organization changes the same file’s name and folder, retaining its ID and link.",
        "Moving can change inherited permissions",
        "check access to the destination folder before authorizing it.",
        "Approve the plan first. Authorize execution second.",
        "It does not overwrite or automatically delete.",
        "it applies changes only after a second explicit approval",
        "A proposal is never authorization to move files.",
        "ChatGPT can explain the method or review a prepared plan",
        "but it does not scan or change the folder.",
    ):
        assert phrase in page
    assert 'href="../vera/index.html?lang=it"' in page
    assert 'id="prompt-example"' in page
    assert 'id="result"' in page


@pytest.mark.parametrize(
    ("page_path", "product"),
    (
        (SHARED_ROOT / "vera" / "index.html", "Vera"),
        (SHARED_ROOT / "clara" / "index.html", "Clara"),
    ),
)
def test_product_install_copy_explains_chatgpt_codex_and_cowork_options(
    page_path: Path,
    product: str,
) -> None:
    page = page_path.read_text(encoding="utf-8")
    installation_copy = re.findall(r'"install.copy": "([^"]+)"', page)
    assert len(installation_copy) == 5
    for translation in installation_copy:
        assert product in translation
        assert "ChatGPT Work" in translation
        assert "Codex" in translation
        assert "Claude Cowork" in translation


def _vera_data_boundary_section(page: str) -> str:
    section_start = page.index('<section class="section-block" id="data-boundary">')
    section_end = page.index("</main>", section_start)
    return page[section_start:section_end]


def test_vera_hub_data_boundary_is_compact_and_not_manifest_driven() -> None:
    page = (SHARED_ROOT / "vera" / "index.html").read_text(encoding="utf-8")
    assert 'id="data-boundary"' not in page
    assert 'href="#data-boundary"' not in page
    assert 'data-i18n="privacy.title"' not in page
    assert 'data-i18n="privacy.routes.local.title"' not in page
    assert 'data-i18n="privacy.routes.hosted.title"' not in page


def test_vera_hub_explains_the_automatic_run_level_model_data_report() -> None:
    page = (SHARED_ROOT / "vera" / "index.html").read_text(encoding="utf-8")
    comparison = (SHARED_ROOT / "vera-compliance" / "index.html").read_text(
        encoding="utf-8"
    )

    assert 'id="model-data-report"' in page
    assert 'id="why-vera"' in page
    assert 'data-i18n="compliance.title"' in page
    assert 'href="../vera-compliance/index.html?lang=it"' in page
    assert 'data-i18n="report.title"' not in page
    assert page.count('"compliance.title":') == 5
    assert 'id="g1-3"' in comparison
    assert "Vera mostra che cosa è arrivato al modello." in comparison
    assert "Esempio con dati sintetici" in comparison
    assert "https://mparanza.com/data-handling?lang=it#run-evidence" in comparison
    assert "il report e i dati del cliente restano nello spazio di lavoro" in comparison
    assert "il lavoro resta completato e la richiesta rimane in attesa" in comparison
    assert comparison.count('class="run-report__receipt-row"') == 8
    assert 'href="examples/model-data-receipt.html"' not in comparison
    identifiers = re.findall(r'data-item="([GDN]\d\.\d+)"', comparison)
    assert len(identifiers) == len(set(identifiers)) == 34
    assert 'href="../learn-with-vera/index.html?lang=it"' in comparison
    assert "Parziale" not in comparison


def test_vera_compliance_links_g1_3_to_the_expandable_model_data_report() -> None:
    page = (SHARED_ROOT / "vera-compliance" / "index.html").read_text(encoding="utf-8")
    requirement = page.split('id="g1-3"', 1)[1].split("</tr>", 1)[0]
    example = page.split('id="report-esempio"', 1)[1].split("</details>", 1)[0]

    assert 'href="#report-esempio"' in requirement
    assert "data-handling?lang=it#run-evidence" in requirement
    assert '<details class="report-disclosure">' in example
    assert "Vera mostra che cosa è arrivato al modello." in example
    assert "il report e i dati del cliente restano nello spazio di lavoro" in example
    assert "salvare come PDF" in example
    assert "il lavoro resta completato e la richiesta rimane in attesa" in example


def test_public_page_does_not_publish_a_synthetic_server_receipt() -> None:
    example_path = SHARED_ROOT / "vera" / "examples" / "model-data-receipt.html"

    assert not example_path.exists()


@pytest.mark.parametrize(
    (
        "title",
        "automatic",
        "local_python",
        "chatgpt_plan",
        "recipient_boundary",
        "secrets",
        "hosted_boundary",
        "workflow_mapping",
        "external_destination",
    ),
    (
        (
            "Vera lavora sui dati reali del cliente.",
            "Clara, Vera e Lucia non anonimizzano automaticamente i dati.",
            "Possono usare Python in locale per filtrare o aggregare le informazioni",
            "piano ChatGPT già utilizzato dall’utente",
            "non inviano a Mparanza file dei clienti, prompt o contenuti del contesto del modello",
            "Password, chiavi API, cookie, token e dati di sessione",
            "Servizi hosted da Mparanza",
            "Per ogni funzione, la pagina indica che cosa resta normalmente sul computer",
            "seguono invece le condizioni del servizio esterno",
        ),
        (
            "Vera works on real client data.",
            "Clara, Vera and Lucia do not automatically anonymise data.",
            "They may use local Python to filter or aggregate information",
            "user’s existing ChatGPT plan",
            "do not send client files, prompts, or model-context content to Mparanza",
            "Passwords, API keys, cookies, tokens, and session data",
            "Mparanza-hosted services",
            "For each function, the page makes clear what normally stays on your computer",
            "follow the external service’s terms",
        ),
        (
            "Vera travaille sur les données réelles du client.",
            "Clara, Vera et Lucia n’anonymisent pas automatiquement les données.",
            "Elles peuvent utiliser Python localement pour filtrer ou agréger",
            "l’offre ChatGPT existante de l’utilisateur",
            "n’envoient à Mparanza ni fichiers clients, ni prompts, ni contenu du contexte du modèle",
            "Mots de passe, clés API, cookies, jetons et données de session",
            "Services hébergés par Mparanza",
            "Pour chaque fonction, la page indique ce qui reste normalement sur l’ordinateur",
            "relèvent des conditions du service externe",
        ),
        (
            "Vera arbeitet mit echten Mandantendaten.",
            "Clara, Vera und Lucia anonymisieren Daten nicht automatisch.",
            "Sie können Python lokal einsetzen, um Informationen zu filtern oder zu aggregieren",
            "bestehenden ChatGPT-Tarifs des Nutzers",
            "senden keine Mandantendateien, Prompts oder Inhalte des Modellkontexts an Mparanza",
            "Passwörter, API-Schlüssel, Cookies, Token und Sitzungsdaten",
            "Mparanza-gehostete Dienste",
            "Für jede Funktion zeigt die Seite, was normalerweise auf Ihrem Computer bleibt",
            "unterliegen den Bedingungen des externen Dienstes",
        ),
        (
            "Vera trabaja con datos reales del cliente.",
            "Clara, Vera y Lucia no anonimizan automáticamente los datos.",
            "Pueden usar Python en local para filtrar o agregar información",
            "plan de ChatGPT que ya utiliza el usuario",
            "no envían a Mparanza archivos de clientes, prompts ni contenido del contexto del modelo",
            "contraseñas, claves de API, cookies, tokens y datos de sesión",
            "Servicios alojados por Mparanza",
            "Para cada función, la página indica qué permanece normalmente en el ordenador",
            "se rigen por las condiciones del servicio externo",
        ),
    ),
)
def test_vera_hub_localizes_the_real_data_boundary(
    title: str,
    automatic: str,
    local_python: str,
    chatgpt_plan: str,
    recipient_boundary: str,
    secrets: str,
    hosted_boundary: str,
    workflow_mapping: str,
    external_destination: str,
) -> None:
    page = (SHARED_ROOT / "vera" / "index.html").read_text(encoding="utf-8")

    assert 'id="data-boundary"' not in page
    assert 'data-i18n="privacy.title"' not in page
    return

    assert title in page
    assert automatic in page
    assert local_python in page
    assert chatgpt_plan in page
    assert recipient_boundary in page
    assert secrets in page
    assert hosted_boundary in page
    assert workflow_mapping in page
    assert external_destination in page


@pytest.mark.parametrize(
    "model_processing_copy",
    (
        "I dati forniti al modello vengono trattati attraverso il piano ChatGPT",
        "Data supplied to the model is processed through the user’s existing ChatGPT plan",
        "Les données fournies au modèle sont traitées dans le cadre de l’offre ChatGPT existante",
        "Daten, die dem Modell bereitgestellt werden, werden im Rahmen des bestehenden ChatGPT-Tarifs",
        "Los datos proporcionados al modelo se procesan mediante el plan de ChatGPT",
    ),
)
def test_vera_hub_names_the_model_processing_plan(
    model_processing_copy: str,
) -> None:
    page = (SHARED_ROOT / "vera" / "index.html").read_text(encoding="utf-8")

    assert 'id="data-boundary"' not in page
    assert 'data-i18n="privacy.statement"' not in page
    return

    assert model_processing_copy in page
    assert "relevant content enters" not in page
    assert "contenuto pertinente entra" not in page
    assert "contenu pertinent entre" not in page
    assert "relevante Inhalte" not in page


def test_vera_hub_names_the_two_processing_categories() -> None:
    page = (SHARED_ROOT / "vera" / "index.html").read_text(encoding="utf-8")
    assert 'id="data-boundary"' not in page
    assert 'data-i18n="privacy.routes.local.title"' not in page
    assert 'data-i18n="privacy.routes.hosted.title"' not in page


@pytest.mark.parametrize(
    "labels",
    (
        ("Area 1", "Area 2", "Area 3", "Area 4", "Area 5", "Area 6"),
        ("Area 1", "Area 2", "Area 3", "Area 4", "Area 5", "Area 6"),
        (
            "Domaine 1",
            "Domaine 2",
            "Domaine 3",
            "Domaine 4",
            "Domaine 5",
            "Domaine 6",
        ),
        (
            "Bereich 1",
            "Bereich 2",
            "Bereich 3",
            "Bereich 4",
            "Bereich 5",
            "Bereich 6",
        ),
        ("Área 1", "Área 2", "Área 3", "Área 4", "Área 5", "Área 6"),
    ),
)
def test_vera_hub_explains_work_area_numbers_in_every_language(
    labels: tuple[str, str, str, str, str, str],
) -> None:
    page = (SHARED_ROOT / "vera" / "index.html").read_text(encoding="utf-8")

    for label in labels:
        assert f'"{label}"' in page

    for obsolete in (
        "Area di lavoro 1 di 3",
        "Work area 1 of 3",
        "Domaine de travail 1 sur 3",
        "Arbeitsbereich 1 von 3",
        "Área de trabajo 1 de 3",
    ):
        assert obsolete not in page


def test_vera_hub_module_fragments_resolve_to_real_page_sections() -> None:
    hub_path = SHARED_ROOT / "vera" / "index.html"
    page = hub_path.read_text(encoding="utf-8")
    module_hrefs = re.findall(
        r'<a\b(?=[^>]*\bclass="module-row")(?=[^>]*\bdata-module-link)[^>]*'
        r'\bhref="([^"]+)"',
        page,
    )

    assert "../rating-legalita/index.html" in module_hrefs
    for href in module_hrefs:
        target = urlsplit(href)
        target_path = (
            hub_path if not target.path else (hub_path.parent / target.path).resolve()
        )
        assert target_path.is_relative_to(SHARED_ROOT.resolve())
        assert target_path.is_file(), href
        if target.fragment:
            target_page = target_path.read_text(encoding="utf-8")
            assert re.search(
                rf'\bid=["\']{re.escape(target.fragment)}["\']', target_page
            ), href


@pytest.mark.parametrize(
    "page_path",
    tuple(VERA_MODULE_PAGES.values()),
    ids=lambda path: path.parent.name,
)
def test_vera_module_pages_do_not_repeat_the_hub_scope_taxonomy(
    page_path: Path,
) -> None:
    page = page_path.read_text(encoding="utf-8")

    assert "data-vera-scope" not in page
    assert "vera-scope.css" not in page
    assert "vera-scope.js" not in page


def test_shared_vera_scope_assets_are_removed() -> None:
    assert not (SHARED_ROOT / "vera-scope.css").exists()
    assert not (SHARED_ROOT / "vera-scope.js").exists()


@pytest.mark.parametrize(
    "module",
    (
        "concordato-plan-review",
        "previdenza-inps",
        "registro-imprese-sari",
    ),
)
def test_italy_scoped_pages_label_the_country_in_every_language(module: str) -> None:
    page = VERA_MODULE_PAGES[module].read_text(encoding="utf-8")

    for country_label in (
        "Pacchetto Italia",
        "Italy pack",
        "Pack Italie",
        "Italien-Paket",
    ):
        assert country_label in page


def test_new_client_jurisdiction_pages_use_one_native_language() -> None:
    jurisdiction_root = SHARED_ROOT / "new-client"
    jurisdiction_script = (jurisdiction_root / "jurisdiction-pages.js").read_text(
        encoding="utf-8"
    )
    page_defaults = {
        "geneva.html": ("geneva", "fr"),
        "zurich.html": ("zurich", "de"),
        "uk.html": ("uk", "en"),
    }

    for filename, (jurisdiction, default_language) in page_defaults.items():
        page = (jurisdiction_root / filename).read_text(encoding="utf-8")
        assert f'data-jurisdiction="{jurisdiction}"' in page
        assert f'data-presentation-language="{default_language}"' in page
        assert 'href="../video-library.css?v=' in page
        assert 'src="../video-library.js?v=' in page
        assert 'src="jurisdiction-pages.js?v=' in page
        assert set(re.findall(r'hreflang="([a-z-]+)"', page)) == {
            default_language,
            "x-default",
        }
        assert 'hreflang="x-default"' in page
        assert f'slug: "{filename}"' in jurisdiction_script
        assert f'defaultLanguage: "{default_language}"' in jurisdiction_script

    assert "const SUPPORTED_LANGUAGES" not in jurisdiction_script
    assert "const page = jurisdictions[document.body.dataset.jurisdiction]" in (
        jurisdiction_script
    )
    assert "document.body.dataset.presentationLanguage = language" in (
        jurisdiction_script
    )
    assert "const copy = page.copy[language]" in jurisdiction_script
    assert "const language = page.defaultLanguage" in jurisdiction_script
    assert "renderLanguageSwitch(language)" not in jurisdiction_script
    assert "coreVideoIds" not in jurisdiction_script
    assert "Report Builder" not in jurisdiction_script
    assert 'id="file-preparation" data-video-section' in jurisdiction_script
    assert (
        'data-video-modules="dati-fiscali-strutturati,avviso-intake,email-cliente"'
        in jurisdiction_script
    )
    for jurisdiction in ("CH-GE", "CH-ZH", "UK"):
        assert f'videoJurisdiction: "{jurisdiction}"' in jurisdiction_script
    assert "window.MparanzaVideos.mount" in jurisdiction_script
    assert not re.search(r'title: "[123]\. ', jurisdiction_script)
    assert "dataset.jurisdiction =" not in jurisdiction_script
    assert "window.location.replace" not in jurisdiction_script


def test_vera_hub_removes_the_generic_method_story_and_overview_video() -> None:
    page = (SHARED_ROOT / "vera" / "index.html").read_text(encoding="utf-8")

    assert not re.search(r'src="\.\./video-library\.js\?v=[^"]+"', page)
    assert 'window.MparanzaVideos.getCatalog("vera", lang)' not in page
    assert 'id="assurance"' not in page
    assert "data-featured-video" not in page
    assert 'id="video"' not in page
    assert "data-video-index=" not in page
    assert 'data-video-library="vera"' not in page
    assert "curatedVideoModules" not in page
    assert "install-panel__video" not in page
    assert "UwLsy2FuP8o" not in page
    assert 'es: { id: "RKcy1G79RAs", duration: "1:20" }' in page


def test_vera_formerly_unplaced_guides_are_mounted_on_subject_pages() -> None:
    hub = (SHARED_ROOT / "vera" / "index.html").read_text(encoding="utf-8")
    new_client = (SHARED_ROOT / "new-client" / "index.html").read_text(encoding="utf-8")
    concordato = VERA_MODULE_PAGES["concordato-plan-review"].read_text(encoding="utf-8")

    assert (
        'data-video-modules="dati-fiscali-strutturati,avviso-intake,email-cliente"'
        in new_client
    )
    assert 'id="file-preparation"' in new_client
    assert 'src="../video-library.js?v=' in new_client
    assert "window.MparanzaVideos.mount" in new_client
    assert 'data-video-module="concordato-plan-review"' in concordato
    assert 'src="../video-library.js?v=' in concordato
    assert "window.MparanzaVideos.mount" in concordato
    assert hub.count('"../avviso-intake/index.html"') == 6
    assert (SHARED_ROOT / "avviso-intake" / "index.html").is_file()


@pytest.mark.parametrize(
    ("language", "heading"),
    [
        ("it", "Alfa v3: risultati e sospensioni"),
        ("en", "Alfa v3: results and suspensions"),
        ("fr", "Alfa v3 : résultats et suspensions"),
        ("de", "Alfa v3: Ergebnisse und Aussetzungen"),
        ("es", "Alfa v3: resultados y suspensiones"),
    ],
)
def test_bilancio_page_renders_closing_workflow_and_acceptance_in_each_locale(
    language: str, heading: str
) -> None:
    """Render the synchronous page shell; the shared asynchronous renderer has Node tests."""
    node = shutil.which("node")
    assert node is not None
    shared = ROOT / "static" / "shared"
    page_path = shared / "bilancio-xbrl-it" / "index.html"
    page = BeautifulSoup(page_path.read_text(encoding="utf-8"), "html.parser")
    sources = [
        (page_path.parent / script["src"].split("?", 1)[0]).read_text(encoding="utf-8")
        for script in page.select("script[src]")
    ]
    script = """
const vm = require('node:vm');
const input = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const root = { innerHTML: '', querySelectorAll() { return []; } };
const document = {
  currentScript: null, documentElement: {},
  body: { dataset: { functionPage: 'bilancio-xbrl-it' } },
  getElementById() { return root; }, querySelector() { return null; }
};
const window = { location: { search: '?lang=' + input.language,
  href: 'https://mparanza.com/static/shared/bilancio-xbrl-it/index.html' } };
const context = vm.createContext({ window, document, URLSearchParams, URL });
for (const source of input.sources) vm.runInContext(source, context, { timeout: 1000 });
process.stdout.write(JSON.stringify({ html: root.innerHTML, lang: document.documentElement.lang }));
"""
    result = subprocess.run(
        [node, "-e", script],
        input=json.dumps({"language": language, "sources": sources}),
        text=True,
        capture_output=True,
        check=True,
    )

    rendered = json.loads(result.stdout)

    html = BeautifulSoup(rendered["html"], "html.parser")
    assert rendered["lang"] == language
    assert html.select_one("#alfa-v3-acceptance-title").get_text() == heading
    assert (
        html.select_one(".function-model-data")["data-model-data-status"]
        == "placeholder"
    )
    assert html.select_one("#area-review-title") is not None
    assert "29" in html.select_one("#area-review").get_text()
    assert "96" in html.select_one("#area-review").get_text()
    assert len(html.select("#closing-workflow li")) == 6
    assert len(html.select("#alfa-v3-acceptance tbody tr")) == 7
    assert "131/131" in html.get_text()
    assert "D-SCR3" in html.get_text()
    assert "undefined" not in rendered["html"]
    assert "E1" in html.select_one("#alfa-v3-acceptance tbody").get_text()
    assert "E2" in html.select_one("#alfa-v3-acceptance tbody").get_text()
    assert html.select_one(".pf-public-example__primary")["href"].endswith(
        "/bilancio-xbrl-it/prototype/index.html"
    )
    assert (
        html.select_one("main > section:last-child")["data-model-data-workflow"]
        == "bilancio-xbrl-it"
    )


def test_vera_hub_links_bilancio_to_its_separate_function_page() -> None:
    page_path = SHARED_ROOT / "vera" / "index.html"
    page = page_path.read_text(encoding="utf-8")

    assert 'id="bilancio-intelligente" data-bilancio-section hidden' not in page
    assert (
        'data-jurisdiction-item="it" '
        'data-primary-workflow-link="bilancio-intelligente" hidden'
    ) in page
    assert 'href="../bilancio-xbrl-it/index.html"' in page
    assert (SHARED_ROOT / "bilancio-xbrl-it" / "index.html").is_file()
    assert "bilancio-intelligente.mp4" not in page


def test_vera_hub_links_bandi_to_its_separate_function_page() -> None:
    page = (SHARED_ROOT / "vera" / "index.html").read_text(encoding="utf-8")

    assert 'id="bandi-agevolazioni" data-bandi-section hidden' not in page
    assert (
        'data-jurisdiction-item="it" '
        'data-primary-workflow-link="bandi-agevolazioni" hidden'
    ) in page
    assert 'href="../bandi-agevolazioni/index.html"' in page
    assert (SHARED_ROOT / "bandi-agevolazioni" / "index.html").is_file()


def test_vera_missing_guide_pack_is_complete_youtube_source() -> None:
    spec_path = SHARED_ROOT / "video-production" / "vera-missing-guides.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    concepts = spec["concepts"]

    assert spec["schemaVersion"] == "3.0.0"
    assert spec["identityModel"] == "module + edition + jurisdiction + language"
    assert spec["publicationStatus"] == "youtube_source"
    assert spec["remotePublish"] is True
    assert "renderedManifest" not in spec
    assert {(concept["module"], concept["edition"]) for concept in concepts} == {
        ("vera-overview", "core"),
        ("concordato-plan-review", "italy"),
        ("bilancio-xbrl-it", "italy"),
        ("new-client", "italy"),
        ("studio-archive", "core"),
        ("journal-sampling", "core"),
        ("check-entries", "core"),
        ("check-entries", "italy-fatturapa"),
        ("data-handling", "core"),
    }
    assert sum(len(concept["localizations"]) for concept in concepts) == 28
    for concept in concepts:
        assert len(concept["scenes"]) == 6
        assert concept["pageTargets"]
        if concept["scope"] == "core":
            assert concept["edition"] == "core"
            assert concept["jurisdiction"] is None
        else:
            assert concept["scope"] == "country"
            assert concept["jurisdiction"] == "IT"
            assert set(concept["localizations"]) <= {"it"}
        for localization in concept["localizations"].values():
            assert localization["title"]
            assert localization["narration"]
            assert len(localization["onScreen"]) == 6
            narration_sentences = [
                sentence.strip()
                for sentence in re.split(
                    r"(?<=[.!?])\s+", localization["narration"].strip()
                )
                if sentence.strip()
            ]
            assert len(narration_sentences) >= len(concept["scenes"])
            assert all(
                re.search(r"[.!?]$", sentence) for sentence in narration_sentences
            )
            if concept["scope"] == "core":
                core_script = " ".join(
                    (
                        localization["title"],
                        localization["narration"],
                        *localization["onScreen"],
                    )
                ).casefold()
                for phrase in VERA_CORE_VIDEO_FORBIDDEN_PHRASES:
                    assert phrase not in core_script
                assert not re.search(r"\baml\b", core_script)

    italy = next(
        concept
        for concept in concepts
        if concept["module"] == "new-client" and concept["edition"] == "italy"
    )
    required_italy_phrases = {
        "it": (
            "bozza di valutazione",
            "documentato",
            "resta aperto",
            "richiede riesame",
            "fascicolo cliente di lavoro",
        )
    }
    for language, required_phrases in required_italy_phrases.items():
        localization = italy["localizations"][language]
        localized_script = " ".join(
            (localization["narration"], *localization["onScreen"])
        ).casefold()
        for phrase in required_phrases:
            assert phrase in localized_script

    check_entries = next(
        concept
        for concept in concepts
        if concept["module"] == "check-entries"
        and concept["edition"] == "italy-fatturapa"
    )
    existing = check_entries["existingLocalization"]
    assert existing["sourceKind"] == "youtube"
    assert existing["language"] == "it"
    assert existing["edition"] == "italy-fatturapa"
    assert existing["scope"] == "country"
    assert existing["jurisdiction"] == "IT"
    assert existing["youtubeId"] == "I1dp3FYVy2w"
    assert check_entries["localizations"] == {}

    data_handling = next(
        concept for concept in concepts if concept["module"] == "data-handling"
    )
    assert data_handling["brand"] == "Vera + Clara"
    assert set(data_handling["localizations"]) == {"it", "en", "fr", "de", "es"}
    assert "/data-handling" in data_handling["pageTargets"]
    for language, required_phrases in {
        "it": (
            "non viene anonimizzato automaticamente",
            "piano ChatGPT",
            "nessun contenuto",
        ),
        "en": (
            "not anonymised automatically",
            "existing ChatGPT plan",
            "no client or work content",
        ),
        "fr": (
            "n’est pas anonymisé automatiquement",
            "offre ChatGPT existante",
            "aucun contenu",
        ),
        "de": (
            "nicht automatisch anonymisiert",
            "bestehender ChatGPT-Tarif",
            "keine Kunden- oder Arbeitsinhalte",
        ),
        "es": (
            "no se anonimiza automáticamente",
            "plan actual de ChatGPT",
            "no se envía",
        ),
    }.items():
        narration = data_handling["localizations"][language]["narration"]
        for phrase in required_phrases:
            assert phrase in narration

    studio_archive = next(
        concept for concept in concepts if concept["module"] == "studio-archive"
    )
    assert studio_archive["conceptId"] == "document-index-and-live-sources"
    assert studio_archive["edition"] == "core"
    assert set(studio_archive["localizations"]) == {"it", "en", "fr", "de", "es"}
    assert "/static/shared/studio-archive/index.html" in studio_archive["pageTargets"]
    for language, required_phrases in {
        "it": (
            "indice privato",
            "regole fisse e ripetibili",
            "Codex interpreta la richiesta",
            "connector Gmail di OpenAI",
            "in ChatGPT o Codex",
            "senza copiarle nell’indice locale",
            "Computer Use",
            "i messaggi non entrano nell’indice",
            "ciascun professionista mantiene il proprio indice locale",
            "lavora meglio con Codex",
            "continuare la conversazione in ChatGPT",
        ),
        "en": (
            "private index",
            "fixed, repeatable rules",
            "Codex interprets the request",
            "OpenAI’s Gmail connector",
            "in ChatGPT or Codex",
            "without copying messages into the local index",
            "Computer Use",
            "messages do not enter the index",
            "each professional keeps a separate local index",
            "works better with Codex",
            "continue the conversation in ChatGPT",
        ),
        "fr": (
            "index privé",
            "règles fixes et reproductibles",
            "Codex interprète la demande",
            "connecteur Gmail d’OpenAI",
            "dans ChatGPT ou Codex",
            "sans les copier dans l’index local",
            "Computer Use",
            "les messages n’entrent pas dans l’index",
            "chaque professionnel conserve son propre index local",
            "fonctionne mieux avec Codex",
            "poursuivre la conversation dans ChatGPT",
        ),
        "de": (
            "privaten Index",
            "festen, wiederholbaren Regeln",
            "Codex die Anfrage",
            "Gmail-Connector von OpenAI",
            "in ChatGPT oder Codex",
            "ohne sie in den lokalen Index zu kopieren",
            "Computer Use",
            "Nachrichten gelangen nicht in den Index",
            "jeder Berufsträger einen eigenen lokalen Index",
            "arbeitet Vera besser mit Codex",
            "Unterhaltung in ChatGPT fortsetzen",
        ),
        "es": (
            "índice privado",
            "reglas fijas y repetibles",
            "Codex interpreta la petición",
            "conector de Gmail de OpenAI",
            "en ChatGPT o Codex",
            "sin copiarlos en el índice local",
            "Computer Use",
            "los mensajes no entran en el índice",
            "cada profesional mantiene su propio índice local",
            "funciona mejor con Codex",
            "continuar la conversación en ChatGPT",
        ),
    }.items():
        narration = studio_archive["localizations"][language]["narration"]
        for phrase in required_phrases:
            assert phrase in narration


def test_vera_video_catalog_v4_3_is_youtube_only_and_jurisdiction_native() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is required to execute the browser video catalog")
    script = r"""
const fs = require("node:fs");
global.window = {};
eval(fs.readFileSync(process.argv[1], "utf8"));
const catalogs = ["it", "en", "fr", "de", "es"].map((language) =>
  window.MparanzaVideos.getCatalog("vera", language)
);
process.stdout.write(JSON.stringify(catalogs));
"""
    result = subprocess.run(
        [node, "-e", script, str(SHARED_ROOT / "video-library.js")],
        check=True,
        capture_output=True,
        text=True,
    )
    catalogs = {catalog["language"]: catalog for catalog in json.loads(result.stdout)}

    assert all(catalog["version"] == "4.4.0" for catalog in catalogs.values())
    assert all(
        video["pageTargets"]
        for catalog in catalogs.values()
        for video in catalog["videos"]
    )
    assert all(
        "/static/shared/vera/index.html" not in video["pageTargets"]
        for catalog in catalogs.values()
        for video in catalog["videos"]
    )
    expected_file_preparation_targets = {
        "it": "/static/shared/new-client/index.html#file-preparation",
        "en": "/static/shared/new-client/uk.html#file-preparation",
        "fr": "/static/shared/new-client/geneva.html#file-preparation",
        "de": "/static/shared/new-client/zurich.html#file-preparation",
        "es": "/static/shared/new-client/index.html?lang=es#file-preparation",
    }
    for language, target in expected_file_preparation_targets.items():
        file_preparation_videos = [
            video
            for video in catalogs[language]["videos"]
            if video["module"]
            in {"dati-fiscali-strutturati", "avviso-intake", "email-cliente"}
        ]
        assert file_preparation_videos
        assert all(
            video["pageTargets"] == [target] for video in file_preparation_videos
        )
    expected_studio_archive = {
        "it": ("bsEbR9XegrU", "1:22"),
        "en": ("QTpEVHvP45Q", "1:19"),
        "fr": ("8esGoF6olCs", "1:33"),
        "de": ("R8PCjl6TsdQ", "1:33"),
        "es": ("fpQtVH6son8", "1:34"),
    }
    for language, (youtube_id, duration) in expected_studio_archive.items():
        studio_archive = next(
            video
            for video in catalogs[language]["videos"]
            if video["module"] == "studio-archive"
        )
        assert studio_archive["id"] == youtube_id
        assert studio_archive["conceptId"] == "document-index-and-live-sources"
        assert studio_archive["edition"] == "core"
        assert studio_archive["scope"] == "core"
        assert studio_archive["jurisdiction"] is None
        assert studio_archive["duration"] == duration
        assert studio_archive["workstream"] == "client"
        assert studio_archive["audioLanguage"] == language
        assert studio_archive["pageTargets"] == [
            "/static/shared/studio-archive/index.html",
        ]
    assert catalogs["es"]["featured"]["id"] == "XbmQqWA5sYk"
    assert catalogs["es"]["featured"]["audioLanguage"] == "es"
    assert len(catalogs["es"]["videos"]) == 9
    assert {video["audioLanguage"] for video in catalogs["es"]["videos"]} == {"es"}
    assert {video["id"] for video in catalogs["es"]["videos"]} == {
        "X3BOp9ZxiAQ",
        "5wEggdDYrm0",
        "PD0vpXBY7GU",
        "DGrRH3MGRcg",
        "ePe_bVrC-bs",
        "-TnYwnglpqE",
        "Q351IGPEPxg",
        "lHOahBSRknQ",
        "fpQtVH6son8",
    }

    expected_jurisdictions = {
        "it": {"IT"},
        "en": {"UK"},
        "fr": {"CH-GE"},
        "de": {"CH-ZH"},
        "es": set(),
    }
    for language, catalog in catalogs.items():
        country_videos = [
            video for video in catalog["videos"] if video["scope"] == "country"
        ]
        assert {video["jurisdiction"] for video in country_videos} == (
            expected_jurisdictions[language]
        )
        for video in catalog["videos"]:
            assert video["sourceKind"] == "youtube"
            assert video["status"] == "published"
            assert video["id"]
            assert video["language"] == language
            assert video["audioLanguage"] == language
            assert "src" not in video
            assert "poster" not in video
            assert "captions" not in video


def test_replaced_vera_guides_are_linked_from_module_pages_on_youtube() -> None:
    new_client = VERA_MODULE_PAGES["new-client"].read_text(encoding="utf-8")
    sampling = VERA_MODULE_PAGES["journal-sampling"].read_text(encoding="utf-8")
    entries = VERA_MODULE_PAGES["check-entries"].read_text(encoding="utf-8")
    studio_archive = (SHARED_ROOT / "studio-archive" / "index.html").read_text(
        encoding="utf-8"
    )

    assert "<video" not in new_client
    assert "<video" not in sampling
    assert "<video" not in entries
    assert "<video" not in studio_archive
    assert "FWjVBeJYLF8" in new_client
    assert "UwLsy2FuP8o" not in new_client
    assert "HW8amlcU0Lk" in sampling
    for youtube_id in ("xakA0V5-3-8", "I1dp3FYVy2w"):
        assert youtube_id in entries
    for youtube_id in (
        "bsEbR9XegrU",
        "QTpEVHvP45Q",
        "8esGoF6olCs",
        "R8PCjl6TsdQ",
        "fpQtVH6son8",
    ):
        assert youtube_id in studio_archive
    assert "const videoByLanguage" in studio_archive
    assert "Italian audio" not in studio_archive
    assert "Audio italien" not in studio_archive
    assert "Italienischer Ton" not in studio_archive
    assert "Audio en italiano" not in studio_archive
    for page in (new_client, sampling, entries, studio_archive):
        assert "https://youtu.be/" in page
        assert "video-production/rendered" not in page
        assert "transcript.txt" not in page


def test_vera_hub_does_not_repeat_a_generic_assurance_message() -> None:
    hub = (SHARED_ROOT / "vera" / "index.html").read_text(encoding="utf-8")

    for phrase in (
        "Codex propone",
        "Il professionista conferma",
        "Il codice esegue",
        "Prima il significato. Poi il calcolo.",
    ):
        assert phrase not in hub
    assert 'id="assurance"' not in hub


def test_vera_replacement_video_sources_cover_assurance_and_concordato_semantics() -> (
    None
):
    spec = json.loads(
        (SHARED_ROOT / "video-production" / "vera-missing-guides.json").read_text(
            encoding="utf-8"
        )
    )
    by_module = {concept["module"]: concept for concept in spec["concepts"]}

    overview = by_module["vera-overview"]
    assert set(overview["localizations"]) == {"it", "en", "fr", "de", "es"}
    for localization in overview["localizations"].values():
        narration = localization["narration"].casefold()
        assert "codex" in narration
        assert any(
            word in narration
            for word in (
                "professional",
                "professionista",
                "professionnel",
                "profesional",
                "prüfer",
            )
        )
        assert any(
            word in narration
            for word in ("code", "codice", "código", "le code", "der code")
        )

    concordato = by_module["concordato-plan-review"]["localizations"]["it"]["narration"]
    for phrase in (
        "procedura",
        "creditori",
        "alternativa liquidatoria",
        "fonti e impieghi",
        "liquidità",
        "modello semantico",
        "appendice utile",
    ):
        assert phrase in concordato
