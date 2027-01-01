"""Evidence coverage, human/AI reconciliation attestations and decision gates."""

import calendar
import json
from datetime import date, timedelta
from hashlib import sha256
from typing import Literal
from functools import lru_cache
from pydantic import Field
from .orbita_history import require
from .orbita_registry import Args, Key, Code, writer
from .orbita_periods import bounds
from . import orbita_relationships as banks


class Plan(Args):
    effective: str
    streams: dict[Key, Literal["payment", "operations"]] = Field(
        min_length=1, max_length=100
    )


class Coverage(Args):
    stream: Key
    document_id: Key
    start: str
    end: str


class Check(Args):
    period: str = Field(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")


class Review(Check):
    scope: Literal["payment", "all"]
    fingerprint: str
    conclusion: Literal["verified", "unresolved"]
    reason: str = Field(min_length=5, max_length=2000)


class History(Args):
    offset: int = Field(default=0, ge=0)


class Withdraw(Args):
    document_id: Key
    reason: str = Field(min_length=5, max_length=1000)


class Claim(Args):
    item_id: str = Field(default="", max_length=300)
    document_id: Key
    account: Code
    due: str
    cents: int = Field(gt=0)


class CollectionReview(Args):
    document_id: Key
    version: int = Field(ge=0)
    decision: Literal["challenge", "release"]
    reason: str = Field(min_length=5, max_length=1500)
    source: Key | None = None


def collection_reviews(ev):
    return {x["document_id"]: x for k, x, *_ in ev if k == "review_collection_scope"}


class Reminder(Args):
    document_id: Key
    as_of: str


TOOLS = {
    **banks.TOOLS,
    "get_evidence_history": (
        History,
        "Review the company's evidence, reconciliation decisions and reminder attempts, in pages of 50.",
    ),
    "withdraw_coverage": (
        Withdraw,
        "Admin. Withdraw incorrect coverage with a reason. Retain original and submit replacement under a new source ID.",
    ),
    "define_evidence": (
        Plan,
        "Admin. Declare recurring streams from the first day of a month. Include every collection channel as payment.",
    ),
    "cover_document": (
        Coverage,
        "Admin. Attest inclusive ISO coverage of an immutable source for a required stream.",
    ),
    "check_evidence": (
        Check,
        "Check YYYY-MM coverage, gaps, unresolved reviews, fingerprints and readiness for month end.",
    ),
    "review_evidence": (
        Review,
        "Record reconciliation judgment with current scope fingerprint. Verify only after matching payments and resolving exceptions. Review payments first, then all.",
    ),
    "register_receivable": (
        Claim,
        "Admin. Register posted sale source, due date and amount in cents. Specify item_id for an open item on a shared account or use a dedicated invoice account.",
    ),
    "review_collection_scope": (
        CollectionReview,
        "Challenge an invoice collection assumption at version 0 or the latest version in get_evidence_history. Suspends reminder drafts. Release only after documenting why direct collection is appropriate with a supporting source ID. Never determines ownership or posts payment.",
    ),
    "prepare_reminder": (
        Reminder,
        "Check overdue residual and verified payment coverage from invoice through ISO as_of. A draft is conditional on declared channels. Check assignment, offsets and other evidence first. Never sends.",
    ),
}


def setup(db):
    banks.setup(db)
    db.execute(
        """CREATE TABLE IF NOT EXISTS orbita_evidence(owner INTEGER,company TEXT,seq INTEGER PRIMARY KEY,kind TEXT,payload TEXT,actor TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP)"""
    )


def events(db, uid, c):
    return [
        (k, json.loads(v), a, t)
        for k, v, a, t in db.execute(
            "SELECT kind,payload,actor,created FROM orbita_evidence WHERE owner=? AND company=? ORDER BY seq",
            (uid, c),
        )
    ]


def day(s):
    d = date.fromisoformat(s)
    require(d.isoformat() == s, "ISO date required")
    return d


def month(p):
    first = day(p + "-01")
    return first, first.replace(day=calendar.monthrange(first.year, first.month)[1])


def months(a, b):
    while a <= b:
        p = a.isoformat()[:7]
        yield p
        a = month(p)[1] + timedelta(days=1)


def assess(db, uid, c, rows, ev, p, scope, relationships):
    lo, hi = month(p)
    withdrawn = {x["document_id"] for k, x, *_ in ev if k == "withdraw_coverage"}
    plan = next(
        (x for k, x, *_ in ev if k == "define_evidence" and day(x["effective"]) <= lo),
        None,
    )
    streams = {
        s: v
        for s, v in (plan or {}).get("streams", {}).items()
        if scope == "all" or v == "payment"
    }
    pending = []
    active = {}
    for item in relationships.values():
        if item["since"] > str(hi) or item["status"] == "external":
            continue
        if item["status"] == "pending":
            pending.append(item["iban"])
        else:
            code = item["code"]
            if code not in streams:
                active[code] = item["since"]
            streams[code] = "payment"
    gaps = []
    sources = []
    for stream in streams:
        cursor = max(lo, day(active.get(stream, str(lo))))
        for start, end, key in sorted(
            (day(x["start"]), day(x["end"]), x["document_id"])
            for k, x, *_ in ev
            if k == "cover_document"
            and x["stream"] == stream
            and x["document_id"] not in withdrawn
        ):
            if end < cursor or start > hi:
                continue
            sources.append([stream, str(start), str(end), key])
            if start > cursor:
                gaps.append([stream, str(cursor), str(start - timedelta(days=1))])
            cursor = max(cursor, min(end, hi) + timedelta(days=1))
        if cursor <= hi:
            gaps.append([stream, str(cursor), str(hi)])
    docs = list(
        db.execute(
            "SELECT source,digest FROM orbita_sources WHERE owner=? AND company=? AND stamp BETWEEN ? AND ? ORDER BY source",
            (uid, c, str(lo), str(hi)),
        )
    )
    moves = [r[:5] for r in rows if str(lo) <= r[0] <= str(hi)]
    token = sha256(
        json.dumps(
            [uid, c, p, scope, streams, sources, [list(x) for x in docs], moves]
            + ([active, pending] if active or pending else []),
            sort_keys=True,
        ).encode()
    ).hexdigest()
    last = next(
        (
            dict(**x, actor=a, created=t)
            for k, x, a, t in reversed(ev)
            if k == "review_evidence" and x["period"] == p and x["scope"] == scope
        ),
        None,
    )
    verified = bool(
        last and last["fingerprint"] == token and last["conclusion"] == "verified"
    )
    complete = bool(plan and streams and not gaps and not pending)
    if scope == "all" and verified:
        verified = assess(db, uid, c, rows, ev, p, "payment", relationships)["ready"]
    return dict(
        pending_ibans=pending,
        configured=bool(plan and streams),
        through=str(hi),
        streams=streams,
        gaps=gaps,
        sources=sources,
        complete=complete,
        fingerprint=token,
        review=last,
        coverage_basis="Declared streams and known banking relationships only. Review possible omitted channels separately.",
        ready=complete and verified,
    )


def guard_close(db, wid, year, cfg, rows, digest):
    if not db.execute(
        "SELECT 1 FROM sqlite_master WHERE name='orbita_evidence'"
    ).fetchone():
        return
    from .orbita_registry import workspace

    match = db.execute(
        "SELECT owner,company FROM orbita_companies WHERE id=?", (wid - workspace(0),)
    ).fetchone()
    uid, c = match or (wid, "galactic")
    ev = events(db, uid, c)
    relationships = banks.register(
        banks.scan(db, uid, c, cfg.get("origin", digest)), ev
    )
    a, b = bounds(cfg, year)
    dates = [x["effective"] for k, x, *_ in ev if k == "define_evidence"]
    dates.extend(
        x["since"][:7] + "-01"
        for x in relationships.values()
        if x["status"] != "external"
    )
    if dates:
        for p in months(max(day(a), day(min(dates))), day(b)):
            require(
                assess(db, uid, c, rows, ev, p, "all", relationships)["ready"],
                "Evidence incomplete or unreviewed: " + p,
            )


def run(db, uid, role, email, name, m, s):
    c = m.company
    ev = events(db, uid, c)
    relationships = banks.register(
        banks.scan(db, uid, c, s["seed"], isinstance(m, banks.Resolve)), ev
    )
    if isinstance(m, banks.Resolve):
        return banks.resolve(db, uid, role, email, m, s, relationships, ev)
    rows = s["rows"]

    @lru_cache(maxsize=None)
    def check(p, scope):
        return assess(db, uid, c, rows, ev, p, scope, relationships)

    if isinstance(m, History):
        return dict(
            collection_reviews=collection_reviews(ev),
            reconsider=reconsider(ev, check, s),
            items=[
                dict(action=k, data=x, actor=a, created=t)
                for k, x, a, t in ev[m.offset : m.offset + 50]
            ],
            next_offset=m.offset + 50 if len(ev) > m.offset + 50 else None,
        )
    if isinstance(m, banks.Register):
        return dict(
            company=c,
            revision=s["revision"],
            items=list(relationships.values()),
            reconsider=reconsider(ev, check, s),
        )

    if isinstance(m, Check) and not isinstance(m, Review):
        return {scope: check(m.period, scope) for scope in ["payment", "all"]}
    writer(role)
    if isinstance(m, (Reminder, CollectionReview)):
        claim = next(
            (
                x
                for k, x, *_ in ev
                if k == "register_receivable" and x["document_id"] == m.document_id
            ),
            None,
        )
        require(claim, "Unknown receivable")
        review = collection_reviews(ev).get(m.document_id, {})
        if isinstance(m, CollectionReview):
            require(m.version == review.get("version", 0), "Refresh collection review")
            require(len(m.reason.strip()) >= 5, "Explain the collection assumption")
            if m.decision == "release":
                require(
                    review.get("decision") == "challenge"
                    and m.source
                    and m.source != m.document_id,
                    "Open challenge and independent supporting document required",
                )
            result = m.model_dump()
            if m.source:
                doc = db.execute(
                    "SELECT digest FROM orbita_sources WHERE owner=? AND company=? AND source=?",
                    (uid, c, m.source),
                ).fetchone()
                require(doc, "Missing supporting document")
                result["digest"] = doc[0]
            result["version"] += 1
            db.execute(
                "INSERT INTO orbita_evidence(owner,company,kind,payload,actor) VALUES(?,?,?,?,?)",
                (uid, c, name, json.dumps(result), email),
            )
            return result
        cut = day(m.as_of)
        start = day(claim["issued"])
        require(cut >= start, "Before issue")
        balance = sum(
            r[4] for r in rows if r[2] == claim["account"] and r[0] <= m.as_of
        )
        if claim.get("item_id"):
            item = s["meta"]["outstanding"][claim["item_id"]]
            balance = item["amount"] - sum(
                amount
                for link in s["meta"].get("links_by_voucher", {}).values()
                if link["date"] <= m.as_of
                for key, amount in link["parts"]
                if key == claim["item_id"]
            )
        blocked = [p for p in months(start, cut) if not check(p, "payment")["ready"]]
        status = (
            "settled"
            if balance == 0
            else (
                "not_due"
                if cut <= day(claim["due"])
                else "hold" if blocked or not 0 < balance <= claim["cents"] else "draft"
            )
        )
        # A challenge suspends the action independently of bank coverage.
        # Neither an account balance nor a coverage check establishes collection rights.
        if review.get("decision") == "challenge":
            status = "hold"
        result = dict(
            status=status,
            collection_version=review.get("version", 0),
            collection_review=review or None,
            basis="Ledger residual and declared payment scope only. No finding of non-payment or entitlement to collect.",
            ledger_cents=balance,
            unverified_months=blocked,
            as_of=m.as_of,
            document_id=m.document_id,
        )
        if status == "draft":
            result["reviews"] = {
                p: check(p, "payment")["fingerprint"] for p in months(start, cut)
            }
            result["draft"] = (
                f"Si richiede verifica del saldo della fattura {m.document_id}, EUR {balance//100},{balance%100:02d}."
            )
    else:
        result = m.model_dump()
        if isinstance(m, Review):
            current = check(m.period, m.scope)
            require(
                current["fingerprint"] == m.fingerprint and m.reason.strip(),
                "Refresh evidence",
            )
            require(
                current["complete"] or m.conclusion == "unresolved", "Missing evidence"
            )
            if m.scope == "all" and m.conclusion == "verified":
                require(check(m.period, "payment")["ready"], "Review payments first")
        else:
            require(role == "admin", "Admin required")
            if isinstance(m, Withdraw):
                require(
                    m.reason.strip()
                    and any(
                        k == "cover_document" and x["document_id"] == m.document_id
                        for k, x, *_ in ev
                    ),
                    "Unknown coverage",
                )
            elif isinstance(m, Plan):
                require(
                    day(m.effective).day == 1 and "payment" in m.streams.values(),
                    "Payment channels required",
                )
                require(
                    not any(k == name and x != result for k, x, *_ in ev),
                    "Plan already defined",
                )
            else:
                doc = db.execute(
                    "SELECT stamp,digest FROM orbita_sources WHERE owner=? AND company=? AND source=?",
                    (uid, c, m.document_id),
                ).fetchone()
                require(doc, "Missing source")
                result["digest"] = doc[1]
                if isinstance(m, Coverage):
                    for item in relationships.values():
                        if item["code"] == m.stream:
                            require(
                                m.document_id in item["documents"]
                                and m.start >= item["since"],
                                "Wrong bank evidence or start date",
                            )
                    require(
                        day(m.start) <= day(m.end)
                        and (
                            any(
                                k == "define_evidence" and m.stream in x["streams"]
                                for k, x, *_ in ev
                            )
                            or any(
                                i["code"] == m.stream for i in relationships.values()
                            )
                        ),
                        "Invalid coverage",
                    )
                    require(
                        not any(
                            k == name
                            and x["document_id"] == m.document_id
                            and x != result
                            for k, x, *_ in ev
                        ),
                        "Conflicting coverage",
                    )
                else:
                    from .orbita_registry import decisions

                    history = decisions(db, uid, c, m.document_id)
                    require(
                        history
                        and (history[-1].get("posted") or history[-1].get("entries"))
                        and day(doc[0]) <= day(m.due),
                        "Posted invoice required",
                    )
                    result["issued"] = doc[0]
                    require(
                        not any(
                            k == name
                            and (
                                (
                                    x["account"] == m.account
                                    and (
                                        not m.item_id
                                        or not x.get("item_id")
                                        or x["item_id"] == m.item_id
                                    )
                                )
                                or x["document_id"] == m.document_id
                            )
                            and x != result
                            for k, x, *_ in ev
                        ),
                        "Dedicated account required",
                    )
                    if m.item_id:
                        item = s["meta"].get("outstanding", {}).get(m.item_id)
                        require(
                            item
                            and item["code"] == m.account
                            and item["amount"] == m.cents
                            and item["date"] == doc[0]
                            and item["due"] == m.due
                            and item["voucher"] in history[-1].get("vouchers", []),
                            "Invoice and open item differ",
                        )
                    else:
                        lines = [r for r in rows if r[2] == m.account]
                        require(
                            len(lines) == 1
                            and lines[0][4] == m.cents
                            and lines[0][0] + "|" + str(lines[0][1])
                            == history[-1]["ref"],
                            "Dedicated invoice account required",
                        )
            if any(k == name and x == result for k, x, *_ in ev):
                return result
    db.execute(
        "INSERT INTO orbita_evidence(owner,company,kind,payload,actor) VALUES(?,?,?,?,?)",
        (uid, c, name, json.dumps(result), email),
    )
    return result


def reconsider(ev, check, s):
    """Re-evaluate old approvals against current facts without rewriting their history."""
    from .orbita_periods import fiscal

    cfg = s["meta"].get("ledger", {})
    closed = s["meta"].get("closed", [])
    claims = {}
    latest = {}
    reviews = collection_reviews(ev)
    drafts = {}
    for k, x, *_ in ev:
        if k == "register_receivable":
            claims[x["document_id"]] = x["issued"]
        elif k == "review_evidence":
            latest[x["period"], x["scope"]] = x
        elif k == "prepare_reminder":
            if x["status"] == "draft":
                drafts[x["document_id"], x["as_of"]] = x
    pending = []
    for (p, scope), x in latest.items():
        if x["conclusion"] == "verified" and not check(p, scope)["ready"]:
            pending.append(
                dict(
                    kind="review",
                    period=p,
                    scope=scope,
                    status="recheck",
                    closed=fiscal(cfg, p + "-01") in closed,
                )
            )
    for (key, cut), x in drafts.items():
        if x["status"] != "draft":
            continue
        periods = months(day(claims[key]), day(cut))
        stale = [
            p
            for p in periods
            if not check(p, "payment")["ready"]
            or x.get("reviews", {}).get(p) != check(p, "payment")["fingerprint"]
        ]
        changed = reviews.get(key, {}).get("version", 0) != x.get(
            "collection_version", 0
        )
        if stale or changed:
            pending.append(
                dict(
                    kind="reminder",
                    document_id=key,
                    as_of=cut,
                    status="withdrawn",
                    months=stale,
                    collection_scope_changed=changed,
                )
            )
    return pending
