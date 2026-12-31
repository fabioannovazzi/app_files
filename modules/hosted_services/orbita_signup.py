"""Self-service access to synthetic Orbita books with the site's verified identity."""

import json
import secrets
import time
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from jinja2 import Environment, FileSystemLoader

from . import orbita as o, orbita_grants as g, orbita_play as play

router = APIRouter(include_in_schema=False)
templates = Environment(loader=FileSystemLoader(Path(__file__).parent), autoescape=True)
EVENT = "orbita-prima-scrittura-01"


def progress(db, uid):
    connected = bool(
        db.execute(
            "SELECT 1 FROM play_grants WHERE uid=? AND client=? AND kind IN ('access','refresh') AND expires>? LIMIT 1",
            (uid, g.CLIENT, int(time.time())),
        ).fetchone()
    )
    row = db.execute(
        "SELECT receipt FROM play_entries WHERE uid=? AND company='napoli' AND event_id=?",
        (uid, EVENT),
    ).fetchone()
    return dict(
        connected=connected, voucher=json.loads(row[0])["voucher"] if row else None
    )


@router.get("/orbita/play/status")
def status(user=Depends(o.require_authenticated_user)):
    with g.session() as db:
        uid, _ = o.member(db, o.identity(user))
        return JSONResponse(progress(db, uid), headers=g.HEADERS)


@router.post("/orbita/play/join")
def join(request: Request, user=Depends(o.require_authenticated_user)):
    if request.headers.get("origin") != g.ORIGIN:
        raise HTTPException(403)
    email = o._validate_email_address(o.identity(user))
    config = o.get_auth_config()
    o._enforce_email_policy(email, config.allowed_domains, config.allowed_emails)
    with g.session(True) as db:
        if not all((o.ROOT / (k + ".json")).is_file() for k in ("galactic", "napoli")):
            raise HTTPException(503, "Aziende in preparazione")
        db.execute(
            "INSERT INTO members(email,role,active,first_visit) VALUES(?,'accountant',1,CURRENT_TIMESTAMP) ON CONFLICT(email) DO NOTHING",
            (email,),
        )
        uid, _ = o.member(db, email)
        db.execute("INSERT OR IGNORE INTO state VALUES(?,0,'[]')", (uid,))
    return RedirectResponse("/orbita/play", status_code=303, headers=g.HEADERS)


@router.get("/orbita/play")
def playground(user=Depends(o.maybe_current_user)):
    nonce = secrets.token_urlsafe(24)
    ctx = dict(
        nonce=nonce,
        event=EVENT,
        command=f"codex mcp add orbita --url {g.RESOURCE} --oauth-client-id {g.CLIENT} --oauth-resource {g.RESOURCE}",
    )
    if user:
        email = o.identity(user)
        ctx["email"] = email
        with g.session() as db:
            row = db.execute(
                "SELECT id,role,active FROM members WHERE email=?", (email,)
            ).fetchone()
            if row and row[2]:
                ctx.update(
                    progress(db, row[0]),
                    role=row[1],
                    companies=play.run(db, email, "list_companies", {})["companies"],
                )
            elif row:
                ctx["disabled"] = True
    headers = g.HEADERS | {
        "Content-Security-Policy": f"default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-{nonce}'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    }
    return HTMLResponse(
        templates.get_template("orbita_playground.html").render(**ctx), headers=headers
    )
