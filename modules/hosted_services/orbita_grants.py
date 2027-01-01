"""Short-lived OAuth grants for an interactive, loopback-only Codex client."""

from __future__ import annotations

import base64
import hashlib
import re
import secrets
import time
from contextlib import contextmanager, closing
from html import escape
from urllib.parse import urlencode, urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from . import orbita

__all__ = ["router", "session", "authenticate", "RESOURCE", "ORIGIN", "PROTECTED"]
router = APIRouter(include_in_schema=False)
ORIGIN = "https://mparanza.com"
ISSUER = ORIGIN + "/orbita/oauth"
RESOURCE = ORIGIN + "/orbita/mcp"
PROTECTED = ORIGIN + "/orbita/resource"
SCOPE = "orbita"
CLIENT = "orbita-codex"
HEADERS = orbita.HEADERS | {
    # A no-referrer form POST can send Origin: null, failing our same-origin check.
    "Referrer-Policy": "same-origin",
    "Content-Security-Policy": "default-src 'none'; img-src 'self'; font-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'",
}


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


@contextmanager
def session(write=False, root=None):
    with (
        closing(orbita.connect(root) if root is not None else orbita.connect()) as db,
        db,
    ):
        db.execute(
            """CREATE TABLE IF NOT EXISTS play_entries(
          uid INTEGER,company TEXT,event_id TEXT,revision INTEGER,intent TEXT,receipt TEXT,
          seed TEXT,rows_json TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP,
          PRIMARY KEY(uid,company,event_id),UNIQUE(uid,company,revision))"""
        )
        db.execute(
            """CREATE TABLE IF NOT EXISTS play_grants(
          digest TEXT PRIMARY KEY,kind TEXT,uid INTEGER,email TEXT,client TEXT,
          binding TEXT,expires INTEGER)"""
        )
        db.execute(
            """CREATE TABLE IF NOT EXISTS play_decisions(
            uid INTEGER, period TEXT, source TEXT, payload TEXT NOT NULL,
            PRIMARY KEY(uid,period,source))"""
        )
        db.execute(
            """CREATE TABLE IF NOT EXISTS play_operations(
            uid INTEGER,company TEXT,seed TEXT,ref TEXT,version INTEGER,
            payload TEXT NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(uid,company,seed,ref,version))"""
        )
        db.execute(
            """CREATE TABLE IF NOT EXISTS play_chapters(
            uid INTEGER, chapter TEXT,version INTEGER,payload TEXT NOT NULL,
            seeds TEXT NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(uid,chapter,version))"""
        )
        db.execute(
            """CREATE TABLE IF NOT EXISTS play_contracts(
            uid INTEGER, company TEXT, code TEXT, version INTEGER, payload TEXT NOT NULL,
            created TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(uid,company,code,version))"""
        )
        from .orbita_enquiries import DDL

        db.execute(DDL)
        from .orbita_registry import setup

        setup(db)
        from . import orbita_evidence

        orbita_evidence.setup(db)
        from . import orbita_work

        orbita_work.setup(db)
        from . import orbita_archive

        orbita_archive.setup(db)
        from . import orbita_calculations

        orbita_calculations.setup(db)
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        if write:
            db.execute("DELETE FROM play_grants WHERE expires<=?", (int(time.time()),))
        yield db


def issue(db, kind, uid, email, client, binding, seconds):
    ticket = secrets.token_urlsafe(40)
    db.execute(
        "INSERT INTO play_grants VALUES(?,?,?,?,?,?,?)",
        (_hash(ticket), kind, uid, email, client, binding, int(time.time()) + seconds),
    )
    return ticket


def lookup(db, kind, ticket):
    return db.execute(
        "SELECT uid,email,client,binding FROM play_grants WHERE digest=? AND kind=? AND expires>?",
        (_hash(ticket), kind, int(time.time())),
    ).fetchone()


def authenticate(db, request):
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    grant = lookup(db, "access", token) if scheme.lower() == "bearer" else None
    if not grant or grant[3] != RESOURCE or orbita.member(db, grant[1])[0] != grant[0]:
        raise HTTPException(
            401,
            "Connect Orbita",
            headers={
                "WWW-Authenticate": f'Bearer resource_metadata="{PROTECTED}", scope="{SCOPE}"',
                "Cache-Control": "no-store",
            },
        )
    request.state.orbita_connection = _hash(token)
    return grant[1]


