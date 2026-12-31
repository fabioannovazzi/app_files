from pathlib import Path
import pytest
from dataclasses import replace
from modules.auth import api, dependencies, magic_links
from modules.hosted_services.orbita_signup import EVENT
import base64, hashlib, json, re
from urllib.parse import parse_qs, urlsplit
from fastapi import FastAPI
from fastapi.testclient import TestClient
from modules.hosted_services import orbita as o, orbita_grants as g, orbita_mcp as m


@pytest.mark.parametrize("phone", [False, True])
def test_remote(tmp_path, monkeypatch, phone):
    # The suite uses a dummy template engine for unrelated preview tests.
    # Render this journey with the installed Jinja engine, scoped to this test.
    import importlib, sys
    from modules.hosted_services import orbita_signup as signup_module

    if not getattr(sys.modules.get("jinja2"), "__file__", None):
        monkeypatch.delitem(sys.modules, "jinja2", raising=False)
        engine = importlib.import_module("jinja2")
        monkeypatch.setattr(
            signup_module,
            "templates",
            engine.Environment(
                loader=engine.FileSystemLoader(Path(o.__file__).parent), autoescape=True
            ),
        )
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
    app.include_router(api.router)
    cfg = replace(
        o.get_auth_config(),
        authentication_enabled=True,
        session_secret="local-fixture-only",
        public_base_url=g.ORIGIN,
        allowed_domains=(),
        allowed_emails=(),
    )
    for module in (api, dependencies, o):
        monkeypatch.setattr(module, "get_auth_config", lambda: cfg)
    monkeypatch.setattr(magic_links, "_get_redis_client", lambda: None)
    monkeypatch.setattr(magic_links, "_TOKENS", {})
    monkeypatch.setenv("AUTH_MAGIC_LINK_STORE_PATH", str(tmp_path / "mail.json"))
    monkeypatch.setattr(api, "is_resend_configured", lambda: True)
    monkeypatch.setattr(
        api, "get_magic_link_rate_limiter", lambda: api.MagicLinkRateLimiter()
    )
    mail = []
    monkeypatch.setattr(
        api, "send_email", lambda email, subject, text, **kw: mail.append(text) or True
    )
    origin = {"Origin": g.ORIGIN}

    def signup(email):
        client = TestClient(app, base_url=g.ORIGIN)
        assert "Registrati" in client.get("/orbita/play").text
        assert client.post("/orbita/play/join", headers=origin).status_code == 401
        assert (
            client.post(
                "/auth/magic/request",
                json=dict(email=email, redirect_path="/orbita/play"),
            ).status_code
            == 200
        )
        url = re.search(
            r"https://mparanza.com/auth/magic/consume[?]token=[a-zA-Z0-9_-]+", mail[-1]
        )[0]
        assert "Attiva il tuo spazio" in client.get(url).text
        assert client.post("/orbita/play/join").status_code == 403
        for _ in range(2):
            home = client.post("/orbita/play/join", headers=origin).text
            assert "Galactic Apple Factory" in home and "Napoli 1926" in home
        return client

    email = "first@example.org"
    c = signup(email)
    other = signup("other@example.org")
    assert c.post("/orbita/mcp").status_code == 401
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
            data=dict(email=email, challenge=challenge, callback=uri),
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

        assert (
            other.post(
                "/orbita/device/approve",
                headers=origin,
                data=dict(code=device["user_code"], ticket=ticket),
            ).status_code
            == 403
        )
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
            event_id=EVENT,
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
        assert "Demo" not in other.get(url).text
    assert "Prima prova completata" in c.get("/orbita/play").text
    assert other.get("/orbita/play/status").json() == dict(
        connected=False, voucher=None
    )
    assert "Demo" in c.get(url).text
    with g.session(True) as db:
        db.execute("UPDATE members SET role='reviewer' WHERE email='other@example.org'")
    assert "Sola lettura" in other.post("/orbita/play/join", headers=origin).text
    with g.session(True) as db:
        db.execute("UPDATE members SET active=0 WHERE email='other@example.org'")
    assert other.post("/orbita/play/join", headers=origin).status_code == 403
    assert "Accesso sospeso" in other.get("/orbita/play").text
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
