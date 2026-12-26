import json
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules.hosted_services import orbita as o


def test_guide_isolation(tmp_path, monkeypatch):
    monkeypatch.setattr(o, "ROOT", tmp_path)
    (tmp_path / "galactic.json").write_text(
        json.dumps([[], {}, {}, {"1": "X", "2": "Y"}, {}, []])
    )
    app = FastAPI()
    app.include_router(o.router)
    user = None
    for dep in (
        o.maybe_current_user,
        o.require_authenticated_user,
        o.require_authenticated_user_for_site,
    ):
        app.dependency_overrides[dep] = lambda: user
    c = TestClient(app, headers={"origin": "https://mparanza.com", "x-orbita": "1"})

    def access():
        res = c.get("/orbita/access")
        assert "no-store" in res.headers["cache-control"]
        return res.json()

    assert access() == dict(signedIn=False, allowed=False)
    user = SimpleNamespace(email="visitor@example.org")
    assert not access()["allowed"]
    for route in ["/orbita", "/orbita/lab", "/orbita/galactic"]:
        assert c.get(route).status_code == 403
    user.email = o.ADMIN
    assert access()["allowed"]
    assert "Orbita è il simulatore" in c.get("/orbita").text
    assert "Prova Vera su Galactic" in c.get("/vera/automazione-contabile").text

    def send(url, uid):
        return c.post(
            url,
            json=dict(
                workspace=uid,
                revision=0,
                action="draft",
                data=["2032-03-01", [["1", "lab-only", 42], ["2", "lab-only", -42]]],
            ),
        )

    assert send("/orbita/state", -1).status_code == 403
    assert send("/orbita/lab/state", 1).status_code == 403
    assert send("/orbita/lab/state", -1).status_code == 200
    lab = c.get("/vera/automazione-contabile/lab").text
    assert "lab-only" in lab and "Copia per Vera" in lab and "/orbita/lab/state" in lab
    assert "lab-only" not in c.get("/orbita/galactic").text
    monkeypatch.setattr(o, "send_email", lambda *a, **kw: True)
    email = "reader@example.org"

    def manage(action):
        return c.post(
            "/orbita/members", json=dict(action=action, email=email, role="reviewer")
        )

    assert manage("invite").status_code == 200
    user.email = email
    assert access()["allowed"] and "lab-only" not in c.get("/orbita/lab").text
    assert send("/orbita/lab/state", -2).status_code == 403
    user.email = o.ADMIN
    assert manage("revoke").status_code == 200
    user.email = email
    assert not access()["allowed"] and c.get("/orbita/lab").status_code == 403
