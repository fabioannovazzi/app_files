"""Read one document with the same pipeline as a folder, no ledger or plugin runtime."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from defusedxml import ElementTree
from .extract_documents import extract_documents
from .scan_folder import scan_folder
from .parse_fatturapa_xml import parse_fatturapa_bodies
from .parse_fiscal_forms import parse_structured_fiscal_fields
from .detect_duplicates import duplicate_hint


def read(name: str, data: bytes, *, ocr=False, lang="it"):
    if not name or name in (".", "..") or Path(name).name != name or "\\" in name:
        raise ValueError("Expected a basename")
    ext = Path(name).suffix.lower()
    facts = dict(hint=duplicate_hint(Path(name), len(data)))
    with TemporaryDirectory() as tmp:
        source = Path(tmp) / "input"
        source.mkdir()
        out = Path(tmp) / "work"
        path = source / name
        path.write_bytes(data)
        if ext == ".xml":
            text = data.decode("utf-8-sig")
            root = ElementTree.fromstring(data, forbid_dtd=True)
            if root.tag.split("}")[-1] == "FatturaElettronica":
                invoices = parse_fatturapa_bodies(path)
                facts.update(
                    method="FatturaPA",
                    invoices=[r.as_row() for r in invoices],
                    identities=[
                        r.duplicate_key
                        for r in invoices
                        if r.invoice_number and r.supplier_vat and r.invoice_date
                    ],
                )
                return (
                    text,
                    "invoice_xml",
                    (
                        "review"
                        if not invoices
                        or any(r.malformed or r.anomalies for r in invoices)
                        else "text"
                    ),
                    facts,
                )
            return text, "xml", "text", facts
        if ext in {".txt", ".json", ".md", ".csv"}:
            return data.decode("utf-8-sig"), ext[1:], "text", facts
        records = scan_folder(source)
        if len(records) != 1:
            raise ValueError("Unreadable document")
        (item,) = extract_documents(
            records, source, out, enable_ocr=ocr, lang=lang, max_pages=25
        )
        text = (
            (out / item.text_path).read_text(encoding="utf-8") if item.text_path else ""
        )
        facts.update(
            method=item.extraction_method,
            confidence=item.confidence,
            pages=item.page_count,
            coverage=item.pdf_text_coverage,
            category=item.category,
            fields=json.loads(item.detected_fields_json),
            notes=item.notes,
        )
        if text:
            facts["fiscal"] = [
                f.as_json() for f in parse_structured_fiscal_fields([item], out)
            ]
        review = (
            item.needs_ocr
            or not item.readable
            or item.confidence != "alta"
            or ext == ".eml"
            or item.page_count > 25
        )
        return text, ext[1:] or "file", "review" if review else "text", facts
