"""Exercise booked asset allocations through the public local interface."""

import pytest
from fastapi import HTTPException
from modules.hosted_services import orbita, orbita_local


@pytest.fixture
def office(tmp_path):
    def call(tool, **kw):
        return orbita_local.call(
            tmp_path,
            orbita.ADMIN,
            tool,
            kw if tool == "get_accounting_help" else dict(company="factory", **kw),
        )

    call(
        "create_company",
        name="Factory",
        first_year=2040,
        accounts={k: k for k in ("COST", "VAT", "DUE", "EXP", "FUND", "GRANT")},
        income=["EXP"],
    )

    def cmd(action, data, event=None, revision=None):
        if revision is None:
            revision = call("get_ledger")["revision"]
        return call(
            "execute_accounting",
            action=action,
            data=data,
            revision=revision,
            event_id=event or f"write-{revision}",
        )

    def entry(date, amounts):
        return dict(
            date=date,
            source="test invoice",
            lines=[[k, "Fixture", v] for k, v in amounts.items()],
        )

    cmd(
        "journal",
        dict(
            entries=[
                entry("2040-01-01", dict(COST=90000, VAT=19800, DUE=-109800)),
                entry("2040-01-02", dict(COST=30000, DUE=-30000)),
                entry("2040-01-30", dict(BANK=20000, GRANT=-20000)),
                entry("2040-01-31", dict(EXP=10000, FUND=-10000)),
            ]
        ),
    )
    journal = call("get_journal")["items"]
    rows = {r["cents"]: r for r in journal}

    def data(key="a", first=90000, second=30000):
        purchases = [dict(line=rows[90000]["serial"], amount=first)]
        if second:
            purchases.append(dict(line=rows[30000]["serial"], amount=second))
        return dict(
            date="2040-01-31",
            source="Invoice and journal",
            reason="Review",
            asset=dict(
                id=key,
                site="Site",
                name="Plant",
                service="2040-01-02",
                cost=first + second,
                life=12,
                residual=0,
                account="COST",
                expense="EXP",
                fund="FUND",
            ),
            purchases=purchases,
            charges=[
                dict(
                    expense_line=rows[10000]["serial"],
                    fund_line=rows[-10000]["serial"],
                    amount=(first + second) // 12,
                )
            ],
            financing=[dict(kind="Grant", voucher=rows[20000]["voucher"])],
        )

    return call, cmd, data, rows


def test_split_combine_and_continue(office):
    call, cmd, data, rows = office
    journal = call("get_journal")["items"]
    assert "fa_attach" in call("get_accounting_help", action="fa_attach")["actions"]
    d = data("a", 60000, 0)
    receipt = cmd("fa_attach", d, "same", 1)
    assert not receipt["entries"]
    assert cmd("fa_attach", d, "same", 1)["replayed"]
    with pytest.raises(HTTPException):
        cmd("fa_attach", data("over", 60000, 0))
    cmd("fa_attach", data("b", 30000, 30000))
    assert call("get_journal")["items"] == journal
    statement = call("get_statement", kind="assets")["html"]
    assert "Grant" in statement and "Raccordo" in statement
    assert "1.100,00" in statement
    for amount in (90000, 10000):
        with pytest.raises(HTTPException):
            cmd("reverse", dict(target=rows[amount]["voucher"], date="2040-02-01"))
    for key in ("a", "b"):
        cmd(
            "fa_charge",
            dict(id=key, date="2040-02-29", reason="February", source="Plan"),
        )
    assert (
        call("get_accounts", account="EXP", as_of="2040-02-29")["items"][0]["cents"]
        == 20000
    )


def test_invalid_links_are_atomic(office):
    call, cmd, data, rows = office
    for field, value in [
        ("purchases", [dict(line=rows[19800]["serial"], amount=120000)]),
        ("purchases", [dict(line="missing", amount=120000)]),
        ("charges", []),
        ("charges", [data()["charges"][0] | dict(amount=9999)]),
        ("charges", [data()["charges"][0] | dict(fund_line=rows[-20000]["serial"])]),
        ("financing", [dict(kind="Loan", voucher="missing")]),
    ]:
        with pytest.raises(HTTPException):
            cmd("fa_attach", data() | {field: value})
        assert call("get_ledger")["revision"] == 1
    with pytest.raises(HTTPException, match="fa_attach"):
        cmd("fa_buy", data() | dict(line=rows[90000]["serial"], counter="DUE"))
    cmd("fa_attach", data())
    with pytest.raises(HTTPException):
        cmd("fa_attach", data("second"))


def test_reversed_cost_cannot_be_attached(office):
    call, cmd, data, rows = office
    cmd("reverse", dict(target=rows[90000]["voucher"], date="2040-01-31"))
    with pytest.raises(HTTPException):
        cmd("fa_attach", data())


def test_link_first_then_restore_prior_fiscal_year():
    """Closed balances and a shared charge are evidence, never new postings."""
    from copy import deepcopy
    from modules.hosted_services import orbita_assets

    def row(day, ref, code, amount, serial):
        return [day, ref, code, "MI | detail", amount, "", serial, "", "", "", True]

    rows = [
        row("2040-06-30", "close", "COST", -24000, 1),
        row("2040-06-30", "close", "FUND", 12000, 2),
        row("2040-06-30", "close", "CAP", 12000, 3),
        row("2040-07-31", "am", "EXP", 1000, 4),
        row("2040-07-31", "am", "FUND", -1000, 5),
        row("2040-08-01", "bill", "COST", 12000, 6),
        row("2040-08-01", "bill", "DUE", -12000, 7),
    ]
    before = deepcopy(rows)
    meta = dict(ledger=dict(first_year=2040, start_month=7))
    spec = dict(
        id="new",
        service="2040-08-01",
        site="MI",
        name="Press",
        cost=12000,
        account="COST",
        fund="FUND",
        expense="EXP",
        life=12,
        residual=0,
    )

    def apply(action, d):
        orbita_assets.apply(
            [[], {}, {}, dict.fromkeys(["COST", "FUND", "EXP"]), {}, ["EXP"]],
            rows,
            meta,
            action,
            dict(d, source="archive", reason="restore"),
            7,
            lambda *args: pytest.fail("unexpected journal write"),
            "accountant",
            3,
        )

    apply(
        "fa_attach",
        dict(
            asset=spec,
            date="2040-08-01",
            purchases=[dict(line=6, amount=12000)],
            charges=[],
        ),
    )
    legacy = dict(spec, service="2039-07-01", opening=6000)
    opening = dict(
        date="2040-07-31",
        closing="close",
        existing={"MI/FUND": "am"},
        assets=[dict(legacy, id=k) for k in ("one", "two")],
    )
    apply("fa_open", opening)
    assert rows == before
    items = meta["fixed"]["items"]
    assert set(items) == {"new", "one", "two"}
    assert items["one"]["accumulated"] == items["two"]["accumulated"] == 6500
    with pytest.raises(HTTPException):
        apply("fa_open", opening)
