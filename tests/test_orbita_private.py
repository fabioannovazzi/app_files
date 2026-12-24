import json
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules.hosted_services import orbita


def test_private_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(orbita, "ROOT", tmp_path)
    (tmp_path / "galactic.json").write_text(
        json.dumps([[], {}, {}, {"1": "a", "2": "b"}, {}, []])
    )
    app = FastAPI()
    app.include_router(orbita.router)
    client = TestClient(app)
    for dep in (
        orbita.require_authenticated_user_for_site,
        orbita.require_authenticated_user,
    ):
        app.dependency_overrides[dep] = lambda: None
    assert client.get("/orbita").status_code == 403
    user = SimpleNamespace(email="other@example.org")
    for dep in list(app.dependency_overrides):
        app.dependency_overrides[dep] = lambda: user
    headers = {"origin": "https://mparanza.com", "x-orbita": "1"}

    def send(revision, action, data=None):
        return client.post(
            "/orbita/state",
            headers=headers,
            json=dict(revision=revision, action=action, data=data),
        )

    assert client.get("/orbita").status_code == send(0, "reset").status_code == 403
    user.email = "fabio@mparanza.com"
    assert client.post("/orbita/state", json={}).status_code == 403
    assert "no-store" in client.get("/orbita").headers["cache-control"]
    draft = ["2032-02-29", [["1", "</script>", 1200], ["2", "test", -1100]]]
    assert send(0, "draft", draft).status_code == 422
    draft[1][1][2] = -1200
    assert send(0, "draft", draft).json()["rows"][0][-1] is False
    assert send(0, "reset").status_code == 409
    assert send(1, "post", "LAB900000").json()["rows"][1][-1] is True
    html = TestClient(app).get("/orbita").text
    assert "LAB900000" in html and r"\u003c/script>" in html
    assert send(2, "reset").json()["rows"] == []
    assert "LAB900000" not in client.get("/orbita").text
