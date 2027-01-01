"""Company-scoped IBAN sightings and dated decisions. No automatic ownership inference."""

import json
import re
from hashlib import sha256
from typing import Literal
from fastapi import HTTPException
from pydantic import Field
from . import orbita_registry as registry
from .orbita_history import require

# Candidate extraction, not payment validation. Fictional or mistyped check
# digits must never hide a possible relationship from the reviewer.
LENGTHS = {
    country: length
    for length, group in {
        15: "NO",
        16: "BE",
        18: "DK FI FO GL NL",
        19: "MK SI",
        20: "AT BA EE KZ LT LU XK",
        21: "CH HR LI LV",
        22: "BG BH CR DE GB GE IE ME RS VA",
        23: "AE GI IL IQ OM SO TL",
        24: "AD CZ ES MD PK RO SA SE SK TN VG",
        25: "AO CV GW MZ PT ST",
        26: "IS TR",
        27: "FR GR IT MC MR SM",
        28: "AL AZ BY CY DO GT HU LB PL SV",
        29: "BR EG PS QA UA",
        30: "JO KW MU",
        31: "MT SC",
        32: "LC",
        33: "RU",
    }.items()
    for country in group.split()
}
START = re.compile(r"(?<![A-Z0-9])([A-Z]{2})[0-9]{2}", re.ASCII)


def extract(text):
    text = text.upper()
    found = set()
    for match in START.finditer(text):
        size = LENGTHS.get(match[1])
        if not size:
            continue
        part = text[match.start() : match.start() + 90]
        candidate = re.match(
            r"[A-Z0-9]{4}(?:[ \t\r\n-]*[A-Z0-9]){%d}(?![A-Z0-9])" % (size - 4), part
        )
        if candidate:
            raw = re.sub("[^A-Z0-9]", "", candidate[0])
            if sum(c.isdigit() for c in raw) >= 6:
                found.add(raw)
    return sorted(found)


class Register(registry.Args):
    pass


class Resolve(registry.Write):
    iban: str = Field(min_length=15, max_length=70)
    decision: Literal["confirm", "external"]
    document_id: registry.Key
    reason: str = Field(min_length=4, max_length=500)
    fingerprint: str
    code: registry.Code | None = None
    name: str = Field(default="", max_length=150)
    opened: str = ""


TOOLS = {
    "get_bank_relationships": (
        Register,
        "Review detected IBANs, source IDs, pending ownership, confirmed bank accounts and past decisions to revisit. Never assume an IBAN belongs to the company.",
    ),
    "resolve_bank_relationship": (
        Resolve,
        "Use the current fingerprint and an original mentioning this IBAN. Confirm documented company ownership with code, name and ISO opening date, or classify a third party as external with a reason. Never infer ownership from a payment instruction alone.",
    ),
}


def setup(db):
    db.execute(
        """CREATE TABLE IF NOT EXISTS orbita_iban_index(
        owner INTEGER,company TEXT,source TEXT,digest TEXT,ibans TEXT,
        PRIMARY KEY(owner,company,source))"""
    )


def remember(db, uid, c, key, digest, values):
    db.execute(
        "INSERT OR IGNORE INTO orbita_iban_index VALUES (?,?,?,?,?)",
        (uid, c, key, digest, json.dumps(values)),
    )


def scan(db, uid, c, seed, write=False):
    # Unindexed originals include archives created before this register.
    rows = db.execute(
        """SELECT s.source,s.stamp,s.digest,i.ibans,
       CASE WHEN i.ibans IS NULL THEN s.title||char(10)||s.content END
       FROM orbita_sources s LEFT JOIN orbita_iban_index i
       ON (s.owner,s.company,s.source,s.digest)=(i.owner,i.company,i.source,i.digest)
       WHERE s.owner=? AND s.company=? ORDER BY s.stamp,s.source""",
        (uid, c),
    )
    hits = {}
    for key, stamp, digest, indexed, content in rows:
        values = extract(content) if indexed is None else json.loads(indexed)
        if write and indexed is None:
            remember(db, uid, c, key, digest, values)
        for iban in values:
            hits.setdefault(iban, {})[key] = dict(date=stamp, digest=digest)
    # Replies are dated for risk assessment by the earliest referenced
    # accounting entry, never by the wall clock of a simulation.
    for ticket, version, body, initial in db.execute(
        """SELECT r.ticket,r.version,r.payload,q.payload
        FROM play_enquiries r JOIN play_enquiries q
        ON (q.owner,q.company,q.seed,q.ticket,q.version)=(r.owner,r.company,r.seed,r.ticket,1)
        WHERE r.owner=? AND r.company=? AND r.seed=? AND r.action='reply'
        ORDER BY r.ticket,r.version""",
        (uid, c, seed),
    ):
        reply = json.loads(body)
        since = min(ref[:10] for ref in json.loads(initial)["refs"])
        for index, text in enumerate([reply["message"], *reply["files"].values()]):
            for iban in extract(text):
                hits.setdefault(iban, {})["reply." + ticket + f".{version}.{index}"] = (
                    dict(
                        date=since,
                        ticket=ticket,
                        version=version,
                        digest=sha256(text.encode()).hexdigest(),
                    )
                )
    return hits


