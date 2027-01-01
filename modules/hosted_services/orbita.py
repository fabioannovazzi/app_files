"""Member-scoped accounting simulator. The original dataset stays outside the site."""

import hashlib
import json
import re
import sqlite3
from contextlib import closing
from datetime import date
from html import escape
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

from modules.auth.api import _enforce_email_policy, _validate_email_address
from modules.auth.config import get_auth_config
from modules.auth.dependencies import (
    maybe_current_user,
    require_authenticated_user,
    require_authenticated_user_for_site,
)
from modules.hosted_services.orbita_balances import galactic_openings
from modules.hosted_services import orbita_xml, orbita_continuity, orbita_history
from modules.hosted_services.orbita_books import (
    ACCRUALS,
    FUNDS,
    VAT,
    locked_exceptions,
    operate,
    reconcile,
    tax_register,
    writable,
)
from modules.notifications.resend_client import send_email

router = APIRouter(include_in_schema=False)
ROOT = Path.home() / ".local" / "share" / "orbita"
HEADERS = {
    "Cache-Control": "private, no-store",
    "Vary": "Cookie",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "X-Robots-Tag": "noindex, nofollow",
}


ADMIN = "fabio@mparanza.com"
ROLES = {"admin": "Amministratore", "accountant": "Contabile", "reviewer": "Revisore"}


def identity(user):
    if not user:
        raise HTTPException(403)
    return user.email.strip().lower()


def admin(user):
    if identity(user) != ADMIN:
        raise HTTPException(403)


def member(db, email):
    row = db.execute(
        "SELECT id,role FROM members WHERE email=? AND active=1", (email,)
    ).fetchone()
    if not row:
        raise HTTPException(
            403, "Accesso ad Automazione contabile non attivo per questo indirizzo."
        )
    return row


def same_site(request):
    if (
        request.headers.get("x-orbita") != "1"
        or request.headers.get("origin") != "https://mparanza.com"
    ):
        raise HTTPException(403)


def connect(root=None):
    db = sqlite3.connect((root or ROOT) / "state.sqlite3")
    db.execute(
        "CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY, revision INTEGER, payload TEXT)"
    )
    db.execute("INSERT OR IGNORE INTO state VALUES (1,0,'[]')")
    db.execute(
        "CREATE TABLE IF NOT EXISTS members (id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, role TEXT NOT NULL, active INTEGER NOT NULL, first_visit TEXT)"
    )
    # Existing installations store the administrator's transactions at id 1.
    db.execute(
        "INSERT OR IGNORE INTO members(id,email,role,active) VALUES(1,?,'admin',1)",
        (ADMIN,),
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS books (id INTEGER PRIMARY KEY, metadata TEXT NOT NULL)"
    )
    db.execute(
        """CREATE TABLE IF NOT EXISTS workspace_events (
        workspace INTEGER, revision INTEGER, event_id TEXT, intent TEXT,
        action TEXT, actor TEXT, reason TEXT, seed TEXT, highwater INTEGER,
        recorded TEXT DEFAULT CURRENT_TIMESTAMP, command TEXT,
        PRIMARY KEY(workspace, revision), UNIQUE(workspace, event_id))"""
    )
    db.execute(
        """CREATE TABLE IF NOT EXISTS xml_registry(workspace INTEGER,sale INTEGER,declaration TEXT,digest TEXT,PRIMARY KEY(workspace,sale,declaration))"""
    )
    db.execute(
        """CREATE TABLE IF NOT EXISTS xml_reviews(workspace INTEGER,voucher TEXT,fingerprint TEXT,PRIMARY KEY(workspace,voucher))"""
    )
    db.commit()
    return db


def workspace_seed(db, uid, root=None):
    raw = ((root or ROOT) / "galactic.json").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    previous = db.execute(
        "SELECT seed,highwater FROM workspace_events WHERE workspace=? ORDER BY revision DESC LIMIT 1",
        (uid,),
    ).fetchone()
    if previous and previous[0] != digest:
        raise HTTPException(
            409, "Archivio di origine cambiato. Ripristina la versione associata."
        )
    return json.loads(raw), digest, previous[1] if previous else 899999


