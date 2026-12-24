"""Owner-only accounting simulator. The original dataset stays outside the site."""

import json
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

from modules.auth.dependencies import (
    require_authenticated_user,
    require_authenticated_user_for_site,
)

router = APIRouter(include_in_schema=False)
ROOT = Path.home() / ".local" / "share" / "orbita"
HEADERS = {
    "Cache-Control": "private, no-store",
    "Vary": "Cookie",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "X-Robots-Tag": "noindex, nofollow",
}


def authorize(user):
    if not user or user.email.casefold() != "fabio@mparanza.com":
        raise HTTPException(403)


def connect():
    db = sqlite3.connect(ROOT / "state.sqlite3")
    db.execute(
        "CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY, revision INTEGER, payload TEXT)"
    )
    db.execute("INSERT OR IGNORE INTO state VALUES (1,0,'[]')")
    db.commit()
    return db


def encode(data):
    return json.dumps(data, ensure_ascii=True).replace("<", r"\u003c")


@router.get("/orbita")
def page(user=Depends(require_authenticated_user_for_site)):
    authorize(user)
    with closing(connect()) as db:
        revision, payload = db.execute(
            "SELECT revision,payload FROM state WHERE id=1"
        ).fetchone()
    template = Path(__file__).with_suffix(".html").read_text()
    before, after = template.split("PAYLOAD")
    after = after.replace("REVISION", str(revision)).replace(
        "STATE", encode(json.loads(payload))
    )
    return HTMLResponse(
        before + encode(json.loads((ROOT / "galactic.json").read_text())) + after,
        headers=HEADERS,
    )


def append_draft(rows, data):
    try:
        day, lines = data
        if (
            date.fromisoformat(day).year not in (2031, 2032)
            or len(day) != 10
            or not 2 <= len(lines) <= 100
        ):
            raise ValueError
        accounts = json.loads((ROOT / "galactic.json").read_text())[3]
        serial = 900000 + len(rows)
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


@router.post("/orbita/state")
def update(request: Request, body: dict, user=Depends(require_authenticated_user)):
    authorize(user)
    if (
        request.headers.get("x-orbita") != "1"
        or request.headers.get("origin") != "https://mparanza.com"
    ):
        raise HTTPException(403)
    with closing(connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        rev, payload = db.execute(
            "SELECT revision,payload FROM state WHERE id=1"
        ).fetchone()
        if body.get("revision") != rev:
            raise HTTPException(409)
        rows = json.loads(payload)
        action, data = body.get("action"), body.get("data")
        if action == "draft":
            append_draft(rows, data)
        elif action == "post":
            draft = [r for r in rows if r[1] == data and not r[10]]
            if not draft:
                raise HTTPException(409)
            for row in draft:
                row[10] = True
        elif action == "reset":
            rows = []
        else:
            raise HTTPException(422)
        db.execute(
            "UPDATE state SET revision=?,payload=? WHERE id=1", (rev + 1, encode(rows))
        )
    return JSONResponse({"revision": rev + 1, "rows": rows}, headers=HEADERS)
