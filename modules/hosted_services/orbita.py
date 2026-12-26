"""Invitation-only accounting simulator. The original dataset stays outside the site."""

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
from modules.hosted_services.orbita_books import operate, writable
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


def connect():
    db = sqlite3.connect(ROOT / "state.sqlite3")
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
    db.commit()
    return db


def read_books(db, uid):
    record = db.execute("SELECT metadata FROM books WHERE id=?", (uid,)).fetchone()
    return json.loads(record[0]) if record else {}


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
            (
                '<a href="/vera/automazione-contabile/users">Gestisci utenti</a>'
                if email == ADMIN
                else ""
            ),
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
        metadata = read_books(db, uid)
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
        (
            '<a href="/vera/automazione-contabile/users">Gestisci utenti</a>'
            if email == ADMIN
            else ""
        ),
    ).replace("USER_LABEL", escape(email) + " · " + ROLES[role])
    after = after.replace("READ_ONLY", encode(role == "reviewer")).replace(
        "WORKSPACE_ID", str(uid)
    )
    after = after.replace("REVISION", str(revision)).replace(
        "STATE", encode(json.loads(payload))
    )
    before = before.replace("BOOKS_DATA", encode(metadata), 1)
    return HTMLResponse(
        before + encode(json.loads((ROOT / "galactic.json").read_text())) + after,
        headers=HEADERS,
    )


def append_draft(rows, data):
    try:
        day, lines = data
        if (
            date.fromisoformat(day).year not in (2031, 2032, 2033)
            or len(day) != 10
            or not 2 <= len(lines) <= 100
        ):
            raise ValueError
        accounts = json.loads((ROOT / "galactic.json").read_text())[3]
        serial = max([899999] + [r[6] for r in rows]) + 1
        if len(rows) + len(lines) > 10000:
            raise ValueError
        if sum(v for c, note, v in lines) != 0:
            raise ValueError
        for i, (c, note, v) in enumerate(lines):
            if (
                c not in accounts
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


@router.post("/orbita/lab/state")
@router.post("/orbita/state")
def update(request: Request, body: dict, user=Depends(require_authenticated_user)):
    email = identity(user)
    same_site(request)
    with closing(connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        uid, role = member(db, email)
        if request.url.path == "/orbita/lab/state":
            uid = -uid
            db.execute("INSERT OR IGNORE INTO state VALUES(?,0,'[]')", (uid,))
        if role not in ("admin", "accountant") or body.get("workspace") != uid:
            raise HTTPException(403)
        rev, payload = db.execute(
            "SELECT revision,payload FROM state WHERE id=?", (uid,)
        ).fetchone()
        if body.get("revision") != rev:
            raise HTTPException(409)
        metadata = read_books(db, uid)
        rows = json.loads(payload)
        action, data = body.get("action"), body.get("data")
        if action == "draft":
            append_draft(rows, data)
            writable(metadata, rows[-1][0])
        elif action in ("post", "discard"):
            draft = [r for r in rows if r[1] == data and not r[10]]
            if not draft:
                raise HTTPException(409)
            writable(metadata, draft[0][0])
            if action == "discard":
                rows = [r for r in rows if r[1] != data]
            else:
                for row in draft:
                    row[10] = True
        elif action == "reset":
            rows = []
            metadata = {}
        else:
            operate(
                json.loads((ROOT / "galactic.json").read_text()),
                rows,
                metadata,
                action,
                data,
            )
        db.execute("INSERT OR REPLACE INTO books VALUES (?,?)", (uid, encode(metadata)))
        db.execute(
            "UPDATE state SET revision=?,payload=? WHERE id=?",
            (rev + 1, encode(rows), uid),
        )
    return JSONResponse(
        {"revision": rev + 1, "rows": rows, "books": metadata}, headers=HEADERS
    )


@router.get("/vera/automazione-contabile/users")
@router.get("/orbita/users")
def users(user=Depends(require_authenticated_user_for_site)):
    admin(user)
    return HTMLResponse(
        Path(__file__).with_name("orbita_users.html").read_text(), headers=HEADERS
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
                "Vera · Automazione contabile · Galactic Apple Factory",
                "Fabio ti ha invitato a provare l’automazione contabile con Vera. Apri https://mparanza.com/vera/automazione-contabile e accedi con questo indirizzo email. Troverai una copia personale di Galactic Apple Factory per le tue prove. Le tue operazioni restano separate da quelle degli altri utenti.",
                cta_label="Apri Vera · Automazione contabile",
                cta_url="https://mparanza.com/vera/automazione-contabile",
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