def read_books(db, uid, seed=None):
    record = db.execute("SELECT metadata FROM books WHERE id=?", (uid,)).fetchone()
    metadata = json.loads(record[0]) if record else {}
    state = db.execute("SELECT payload FROM state WHERE id=?", (uid,)).fetchone()
    cases = orbita_xml.review_cases(
        db,
        uid,
        json.loads(state[0]) if state else [],
        metadata,
        seed[6] if seed and len(seed) > 6 else {},
    )
    metadata.pop("xml_cases", None)
    if cases:
        metadata["xml_cases"] = cases
    if seed:
        orbita_history.configure(seed, metadata)
        orbita_continuity.chart(seed, metadata)
    return metadata


def encode(data):
    return json.dumps(data, ensure_ascii=True).replace("<", r"\u003c")


@router.get("/orbita/access")
def access(user=Depends(maybe_current_user)):
    if not user:
        return JSONResponse({"signedIn": False, "allowed": False}, headers=HEADERS)
    with closing(connect()) as db:
        active = db.execute(
            "SELECT 1 FROM members WHERE email=? AND active=1", (identity(user),)
        ).fetchone()
    return JSONResponse({"signedIn": True, "allowed": bool(active)}, headers=HEADERS)


def guide_code():
    return Path(__file__).with_name("orbita_guide.js").read_text()


@router.get("/vera/automazione-contabile")
@router.get("/orbita")
def landing(user=Depends(require_authenticated_user_for_site)):
    email = identity(user)
    with closing(connect()) as db, db:
        uid, role = member(db, email)
        db.execute(
            "UPDATE members SET first_visit=CURRENT_TIMESTAMP WHERE id=? AND first_visit IS NULL",
            (uid,),
        )
    html = Path(__file__).with_name("orbita_start.html").read_text()
    return HTMLResponse(
        html.replace(
            "ADMIN_LINK",
            ('<a href="/orbita/users">Gestisci utenti</a>' if email == ADMIN else ""),
        )
        .replace("READ_ONLY", encode(role == "reviewer"))
        .replace("GUIDE_CODE", guide_code())
        .replace("USER_LABEL", escape(email) + " · " + ROLES[role]),
        headers=HEADERS,
    )


@router.get("/vera/automazione-contabile/lab")
@router.get("/orbita/lab")
@router.get("/vera/automazione-contabile/galactic")
@router.get("/orbita/galactic")
def page(request: Request, user=Depends(require_authenticated_user_for_site)):
    practice = request.url.path.endswith("/lab")

    email = identity(user)
    with closing(connect()) as db, db:
        uid, role = member(db, email)
        db.execute(
            "UPDATE members SET first_visit=CURRENT_TIMESTAMP WHERE id=? AND first_visit IS NULL",
            (uid,),
        )
        if practice:
            # Member IDs are positive. Negative keys isolate the training ledger and metadata.
            uid = -uid
            db.execute("INSERT OR IGNORE INTO state VALUES(?,0,'[]')", (uid,))
        revision, payload = db.execute(
            "SELECT revision,payload FROM state WHERE id=?", (uid,)
        ).fetchone()
        seed, _, _ = workspace_seed(db, uid)
        metadata = read_books(db, uid, seed)
    template = Path(__file__).with_suffix(".html").read_text()
    before, after = template.split("PAYLOAD")
    before = before.replace(
        "LAB_PANEL", '<section id="training"></section>' if practice else ""
    )
    after = after.replace("GUIDE_CODE", guide_code() if practice else "").replace(
        "STATE_URL", "/orbita/lab/state" if practice else "/orbita/state"
    )
    before = before.replace(
        "ADMIN_LINK",
        ('<a href="/orbita/users">Gestisci utenti</a>' if email == ADMIN else ""),
    ).replace("USER_LABEL", escape(email) + " · " + ROLES[role])
    after = after.replace("READ_ONLY", encode(role == "reviewer")).replace(
        "WORKSPACE_ID", str(uid)
    )
    after = after.replace(
        "IS_RETAINED",
        encode(not practice and len(seed) > 6 and seed[6].get("retained") is True),
    )
    after = after.replace("REVISION", str(revision)).replace(
        "STATE", encode(json.loads(payload))
    )
    before = before.replace(
        "YEAR_OPENINGS", encode(galactic_openings(seed, json.loads(payload))), 1
    )
    before = before.replace("BOOKS_DATA", encode(metadata), 1)
    return HTMLResponse(
        before + encode(seed[:6]) + after,
        headers=HEADERS,
    )


