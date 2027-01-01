"""Company, period and evidence regressions with no demo files."""

from contextlib import closing
import pytest
from fastapi import HTTPException
from modules.hosted_services import (
    orbita,
    orbita_local,
    orbita_play as play,
    orbita_grants as auth,
    orbita_mcp as mcp,
)
from types import SimpleNamespace

ORG = dict(
    company="atlas",
    name="Atlas Textile",
    first_year=2045,
    fiscal_start_month=7,
    banks={"CASH": "Bank"},
    result="PROFIT",
    accounts={"CAP": "Capital", "SALES": "Sales"},
    income=["SALES"],
)


@pytest.fixture
def call(tmp_path):
    def call(tool, **data):
        return orbita_local.call(tmp_path, orbita.ADMIN, tool, data)

    assert call("list_companies")["companies"] == []
    assert call("create_company", **ORG)["revision"] == 0
    return call


def test_period(call):
    assert call("create_company", **ORG)["replayed"]
    assert call("list_companies")["companies"][0]["name"] == "Atlas Textile"
    account = dict(
        company="atlas",
        code="EXP",
        category="CE",
        name="Packaging",
        reason="New expense",
    )
    call("manage_account", **account, event_id="create-1", revision=0)
    move = dict(
        company="atlas",
        date="2046-05-05",
        revision=1,
        event_id="test-sale",
        description="Sale",
        lines=[dict(account="CASH", cents=250), dict(account="SALES", cents=-250)],
    )
    receipt = call("post_journal_entry", **move)
    assert call("post_journal_entry", **move)["replayed"]
    assert receipt["revision"] == 2
    assert (
        call("get_accounts", company="atlas", as_of="2046-05-31", account="SALES")[
            "items"
        ][0]["cents"]
        == -250
    )
    assert call("get_journal", company="atlas")["items"][0]["ref"] == receipt["ref"]
    call(
        "execute_accounting",
        company="atlas",
        revision=2,
        event_id="close-45",
        action="close",
        data={"year": 2045},
    )
    with pytest.raises(HTTPException):
        call(
            "post_journal_entry", **(move | dict(revision=3, event_id="test-backdate"))
        )
    assert (
        call("get_accounts", company="atlas", as_of="2046-07-01", account="PROFIT")[
            "items"
        ][0]["opening_cents"]
        == -250
    )
    assert (
        call("get_accounts", company="atlas", as_of="2046-07-01", account="SALES")[
            "items"
        ][0]["opening_cents"]
        == 0
    )
    call("manage_account", **account, event_id="archive-1", revision=3, active=False)
    assert not call("get_accounts", company="atlas", account="EXP")["items"][0][
        "manual_entry"
    ]
    call("manage_account", **account, event_id="restore-1", revision=4, active=True)
    assert call("get_accounts", company="atlas", account="EXP")["items"][0][
        "manual_entry"
    ]


def test_documents(call):
    doc = dict(
        company="atlas",
        document_id="a1",
        date="2045-10-01",
        title="Sale",
        content="Atlas invoice",
    )
    assert not call("add_document", **doc)["replayed"]
    assert call("add_document", **doc)["replayed"]
    with pytest.raises(HTTPException):
        call("add_document", **(doc | dict(content="altered")))
    d = dict(
        company="atlas",
        document_id="a1",
        action="question",
        revision=0,
        reason="Missing amount",
    )
    call("record_document", **d)
    assert (
        call("get_documents", company="atlas", period="2045-10")["documents"][0][
            "version"
        ]
        == 1
    )
    d.update(
        version=1,
        action="post",
        reason="Customer confirmed",
        lines=[dict(account="CASH", cents=200), dict(account="SALES", cents=-200)],
    )
    assert call("record_document", **d)["posted"]
    assert call("record_document", **d)["replayed"]
    assert (
        len(
            call("get_documents", company="atlas", document_ids=["a1"])["documents"][0][
                "history"
            ]
        )
        == 2
    )
    assert call("get_journal", company="atlas")["total"] == 2
    call("create_company", **(ORG | dict(company="atlas-2")))
    assert call("get_documents", company="atlas-2")["documents"] == []
    assert call("get_journal", company="atlas-2")["total"] == 0


