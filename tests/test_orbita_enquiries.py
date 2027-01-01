import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from modules.hosted_services import (
    orbita,
    orbita_grants as grants,
    orbita_mcp as m,
    orbita_play as play,
)


def test_client_exchange(tmp_path, monkeypatch):
    monkeypatch.setattr(orbita, "ROOT", tmp_path)
    ref = "2031-03-31|A1"
    rows = [
        ["2031-03-31", "A1", "CA", "test", 100],
        ["2031-03-31", "A1", "MA", "test", -100],
    ]
    chart = {"CA": "Cash", "MA": "Manutenzione"}
    (tmp_path / "napoli.json").write_text(
        json.dumps(
            dict(
                rows=rows,
                names=chart,
                accounts=chart,
                controls=[],
                closed=[2031],
                revision=0,
            )
        )
    )
    with grants.session(True) as db:
        for i in [2, 3, 4]:
            db.execute(
                "INSERT INTO members(id,email,role,active) VALUES(?,?,'accountant',1)",
                (i, f"{i}@example.org"),
            )

    def call(i, action="", **kwargs):
        with grants.session(True) as db:
            return play.run(
                db,
                f"{i}@example.org",
                "update_enquiry" if action else "get_enquiries",
                dict(
                    company="napoli",
                    ticket="case1",
                    **(dict(action=action) if action else {}),
                    **kwargs,
                ),
            )

    office = dict(office="2@example.org")
    ask = dict(client="3@example.org", message="Richiesta", version=0, refs=[ref])
    with pytest.raises(HTTPException):
        call(2, "ask", **(ask | dict(refs=["missing"])))
    assert call(2, "ask", **ask)["version"] == 1
    with pytest.raises(HTTPException):
        call(2, "ask", **ask)
    assert call(4, **office)["items"] == []
    assert call(3)["incoming"] == ["2@example.org"]
    assert ref not in str(call(3, **office))
    with pytest.raises(HTTPException):
        call(3, "correct", version=1, message="x", **office)
    call(
        3,
        "reply",
        version=1,
        message="Risposta",
        files={"test.csv": "<tag>\n", "terms.txt": "IBAN IT60X0542811101000000123456"},
        **office,
    )
    assert call(2)["items"][0]["events"][1]["files"]["test.csv"] == "<tag>\n"
    with grants.session() as db:
        for i in (2, 3, 4):
            hits = play.run(
                db, f"{i}@example.org", "get_bank_relationships", {"company": "napoli"}
            )["items"]
            if i == 2:
                assert (
                    hits[0]["status"] == "pending" and hits[0]["since"] == "2031-03-31"
                )
            else:
                assert hits == []
    call(2, "escalate", version=2, message="private")
    assert "private" not in str(call(3, **office))
    call(2, "ask", version=3, message="Altra domanda")
    assert "private" not in str(call(3, **office))
    with pytest.raises(HTTPException):
        call(2, "correct", version=4, message="x", postings=["bad"])
    assert call(2)["items"][0]["version"] == 4
    assert "get_enquiries" in m.READS and "update_enquiry" not in m.READS
    call(2, "correct", version=4, message="Decisione privata", postings=[ref])
    client = call(3, **office)["items"][0]
    assert client["status"] == "closed" and "privata" not in str(client)
    assert call(2)["items"][0]["linked"] == [ref]
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    app = FastAPI()
    app.include_router(m.router)
    app.dependency_overrides[orbita.require_authenticated_user] = (
        lambda: SimpleNamespace(email="2@example.org")
    )
    web = TestClient(app)
    path = "/orbita/enquiries?workspace_email=2@example.org"
    body = dict(
        company="napoli", ticket="case1", action="ask", version=5, message="Riapertura"
    )
    assert web.post(path, json=body).status_code == 403
    headers = {"X-Orbita": "1", "Origin": "https://mparanza.com"}
    assert web.post(path, json=body, headers=headers).json()["version"] == 6
    assert web.post(path, json=body, headers=headers).status_code == 409
    assert call(3, **office)["items"][0]["status"] == "ask"
