import pytest
import base64, hashlib, json, re
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit
from fastapi import FastAPI
from fastapi.testclient import TestClient
from modules.hosted_services import orbita as o, orbita_grants as g, orbita_mcp as m


@pytest.mark.parametrize("phone", [False, True])
def test_remote(tmp_path, monkeypatch, phone):
    monkeypatch.setattr(o, "ROOT", tmp_path)
    chart = {"CA": "Cash", "MA": "Maintenance"}
    (tmp_path / "galactic.json").write_text(json.dumps([[], chart, [], chart, [], []]))
    (tmp_path / "napoli.json").write_text(
        json.dumps(
            dict(
                rows=[],
                accounts=chart,
                names=chart,
                revision=0,
                controls=[],
                closed=[2031],
            )
        )
    )
    app = FastAPI()
    app.include_router(m.router)
    user = SimpleNamespace(email=o.ADMIN)
    for dep in (o.require_authenticated_user, o.require_authenticated_user_for_site):
        app.dependency_overrides[dep] = lambda: user
    c = TestClient(app)
    assert c.post("/orbita/mcp").status_code == 401
    origin = {"Origin": g.ORIGIN}
    uri = "http://127.0.0.1:8888/callback"
    v = "v" * 50
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest())
        .decode()
        .rstrip("=")
    )
    p = dict(
        client_id=g.CLIENT,
        redirect_uri=uri,
        state="abc",
        code_challenge_method="S256",
        response_type="code",
        code_challenge=challenge,
    )
    if phone:
        device = c.post(
            "/orbita/device/start",
            data=dict(email=user.email, challenge=challenge, callback=uri),
        ).json()

        def poll():
            return c.post(
                "/orbita/device/poll", data=dict(device_code=device["device_code"])
            )

        assert poll().json() == {"pending": True}
        page = c.get("/orbita/device")
        assert page.headers["referrer-policy"] == "same-origin"
        assert (
            c.post("/orbita/device/approve", headers={"Origin": "null"}).status_code
            == 403
        )
        ticket = re.search('name="ticket" value="([^"]+)"', page.text)[1]

        def allow():
            return c.post(
                "/orbita/device/approve",
                headers=origin,
                data=dict(code=device["user_code"], ticket=ticket),
            )

        user.email = "different@example.org"
        assert allow().status_code == 403
        user.email = o.ADMIN
        assert "approvata" in allow().text
        assert allow().status_code == 403
        code = poll().json()["code"]
        assert poll().status_code == 410
    else:
        page = c.get("/orbita/oauth/authorize", params=p)
        assert page.status_code == 200, page.text
        ticket = re.search('name="ticket" value="([^"]+)"', page.text)[1]
        r = c.post(
            "/orbita/oauth/allow",
            data=dict(ticket=ticket),
            headers=origin,
            follow_redirects=False,
        )
        code = parse_qs(urlsplit(r.headers["location"]).query)["code"][0]

    def token(**args):
        return c.post("/orbita/oauth/token", data=dict(client_id=g.CLIENT, **args))

    args = dict(
        grant_type="authorization_code", code=code, redirect_uri=uri, code_verifier=v
    )
    assert token(**(args | dict(code_verifier="x" * 50))).status_code == 400
    t = token(**args).json()
    assert token(**args).status_code == 400
    refresh = dict(grant_type="refresh_token", refresh_token=t["refresh_token"])
    access = token(**refresh).json()["access_token"]
    assert token(**refresh).status_code == 400

    def call(name, **kw):
        return c.post(
            "/orbita/mcp",
            headers={"Authorization": "Bearer " + access},
            json=dict(
                jsonrpc="2.0",
                id=1,
                method="tools/call",
                params=dict(name=name, arguments=kw),
            ),
        )

    assert (
        len(call("list_companies").json()["result"]["structuredContent"]["companies"])
        == 2
    )
    for company in ("napoli", "galactic"):
        entry = dict(
            company=company,
            revision=0,
            event_id="demo-123",
            description="Demo <x>",
            date="2032-09-01",
            lines=[dict(account="MA", cents=100), dict(account="CA", cents=-100)],
        )

        def post(**changes):
            return call("post_journal_entry", **(entry | changes)).json()["result"]

        assert post(lines=[entry["lines"][0], dict(account="CA", cents=-30)])["isError"]
        if company == "napoli":
            assert post(date="2031-02-01")["isError"]
        result = post()
        assert not result["isError"], result
        assert post()["structuredContent"]["replayed"]
        assert post(event_id="other-id")["isError"]
        assert post(description="other")["isError"]
        url = result["structuredContent"]["url"]
        assert c.get(url).text.count("Demo &lt;x&gt;") == 2
        assert (
            call("get_accounts", company=company, account="MA").json()["result"][
                "structuredContent"
            ]["items"][0]["cents"]
            == 100
        )
        assert (
            call("get_journal", company=company).json()["result"]["structuredContent"][
                "total"
            ]
            == 2
        )
    with g.session(True) as db:
        db.execute(
            "INSERT INTO members VALUES(2,'other@example.org','accountant',1,NULL)"
        )
    user.email = "other@example.org"
    assert "Demo" not in c.get(url).text
    user.email = o.ADMIN
    c.post("/orbita/oauth/disconnect", headers=origin)
    assert call("list_companies").status_code == 401


def test_codex_callback():
    assert g.callback("http://127.0.0.1:56746/callback/abc-123_4567")
    for target in (
        "https://example.org:8000/callback",
        "http://localhost:8000/callback/../",
        "http://127.0.0.1:8000/callback?other=x",
    ):
        assert not g.callback(target)
