"""Versioned recurring commitments. A schedule is never a payment instruction."""

from typing import Literal
import calendar
import json
from datetime import date
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator


def shift(day, months, target=None):
    year, m = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(
        year, m + 1, min(target or day.day, calendar.monthrange(year, m + 1)[1])
    )


class Request(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    company: str = Field(min_length=1, max_length=64)
    contract_id: str = Field(pattern=r"^[a-z0-9-]{1,64}$")


class Register(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    company: str
    as_of: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    contract_id: str = ""
    version: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def valid(self):
        date.fromisoformat(self.as_of)
        if self.version and not self.contract_id:
            raise ValueError("Specify a contract")
        return self


class Terms(Request):
    version: int = Field(ge=0)
    title: str = Field(min_length=1, max_length=160)
    counterparty: str = Field(min_length=1, max_length=160)
    source_text: str = Field(min_length=1, max_length=24000)
    rationale: str = Field(min_length=1, max_length=2000)
    follow_up: str = Field(default="", max_length=1500)
    start: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    end: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    first_due: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    interval_months: int = Field(default=1, ge=1, le=12)
    cents: int = Field(gt=0, le=10**12)
    deposit_cents: int = Field(default=0, ge=0, le=10**12)
    deposit_ref: str = ""
    renewal_months: int = Field(default=0, ge=0, le=600)
    notice_months: int | None = Field(default=None, ge=0, le=600)
    indexation: str = Field(default="", max_length=500)
    review_date: str = Field(default="", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    # Keys are due dates. Adjustments persist until the next change.
    changes: dict[str, int] = Field(default_factory=dict)
    invoice_requirement: Literal["required", "not_required", "undetermined"] = (
        "undetermined"
    )
    invoice_reason: str = Field(default="", max_length=1000)
    obligations: dict[str, str] = Field(default_factory=dict)
    invoices: dict[str, str] = Field(default_factory=dict)
    payments: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def valid(self):
        start, end, first = map(
            date.fromisoformat, (self.start, self.end, self.first_due)
        )
        if not (
            1900 <= start.year <= end.year <= 9900
            and start <= first <= end
            and end.year - start.year <= 50
        ):
            raise ValueError("Invalid term")
        if self.review_date:
            date.fromisoformat(self.review_date)
        if any(
            not v.strip()
            for v in (self.title, self.counterparty, self.source_text, self.rationale)
        ):
            raise ValueError("Empty field")
        if (
            self.invoice_requirement != "undetermined"
            and not self.invoice_reason.strip()
        ):
            raise ValueError("Document the invoice decision")
        if self.obligations.keys() & self.invoices.keys():
            raise ValueError("Duplicate payable")
        dates = {d for d, _ in schedule(self)}
        if (
            self.changes.keys()
            | self.obligations.keys()
            | self.invoices.keys()
            | self.payments.keys()
        ) - dates or any(not 0 < v <= 10**12 for v in self.changes.values()):
            raise ValueError("Invalid instalment")
        if self.deposit_ref and not self.deposit_cents:
            raise ValueError("Missing deposit")
        return self


def schedule(t):
    first, end = map(date.fromisoformat, (t.first_due, t.end))
    value = t.cents
    for i in range(0, 612, t.interval_months):
        due = shift(first, i)
        if due > end:
            break
        key = due.isoformat()
        value = t.changes.get(key, value)
        yield key, value


def links(t):
    if t.deposit_ref:
        yield t.deposit_ref, t.deposit_cents, "deposit"
    for due, value in schedule(t):
        for kind, refs in (
            ("obligation", t.obligations),
            ("invoice", t.invoices),
            ("payment", t.payments),
        ):
            if due in refs:
                yield refs[due], value, kind


def current(db, uid, company):
    return {
        k: (v, json.loads(p), created)
        for k, v, p, created in db.execute(
            """SELECT a.code,a.version,a.payload,a.created FROM play_contracts a
        WHERE a.uid=? AND a.company=? AND a.version=(SELECT max(b.version) FROM play_contracts b
        WHERE b.uid=a.uid AND b.company=a.company AND b.code=a.code) ORDER BY a.code""",
            (uid, company),
        )
    }


def save(db, uid, role, s, t):
    if role not in ("accountant", "admin"):
        raise HTTPException(403)
    records = current(db, uid, t.company)
    version, prior, _ = records.pop(t.contract_id, (0, None, None))
    payload = t.model_dump(exclude={"version"})
    if t.version != version:
        if (
            t.version + 1 == version
            and Terms(version=0, **prior).model_dump(exclude={"version"}) == payload
        ):
            return dict(version=version, replayed=True)
        raise HTTPException(409, "Rileggi il contratto prima di modificarlo")
    # A terms amendment cannot remove or reassign a posted rent voucher.
    posted = {}
    for row in s.get("extra", []):
        if len(row) < 12 or not row[10] or not isinstance(row[11], dict):
            continue
        meta = row[11].get("rent")
        if not meta or meta["contract"] != t.contract_id:
            continue
        due = meta["due"]
        ref = row[0] + "|" + row[1]
        if meta.get("kind") == "obligation":
            posted[due] = ref
        elif (t.payments if meta["settles"] else t.invoices).get(due) != ref:
            raise HTTPException(409, "Conserva le scritture di locazione registrate")
    if posted != t.obligations:
        raise HTTPException(409, "Verifica i canoni registrati da contratto")
    used = {
        ref
        for _, p, _ in records.values()
        for ref, _, _ in links(Terms(version=0, **p))
    }
    credits = {}
    for day, voucher, account, description, cents in s["rows"]:
        if cents < 0:
            credits.setdefault(day + "|" + voucher, set()).add(-cents)
    for ref, value, kind in links(t):
        if ref in used or value not in credits.get(ref, ()):
            raise HTTPException(
                422, "Scrittura già collegata o importo in avere non corrispondente"
            )
        used.add(ref)
    db.execute(
        "INSERT INTO play_contracts(uid,company,code,version,payload) VALUES(?,?,?,?,?)",
        (uid, t.company, t.contract_id, version + 1, json.dumps(payload)),
    )
    return dict(
        contract_id=t.contract_id,
        version=version + 1,
        replayed=False,
        url=s["url"] + "&view=contratti",
    )


def read(db, uid, q, web=False):
    today = date.fromisoformat(q.as_of)
    if q.contract_id and q.version:
        records = {
            k: (v, json.loads(p), created)
            for k, v, p, created in db.execute(
                "SELECT code,version,payload,created FROM play_contracts WHERE uid=? AND company=? AND code=? AND version=?",
                (uid, q.company, q.contract_id, q.version),
            )
        }
    else:
        records = current(db, uid, q.company)
    result = []
    for key, (v, p, created) in records.items():
        if q.contract_id and q.contract_id != key:
            continue
        t = Terms(version=v, **p)
        end = date.fromisoformat(t.end)
        notice = (
            shift(end, -t.notice_months).isoformat()
            if t.notice_months is not None
            else None
        )
        rows = []
        for d, value in schedule(t):
            invoice = t.invoices.get(d, "")
            obligation = t.obligations.get(d, "")
            payment = t.payments.get(d, "")
            paid = bool(payment and payment[:10] <= q.as_of)
            billed = bool(invoice and invoice[:10] <= q.as_of)
            recognized = bool(billed or (obligation and obligation[:10] <= q.as_of))
            recognition_check = (
                d <= q.as_of
                and t.invoice_requirement == "not_required"
                and not recognized
                and not paid
            )
            payment_check = d <= q.as_of and not paid
            invoice_check = (
                d <= q.as_of and t.invoice_requirement == "required" and not billed
            )
            rows.append(
                dict(
                    due=d,
                    cents=value,
                    invoice=invoice,
                    obligation=obligation,
                    recognized=recognized,
                    recognition_check=recognition_check,
                    payment=payment,
                    paid=paid,
                    billed=billed,
                    payment_check=payment_check,
                    invoice_check=invoice_check,
                    check=payment_check or invoice_check or recognition_check,
                )
            )
        alerts = [r for r in rows if r["check"]]
        info = dict(
            contract_id=key,
            title=t.title,
            invoice_requirement=t.invoice_requirement,
            invoice_decision_pending=t.invoice_requirement == "undetermined",
            recognition_checks=sum(r["recognition_check"] for r in rows),
            invoice_checks=sum(r["invoice_check"] for r in rows),
            payment_checks=sum(r["payment_check"] for r in rows),
            version=v,
            created=created,
            end=t.end,
            notice=notice,
            review_date=t.review_date,
            follow_up=t.follow_up,
            checks=len(alerts),
            notice_due=bool(notice and notice <= q.as_of),
            review_due=bool(t.review_date and t.review_date <= q.as_of),
            expired=t.end < q.as_of,
            first_unresolved=alerts[0]["due"] if alerts else None,
            next_due=next((r["due"] for r in rows if r["due"] > q.as_of), None),
        )
        if web or q.contract_id:
            info.update(terms=t.model_dump(), schedule=rows)
        result.append(info)
    if q.contract_id and not result:
        raise HTTPException(404, "Contratto inesistente")
    return dict(company=q.company, as_of=today.isoformat(), contracts=result)