def test_mcp(call, tmp_path, monkeypatch):
    monkeypatch.setattr(orbita, "ROOT", tmp_path)
    req = SimpleNamespace(state=SimpleNamespace(orbita_connection="demo"))
    with auth.session(write=True) as db:
        db.execute(
            "INSERT INTO members(email,role,active) VALUES('review@example.invalid','reviewer',1)"
        )
        with pytest.raises(HTTPException):
            play.run(db, "review@example.invalid", "create_company", ORG)
        with pytest.raises(HTTPException):
            play.run(db, "review@example.invalid", "get_accounts", {"company": "atlas"})
        p = mcp.workspace_call(db, req, orbita.ADMIN, "list_companies", {})
        check = dict(workspace_email=orbita.ADMIN, workspace_check=p["workspace_check"])
        with pytest.raises(HTTPException):
            mcp.workspace_call(db, req, orbita.ADMIN, "create_company", ORG)
        assert (
            mcp.workspace_call(
                db,
                req,
                orbita.ADMIN,
                "create_company",
                ORG | check | dict(company="second"),
            )["revision"]
            == 0
        )
        for name, (cls, description) in play.TOOLS.items():
            assert mcp.descriptor(name, cls, description)["inputSchema"]


def test_mapping(call):
    company = "glass"
    accounts = {
        k: k
        for k in (
            "MACHINE",
            "AMORT",
            "FUND",
            "DUE",
            "TAX",
            "IG",
            "NET",
            "COST",
            "RECEIVABLE",
            "OUTPUT",
        )
    }
    call(
        "create_company",
        company=company,
        name="Glass",
        accounts=accounts,
        income=["AMORT", "COST", "NET", "IG"],
        first_year=2050,
        customers={"X": "IT99999999999"},
        suppliers={"Y": "IT88888888888"},
        mappings={
            "customer": "RECEIVABLE",
            "output_vat": "OUTPUT",
            "supplier": "DUE",
            "input_vat": "TAX",
            "imu_cost": "IG",
        },
    )

    def cmd(action, data):
        rev = call("get_ledger", company=company)["revision"]
        return call(
            "execute_accounting",
            company=company,
            action=action,
            data=data,
            revision=rev,
            event_id=f"glass-{rev}",
        )

    inv = cmd(
        "invoice",
        dict(
            date="2050-01-05",
            due="2050-01-15",
            side="sale",
            party="X",
            number="T1",
            note="delivery",
            items=[dict(code="NET", base=10000, rate="22")],
        ),
    )
    cmd("post", inv["vouchers"][0])
    assert (
        call("get_accounts", company=company, account="OUTPUT")["items"][0]["cents"]
        == -2200
    )
    row = call("get_journal", company=company, account="RECEIVABLE")["items"][0]
    cmd("pay", dict(invoice=row["serial"], date="2050-01-15", value=12200))
    cmd(
        "bank_import",
        dict(
            account="BANK",
            source="statement",
            start="2050-01-01",
            end="2050-01-31",
            currency="EUR",
            opening=0,
            closing=12200,
            lines=[["sale", "2050-01-15", "transfer", 12200]],
        ),
    )
    serial = call("get_journal", company=company, account="BANK")["items"][0]["serial"]
    cmd(
        "bank_match",
        dict(
            account="BANK",
            source="statement",
            ids=["sale"],
            refs=[serial],
            reason="exact",
        ),
    )
    assert call("calculate", company=company, kind="bank", data={"account": "BANK"})[
        "result"
    ]["complete"]
    cmd(
        "fa_buy",
        dict(
            date="2050-02-01",
            source="supplier",
            reason="equipment",
            line="A1",
            counter="DUE",
            asset=dict(
                id="press",
                name="Press",
                service="2050-02-01",
                cost=120000,
                residual=0,
                life=120,
                site="MI",
                account="MACHINE",
                expense="AMORT",
                fund="FUND",
            ),
        ),
    )
    cmd(
        "fa_charge",
        dict(id="press", date="2050-02-28", source="plan", reason="monthly"),
    )
    assert "press" in call("get_statement", company=company, kind="assets")["html"]
    assert (
        call("get_accounts", company=company, account="AMORT")["items"][0]["cents"]
        == 1000
    )
    assert (
        call("get_statement", company=company, kind="reconciliation", period="2050")[
            "blocked"
        ]
        is False
    )