def append_local(rows, data, accounts, floor):
    return append_draft(rows, data, accounts, floor, local=True)


def append_draft(rows, data, accounts=None, floor=899999, *, local=False):
    try:
        day, lines = data
        if (
            date.fromisoformat(day).isoformat() != day
            or len(day) != 10
            or not 2 <= len(lines) <= 100
        ):
            raise ValueError
        if accounts is None:
            accounts = json.loads((ROOT / "galactic.json").read_text())[3]
        serial = max([floor] + [r[6] for r in rows]) + 1
        if not local and len(rows) + len(lines) > 10000:
            raise ValueError
        if sum(v for c, note, v in lines) != 0:
            raise ValueError
        for i, (c, note, v) in enumerate(lines):
            if (
                (not local and (c in ACCRUALS.values() or c in VAT or c in FUNDS))
                or c not in accounts
                or not isinstance(note, str)
                or not note.strip()
                or len(note) > 500
                or type(v) is not int
                or not 0 < abs(v) < 10**12
            ):
                raise ValueError
            rows.append(
                [
                    day,
                    f"LAB{serial}",
                    c,
                    note,
                    v,
                    "",
                    serial + i,
                    "Prima nota di prova",
                    "",
                    "",
                    False,
                ]
            )
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        raise HTTPException(422, "Registrazione non valida") from exc


@router.get("/orbita/reconciliation/{year}")
def checks(year: int, user=Depends(require_authenticated_user)):
    with closing(connect()) as db, db:
        db.execute("BEGIN")
        uid, _ = member(db, identity(user))
        seed, _, _ = workspace_seed(db, uid)
        revision, payload = db.execute(
            "SELECT revision,payload FROM state WHERE id=?", (uid,)
        ).fetchone()
        rows = json.loads(payload)
        meta = read_books(db, uid, seed)
        profile = seed[6] if len(seed) > 6 else {}
        report = reconcile(seed[0], rows, meta, year, profile)
        report["locked_exceptions"] = locked_exceptions(seed[0], rows, meta, profile)
        return JSONResponse(dict(revision=revision, **report), headers=HEADERS)


@router.post("/orbita/lab/state")
@router.post("/orbita/state")
def update(request: Request, body: dict, user=Depends(require_authenticated_user)):
    email = identity(user)
    same_site(request)
    return apply_command(ROOT, email, body, request.url.path == "/orbita/lab/state")


