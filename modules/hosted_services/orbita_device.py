"""Phone approval bridge for Codex's manual OAuth callback. No tokens on the phone."""

import re
import secrets
import time
from html import escape

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import JSONResponse

from . import orbita, orbita_grants as g

router = APIRouter(include_in_schema=False)
TTL = 600
ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


@router.post("/orbita/device/start")
def start(
    email: str = Form(...), challenge: str = Form(...), callback: str = Form(...)
):
    if (
        not g.callback(callback)
        or not re.fullmatch("[A-Za-z0-9_-]{43}", challenge)
        or not 3 <= len(email) <= 254
    ):
        raise HTTPException(400)
    code = "".join(secrets.choice(ALPHABET) for _ in range(12))
    with g.session(True) as db:
        if (
            db.execute("SELECT count(*) FROM play_grants WHERE kind='pair'").fetchone()[
                0
            ]
            >= 300
        ):
            raise HTTPException(429)
        secret = g.issue(
            db,
            "pair",
            None,
            email.lower().strip(),
            g.CLIENT,
            "\n".join([g._hash(code), challenge, callback]),
            TTL,
        )
    return JSONResponse(
        dict(
            user_code="-".join([code[:4], code[4:8], code[8:]]),
            device_code=secret,
            expires_in=TTL,
        ),
        headers=g.HEADERS,
    )


@router.get("/orbita/device")
def device(user=Depends(orbita.require_authenticated_user_for_site)):
    email = orbita.identity(user)
    with g.session(True) as db:
        uid, role = orbita.member(db, email)
        ticket = g.issue(db, "phone", uid, email, g.CLIENT, "", TTL)
    rights = (
        "consultare i conti e registrare scritture simulate"
        if role in ("admin", "accountant")
        else "consultare i conti"
    )
    return g.html(
        "Collega Codex",
        f"""<p>Spazio di {escape(email)}. Codex potrà {rights} nelle tue aziende del laboratorio.</p>
<p>Usa solo il codice della connessione che hai avviato sul tuo computer. Non accettare codici inviati da altre persone.</p>
<form method="post" action="/orbita/device/approve"><input type="hidden" name="ticket" value="{ticket}">
<label>Codice di 12 caratteri<br><input name="code" required maxlength="20" autocomplete="off" autocapitalize="characters" style="font:inherit;padding:12px;width:85%" placeholder="XXXX-XXXX-XXXX"></label>
<p><button>Autorizza Codex</button> <a href="/orbita/companies">Annulla</a></p></form>""",
    )


@router.post("/orbita/device/approve")
async def approve(request: Request, user=Depends(orbita.require_authenticated_user)):
    if request.headers.get("origin") != g.ORIGIN:
        raise HTTPException(403)
    f = await request.form()
    email = orbita.identity(user)
    ticket = str(f.get("ticket", ""))
    code = re.sub("[- ]", "", str(f.get("code", "")).upper().strip())
    with g.session(True) as db:
        uid, _ = orbita.member(db, email)
        consent = g.lookup(db, "phone", ticket)
        if not consent or consent[:2] != (uid, email):
            raise HTTPException(403)
        db.execute("DELETE FROM play_grants WHERE digest=?", (g._hash(ticket),))
        row = db.execute(
            "SELECT digest,binding FROM play_grants WHERE kind='pair' AND email=? AND substr(binding,1,64)=? AND expires>?",
            (email, g._hash(code), int(time.time())),
        ).fetchone()
        if not row:
            return g.html(
                "Codice non valido o scaduto",
                '<a href="/orbita/device">Riprova con il tuo account</a>',
            )
        db.execute(
            "UPDATE play_grants SET uid=?,kind='approved',binding=? WHERE digest=?",
            (uid, row[1].split("\n", 1)[1], row[0]),
        )
    return g.html(
        "Richiesta approvata",
        '<p>Codex completerà il collegamento sul computer.</p><a href="/orbita/companies">Apri le aziende</a>',
    )


@router.post("/orbita/device/poll")
async def poll(request: Request):
    ticket = str((await request.form()).get("device_code", ""))
    with g.session(True) as db:
        if g.lookup(db, "pair", ticket):
            return JSONResponse({"pending": True}, headers=g.HEADERS)
        grant = g.lookup(db, "approved", ticket)
        if not grant or orbita.member(db, grant[1])[0] != grant[0]:
            raise HTTPException(410)
        db.execute("DELETE FROM play_grants WHERE digest=?", (g._hash(ticket),))
        code = g.issue(db, "code", *grant[:3], grant[3], 90)
    return JSONResponse({"code": code}, headers=g.HEADERS)
