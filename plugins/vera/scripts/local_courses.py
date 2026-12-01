#!/usr/bin/env python3
"""Render the installed product's prepared teaching materials locally."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

__all__ = ["main"]

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
for candidate in (
    PLUGIN_ROOT / "vendor/modules",
    PLUGIN_ROOT.parent / "_shared/vendor/modules",
):
    if (candidate / "courseware/library.py").is_file():
        sys.path.insert(0, str(candidate))
        break
else:
    raise RuntimeError("The installed course library is missing; reinstall this plugin")

from courseware.library import CourseError, CourseLibrary
from courseware.library import main as _main
from local_onboarding import eligible_workflows


SETUP_COURSE = "set-up-studio-archive"


def _archive_setup_catalogue() -> dict:
    path = PLUGIN_ROOT / "skills/learn-with-vera/references/archive-setup.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _show_archive_setup(arguments: list[str]) -> int | None:
    if not arguments or arguments[0] != "show":
        return None
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--workflow")
    parser.add_argument("--language")
    options, remaining = parser.parse_known_args(arguments[1:])
    if options.workflow != SETUP_COURSE or remaining:
        return None
    try:
        locales = _archive_setup_catalogue()
        if options.language not in locales:
            parser.error("Archive setup requires --language it, en, fr, de, or es")
        result = {
            "product": "vera",
            "workflow": SETUP_COURSE,
            "language": options.language,
            "execution": {"mode": "guided_archive_setup"},
            "content": locales[options.language],
            "files": [],
        }
        print(json.dumps(result, ensure_ascii=True, indent=2))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Course unavailable: {exc}\n")
    return 0


def main(argv: list[str] | None = None) -> int:
    """List Vera courses and route the standalone setup outline before kit actions."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments == ["list"]:
        try:
            locales = _archive_setup_catalogue()
            catalogue = CourseLibrary(PLUGIN_ROOT, eligible_workflows()).catalog()
            setup = {
                "workflow": SETUP_COURSE,
                "group": "setup",
                "languages": list(locales),
                "titles": {key: text["title"] for key, text in locales.items()},
                "goals": {key: text["lead"] for key, text in locales.items()},
                "execution": {"mode": "guided_archive_setup"},
            }
            print(json.dumps([setup, *catalogue], ensure_ascii=True, indent=2))
        except (CourseError, OSError, KeyError, ValueError) as exc:
            print(f"Course unavailable: {exc}", file=sys.stderr)
            return 2
        return 0
    if (setup_result := _show_archive_setup(arguments)) is not None:
        return setup_result
    if (
        arguments
        and arguments[0] in {"render", "results"}
        and os.environ.get("MPARANZA_MANAGED_RUNTIME_VERIFY") != "1"
    ):
        # Listing/setup stay stdlib-only. Rendering uses the normal verified
        # launcher, which provisions declared dependencies and preserves host
        # permission failures instead of falling back to the system Python.
        return subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                str(PLUGIN_ROOT / "scripts/managed_python_runtime.py"),
                "run",
                "scripts/local_courses.py",
                *arguments,
            ],
            cwd=PLUGIN_ROOT,
            check=False,
        ).returncode
    return _main(PLUGIN_ROOT, eligible_workflows(), arguments)


if __name__ == "__main__":
    raise SystemExit(main())