def test_template_extension(tmp_path, monkeypatch):
    import json

    monkeypatch.setattr(orbita, "ROOT", tmp_path)
    chart = dict(B1="bank", UT="profit", RI="sales")
    raw = json.dumps(
        dict(
            rows=[
                ["2032-01-01", "old", "B1", "sale", 100],
                ["2032-01-01", "old", "RI", "sale", -100],
            ],
            accounts=chart,
            names=chart,
            revision=5,
            controls=[],
            closed=[2030, 2031],
        )
    )
    (tmp_path / "napoli.json").write_text(raw)

    def invoke(tool, **data):
        with auth.session(write=True) as db:
            return play.run(db, orbita.ADMIN, tool, dict(company="napoli", **data))

    invoke(
        "manage_account",
        code="NEW",
        name="Premio",
        category="CE",
        reason="annual",
        revision=5,
        event_id="add-acct",
    )
    invoke(
        "post_journal_entry",
        date="2032-10-01",
        revision=6,
        event_id="new-bonus",
        description="bonus",
        lines=[dict(account="B1", cents=-10), dict(account="NEW", cents=10)],
    )
    assert invoke("get_accounts", account="B1")["items"][0]["cents"] == 90
    assert invoke("get_journal")["total"] == 4
    assert (tmp_path / "napoli.json").read_text() == raw