@router.get("/orbita/resource")
@router.get("/.well-known/oauth-protected-resource/orbita/mcp")
def resource():
    return dict(
        resource=RESOURCE,
        authorization_servers=[ISSUER],
        scopes_supported=[SCOPE],
        bearer_methods_supported=["header"],
    )


@router.get("/.well-known/oauth-authorization-server/orbita/oauth")
@router.get("/orbita/oauth/.well-known/oauth-authorization-server")
@router.get("/orbita/oauth/.well-known/openid-configuration")
def discovery():
    return dict(
        issuer=ISSUER,
        authorization_endpoint=ISSUER + "/authorize",
        token_endpoint=ISSUER + "/token",
        registration_endpoint=ISSUER + "/register",
        response_types_supported=["code"],
        grant_types_supported=["authorization_code", "refresh_token"],
        token_endpoint_auth_methods_supported=["none"],
        code_challenge_methods_supported=["S256"],
        scopes_supported=[SCOPE],
    )


def callback(uri):
    try:
        url = urlsplit(uri)
        return (
            url.hostname in ("127.0.0.1", "localhost", "::1")
            and url.scheme == "http"
            and url.port
            and 1024 <= url.port <= 65535
            and not any((url.username, url.password, url.query, url.fragment))
            and re.fullmatch(
                r"http://(?:127\.0\.0\.1|localhost|\[::1\]):[0-9]+/callback(?:/[A-Za-z0-9_-]{8,128})?",
                uri,
            )
        )
    except ValueError:
        return False


def callback_key(uri):
    # RFC 8252 permits ephemeral loopback ports. Keep the host and path exact.
    parsed = urlsplit(uri)
    return parsed.hostname + "|" + parsed.path


@router.post("/orbita/oauth/register")
def register(body: dict):
    """Register one public native client. No login, membership or access is granted."""
    uris = body.get("redirect_uris")
    if not (
        isinstance(uris, list)
        and len(uris) == 1
        and isinstance(uris[0], str)
        and callback(uris[0])
    ):
        return JSONResponse({"error": "invalid_redirect_uri"}, 400, headers=HEADERS)
    fixed = dict(
        application_type="native",
        token_endpoint_auth_method="none",
        grant_types=["authorization_code", "refresh_token"],
        response_types=["code"],
        scope=SCOPE,
    )
    if any(body.get(k, v) != v for k, v in fixed.items()):
        return JSONResponse({"error": "invalid_client_metadata"}, 400, headers=HEADERS)
    with session(True) as db:
        if (
            db.execute(
                "SELECT COUNT(*) FROM play_grants WHERE kind='native'"
            ).fetchone()[0]
            >= 10000
        ):
            raise HTTPException(429)
        client = issue(
            db, "native", None, None, CLIENT, callback_key(uris[0]), 30 * 86400
        )
    return JSONResponse(
        dict(
            client_id=client,
            client_id_issued_at=int(time.time()),
            redirect_uris=uris,
            **fixed,
        ),
        201,
        headers=HEADERS,
    )


def html(title, body):
    return HTMLResponse(
        f"""<!doctype html><html lang="it"><meta charset="utf-8"><meta name="referrer" content="same-origin"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<link rel="stylesheet" href="/static/css/orbita-brand.css?v=4">
    <style>body{{font:18px/1.55 var(--orbita-font);max-width:620px;color:var(--ink);margin:10vh auto;padding:20px}}button{{font:inherit;padding:12px 20px;background:var(--blue);color:white;border:none;border-radius:6px;cursor:pointer}}a{{color:var(--blue)}}small{{color:var(--blue)}}</style>
    <a class="orbita-brand" href="/orbita/play">Orbita</a><h1>{title}</h1>{body}</html>""",
        headers=HEADERS,
    )


