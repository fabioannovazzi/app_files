"""Render the standalone Studio Archive setup course and its catalogue entry."""

from __future__ import annotations

import html
import json
import shutil
from pathlib import Path

from course_start import COPY
from get_started import LANGUAGES


def render_archive_setup(destination: Path) -> str:
    """Teach the real folder setup without starting a fictional workflow."""
    source = Path(__file__).with_name("archive_setup.json")
    locales = json.loads(source.read_text(encoding="utf-8"))
    if locales.keys() != LANGUAGES.keys():
        raise ValueError("Studio Archive setup requires all five catalogue languages")
    shutil.copyfile(source.with_suffix(".css"), destination / "archive-setup.css")
    links = []
    for language, language_name in LANGUAGES.items():
        copy = locales[language]
        text = {
            key: html.escape(value) for key, value in copy.items() if key != "steps"
        }
        controls = COPY[language]
        steps = "".join(f"<li>{html.escape(step)}</li>" for step in copy["steps"])
        relative = Path(f"vera/set-up-studio-archive/{language}/course.html")
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            f'<!doctype html><html lang="{language}"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'self'; script-src 'self'; font-src 'self'; base-uri 'none'; form-action 'none'\">"
            f'<title>{text["title"]} · Vera</title>'
            '<link rel="stylesheet" href="../../../course.css">'
            '<link rel="stylesheet" href="../../../archive-setup.css">'
            '<script defer src="../../../course-start.js"></script></head><body class="archive-setup" data-vera-course-mode="self-guided">'
            f'<header class="masthead"><b>Vera</b><a href="../../../index.html#studio-archive-setup">← {text["back"]}</a></header><main>'
            f'<div class="hero"><h1>{text["title"]}</h1><p class="lead">{text["lead"]}</p></div>'
            '<div class="archive-story">'
            f'<section aria-labelledby="archive-what"><h2 id="archive-what">{text["what"]}</h2><p>{text["what_text"]}</p></section>'
            f'<section aria-labelledby="archive-how"><h2 id="archive-how">{text["how"]}</h2><p>{text["how_text"]}</p></section>'
            "</div>"
            f'<section class="archive-example" aria-labelledby="archive-example"><h2 id="archive-example">{text["example"]}</h2>'
            f'<p>{text["question"]}</p>'
            '<details name="folder-choice" class="archive-root"><summary>'
            f'<span>Studio Bianchi</span><small>{text["root_label"]}</small></summary><p>{text["correct"]}</p></details>'
            '<div class="archive-children">'
            f'<details name="folder-choice"><summary>Rossi S.r.l.</summary><p>{text["try_again"]}</p></details>'
            f'<details name="folder-choice"><summary>Verdi S.r.l.</summary><p>{text["try_again"]}</p></details>'
            "</div></section>"
            f'<section class="archive-connect" aria-labelledby="archive-connect"><h2 id="archive-connect">{text["setup"]}</h2><ol>{steps}</ol>'
            f'<label for="archive-request">{text["prompt_label"]}</label>'
            f'<textarea id="archive-request" rows="6" readonly>{text["prompt"]}</textarea>'
            '<button type="button" data-copy-target="archive-request" data-copy-status="archive-copy-status"'
            f' data-copied="{html.escape(controls["copied"], quote=True)}" data-fallback="{html.escape(controls["fallback"], quote=True)}">'
            f'{html.escape(controls["button"])}</button><p id="archive-copy-status" role="status"></p>'
            f'<p class="archive-finish">{text["finish"]}</p></section></main></body></html>',
            encoding="utf-8",
        )
        links.append(
            f'<a href="{relative.as_posix()}" lang="{language}">{language_name}</a>'
        )
    italian = locales["it"]
    return (
        '<section id="vera" class="archive-start" aria-labelledby="studio-archive-setup" data-vera-course-mode="self-guided">'
        '<h2 id="studio-archive-setup"><a href="vera/set-up-studio-archive/it/course.html">'
        f'{html.escape(italian["title"])} ↗</a></h2>'
        "<p>Il primo corso di Vera. Scopri che cos’è Studio Archive, come funziona "
        "e come collegare la cartella principale del tuo studio.</p>"
        '<nav aria-label="Lingua del corso Studio Archive">'
        + " · ".join(links)
        + "</nav></section>"
    )
