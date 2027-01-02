from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from modules.hosted_services import (
    orbita as o,
    orbita_local as local,
    orbita_mcp as m,
    orbita_archive as archive,
    orbita_grants as auth,
)


@pytest.fixture
def office(tmp_path, monkeypatch):
    import sys

    if not hasattr(sys.modules.get("jinja2"), "Template"):
        monkeypatch.delitem(sys.modules, "jinja2", raising=False)
        from jinja2 import Environment, FileSystemLoader
        from pathlib import Path

        monkeypatch.setattr(
            m.orbita_signup,
            "templates",
            Environment(
                loader=FileSystemLoader(Path(o.__file__).parent), autoescape=True
            ),
        )
    root = tmp_path / "books"
    email = "office@example.org"
    local.initialize(root, email)
    monkeypatch.setattr(o, "ROOT", root)
    for slug in ("atlas", "other"):
        local.call(
            root,
            email,
            "create_company",
            dict(
                company=slug,
                name=slug,
                first_year=2045,
                fiscal_start_month=7,
                banks={"CASH": "Bank"},
                result="PROFIT",
                accounts={"CAP": "Capital", "SALES": "Sales"},
                income=["SALES"],
            ),
        )
    app = FastAPI()
    app.include_router(m.router)
    user = SimpleNamespace(email=email)
    for dep in (o.require_authenticated_user, o.require_authenticated_user_for_site):
        app.dependency_overrides[dep] = lambda: user
    return root, user, TestClient(app, base_url="https://mparanza.com")


def test_folder_and_browser_share_originals(office):
    root, user, c = office
    inbox, _ = archive.sync_folder(root, user.email, "atlas")
    data = b"Agreement with Delta"
    (inbox / "agreement.txt").write_bytes(data)
    _, results = archive.sync_folder(root, user.email, "atlas", "2045-12-20")
    key = results[0]["document_id"]
    assert next((inbox.parent / "Archivio").rglob("*.txt")).read_bytes() == data
    assert archive.sync_folder(root, user.email, "atlas")[1][0]["duplicate"]

    def call(tool, **args):
        return local.call(root, user.email, tool, dict(company="atlas", **args))

    from base64 import b64decode

    assert b64decode(call("get_original", document_id=key)["content_base64"]) == data
    assert call("search_archive", query="delta")["items"][0]["id"] == key
    assert (
        call("get_documents", document_ids=[key])["documents"][0]["content"]
        == data.decode()
    )
    receipt = call(
        "post_journal_entry",
        revision=0,
        event_id="entry001",
        date="2045-12-21",
        description="Sale",
        lines=[dict(account="CASH", cents=250), dict(account="SALES", cents=-250)],
    )
    call(
        "link_document",
        document_id=key,
        ref=receipt["ref"],
        reason="Agreement supports sale",
    )
    assert call("search_archive")["items"][0]["refs"] == [receipt["ref"]]
    assert "Scrittura" in c.get("/orbita/archive?company=atlas").text
    assert (
        "agreement.txt"
        in c.get(
            "/orbita/companies",
            params=dict(company="atlas", voucher=receipt["voucher"]),
        ).text
    )
    assert (
        c.get(
            "/orbita/archive/download", params=dict(company="other", source=key)
        ).status_code
        == 404
    )
    with pytest.raises(HTTPException):
        call(
            "link_document",
            document_id=key,
            ref="2045-12-01|bad",
            reason="Missing entry",
        )


def test_upload(office):
    root, user, c = office
    params = dict(
        company="atlas",
        stamp="2045-08-10",
        filename="allegato.pdf",
        workspace_email=user.email,
    )
    headers = {"origin": "https://mparanza.com", "x-orbita": "1"}
    raw = b"%PDF-1.7\x00incomplete"

    def upload(**changes):
        opts = params | changes
        return c.post(
            "/orbita/archive",
            params=dict(company=opts["company"], stamp=opts["stamp"]),
            headers=headers
            | {
                "x-orbita-filename": opts["filename"],
                "x-orbita-workspace": opts["workspace_email"],
            },
            content=raw,
        )

    assert upload(workspace_email="another@example.org").status_code == 409
    assert upload(filename="../path").status_code == 422
    assert c.post("/orbita/archive", params=params, content=raw).status_code == 403
    item = upload().json()
    assert item["extraction"] == "review"
    assert upload(filename="renamed.pdf").json()["duplicate"]
    assert (
        c.get(
            "/orbita/archive/download",
            params=dict(company="atlas", source=item["document_id"]),
        ).content
        == raw
    )
    z = ZipFile(BytesIO(c.get("/orbita/archive/download?company=atlas").content))
    assert len(z.namelist()) == 1 and z.read(z.namelist()[0]) == raw
    with auth.session(True) as db:
        db.execute("UPDATE members SET role='reviewer' WHERE email=?", (user.email,))
    assert upload().status_code == 403


def test_native_receipts_and_workspace_boundary(office):
    import json
    from base64 import b64decode

    root, user, c = office
    data = b"A" * 70000
    with auth.session(True) as db:
        key = archive.ingest(
            db, user.email, "atlas", "2045-08-01", "contract.txt", data, "local"
        )["document_id"]
        uid, _ = o.member(db, user.email)
        refs = ["2045-08-01|one", "2045-08-01|two"]
        db.execute(
            "INSERT INTO orbita_decisions(owner,company,source,version,payload,actor) VALUES(?,?,?,?,?,?)",
            (uid, "atlas", key, 1, json.dumps(dict(entries=refs)), user.email),
        )
        assert archive.references(db, uid, "atlas", key) == refs
        assert not archive.references(db, uid + 1, "atlas", key)
        assert not list(archive.files(db, uid + 1, "atlas"))

    def read(offset):
        return local.call(
            root,
            user.email,
            "get_original",
            dict(company="atlas", document_id=key, offset=offset),
        )

    a = read(0)
    b = read(a["next_offset"])
    assert b["next_offset"] is None
    assert b64decode(a["content_base64"]) + b64decode(b["content_base64"]) == data
    assert (
        c.get("/orbita/archive", params=dict(company="other", document=key)).status_code
        == 404
    )
    assert (
        "contract.txt"
        in c.get("/orbita/archive", params=dict(company="atlas", document=key)).text
    )


def test_generic_xml_and_electronic_invoice():
    assert archive.extract("file.xml", b"<report/>")[1] == "xml"
    assert archive.extract("file.xml", b"<FatturaElettronica/>")[1] == "invoice_xml"
    assert archive.extract("scan.jpg", b"photo")[2] == "review"
