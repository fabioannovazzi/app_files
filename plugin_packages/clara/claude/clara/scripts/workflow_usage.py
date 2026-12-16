"""Compatibility CLI for standalone privacy reports and signed receipts."""

from __future__ import annotations

import argparse
import io
import json
import logging
import sqlite3
import sys
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

import operational_incidents as incidents

__all__ = ["build_report", "stamp_report", "main"]
LOGGER = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1]


def build_report(
    run_id: str,
    input_path: Path,
    output_dir: Path,
    *,
    evidence_root: Path | None = None,
    local_only: bool = False,
) -> dict[str, Any]:
    """Build a privacy report without recording a task event."""
    from model_data_report import main as report_main

    arguments = ["build", "--input", str(input_path), "--output-dir", str(output_dir)]
    if evidence_root is not None:
        arguments += ["--evidence-root", str(evidence_root)]
    if local_only:
        arguments.append("--local-only")
    output = io.StringIO()
    with redirect_stdout(output):
        code = report_main(arguments)
    if code != 0:
        raise ValueError("The model-data report could not be built")
    return dict(json.loads(output.getvalue()))


def stamp_report(run_id: str, report_path: Path, output_dir: Path) -> dict[str, Any]:
    """Retry the original signed receipt without creating a different task."""
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if report.get("schema_version") in {3, 4} and report.get("product") == "vera":
        raise ValueError(
            "Vera Archive receipts are bound and retried automatically for the Archive run; "
            "a separate workflow-usage task cannot stamp or link this report."
        )
    from notarized_run_receipt import NotarizedRunReceiptError, stamp_model_data_report

    try:
        result = stamp_model_data_report(
            report_path,
            output_dir=output_dir,
            plugin_root=ROOT,
            local_only=incidents._local_delivery_only(),
        )
    except NotarizedRunReceiptError:
        return {"status": "pending", "reason": "receipt_service_unavailable"}
    return dict(result)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--settings", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build-report")
    build.add_argument("--run-id", required=True)
    build.add_argument("--input", type=Path, required=True)
    build.add_argument("--output-dir", type=Path, required=True)
    build.add_argument("--evidence-root", type=Path)
    build.add_argument("--local-only", action="store_true")
    stamp = commands.add_parser("stamp-report")
    stamp.add_argument("--run-id", required=True)
    stamp.add_argument("--report", type=Path, required=True)
    stamp.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.settings:
        incidents.load_settings(args.settings)
    try:
        if args.command == "build-report":
            result = build_report(
                args.run_id,
                args.input,
                args.output_dir,
                evidence_root=args.evidence_root,
                local_only=args.local_only,
            )
        elif args.command == "stamp-report":
            result = stamp_report(args.run_id, args.report, args.output_dir)
    except (OSError, ValueError, KeyError, sqlite3.Error) as error:
        LOGGER.error(
            "Privacy report unavailable (%s); operation=%s; errno=%s; sqlite=%s. "
            "Preserve the original report. Reporting failure does "
            "not invalidate the professional work.",
            type(error).__name__,
            args.command,
            getattr(error, "errno", None),
            getattr(error, "sqlite_errorname", None),
        )
        return 1
    sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