@router.get("/orbita/oauth/authorize")
def authorize(
    request: Request, user=Depends(orbita.require_authenticated_user_for_site)
):
    q = request.query_params
    uri = q.get("redirect_uri", "")
    state = q.get("state", "")
    challenge = q.get("code_challenge", "")
    client = q.get("client_id", "")
    if not (
        bool(client)
        and q.get("response_type") == "code"
        and callback(uri)
        and q.get("code_challenge_method") == "S256"
        and re.fullmatch("[A-Za-z0-9_-]{43}", challenge)
        and 0 < len(state) <= 512
        and q.get("resource", RESOURCE) == RESOURCE
        and q.get("scope", "") in ("", SCOPE)
    ):
        raise HTTPException(400, "Connessione non valida. Riparti da Codex.")
    email = orbita.identity(user)
    with session(True) as db:
        if client != CLIENT:
            registration = lookup(db, "native", client)
            if not registration or registration[3] != callback_key(uri):
                raise HTTPException(400, "Registrazione non valida. Ricollega Codex.")
        uid, role = orbita.member(db, email)
        ticket = issue(
            db,
            "consent",
            uid,
            email,
            client,
            "\n".join([challenge, uri, urlencode({"state": state})]),
            600,
        )
    rights = (
        "consultare i conti e registrare scritture di prova"
        if role in ("admin", "accountant")
        else "consultare i conti in sola lettura"
    )
    return html(
        "Collega Codex a Orbita",
        f"""<p>Spazio di {escape(email)}. Il programma locale potrà {rights} nelle tue aziende simulate. Nessun invio fiscale.</p>
    <p>Continua solo se hai appena avviato il collegamento da Codex su questo computer. Il nome del programma non è verificato. Destinazione locale <code>{escape(uri)}</code>.</p>
    <form method="post" action="/orbita/oauth/allow"><input type="hidden" name="ticket" value="{ticket}"><button>Autorizza Codex</button> <a href="/orbita/companies">Annulla</a></form>""",
    )


@router.post("/orbita/oauth/allow")
async def allow(request: Request, user=Depends(orbita.require_authenticated_user)):
    if request.headers.get("origin") != ORIGIN:
        raise HTTPException(403)
    ticket = str((await request.form()).get("ticket", ""))
    with session(True) as db:
        grant = lookup(db, "consent", ticket)
        if (
            not grant
            or grant[1] != orbita.identity(user)
            or grant[0] != orbita.member(db, grant[1])[0]
        ):
            raise HTTPException(403)
        db.execute("DELETE FROM play_grants WHERE digest=?", (_hash(ticket),))
        challenge, uri, state = grant[3].split("\n")
        code = issue(db, "code", *grant[:3], challenge + "\n" + uri, 90)
    return RedirectResponse(
        uri + "?" + state + "&" + urlencode({"code": code}),
        status_code=303,
        headers=HEADERS,
    )


@router.post("/orbita/oauth/token")
async def exchange(request: Request):
    f = await request.form()
    bad = JSONResponse({"error": "invalid_grant"}, status_code=400, headers=HEADERS)
    if f.get("resource", RESOURCE) != RESOURCE or not f.get("client_id"):
        return bad
    with session(True) as db:
        if f.get("grant_type") == "authorization_code":
            ticket = str(f.get("code", ""))
            grant = lookup(db, "code", ticket)
            verifier = str(f.get("code_verifier", ""))
            if not grant or not re.fullmatch(r"[a-zA-Z0-9._~-]{43,128}", verifier):
                return bad
            ch, uri = grant[3].split("\n")
            actual = (
                base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
                .decode()
                .rstrip("=")
            )
            if uri != f.get("redirect_uri") or not secrets.compare_digest(actual, ch):
                return bad
        elif f.get("grant_type") == "refresh_token":
            ticket = str(f.get("refresh_token", ""))
            grant = lookup(db, "refresh", ticket)
            if not grant or grant[3] != RESOURCE:
                return bad
        else:
            return bad
        if grant[2] != f.get("client_id") or orbita.member(db, grant[1])[0] != grant[0]:
            return bad
        db.execute("DELETE FROM play_grants WHERE digest=?", (_hash(ticket),))
        access = issue(db, "access", *grant[:3], RESOURCE, 3600)
        refresh = issue(db, "refresh", *grant[:3], RESOURCE, 30 * 86400)
        return JSONResponse(
            dict(
                access_token=access,
                refresh_token=refresh,
                expires_in=3600,
                token_type="Bearer",
                scope=SCOPE,
            ),
            headers=HEADERS,
        )


@router.post("/orbita/oauth/disconnect")
def disconnect(request: Request, user=Depends(orbita.require_authenticated_user)):
    if request.headers.get("origin") != ORIGIN:
        raise HTTPException(403)
    with session(True) as db:
        uid, _ = orbita.member(db, orbita.identity(user))
        db.execute("DELETE FROM play_grants WHERE uid=?", (uid,))
    return RedirectResponse("/orbita/companies", status_code=303, headers=HEADERS)
