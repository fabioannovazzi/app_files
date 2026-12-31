"""Self-service access to synthetic Orbita books with the site's verified identity."""

import json, io, zipfile
from typing import Literal
import secrets
import time
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response, HTMLResponse, RedirectResponse, JSONResponse
from jinja2 import Environment, FileSystemLoader

from . import orbita as o, orbita_grants as g, orbita_play as play

router = APIRouter(include_in_schema=False)
templates = Environment(loader=FileSystemLoader(Path(__file__).parent), autoescape=True)


def euro(value):
    return f"{value/100:,.2f}".translate(str.maketrans(",.", ".,")) + " €"


def display(value):
    if type(value) is int:
        return euro(value)
    return value


def progress(db, uid):
    connected = bool(
        db.execute(
            "SELECT 1 FROM play_grants WHERE uid=? AND kind IN ('access','refresh') AND expires>? LIMIT 1",
            (uid, int(time.time())),
        ).fetchone()
    )
    case = play.case_status(db, uid)
    return dict(
        connected=connected,
        reviewed=len(case),
        posted=sum(x["action"] == "post" for x in case.values()),
        questions=sum(x["action"] == "question" for x in case.values()),
    )


@router.get("/orbita/play/documents.zip")
def download(user=Depends(o.require_authenticated_user)):
    with g.session() as db:
        o.member(db, o.identity(user))
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("LEGGIMI.txt", play.BRIEF + " Importi in centesimi di euro.")
        for key, doc in play.DOCS.items():
            archive.writestr(
                key + ".json", json.dumps(doc, ensure_ascii=False, indent=2)
            )
    return Response(
        data.getvalue(),
        media_type="application/zip",
        headers=g.HEADERS
        | {"Content-Disposition": "attachment; filename=Napoli-1926-2032-09.zip"},
    )


@router.get("/orbita/play/status")
def status(user=Depends(o.require_authenticated_user)):
    with g.session() as db:
        uid, _ = o.member(db, o.identity(user))
        return JSONResponse(progress(db, uid), headers=g.HEADERS)


@router.post("/orbita/play/join")
def join(
    request: Request,
    user=Depends(o.require_authenticated_user),
    mode: Literal["esplora", "prova", "sperimenta"] = "esplora",
):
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
    return RedirectResponse(
        "/orbita/play?mode=" + mode, status_code=303, headers=g.HEADERS
    )


@router.get("/orbita/play")
def playground(
    mode: Literal["esplora", "prova", "sperimenta"] = "esplora",
    user=Depends(o.maybe_current_user),
):
    nonce = secrets.token_urlsafe(24)
    ctx = dict(
        nonce=nonce,
        mode=mode,
        total=len(play.DOCS),
        display=display,
        euro=euro,
        server_url=g.RESOURCE,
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
                if mode == "prova":
                    ctx["case"] = play.documents(db, row[0], list(play.DOCS))
                    ctx["names"] = play.snapshot(db, row[0], "napoli")["names"]
            elif row:
                ctx["disabled"] = True
    headers = g.HEADERS | {
        "Content-Security-Policy": f"default-src 'none'; img-src 'self'; font-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'nonce-{nonce}'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    }
    return HTMLResponse(
        templates.get_template("orbita_playground.html").render(**ctx), headers=headers
    )