def register(hits, ev):
    last = {x["iban"]: x for k, x, *_ in ev if k == "resolve_bank_relationship"}
    items = {}
    for iban, docs in hits.items():
        fp = sha256(json.dumps([iban, docs], sort_keys=True).encode()).hexdigest()
        decision = last.get(iban, {})
        state = "pending"
        if decision.get("decision") == "confirm":
            state = "confirmed"
        elif decision.get("fingerprint") == fp:
            state = "external"
        items[iban] = dict(
            iban=iban,
            documents=docs,
            fingerprint=fp,
            status=state,
            since=(
                decision["opened"]
                if state == "confirmed"
                else min(x["date"] for x in docs.values())
            ),
            code=decision.get("code"),
            decision=decision,
        )
    return items


def resolve(db, uid, role, email, m, s, items, ev):
    registry.writer(role)
    iban = re.sub(r"[\s-]", "", m.iban.upper())
    data = m.model_dump() | dict(iban=iban)
    for k, x, *_ in ev:
        if k == "resolve_bank_relationship" and x["event_id"] == m.event_id:
            if x != data:
                raise HTTPException(409, "Decision ID already used")
            return dict(revision=s["revision"], replayed=True, iban=iban)
    item = items.get(iban)
    require(
        item and m.document_id in item["documents"] and m.reason.strip(),
        "IBAN evidence required",
    )
    if m.revision != s["revision"] or m.fingerprint != item["fingerprint"]:
        raise HTTPException(409, "Refresh bank register")
    require(item["status"] != "confirmed", "Already registered")
    if m.decision == "confirm":
        registry.orbita_books.day(m.opened)
        require(
            m.code
            and m.name.strip()
            and "ticket" not in item["documents"][m.document_id]
            and m.opened <= item["documents"][m.document_id]["date"],
            "Verify bank and opening date",
        )
        if m.company not in registry.names(db, uid):
            registry.activate(db, uid, email, s)
            s = registry.snapshot(db, uid, m.company)
        cfg = s["meta"]["ledger"]
        require(
            m.code not in {i["code"] for i in items.values()}
            and m.code
            not in [
                cfg["result"],
                *cfg.get("controls", []),
                *cfg.get("mappings", {}).values(),
            ]
            and m.code not in s["income"],
            "Reserved account",
        )
        require(
            m.code not in s["names"]
            or m.code in cfg["banks"]
            or (
                m.code in s["accounts"]
                and s["accounts"][m.code] == m.name
                and not any(r[2] == m.code and r[0] < m.opened for r in s["rows"])
            ),
            "Account already used",
        )
        require(
            all(
                x["streams"].get(m.code, "payment") == "payment"
                for k, x, *_ in ev
                if k == "define_evidence"
            ),
            "Stream conflict",
        )
        name = s["accounts"].get(m.code, m.name)
        command = {
            "code": m.code,
            "name": name,
            "class": "SP",
            "active": True,
            "reason": m.reason,
            "bank_relationship": data,
        }
        receipt = registry.execute(db, uid, role, email, m, "account", command)
        require(not receipt["replayed"], "Event ID already used")
    else:
        require(not (m.code or m.opened or m.name), "Unexpected account details")
        receipt = dict(revision=s["revision"], replayed=False)
    db.execute(
        "INSERT INTO orbita_evidence(owner,company,kind,payload,actor) VALUES(?,?,?,?,?)",
        (uid, m.company, "resolve_bank_relationship", json.dumps(data), email),
    )
    return dict(iban=iban, **receipt)
