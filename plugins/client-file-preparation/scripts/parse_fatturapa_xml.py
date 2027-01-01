from __future__ import annotations

import argparse
import json
import logging
import sys

from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = SCRIPT_DIR.parent
for _vendor_root in (
    PLUGIN_ROOT / "vendor" / "modules",
    PLUGIN_ROOT.parent.parent / "vendor" / "modules",
    PLUGIN_ROOT.parent / "_shared" / "vendor" / "modules",
):
    if (_vendor_root / "vera_assurance").is_dir():
        if str(_vendor_root) not in sys.path:
            sys.path.insert(0, str(_vendor_root))
        break

from vera_assurance import (  # noqa: E402
    AssuranceContractError,
    load_client_engagement_context_file,
)

from vera_documents.parse_fatturapa_xml import (
    InvoiceXmlRecord,
    localize_formal_anomaly,
    parse_fatturapa_audit_file,
    parse_fatturapa_file,
    parse_fatturapa_bodies,
    parse_xml_files,
    write_duplicate_candidates_csv,
    write_formal_anomalies_markdown,
    write_summary_csv,
    write_summary_jsonl,
)
from vera_documents.parse_fatturapa_xml import LOGGER, _duplicate_groups

__all__ = [
    "InvoiceXmlRecord",
    "localize_formal_anomaly",
    "parse_fatturapa_audit_file",
    "parse_fatturapa_file",
    "parse_fatturapa_bodies",
    "parse_xml_files",
    "write_duplicate_candidates_csv",
    "write_formal_anomalies_markdown",
    "write_summary_csv",
    "write_summary_jsonl",
]


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Analizza formalmente file FatturaPA XML e produce CSV."
    )
    parser.add_argument("folder", type=Path, help="Cartella contenente XML.")
    parser.add_argument("--year", type=int, default=None, help="Anno fiscale target.")
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Cartella output dentro il run Client File Preparation.",
    )
    parser.add_argument("--client-engagement", required=True, type=Path)
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _parse_args()
    out_dir = args.out
    try:
        load_client_engagement_context_file(
            args.client_engagement,
            expected_workflow_id="client-file-preparation",
            input_paths=[args.folder],
            output_dir=out_dir,
        )
    except AssuranceContractError as exc:
        LOGGER.error("%s", exc)
        return 2
    records = parse_xml_files(args.folder.rglob("*.xml"), args.folder, args.year)
    write_summary_csv(records, out_dir / "fatture_summary.csv")
    write_summary_jsonl(records, out_dir / "fatture_summary.jsonl")
    write_duplicate_candidates_csv(records, out_dir / "duplicate_candidates.csv")
    write_formal_anomalies_markdown(records, out_dir / "formal_anomalies.md")
    LOGGER.info("Analizzati %s XML. Output in %s", len(records), out_dir)
    return 0


if __name__ == "__main__":
    from vera_assurance.contracts import run_recorded_cli

    raise SystemExit(run_recorded_cli(main, Path(__file__)))
