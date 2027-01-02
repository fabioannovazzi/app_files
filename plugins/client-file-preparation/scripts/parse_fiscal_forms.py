from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

for _vendor_root in (
    PLUGIN_ROOT / "vendor" / "modules",
    PLUGIN_ROOT.parent.parent / "vendor" / "modules",
    PLUGIN_ROOT.parent / "_shared" / "vendor" / "modules",
):
    if (_vendor_root / "vera_assurance").is_dir():
        if str(_vendor_root) not in sys.path:
            sys.path.insert(0, str(_vendor_root))
        break

from extract_documents import DocumentEvidence  # noqa: E402
from vera_assurance import (  # noqa: E402
    AssuranceContractError,
    load_client_engagement_context_file,
)

from vera_documents.parse_fiscal_forms import (
    FiscalField,
    SUMMARY_COPY,
    localize_field_label,
    localize_warning,
    parse_structured_fiscal_fields,
    write_fiscal_fields_csv,
    write_fiscal_fields_jsonl,
    write_fiscal_fields_summary,
)
from vera_documents.parse_fiscal_forms import LOGGER, _normalize_amount


def _load_document_evidence(path: Path) -> list[DocumentEvidence]:
    evidence: list[DocumentEvidence] = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            data = json.loads(line)
            evidence.append(
                DocumentEvidence(
                    relative_path=data["relative_path"],
                    file_name=data["file_name"],
                    extension=data["extension"],
                    category=data["category"],
                    extraction_method=data["extraction_method"],
                    readable=bool(data["readable"]),
                    needs_ocr=bool(data["needs_ocr"]),
                    ocr_available=bool(data["ocr_available"]),
                    page_count=int(data["page_count"]),
                    char_count=int(data["char_count"]),
                    text_path=data["text_path"],
                    confidence=data["confidence"],
                    detected_fields_json=data["detected_fields_json"],
                    notes=tuple(data.get("notes", ())),
                )
            )
    return evidence


__all__ = [
    "FiscalField",
    "SUMMARY_COPY",
    "localize_field_label",
    "localize_warning",
    "parse_structured_fiscal_fields",
    "write_fiscal_fields_csv",
    "write_fiscal_fields_jsonl",
    "write_fiscal_fields_summary",
]


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Estrae campi fiscali strutturati dai testi già estratti."
    )
    parser.add_argument(
        "extracted_dir",
        type=Path,
        help="Cartella extracted prodotta dal workflow.",
    )
    parser.add_argument(
        "--language",
        choices=SUPPORTED_LANGUAGES,
        default="it",
        help="Lingua del riepilogo leggibile.",
    )
    parser.add_argument("--client-engagement", required=True, type=Path)
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _parse_args()
    try:
        load_client_engagement_context_file(
            args.client_engagement,
            expected_workflow_id="client-file-preparation",
            input_paths=[args.extracted_dir],
            output_dir=args.extracted_dir.parent,
        )
    except AssuranceContractError as exc:
        LOGGER.error("%s", exc)
        return 2
    if (args.extracted_dir.parent / "final_artifacts.json").exists():
        LOGGER.error(
            "The intake already has a review package. Prepare a successor run "
            "with reviewed document-kind decisions instead of leaving stale review artifacts."
        )
        return 2
    evidence = _load_document_evidence(args.extracted_dir / "documents.jsonl")
    fields = parse_structured_fiscal_fields(evidence, args.extracted_dir)
    write_fiscal_fields_csv(fields, args.extracted_dir / "structured_fiscal_fields.csv")
    write_fiscal_fields_jsonl(
        fields, args.extracted_dir / "structured_fiscal_fields.jsonl"
    )
    write_fiscal_fields_summary(
        fields,
        args.extracted_dir.parent / "08_dati_fiscali_strutturati.md",
        language=args.language,
    )
    LOGGER.info("Estratti %s campi fiscali strutturati.", len(fields))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
