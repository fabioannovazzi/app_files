"""One pinned decision per release. The web service has no deployment authority."""

import hashlib
import html
from modules.auth.dependencies import maybe_current_user
import json
import os
import secrets
import time
from pathlib import Path
from urllib.parse import quote

from fastapi import Form, APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

app = APIRouter(include_in_schema=False)
ORIGIN = "https://mparanza.com"
PATH = "/orbita/release"
STATE = Path.home() / ".local/share/mparanza-release"
MANIFEST = STATE / "request.json"

headers = {
    "Cache-Control": "private, no-store",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "X-Robots-Tag": "noindex, nofollow",
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'",
}


def identity(request):
    user = maybe_current_user(request)
    return user.email.strip().lower() if user else None


def fingerprint(raw):
    return hashlib.sha256(raw).hexdigest()


def review(request, rid):
    if request.headers.get("host") != "mparanza.com":
        raise HTTPException(404)
    if not MANIFEST.is_file():
        raise HTTPException(404)
    raw = MANIFEST.read_bytes()
    m = json.loads(raw)
    if rid != m["id"]:
        raise HTTPException(404)
    actor = identity(request)
    if actor and (actor != m["owner"] or actor != "fabio@mparanza.com"):
        raise HTTPException(403)
    return m, fingerprint(raw), actor


@app.get(PATH)
def page(request: Request, rid: str):
    m, digest, actor = review(request, rid)
    if not actor:
        return RedirectResponse(
            "/auth/page?redirect=" + quote(PATH + "?rid=" + rid, safe=""),
            303,
            headers=headers,
        )
    receipt = STATE / rid
    if receipt.exists():
        action = json.loads(receipt.read_text())["action"]
        message = (
            "Respinta" if action == "reject" else "Approvata. In attesa del rilascio."
        )
        status = STATE / (rid + ".status")
        if action == "approve" and status.exists():
            message = status.read_text().strip()
        block = f"<strong>{html.escape(message)}</strong>"
    elif time.time() >= m["expires"]:
        block = "<strong>Richiesta scaduta.</strong>"
    else:
        block = f"""<form method="post" action="{PATH}?rid={rid}">
        <input type="hidden" name="digest" value="{digest}">
        <button name="decision" value="approve">Approva il rilascio</button>
        <button name="decision" value="reject">Rifiuta</button></form>"""
    esc = html.escape
    return HTMLResponse(
        f"""<!doctype html><html lang="it"><meta charset=utf-8>
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Orbita · Rilascio</title>
    <style>body{{margin:32px auto;padding:0 22px;max-width:550px;font:17px/1.5 system-ui;color:#102b56}}
    b{{font-size:24px}}h1{{line-height:1.13}}p{{color:#354e68}}small,code{{display:block;overflow-wrap:anywhere;font-size:13px}}
    section{{border-top:1px solid #ccd8e2;padding:16px 0}}button,strong{{display:block;background:#063873;color:white;width:100%;font:600 17px system-ui;border:0;border-radius:8px;padding:15px;margin:10px 0;box-sizing:border-box}}button+button{{background:#eef3fa;color:#133567}}</style>
    <b>Orbita</b><small>{esc(actor)}</small><h1>{esc(m["title"])}</h1><p>{esc(m["scope"])}</p>
    <section>{esc(m["passed"])}<p style="color:#863c06">{esc(m["risks"])}</p></section>
    <section><small>Versione attuale</small><code>{esc(m["previous"])}</code>
    <small>Nuova versione</small><code>{esc(m["sha"])}</code>
    <small>Scadenza {time.strftime("%d/%m/%Y %H:%M UTC",time.gmtime(m["expires"]))}</small></section>
    {block}</html>""",
        headers=headers,
    )


@app.post(PATH)
def decide(
    request: Request, rid: str, decision: str = Form(...), digest: str = Form(...)
):
    if request.headers.get("origin") != ORIGIN:
        raise HTTPException(403)
    m, expected, actor = review(request, rid)
    if not actor or not secrets.compare_digest(digest.encode(), expected.encode()):
        raise HTTPException(403)
    if decision not in ("approve", "reject"):
        raise HTTPException(422)
    now = int(time.time())
    if now >= m["expires"]:
        raise HTTPException(410)
    receipt = dict(
        action=decision,
        actor=actor,
        at=now,
        digest=expected,
        previous=m["previous"],
        sha=m["sha"],
        id=rid,
    )
    tmp = STATE / secrets.token_hex(18)
    with tmp.open("x") as f:
        json.dump(receipt, f)
        f.flush()
        os.fsync(f.fileno())
    try:
        os.link(tmp, STATE / rid)
    except FileExistsError:
        raise HTTPException(409) from None
    finally:
        tmp.unlink()
    return RedirectResponse(PATH + "?rid=" + rid, 303, headers=headers)
