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
    assert client.get("/orbita/galactic").status_code == 403
    user = SimpleNamespace(email="other@example.org")
    for dep in list(app.dependency_overrides):
        app.dependency_overrides[dep] = lambda: user
    headers = {"origin": "https://mparanza.com", "x-orbita": "1"}

    def send(revision, action, data=None):
        return client.post(
            "/orbita/state",
            headers=headers,
            json=dict(workspace=1, revision=revision, action=action, data=data),
        )

    assert (
        client.get("/orbita/galactic").status_code
        == send(0, "reset").status_code
        == 403
    )
    user.email = "fabio@mparanza.com"
    assert client.post("/orbita/state", json={}).status_code == 403
    assert "no-store" in client.get("/orbita/galactic").headers["cache-control"]
    draft = ["2032-02-29", [["1", "</script>", 1200], ["2", "test", -1100]]]
    assert send(0, "draft", draft).status_code == 422
    draft[1][1][2] = -1200
    assert send(0, "draft", draft).json()["rows"][0][-1] is False
    assert send(0, "reset").status_code == 409
    assert send(1, "post", "LAB900000").json()["rows"][1][-1] is True
    html = TestClient(app).get("/orbita/galactic").text
    assert "LAB900000" in html and r"\u003c/script>" in html
    assert send(2, "reset").json()["rows"] == []
    assert "LAB900000" not in client.get("/orbita/galactic").text


def test_separate_copies(tmp_path, monkeypatch):
    monkeypatch.setattr(orbita, "ROOT", tmp_path)
    (tmp_path / "galactic.json").write_text(
        json.dumps([[], {}, {}, {"1": "cash", "2": "bank"}, {}, []])
    )
    monkeypatch.setattr(
        orbita,
        "get_auth_config",
        lambda: SimpleNamespace(allowed_domains=(), allowed_emails=()),
    )
    sent = []
    monkeypatch.setattr(
        orbita, "send_email", lambda email, *args, **kwargs: sent.append(email) or True
    )
    app = FastAPI()
    app.include_router(orbita.router)
    user = SimpleNamespace(email=orbita.ADMIN)
    for dep in (
        orbita.require_authenticated_user,
        orbita.require_authenticated_user_for_site,
    ):
        app.dependency_overrides[dep] = lambda: user
    client = TestClient(
        app, headers={"origin": "https://mparanza.com", "x-orbita": "1"}
    )

    def manage(action, email, role="accountant"):
        return client.post(
            "/orbita/members", json=dict(action=action, email=email, role=role)
        )

    def write(uid, rev, note):
        return client.post(
            "/orbita/state",
            json=dict(
                workspace=uid,
                revision=rev,
                action="draft",
                data=["2032-02-29", [["1", note, 500], ["2", note, -500]]],
            ),
        )

    def page():
        return client.get("/orbita/galactic").text

    a, b = "one@example.org", "two@example.org"
    assert write(1, 0, "owner-private").status_code == 200
    assert "Gestisci utenti" in page()
    assert manage("invite", a.upper()).status_code == 200
    assert manage("invite", a).status_code == 409
    assert manage("invite", b, "reviewer").status_code == 200
    assert manage("invite", "admin@example.org", "admin").status_code == 422
    assert manage("revoke", orbita.ADMIN).status_code == 422
    assert sent == [a, b]
    user.email = a
    assert "owner-private" not in page() and "Gestisci utenti" not in page()
    assert client.get("/orbita/users").status_code == 403
    assert client.get("/orbita/members").status_code == 403
    assert manage("invite", "third@example.org").status_code == 403
    assert write(1, 1, "wrong").status_code == 403
    assert write(2, 0, "first-private").status_code == 200
    user.email = b
    assert "first-private" not in page()
    assert write(3, 0, "blocked").status_code == 403
    user.email = orbita.ADMIN
    assert manage("role", b).status_code == 200
    assert manage("revoke", a).status_code == 200
    user.email = a
    assert client.get("/orbita/galactic").status_code == 403
    assert write(2, 1, "blocked").status_code == 403
    user.email = b
    assert write(3, 0, "other-private").status_code == 200
    assert (
        client.post(
            "/orbita/state", json=dict(workspace=3, revision=1, action="reset")
        ).status_code
        == 200
    )
    assert "other-private" not in page()
    user.email = orbita.ADMIN
    assert "owner-private" in page()
    assert manage("restore", a).status_code == 200
    monkeypatch.setattr(orbita, "send_email", lambda *args, **kwargs: False)
    assert manage("resend", a).status_code == 502
    user.email = a
    assert "first-private" in page()
