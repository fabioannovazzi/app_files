from pathlib import Path
import pytest
from dataclasses import replace
from modules.auth import api, dependencies, magic_links
from modules.hosted_services.orbita_september import DOCS
import base64, hashlib, json, re
from urllib.parse import parse_qs, urlsplit
from fastapi import FastAPI
from fastapi.testclient import TestClient
from modules.hosted_services import orbita as o, orbita_grants as g, orbita_mcp as m


@pytest.mark.parametrize("method", ["legacy", "phone", "desktop"])
def test_remote(tmp_path, monkeypatch, method):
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
    chart = {
        "AF": "Locazioni",
        "CA": "Cash",
        "MA": "Maintenance",
        "B1": "Banca",
        "DF": "Fornitori",
    }
    (tmp_path / "galactic.json").write_text(json.dumps([[], chart, [], chart, [], []]))
    (tmp_path / "napoli.json").write_text(
        json.dumps(
            dict(
                rows=[],
                accounts=chart,
                names=chart,
                revision=0,
                controls=["DF"],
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
        intro = client.get("/orbita/play").text
        assert intro.count('id="signin"') == 1
        assert "Accedi o registrati" in intro and "RT-ISO" not in intro
        assert "Un programma di contabilità progettato" in intro
        assert "copia personale" not in intro
        assert (
            intro.index("direttamente con il motore contabile")
            < intro.index("Accedi o registrati")
            < intro.index("Due aziende immaginarie")
            < intro.index("Che cosa puoi fare")
            < intro.index("Come collegare Codex a Orbita")
        )
        assert "Un esperimento" not in intro and "Copia la richiesta" not in intro
        for slug in ("galactic-apple-factory", "napoli-1926"):
            assert f"/static/shared/vera/{slug}/index.html" in intro
        assert all(
            word not in intro.lower() for word in ("partecipante", "<nav", "?mode=")
        )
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
    home = c.get("/orbita/play").text
    assert "Streamable HTTP" in home and g.RESOURCE in home and "codex mcp" not in home
    assert 'href="codex://settings"' in home
    if method == "desktop":
        meta = c.get("/.well-known/oauth-authorization-server/orbita/oauth").json()
        registered = c.post(
            meta["registration_endpoint"],
            json=dict(
                redirect_uris=[uri],
                application_type="native",
                token_endpoint_auth_method="none",
            ),
        )
        assert registered.status_code == 201
        p["client_id"] = registered.json()["client_id"]
        assert (
            c.get(
                "/orbita/oauth/authorize",
                params=p | dict(redirect_uri=uri + "/different"),
            ).status_code
            == 400
        )
        assert not c.get("/orbita/play/status").json()["connected"]
    if method == "phone":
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
        return c.post(
            "/orbita/oauth/token", data=dict(client_id=p["client_id"], **args)
        )

    args = dict(
        grant_type="authorization_code", code=code, redirect_uri=uri, code_verifier=v
    )
    assert token(**(args | dict(code_verifier="x" * 50))).status_code == 400
    assert (
        c.post(
            "/orbita/oauth/token", data=dict(client_id="different", **args)
        ).status_code
        == 400
    )
    t = token(**args).json()
    assert c.get("/orbita/play/status").json()["connected"]
    assert "Copia la richiesta" not in c.get("/orbita/companies?company=napoli").text
    assert token(**args).status_code == 400
    refresh = dict(grant_type="refresh_token", refresh_token=t["refresh_token"])
    access = token(**refresh).json()["access_token"]
    assert token(**refresh).status_code == 400

    def raw(name, /, bearer=access, **kw):
        return c.post(
            "/orbita/mcp",
            headers={"Authorization": "Bearer " + bearer},
            json=dict(
                jsonrpc="2.0",
                id=1,
                method="tools/call",
                params=dict(name=name, arguments=kw),
            ),
        )

    init = c.post(
        "/orbita/mcp",
        headers={"Authorization": "Bearer " + access},
        json=dict(jsonrpc="2.0", id=1, method="initialize", params={}),
    ).json()["result"]
    assert email in init["instructions"]
    assert "Mandato professionale permanente" in init["instructions"]
    assert "Puoi contestare qualsiasi ipotesi" in init["instructions"]
    assert "Lavora solo sulle priorità" not in init["instructions"]
    assert "review_collection_scope" in init["instructions"]
    assert "needs_ai" in raw("get_attention").json()["result"]["structuredContent"]
    agenda = raw("get_agenda").json()["result"]["structuredContent"]
    assert {c["company"] for c in agenda["companies"]} == {"galactic", "napoli"}
    active = raw("list_companies").json()["result"]["structuredContent"]
    assert active["workspace_email"] == email and len(active["companies"]) == 2
    check = dict(workspace_email=email, workspace_check=active["workspace_check"])
    for name in (
        "create_company",
        "manage_account",
        "add_document",
        "execute_accounting",
        "post_journal_entry",
        "record_document",
        "save_operation",
        "save_chapter",
        "save_contract",
        "update_enquiry",
        "save_work_item",
        "acknowledge_events",
        "review_collection_scope",
        "register_calculation",
        "run_calculation",
        "verify_calculation",
        "update_calculation",
    ):
        assert raw(name).json()["result"]["isError"]
        assert raw(name, **(check | dict(workspace_email="other@example.org"))).json()[
            "result"
        ]["isError"]
        assert raw(name, bearer=t["access_token"], **check).json()["result"]["isError"]

    def call(name, /, **kw):
        if name not in m.READS:
            kw.update(check)
        return raw(name, **kw)

    for company in ("napoli", "galactic"):
        entry = dict(
            company=company,
            revision=0,
            event_id="demo-123",
            description="Demo <x>",
            date="2032-09-01",
            lines=[dict(account="MA", cents=100), dict(account="CA", cents=-100)],
        )

        assert email in c.get("/orbita/companies?company=" + company).text
        assert raw(
            "post_journal_entry",
            **(entry | check | dict(workspace_email="other@example.org")),
        ).json()["result"]["isError"]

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
        if company == "napoli":
            ref = result["structuredContent"]["ref"]
            terms = dict(
                company=company,
                contract_id="brera",
                version=0,
                title="Locazione Brera",
                counterparty="Test",
                source_text="Simulazione <test>",
                rationale="Cauzione distinta",
                start="2032-10-01",
                first_due="2032-10-01",
                end="2038-09-30",
                cents=500000,
                deposit_cents=100,
                deposit_ref=ref,
                notice_months=6,
                renewal_months=72,
                indexation="ISTAT da verificare",
            )

            def save(**changes):
                return call("save_contract", **(terms | changes)).json()["result"]

            assert save(deposit_cents=1500000)["isError"]
            assert save()["structuredContent"]["version"] == 1
            assert save()["structuredContent"]["replayed"]
            assert save(contract_id="another")["isError"]
            assert save(title="stale")["isError"]
            assert (
                save(version=1, changes={"2032-11-01": 510000})["structuredContent"][
                    "version"
                ]
                == 2
            )

            def read_contracts(company="napoli", **kw):
                return call(
                    "get_contracts", company=company, as_of="2032-11-30", **kw
                ).json()["result"]["structuredContent"]["contracts"]

            takeover = raw(
                "get_contracts",
                bearer=t["access_token"],
                company="napoli",
                as_of="2032-11-30",
            ).json()["result"]["structuredContent"]["contracts"]
            assert (
                takeover[0]["first_unresolved"] == "2032-10-01"
                and takeover[0]["checks"] == 2
            )
            assert not read_contracts("galactic")
            assert read_contracts()[0]["checks"] == 2
            current = read_contracts(contract_id="brera")[0]
            assert len(current["schedule"]) == 72 and current["notice"] == "2038-03-30"
            assert current["schedule"][1]["cents"] == 510000
            assert not current["schedule"][1]["paid"]
            assert (
                read_contracts(contract_id="brera", version=1)[0]["schedule"][1][
                    "cents"
                ]
                == 500000
            )
            path = "/orbita/companies?company=napoli&view=contratti&as_of=2032-11-30"
            html = c.get(path).text
            assert (
                "Locazione Brera" in html
                and "Simulazione &lt;test&gt;" in html
                and "5.100,00" in html
            )
            assert "deve emettere fattura?" in html
            assert (
                current["invoice_decision_pending"] and current["invoice_checks"] == 0
            )
            assert current["payment_checks"] == 2
            assert (
                save(
                    version=2,
                    invoice_requirement="not_required",
                    invoice_reason="Test di esenzione",
                )["structuredContent"]["version"]
                == 3
            )
            assert "Fattura non richiesta" in c.get(path).text
            assert read_contracts(contract_id="brera", version=2)[0][
                "invoice_decision_pending"
            ]
            assert "Locazione Brera" not in other.get(path).text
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
        missing = other.get(url)
        assert "Demo" not in missing.text
        assert "other@example.org" in missing.text and email not in missing.text
        assert "Inviami il link alla scrittura" in missing.text
        assert "Nessun movimento nel periodo" not in missing.text
        assert "connect-src 'self'" in missing.headers["content-security-policy"]
        assert "switch-space" not in c.get(url).text
        target = json.loads(re.search(r'redirect_path:(".*?")', missing.text)[1])
        assert g.ORIGIN + target == url
        assert (
            other.post(
                "/auth/magic/request", json=dict(email=email, redirect_path=target)
            ).status_code
            == 200
        )
        link = re.search(
            r"https://mparanza.com/auth/magic/consume[?]token=[a-zA-Z0-9_-]+", mail[-1]
        )[0]
        returned = TestClient(app, base_url=g.ORIGIN).get(link)
        assert str(returned.url) == url and "Demo &lt;x&gt;" in returned.text
        assert "Demo" not in other.get(url).text
        ref = entry["date"] + "|" + result["structuredContent"]["voucher"]

        def narrative(name, **kwargs):
            return call(name, company=company, ref=ref, **kwargs).json()["result"]

        assert narrative("get_operation")["structuredContent"]["version"] == 0
        note = dict(
            version=0,
            title="Forno <A>",
            facts="Manutenzione",
            rationale="Fattura di prova",
            follow_up="Verificare",
        )
        assert narrative("save_operation", **note, related=["2031-01-01|missing"])[
            "isError"
        ]
        assert narrative("save_operation", **note)["structuredContent"]["version"] == 1
        assert narrative("save_operation", **note)["structuredContent"]["version"] == 1
        assert narrative("save_operation", **(note | dict(title="Stale")))["isError"]
        updated = narrative(
            "save_operation",
            **(note | dict(version=1, rationale="Confermata", follow_up="")),
        )["structuredContent"]
        assert updated["version"] == 2 and len(updated["history"]) == 2
        assert "Fattura di prova" in c.get(url).text
        assert "Confermata" not in other.get(url).text
        base = "/orbita/companies?company=" + company
        for view in m.orbita_reports.VIEWS:
            page = c.get(base + "&view=" + view)
            assert page.status_code == 200
            if view == "operazioni":
                assert "Forno &lt;A&gt;" in page.text and "Confermata" in page.text
            if view == "bilancio":
                assert "account=MA" in page.text
        assert (
            result["structuredContent"]["voucher"] in c.get(base + "&account=MA").text
        )
    for suffix in ("", "?mode=esplora", "?mode=prova", "?mode=sperimenta"):
        page = c.get("/orbita/play" + suffix).text
        assert "Accedi o registrati" not in page and "Esci" in page
        assert "<nav" not in page and "Sperimenta" not in page
        assert "sotto il nome" not in page
        assert (
            "documenti" not in page
            and "documents.zip" not in page
            and page.count("Consulta la contabilità →") == 2
        )
        assert page.count("<h1>") == 1 and "Copia la richiesta" not in page
        assert page.rindex("Come collegare Codex a Orbita") > page.rindex("<section")
    journal = "/orbita/companies?company=napoli&view=storia&chapter=base-2032-09"
    assert "Copia la richiesta" in c.get(journal).text
    assert (
        "Copia la richiesta"
        in c.get("/orbita/companies?company=napoli&view=settembre").text
    )
    assert "RT-ISO" in c.get(journal).text
    assert "Tieni la contabilità di settembre" in c.get(journal).text
    assert "Copia la richiesta" not in c.get("/orbita/companies?company=galactic").text
    assert "documents.zip" not in c.get("/orbita/companies?company=galactic").text
    assert c.get("/orbita/play/documents.zip").content.startswith(b"PK")

    def case(tool, **args):
        return call(tool, company="napoli", **args).json()["result"]

    overview = case("get_documents")["structuredContent"]
    assert len(overview["documents"]) == 31
    assert (
        case("get_documents", document_ids=["F01"])["structuredContent"]["documents"][
            0
        ]["totale"]
        == 998400
    )
    event = dict(
        document_id="R901",
        revision=1,
        reason="Saldo Officine Nord fattura 85",
        action="post",
        lines=[dict(account="DF", cents=30000), dict(account="B1", cents=-30000)],
    )
    assert case("record_document", **(event | dict(document_id="R902")))["isError"]
    assert case("record_document", **event)["structuredContent"]["revision"] == 2
    assert case("record_document", **event)["structuredContent"]["replayed"]
    assert case("record_document", **(event | dict(reason="Modifica")))["isError"]
    for key, action in (("MAIL", "question"), ("COPIA", "skip")):
        assert not case(
            "record_document",
            document_id=key,
            action=action,
            revision=2,
            reason="Verifica privata",
        )["isError"]
    assert "Verifica privata" in c.get(journal).text
    assert "Verifica privata" not in other.get(journal).text
    assert other.get("/orbita/play/status").json() == dict(
        connected=False, posted=0, questions=0, reviewed=0
    )
    assert "Demo" in c.get(url).text

    def story_call(tool, **values):
        return call(tool, **values).json()["result"]

    def story(company):
        return "/orbita/companies?company=" + company + "&view=storia"

    auto = story_call("get_story", company="galactic", chapter="month-2032-09")[
        "structuredContent"
    ]["chapters"]
    assert auto[0]["count"] == 1 and auto[0]["period"] == "2032-09"
    assert "month-2032-09" in c.get(story("galactic")).text
    refs = [
        key
        + "|"
        + story_call("get_journal", company=key)["structuredContent"]["items"][0]["ref"]
        for key in ("galactic", "napoli")
    ]
    shared = dict(
        chapter="event-acquisition",
        version=0,
        companies=["galactic", "napoli"],
        period="2032-10",
        title="Acquisizione simulata",
        facts="Prima ipotesi",
        documents={"Contratto": "Accordo <bozza>"},
        task="Controlla il contratto",
        entries=refs,
    )
    assert story_call("save_chapter", **(shared | dict(entries=["galactic|invalid"])))[
        "isError"
    ]
    assert story_call("save_chapter", **shared)["structuredContent"]["version"] == 1
    assert story_call("save_chapter", **shared)["structuredContent"]["replayed"]
    assert story_call("save_chapter", **(shared | dict(facts="Stale")))["isError"]
    assert (
        story_call(
            "save_chapter", **(shared | dict(version=1, facts="Seconda ipotesi"))
        )["structuredContent"]["version"]
        == 2
    )
    for company in shared["companies"]:
        storypage = c.get(story(company)).text
        assert (
            "Accordo &lt;bozza&gt;" in storypage
            and "Controlla il contratto" in storypage
        )
        assert "Seconda ipotesi" in storypage and "Prima ipotesi" in storypage
        assert "Acquisizione simulata" not in other.get(story(company)).text
        assert (
            "Acquisizione simulata"
            not in c.get("/orbita/companies?company=" + company).text
        )
        assert (
            story_call("get_story", company=company, chapter="event-acquisition")[
                "structuredContent"
            ]["chapters"][0]["entries"]
            == refs
        )
    assert (
        story_call(
            "save_chapter",
            **(
                shared
                | dict(
                    chapter="event-merger", period="2033-02", title="Fusione simulata"
                )
            ),
        )["structuredContent"]["version"]
        == 1
    )
    assert "Fusione simulata" in c.get(story("napoli")).text
    assert "Copia la richiesta" in c.get(journal).text
    rent = read_contracts(contract_id="brera")[0]["terms"]
    rent.update(
        invoice_requirement="required",
        invoice_reason="Test N4",
        source_text="Fatture N4 TEST-101 TEST-112, bonifico TEST-TRN",
    )
    assert (
        call("save_contract", **rent).json()["result"]["structuredContent"]["version"]
        == 4
    )

    def book(version, number, day, due="2032-10-01", kind="invoice_n4", cents=500000):
        return call(
            "post_rent_document",
            company="napoli",
            contract_id="brera",
            version=version,
            revision=version - 2,
            kind=kind,
            date=day,
            due=due,
            cents=cents,
            number=number,
            evidence="Documento test",
            follow_up="",
        ).json()["result"]

    assert book(4, "TEST-TRN", "2032-10-03", kind="payment")["isError"]
    assert book(4, "TEST-101", "2032-10-01", cents=1)["isError"]
    assert book(4, "TEST-101", "2032-10-01")["structuredContent"]["revision"] == 3
    assert book(5, "TEST-101", "2032-10-01")["isError"]
    assert (
        book(5, "TEST-TRN", "2032-10-03", kind="payment")["structuredContent"][
            "revision"
        ]
        == 4
    )
    assert (
        book(6, "TEST-112", "2032-11-01", "2032-11-01")["structuredContent"]["revision"]
        == 5
    )
    report = "/orbita/companies?company=napoli&year=2032&view="
    opened = c.get(report + "partite").text
    assert "TEST-112" in opened and "TEST-101" not in opened
    assert "TEST-112" not in other.get(report + "partite").text
    vat = c.get(report + "iva").text
    assert "TEST-112" in vat and "TEST-101" in vat and "N4" in vat
    after = read_contracts(contract_id="brera")[0]
    assert after["payment_checks"] == 1 and after["invoice_checks"] == 0
    private = dict(
        company="napoli",
        contract_id="privato",
        version=0,
        title="Negozio privato",
        counterparty="Locatore privato",
        source_text="Contratto e bonifico TRN-PRIVATE",
        rationale="Canone",
        invoice_requirement="not_required",
        invoice_reason="Contratto simulato senza fattura",
        start="2032-10-01",
        end="2033-09-30",
        first_due="2032-10-01",
        cents=500000,
    )
    assert (
        call("save_contract", **private).json()["result"]["structuredContent"][
            "version"
        ]
        == 1
    )

    def rent_event(v, kind="obligation", due="2032-10-01", day=None, number=""):
        return call(
            "post_rent_document",
            company="napoli",
            contract_id="privato",
            revision=v + 4,
            version=v,
            kind=kind,
            due=due,
            date=day or due,
            cents=500000,
            evidence="Contratto e riscontro",
            follow_up="",
            number=number,
        ).json()["result"]

    def status():
        return read_contracts(contract_id="privato")[0]

    assert status()["recognition_checks"] == 2
    assert rent_event(1, "invoice_n4", number="TRN-PRIVATE")["isError"]
    assert rent_event(1, "payment", number="TRN-PRIVATE")["isError"]
    first = rent_event(1)["structuredContent"]
    assert first["revision"] == 6
    assert rent_event(2)["isError"]
    assert rent_event(2, "payment", number="MISSING")["isError"]
    assert "privato/2032-10-01" in c.get(report + "partite").text
    assert (
        rent_event(2, "payment", day="2032-10-03", number="TRN-PRIVATE")[
            "structuredContent"
        ]["revision"]
        == 7
    )
    assert rent_event(3, "payment", day="2032-10-03", number="TRN-PRIVATE")["isError"]
    second = rent_event(3, due="2032-11-01")["structuredContent"]
    assert second["revision"] == 8
    final = status()
    assert final["recognition_checks"] == final["invoice_checks"] == 0
    assert final["checks"] == final["payment_checks"] == 1
    oct, nov = final["schedule"][:2]
    assert oct["paid"] and not oct["billed"] and oct["obligation"] == first["ref"]
    assert nov["recognized"] and not nov["paid"] and not nov["invoice"]
    assert call("save_contract", **(final["terms"] | dict(obligations={}))).json()[
        "result"
    ]["isError"]
    opened = c.get(report + "partite").text
    assert "privato/2032-11-01" in opened and "privato/2032-10-01" not in opened
    tax = c.get(report + "iva").text
    assert "privato/" not in tax and "TRN-PRIVATE" not in tax and "TEST-112" in tax
    assert second["voucher"] in c.get(path).text
    with g.session(True) as db:
        db.execute("UPDATE members SET role='reviewer' WHERE email='other@example.org'")
    assert "Sola lettura" in other.post("/orbita/play/join", headers=origin).text
    with g.session(True) as db:
        db.execute("UPDATE members SET active=0 WHERE email='other@example.org'")
    assert other.post("/orbita/play/join", headers=origin).status_code == 403
    assert "Accesso sospeso" in other.get("/orbita/play").text

    # The same authenticated HTTP client exercises an unrelated company and year.
    def external(name, /, **data):
        result = call(name, company="textiles", **data).json()["result"]
        assert not result.get("isError"), result
        return result["structuredContent"]

    external("create_company", name="Tela", first_year=2047, banks={"CC1": "Banca"})
    external(
        "manage_account",
        code="SERV",
        name="Servizi",
        category="CE",
        reason="consulenze",
        event_id="account-1",
        revision=0,
    )
    external(
        "add_document",
        document_id="P12",
        date="2047-04-30",
        title="Consulenza esterna",
        content="Saldo consulenza EUR 42",
    )
    sources = external("get_documents", period="2047-04")
    assert sources["documents"][0]["id"] == "P12"
    booked = external(
        "record_document",
        document_id="P12",
        revision=sources["revision"],
        action="post",
        reason="Prestazione saldata",
        lines=[dict(account="SERV", cents=4200), dict(account="CC1", cents=-4200)],
    )
    assert "Consulenza esterna" in c.get(booked["url"]).text
    assert (
        external("get_statement", kind="balances", period="2047-04")["balances"]["SERV"]
        == 4200
    )
    assert (
        external(
            "execute_accounting",
            revision=2,
            event_id="close-tela",
            action="close",
            data={"year": 2047},
        )["revision"]
        == 3
    )
    assert external("get_ledger")["open_year"] == 2048
    assert not external("check_evidence", period="2048-01")["all"]["ready"]
    assert not external("get_evidence_history")["items"]
    external(
        "add_document",
        document_id="contract",
        date="2048-01-10",
        title="Contract",
        content="IT60X0542811101000000123456",
    )
    reg = external("get_bank_relationships")
    assert reg["items"][0]["status"] == "pending"
    external(
        "resolve_bank_relationship",
        iban=reg["items"][0]["iban"],
        fingerprint=reg["items"][0]["fingerprint"],
        document_id="contract",
        event_id="new-relationship",
        revision=reg["revision"],
        code="CC2",
        opened="2048-01-10",
        decision="confirm",
        name="Banca Due",
        reason="Signed contract",
    )
    assert external("get_ledger")["profile"]["banks"] == ["CC1", "CC2"]
    assert ["CC2", "2048-01-10", "2048-01-31"] in external(
        "check_evidence", period="2048-01"
    )["payment"]["gaps"]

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


def test_september_evidence():
    assert len(DOCS) == 31
    for key, d in DOCS.items():
        if "chiusure" in d:
            assert len(d["chiusure"]) == 30
            for r in d["chiusure"]:
                assert (
                    r["lordo"]
                    == r["imponibile"] + r["iva10"]
                    == r["contanti"] + r["pos"] + r["delivery"]
                )
            for col, total in d["totali"].items():
                assert total == sum(r[col] for r in d["chiusure"])
        if "fornitore" in d:
            assert d["imponibile"] + d["iva"] == d["totale"]
    for channel, key in (("pos", "R909"), ("delivery", "R910")):
        assert (
            sum(d["totali"][channel] for d in DOCS.values() if "totali" in d)
            == DOCS[key]["lordo"]
        )
    assert DOCS["F01"]["totale"] + DOCS["NC01"]["totale"] == -DOCS["R905"]["movimento"]
    assert (
        sum(d.get("movimento", 0) for d in DOCS.values()) + DOCS["EC01"]["apertura"]
        == DOCS["EC01"]["chiusura"]
    )


def test_desktop_registration_policy():
    app = FastAPI()
    app.include_router(m.router)
    c = TestClient(app)
    for data in [
        dict(redirect_uris=["https://example.org/callback"]),
        dict(
            redirect_uris=["http://127.0.0.1:9754/callback"],
            token_endpoint_auth_method="client_secret_basic",
        ),
        dict(redirect_uris=[]),
    ]:
        assert c.post("/orbita/oauth/register", json=data).status_code == 400


def test_public_stories():
    root = Path(__file__).resolve().parents[1] / "static/shared/vera"
    galactic = (root / "galactic-apple-factory/index.html").read_text()
    assert "TeamSystem" not in re.search(r"<title>(.*?)</title>", galactic)[1]
    assert "Sei esercizi in TeamSystem" not in galactic
    napoli = root / "napoli-1926"
    story = (napoli / "index.html").read_text()
    assert (
        "la-quarta-pizzeria.pdf" in story
        and (napoli / "la-quarta-pizzeria.pdf").is_file()
    )
    for film in ("la-quarta-pizzeria", "il-forno"):
        for ext in ("mp4", "vtt"):
            name = f"{film}.{ext}"
            assert name in story and (napoli / name).is_file()
