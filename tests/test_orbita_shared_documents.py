"""Cross-runtime contract tests with no plugin installation or private documents."""

from pathlib import Path
from io import BytesIO
import json, subprocess, sys
import xlsxwriter
from scripts import build_orbita_documents as build
from modules.hosted_services import orbita_archive as archive


def workbook():
    buffer = BytesIO()
    with xlsxwriter.Workbook(buffer) as book:
        sheet = book.add_worksheet("Ledger")
        sheet.write("A1", "Accepted hours multiplied by the contract rate")
        sheet.write_formula("B2", "=Tariff!A1*3", None, 126)
        tariff = book.add_worksheet("Tariff")
        tariff.write("A1", 42)
        tariff.hide()
    return buffer.getvalue()


def test_independent_packages(tmp_path):
    standalone = tmp_path / "standalone"
    build.install(standalone)
    build.install(standalone, check=True)
    worker = standalone / "modules/hosted_services/orbita_document_worker.py"
    payload = workbook()
    output = subprocess.check_output(
        [sys.executable, "-I", str(worker), "hours.xlsx"], input=payload, cwd=standalone
    )
    text, kind, state, facts = json.loads(output)
    assert (
        kind == "xlsx"
        and "Tariff (hidden)" in text
        and "Tariff!A1*3" in text
        and "cached: 126" in text
    )
    assert facts["method"] == "xlsx_ooxml"
    # The standalone worker must run without the Vera product or packaging tools.
    for file in build.SOURCE.glob("*.py"):
        assert (
            file.read_bytes()
            == (standalone / "modules/vera_documents" / file.name).read_bytes()
        )
    assert archive.read_original("hours.xlsx", payload)[0] == text


def test_missing_ocr_and_unreadable(monkeypatch):
    monkeypatch.delenv("ORBITA_DOCUMENT_PYTHON", raising=False)
    monkeypatch.delenv("ORBITA_OCR", raising=False)
    assert archive.extract("unreadable.pdf", b"%PDF-1.7")[2] == "review"
    assert archive.extract("broken.docx", b"broken")[2] == "review"
    assert archive.extract("note.txt", b"hi") == ("hi", "txt", "text")


def test_same_invoice_different_originals(tmp_path, monkeypatch):
    from modules.hosted_services import orbita_local as local

    email = "local@example.org"
    root = tmp_path / "data"
    local.initialize(root, email)
    for company in ["first", "second"]:
        local.call(
            root,
            email,
            "create_company",
            dict(
                company=company,
                name=company,
                first_year=2045,
                banks={"CASH": "Bank"},
                result="PROFIT",
                accounts={"CAP": "Capital", "SALES": "Sales"},
                income=["SALES"],
            ),
        )
    raw = b"""<FatturaElettronica><FatturaElettronicaHeader><CedentePrestatore><DatiAnagrafici><IdFiscaleIVA><IdCodice>12345678903</IdCodice></IdFiscaleIVA></DatiAnagrafici></CedentePrestatore></FatturaElettronicaHeader><FatturaElettronicaBody><DatiGenerali><DatiGeneraliDocumento><TipoDocumento>TD01</TipoDocumento><Divisa>EUR</Divisa><Data>2045-12-31</Data><Numero>AA-1</Numero><ImportoTotaleDocumento>100.00</ImportoTotaleDocumento></DatiGeneraliDocumento></DatiGenerali></FatturaElettronicaBody></FatturaElettronica>"""

    def receive(company, body):
        return archive.receive(
            email, company, "2045-12-31", "a.xml", body, "local", root
        )

    original = receive("first", raw)
    assert receive("first", raw)["duplicate"]
    assert not receive("second", raw)["duplicate"]
    copy = receive("first", raw + b"\n")

    def get(company):
        return local.call(
            root,
            email,
            "get_documents",
            dict(company=company, document_ids=[original["document_id"]]),
        )["documents"][0]

    assert get("first")["content"] == raw.decode()
    assert get("first")["extraction_report"]["possible_duplicates"] == [
        dict(id=copy["document_id"], basis="invoice")
    ]
    assert not get("second")["extraction_report"]["possible_duplicates"]


def test_dedicated_reader_is_opt_in(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    for key in ("ORBITA_DOCUMENT_PYTHON", "MP_DOCUMENT_OCR_BACKEND", "ORBITA_OCR"):
        monkeypatch.delenv(key, raising=False)
    calls = []

    def worker(cmd, **kwargs):
        calls.append((cmd[0], kwargs["env"]))
        return subprocess.CompletedProcess(cmd, 0, b'["abc","txt","text",{}]')

    monkeypatch.setattr(subprocess, "run", worker)
    archive.read_original("a.txt", b"abc")
    assert calls[-1][0] == sys.executable and "ORBITA_OCR" not in calls[-1][1]
    folder = tmp_path / ".local/share/OrbitaFactory/reader-1"
    folder.mkdir(parents=True)
    (folder / "ready").touch()
    archive.read_original("a.txt", b"abc")
    exe, env = calls[-1]
    assert exe == str(folder / "env/bin/python")
    assert env["MP_DOCUMENT_OCR_BACKEND"] == "rapidocr" and env["ORBITA_OCR"] == "1"