def apply_command(root, email, body, practice=False, *, offline=False):
    with closing(connect(root)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        uid, role = member(db, email)
        if practice:
            uid = -uid
            db.execute("INSERT OR IGNORE INTO state VALUES(?,0,'[]')", (uid,))
        if role not in ("admin", "accountant") or body.get("workspace") != uid:
            raise HTTPException(403)
        rev, payload = db.execute(
            "SELECT revision,payload FROM state WHERE id=?", (uid,)
        ).fetchone()
        seed, digest, floor = workspace_seed(db, uid, root)
        return execute_transaction(
            db,
            uid,
            email,
            body,
            rev,
            payload,
            seed,
            digest,
            floor,
            practice=practice,
            offline=offline,
        )


def execute_transaction(
    db,
    uid,
    email,
    body,
    rev,
    payload,
    seed,
    digest,
    floor,
    *,
    practice=False,
    offline=False,
):
    """Caller resolves membership and ledger identity inside its write transaction."""
    retained = uid > 0 and len(seed) > 6 and seed[6].get("retained") is True
    metadata = read_books(db, uid, seed)
    rows = json.loads(payload)
    action, data = body.get("action"), body.get("data")
    params = data if isinstance(data, dict) else {}
    key = body.get("event_id", params.get("event_id"))
    # A committed receipt describes a past write. A later XML dispute
    # must appear in the current response, not invalidate that receipt.
    previous = None
    intent = None
    if key is not None:
        if (
            not isinstance(key, str)
            or not 1 <= len(key.strip()) <= 128
            or params.get("event_id", key) != key
        ):
            raise HTTPException(422)
        key = key.strip()
        values = (
            {k: v for k, v in params.items() if k != "event_id"}
            if isinstance(data, dict)
            else data
        )
        intent = hashlib.sha256(
            json.dumps([action, values], sort_keys=True).encode()
        ).hexdigest()
        previous = db.execute(
            "SELECT intent, revision FROM workspace_events WHERE workspace=? AND event_id=?",
            (uid, key),
        ).fetchone()
        if previous and previous[0] != intent:
            raise HTTPException(409, "Identificativo già usato per un’altra operazione")
    if not previous and body.get("revision") != rev:
        raise HTTPException(409)
    if (
        action == "close"
        and not previous
        and type(params.get("year")) is int
        and 1000 <= params["year"] <= 9998
    ):
        from .orbita_evidence import guard_close

        guard_close(
            db,
            uid,
            params["year"],
            metadata.get("ledger", {}),
            [r for r in rows if r[10]],
            digest,
        )
    if retained and (
        action == "reset"
        or (action == "close" and isinstance(data, dict) and data.get("exercise"))
    ):
        raise HTTPException(
            422, "Archivio conservato: operazione di prova non disponibile"
        )
    if retained and action == "split":
        instruction = params.get("instruction")
        if (
            not isinstance(instruction, dict)
            or not instruction.get("reference")
            or instruction.get("parts") != params.get("parts")
        ):
            raise HTTPException(422, "Controlla le istruzioni di pagamento")
    evidence = None
    if retained or offline:
        if action == "invoice" and "xml" in params:
            evidence = orbita_xml.verify(
                db, uid, params["xml"], params.get("side") == "sale", offline
            )
            if not previous:
                orbita_xml.check_choice(metadata, evidence)
        if action == "post" and isinstance(data, str):
            lines = [r for r in rows if r[1] == data]
            review = db.execute(
                "SELECT fingerprint FROM xml_reviews WHERE workspace=? AND voucher=?",
                (uid, data),
            ).fetchone()
            if review or any(len(r) > 11 and "xml" in r[11] for r in lines):
                orbita_xml.require(
                    review and review[0] == orbita_xml.fingerprint(lines),
                    "Verifica di nuovo la bozza XML",
                )
                info = lines[0][11]
                if not previous:
                    orbita_xml.check_choice(metadata, info["evidence"])
                orbita_xml.require(
                    info["evidence"]
                    == orbita_xml.verify(
                        db,
                        uid,
                        info["source"],
                        lines[0][2]
                        == metadata.get("ledger", {})
                        .get("mappings", {})
                        .get("customer", "2310"),
                        offline,
                    )
                )
    if action == "trade_invoice":
        if not offline or not retained or not metadata.get("ledger"):
            raise HTTPException(403)
        from modules.trade.ledger import original

        try:
            checked = original(
                db, uid, params["digest"], params.get("mode", "supplier_direct")
            )
        except (KeyError, ValueError) as exc:
            raise HTTPException(422, str(exc)) from exc
        data = dict(params, checked=checked)
    # Exact retries still require intact original bytes and voucher evidence.
    if previous:
        return JSONResponse(
            dict(
                revision=rev,
                rows=rows,
                books=metadata,
                openings=galactic_openings(seed, rows),
            ),
            headers={**HEADERS, "X-Orbita-Applied-Revision": str(previous[1])},
        )
    reason = params.get("reason", "")
    if not isinstance(reason, str) or len(reason) > 500:
        raise HTTPException(422)
    if (
        uid > 0
        and (action == "reopen" or (action == "reset" and metadata.get("closed")))
        and not reason.strip()
    ):
        raise HTTPException(422, "Specifica il motivo della modifica")
    floor = max([floor] + [r[6] for r in rows])
    if action in orbita_continuity.ACTIONS:
        if not offline or not retained or not metadata.get("ledger"):
            raise HTTPException(403)
        try:
            orbita_continuity.apply(
                seed,
                rows,
                metadata,
                action,
                data,
                floor,
                append_local,
                email,
                rev + 1,
            )
        except (ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
            raise HTTPException(422, "Dati contabili non validi") from exc
    elif action in ("import_year", "settle_item"):
        if not offline or not retained or not metadata.get("ledger"):
            raise HTTPException(403)
        handler = (
            orbita_history.import_year
            if action == "import_year"
            else orbita_history.settle
        )
        try:
            if action == "settle_item":
                writable(metadata, data["date"])
            handler(seed, rows, metadata, data, floor, append_local)
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            raise HTTPException(422, "Dati contabili non validi") from exc
    elif action == "resolve_xml":
        if not offline:
            raise HTTPException(403, "Decisione XML solo nella copia locale")
        orbita_xml.adjudicate(db, uid, metadata, params, email)
    elif action == "draft":
        append_draft(
            rows,
            data,
            seed[3],
            floor,
            local=bool(offline and retained and metadata.get("ledger")),
        )
        writable(metadata, rows[-1][0])
    elif action in ("post", "discard"):
        draft = [r for r in rows if r[1] == data and not r[10]]
        if not draft:
            raise HTTPException(409)
        writable(metadata, draft[0][0])
        if action == "discard":
            rows = [r for r in rows if r[1] != data]
        else:
            if any(
                len(r) > 11 and "xml" in r[11] and not r[11].get("source")
                for r in draft
            ):
                raise HTTPException(422, "Reimporta XML con dettaglio e identificativi")
            if draft[0][7].startswith("Fattura"):
                errors = []
                tax_register(
                    draft, lambda *issue: errors.append(issue), metadata.get("ledger")
                )
                if errors:
                    raise HTTPException(422, "Controlla i conti IVA della bozza")
            for row in draft:
                row[10] = True
    elif action == "reset":
        rows = []
        metadata = {}
    else:
        if action == "reverse":
            orbita_continuity.guard(metadata, params.get("target"))
        operate(
            seed[:6] if practice else seed,
            rows,
            metadata,
            action,
            data,
            floor=floor,
        )
    if evidence:
        lines = [r for r in rows if r[1] == rows[-1][1]]
        for line in lines:
            line[11]["evidence"] = evidence
        db.execute(
            "INSERT INTO xml_reviews VALUES(?,?,?)",
            (uid, lines[0][1], orbita_xml.fingerprint(lines)),
        )
    db.execute(
        """INSERT INTO workspace_events
        (workspace,revision,event_id,intent,action,actor,reason,seed,highwater,command)
        VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (
            uid,
            rev + 1,
            key,
            intent,
            action,
            email,
            reason.strip(),
            digest,
            max([floor] + [r[6] for r in rows]),
            (
                encode(params if action == "trade_invoice" else data)
                if retained
                else None
            ),
        ),
    )
    if metadata.get("xml_cases") or action in ("post", "invoice"):
        cases = orbita_xml.review_cases(
            db, uid, rows, metadata, seed[6] if len(seed) > 6 else {}
        )
        if action in ("post", "invoice"):
            ref = data if action == "post" else rows[-1][1]
            for case in cases:
                if ref in case["vouchers"]:
                    orbita_xml.require(
                        case["selected"] and not case["excluded"],
                        "Registrazione in conflitto con originale XML",
                    )
        if cases:
            metadata["xml_cases"] = cases
        else:
            metadata.pop("xml_cases", None)
    db.execute(
        "INSERT OR REPLACE INTO books VALUES (?,?)",
        (uid, encode({k: v for k, v in metadata.items() if k != "xml_cases"})),
    )
    db.execute(
        "UPDATE state SET revision=?,payload=? WHERE id=?",
        (rev + 1, encode(rows), uid),
    )
    return JSONResponse(
        {
            "revision": rev + 1,
            "rows": rows,
            "books": metadata,
            "openings": galactic_openings(seed, rows),
        },
        headers=HEADERS,
    )


@router.get("/vera/automazione-contabile/users")
@router.get("/orbita/users")
def users(user=Depends(require_authenticated_user_for_site)):
    admin(user)
    return HTMLResponse(
        Path(__file__)
        .with_name("orbita_users.html")
        .read_text()
        .replace("USER_LABEL", escape(identity(user))),
        headers=HEADERS,
    )


@router.get("/orbita/members")
def members(user=Depends(require_authenticated_user)):
    admin(user)
    with closing(connect()) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            "SELECT email,role,active,first_visit FROM members WHERE id<>1 ORDER BY id DESC"
        )
        return JSONResponse([dict(row) for row in rows], headers=HEADERS)


@router.post("/orbita/members")
def manage(request: Request, body: dict, user=Depends(require_authenticated_user)):
    admin(user)
    same_site(request)
    action, role, email = body.get("action"), body.get("role"), body.get("email")
    if not isinstance(email, str) or len(email) > 254:
        raise HTTPException(422, "Indirizzo non valido")
    email = _validate_email_address(email)
    if email == ADMIN or not re.fullmatch(r"[a-z0-9._%+'-]+@[a-z0-9.-]+", email):
        raise HTTPException(422, "Indirizzo non valido o riservato")
    if action in ("invite", "resend", "restore"):
        config = get_auth_config()
        _enforce_email_policy(email, config.allowed_domains, config.allowed_emails)
    if action in ("invite", "role") and role not in ("accountant", "reviewer"):
        raise HTTPException(422, "Ruolo non valido")
    with closing(connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT id,active FROM members WHERE email=?", (email,)
        ).fetchone()
        if action == "invite":
            if row:
                raise HTTPException(
                    409, "Indirizzo già presente. Usa Reinvia o Riattiva."
                )
            uid = db.execute(
                "INSERT INTO members(email,role,active) VALUES(?,?,1)", (email, role)
            ).lastrowid
            db.execute("INSERT INTO state VALUES(?,0,'[]')", (uid,))
        elif not row:
            raise HTTPException(404)
        elif action == "role":
            db.execute("UPDATE members SET role=? WHERE id=?", (role, row[0]))
        elif action in ("revoke", "restore"):
            db.execute(
                "UPDATE members SET active=? WHERE id=?", (action == "restore", row[0])
            )
        elif action != "resend" or not row[1]:
            raise HTTPException(422)
    if action in ("invite", "resend"):
        try:
            sent = send_email(
                email,
                "Invito a Orbita · Automazione contabile con Vera",
                "Fabio ti ha invitato a provare Vera nel simulatore contabile Orbita. Apri https://mparanza.com/orbita e accedi con questo indirizzo email. Troverai una copia personale di Galactic Apple Factory per le tue prove. Le tue operazioni restano separate da quelle degli altri utenti.",
                cta_label="Apri Orbita",
                cta_url="https://mparanza.com/orbita",
            )
        except Exception:
            sent = False
        if not sent:
            return JSONResponse(
                {
                    "message": "Accesso attivo. Invio email non confermato. Usa Reinvia o condividi il link."
                },
                status_code=502,
                headers=HEADERS,
            )
    return JSONResponse(
        {
            "message": (
                "Invito inviato."
                if action in ("invite", "resend")
                else "Accesso aggiornato."
            )
        },
        headers=HEADERS,
    )
