import sqlite3
import pytest
from fastapi import HTTPException
from modules.hosted_services import orbita_contracts as contracts


def test_month_end_and_evidence(tmp_path):
    t = contracts.Terms(
        company="example",
        contract_id="rent",
        version=0,
        title="Rent",
        counterparty="Landlord",
        source_text="Test",
        rationale="Monthly",
        start="2032-01-01",
        first_due="2032-01-31",
        end="2032-03-31",
        cents=500000,
        review_date="2032-02-15",
        invoices={"2032-01-31": "2032-01-05|F1"},
        payments={"2032-01-31": "2032-02-03|P1"},
    )
    assert list(contracts.schedule(t)) == [
        (d, 500000) for d in ("2032-01-31", "2032-02-29", "2032-03-31")
    ]
    path = tmp_path / "handover.sqlite"
    db = sqlite3.connect(path)
    db.execute("create table play_contracts(uid,company,code,version,payload,created)")
    s = dict(
        rows=[
            ["2032-01-05", "F1", "supplier", "Invoice", -500000],
            ["2032-02-03", "P1", "bank", "Transfer", -500000],
        ],
        url="/company",
    )
    with pytest.raises(HTTPException) as error:
        contracts.save(db, 1, "reviewer", s, t)
    assert error.value.status_code == 403
    contracts.save(db, 1, "accountant", s, t)
    db.commit()
    db.close()
    db = sqlite3.connect(path)

    def check(day):
        return contracts.read(
            db, 1, contracts.Register(company="example", contract_id="rent", as_of=day)
        )["contracts"][0]

    jan = check("2032-01-31")
    assert (
        jan["checks"] == 1
        and jan["schedule"][0]["billed"]
        and not jan["schedule"][0]["paid"]
    )
    assert check("2032-02-03")["checks"] == 0
    feb = check("2032-02-29")
    assert feb["review_due"] and feb["checks"] == 1 and feb["schedule"][0]["paid"]
    assert not contracts.read(
        db, 2, contracts.Register(company="example", as_of="2032-02-29")
    )["contracts"]
    db.close()