def test_browser(call, tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from modules.hosted_services import orbita_signup
    import importlib, sys

    if not getattr(sys.modules.get("jinja2"), "__file__", None):
        monkeypatch.delitem(sys.modules, "jinja2", raising=False)
        engine = importlib.import_module("jinja2")
        monkeypatch.setattr(
            orbita_signup,
            "templates",
            engine.Environment(
                loader=engine.FileSystemLoader(
                    __import__("pathlib").Path(orbita.__file__).parent
                ),
                autoescape=True,
            ),
        )
    monkeypatch.setattr(orbita, "ROOT", tmp_path)
    app = FastAPI()
    app.include_router(mcp.router)
    app.include_router(orbita_signup.router)
    user = lambda: SimpleNamespace(email=orbita.ADMIN)
    app.dependency_overrides[orbita.require_authenticated_user_for_site] = user
    app.dependency_overrides[orbita.maybe_current_user] = user
    client = TestClient(app)
    receipt = call(
        "post_journal_entry",
        company="atlas",
        date="2046-05-05",
        revision=0,
        event_id="test-sale",
        description="Custom entry",
        lines=[dict(account="CASH", cents=250), dict(account="SALES", cents=-250)],
    )
    assert "Atlas Textile" in client.get("/orbita/play").text
    assert "Custom entry" in client.get(receipt["url"]).text
    for view in [
        "bilancio",
        "ce",
        "sp",
        "operazioni",
        "storia",
        "conti",
        "partite",
        "contratti",
        "richieste",
        "mastrini",
    ]:
        assert (
            client.get(
                "/orbita/companies", params=dict(company="atlas", view=view)
            ).status_code
            == 200
        )


def test_local_owner_and_company_isolation(tmp_path):
    local = tmp_path / "workspace"
    actor = "accountant@example.invalid"
    orbita_local.initialize(local, actor)
    with pytest.raises(FileExistsError):
        orbita_local.initialize(local, "other@example.invalid")
    orbita_local.call(local, actor, "create_company", ORG)
    with pytest.raises(HTTPException):
        orbita_local.call(local, orbita.ADMIN, "list_companies", {})
    with closing(orbita.connect(local)) as db, db:
        db.execute(
            "INSERT INTO members(email,role,active) VALUES('two@example.invalid','accountant',1)"
        )
    assert not orbita_local.call(local, "two@example.invalid", "list_companies", {})[
        "companies"
    ]
    orbita_local.call(
        local, "two@example.invalid", "create_company", ORG | dict(name="Other")
    )
    assert (
        orbita_local.call(local, actor, "list_companies", {})["companies"][0]["name"]
        == ORG["name"]
    )


def test_imu_and_stock(call):
    accounts = {
        k: k for k in ("TAX_EXP", "TAX_DUE", "PAYABLE", "SUPPLIES", "VAR", "STOCK")
    }
    call(
        "create_company",
        company="shop",
        name="Independent shop",
        first_year=2040,
        accounts=accounts,
        income=["TAX_EXP", "SUPPLIES", "VAR"],
        mappings=dict(
            imu_cost="TAX_EXP",
            imu_payable="TAX_DUE",
            inventory="STOCK",
            purchase="SUPPLIES",
            variation="VAR",
        ),
    )

    def cmd(action, **data):
        rev = call("get_ledger", company="shop")["revision"]
        return call(
            "execute_accounting",
            company="shop",
            action=action,
            revision=rev,
            data=data,
            event_id=f"a-{rev}",
        )

    k = dict(municipality="F205", year=2040)
    cmd(
        "imu_property",
        municipality="F205",
        id="office",
        site="SHOP",
        address="Test",
        category="C/1",
        use="direct_commercial",
        income_cents=1000000,
        share_bp=10000,
        acquired="2028-01-01",
        source="deed",
        parcel="XX",
    )
    cmd(
        "imu_rule",
        **k,
        previous_ppm=10000,
        current_ppm=10000,
        status="simulation",
        minimum_cents=1200,
        previous_source="test",
        current_source="test",
        basis="test",
    )
    cmd("imu_assess", **k)
    cmd("imu_accrue", **k, through=12)
    assert (
        call("get_accounts", company="shop", account="TAX_EXP")["items"][0]["cents"]
        == 577500
    )
    assert (
        "F205"
        in call(
            "get_statement",
            company="shop",
            kind="imu",
            municipality="F205",
            period="2040",
        )["html"]
    )
    cmd(
        "stock_invoice",
        date="2040-10-01",
        site="SHOP",
        ref="A1",
        source="XML",
        counter="PAYABLE",
        lines=[["A", 10, 15000]],
    )
    assert (
        call("get_accounts", company="shop", account="SUPPLIES")["items"][0]["cents"]
        == 15000
    )
    with pytest.raises(HTTPException):
        cmd("close", year=2040)
    assert not call("get_ledger", company="shop")["closed"]


def test_restore_without_templates(call, tmp_path):
    call(
        "manage_account",
        company="atlas",
        revision=0,
        event_id="add",
        code="EXP",
        name="Expense",
        category="CE",
        reason="Supplies",
    )
    restored = tmp_path / "restored"
    orbita_local.snapshot(tmp_path, restored)
    result = orbita_local.call(restored, orbita.ADMIN, "list_companies", {})
    assert result["companies"][0]["revision"] == 1


def test_portfolio(call):
    call("create_company", **(ORG | dict(company="beta", name="Beta")))

    def agenda():
        return {
            c["company"]: c for c in call("get_agenda", as_of="2045-08-01")["companies"]
        }

    def save(**kw):
        return call(
            "save_work_item",
            **(
                dict(
                    company="atlas",
                    key="report",
                    version=0,
                    title="Check",
                    note="Check support",
                    kind="task",
                )
                | kw
            ),
        )

    save(kind="policy", key="rules")
    save(key="source", status="waiting", due="2045-07-31")
    save(depends_on=["source"])
    with pytest.raises(HTTPException):
        save(key="source", version=1, depends_on=["report"])
    with pytest.raises(HTTPException):
        save(version=1, status="done", refs=["memo"], depends_on=["source"])
    with pytest.raises(HTTPException):
        save(version=1, status="done", refs=["memo"])
    a = agenda()
    assert a["beta"]["memory"] == [] and len(a["atlas"]["memory"]) == 1
    assert [x["state"] for x in a["atlas"]["work"]] == ["resume", "blocked"]
    page = call("get_work_events", company="atlas", limit=1)
    assert page["next_after"] == page["items"][0]["id"]
    end = a["atlas"]["through"]
    with pytest.raises(HTTPException):
        call("acknowledge_events", company="beta", through=end)
    save(key="source", version=1, due="2045-07-31", status="done", refs=["receipt"])
    call("acknowledge_events", company="atlas", through=end)
    a = agenda()["atlas"]
    assert a["new_events"] == 1 and a["work"][0]["state"] == "open"
    assert call("get_work_events", company="atlas")["items"][0]["ref"] == "source"


def test_recurring_work(call, monkeypatch):
    def save(version, due, **kw):
        return call(
            "save_work_item",
            company="atlas",
            key="month",
            version=version,
            kind="review",
            due=due,
            repeat_months=1,
            title="Review",
            note="Bank",
            **kw,
        )

    monkeypatch.setattr(play.work, "work_date", lambda *args: "2048-01-30")
    save(0, "2048-01-31")
    with pytest.raises(HTTPException):
        save(1, "2048-01-31", status="done", refs=["premature"])
    monkeypatch.setattr(play.work, "work_date", lambda *args: "2048-01-31")
    with pytest.raises(HTTPException):
        save(1, "2048-01-31", status="done")
    assert (
        save(1, "2048-01-31", status="done", refs=["statement"])["due"] == "2048-02-29"
    )
    with pytest.raises(HTTPException):
        save(1, "2048-01-31", status="done", refs=["statement"])
    monkeypatch.setattr(play.work, "work_date", lambda *args: "2048-02-29")
    assert (
        save(3, "2048-02-29", status="done", refs=["statement2"])["due"] == "2048-03-31"
    )
    h = call("get_work_history", company="atlas", key="month")["items"]
    assert len(h) == 5 and h[1]["refs"] == ["statement2"] and not h[0]["refs"]


def test_attention_filter(call):
    call("create_company", **(ORG | dict(company="beta", name="Beta")))
    for c in call("get_agenda")["companies"]:
        call("acknowledge_events", company=c["company"], through=c["through"])

    def focus(date="2045-07-01"):
        return call("get_attention", as_of=date)

    assert focus()["needs_ai"] is False
    item = dict(company="atlas", version=0, title="Follow up", note="Signed count")
    call(
        "save_work_item",
        **item,
        key="pending",
        kind="task",
        status="waiting",
        due="2045-07-05",
    )
    call(
        "save_work_item",
        **item,
        key="review",
        kind="review",
        due="2045-07-04",
        depends_on=["pending"],
    )
    call("save_work_item", **item, key="sent", kind="task", status="escalated")
    assert not focus()["needs_ai"]
    assert ["blocked_deadline", "review"] in focus("2045-07-04")["companies"][0][
        "reasons"
    ]
    assert ["work", "pending"] in focus("2045-07-05")["companies"][0]["reasons"]
    call(
        "add_document",
        company="beta",
        document_id="F1",
        title="Notice",
        content="Unconfirmed",
        date="2045-07-02",
    )
    assert not focus()["needs_ai"]
    active = focus("2045-07-02")["companies"]
    assert len(active) == 1 and active[0]["company"] == "beta"
    assert active[0]["documents"][0]["content"] == "Unconfirmed"
    call("acknowledge_events", company="beta", through=active[0]["through"])
    assert focus("2045-07-02")["needs_ai"]
    call(
        "record_document",
        company="beta",
        document_id="F1",
        action="question",
        reason="Awaiting evidence",
        revision=active[0]["revision"],
    )
    assert not focus("2045-07-02")["needs_ai"]
    assert (
        call("get_agenda", company="beta", as_of="2045-07-02")["companies"][0][
            "documents"
        ]["2045-07"]["questions"]
        == 1
    )


def test_portfolio_keeps_escalations_when_only_other_client_is_active(call):
    call("create_company", **(ORG | dict(company="beta", name="Beta")))
    call(
        "save_work_item",
        company="atlas",
        key="check",
        kind="task",
        status="escalated",
        version=0,
        title="November",
        note="Await accountant",
    )
    for c in call("get_agenda")["companies"]:
        call("acknowledge_events", company=c["company"], through=c["through"])
    call(
        "add_document",
        company="beta",
        document_id="A31",
        title="Bank",
        content="Fee",
        date="2045-12-31",
    )
    result = call("get_attention", as_of="2045-12-31")
    assert [x["company"] for x in result["companies"]] == ["beta"]
    atlas = next(x for x in result["portfolio"] if x["company"] == "atlas")
    assert atlas["open_work"] == [dict(key="check", state="escalated", due=None)]
    assert len(call("get_attention", company="beta")["portfolio"]) == 1
