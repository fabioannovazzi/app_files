"""Offline commands for an operator with direct access to a private simulator copy."""

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from . import orbita, orbita_xml


def execute(root, actor, command):
    """Actor comes from the trusted local caller. Never expose this as a route."""
    root = Path(root)
    if not (root / "state.sqlite3").is_file() or not command.get("event_id"):
        raise ValueError("Existing workspace and event_id required")
    result = orbita.apply_command(root, actor.strip().lower(), command, offline=True)
    return json.loads(result.body)


def snapshot(root, destination):
    """Create a new self-contained directory. Never overwrite an existing copy."""
    root, destination = Path(root), Path(destination)
    destination.mkdir(mode=0o700)
    raw = (root / "galactic.json").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    with (
        closing(
            sqlite3.connect(
                (root / "state.sqlite3").resolve().as_uri() + "?mode=ro", uri=True
            )
        ) as db,
        closing(sqlite3.connect(destination / "state.sqlite3")) as copy,
    ):
        db.backup(copy)
        if copy.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Inconsistent backup")
        if copy.execute(
            "SELECT 1 FROM sqlite_master WHERE name='workspace_events'"
        ).fetchone():
            if copy.execute(
                "SELECT 1 FROM workspace_events WHERE seed<>?", (digest,)
            ).fetchone():
                raise ValueError("Seed mismatch")
        if raw != (root / "galactic.json").read_bytes():
            raise ValueError("Seed changed during backup")
    (destination / "galactic.json").write_bytes(raw)
    (destination / "manifest.json").write_text(
        json.dumps(
            {
                "seed_sha256": digest,
                "sqlite_sha256": hashlib.sha256(
                    (destination / "state.sqlite3").read_bytes()
                ).hexdigest(),
            }
        )
    )


def register_xml(root, actor, original, sale=False):
    """Trusted operator input from a local file. No command accepts original bytes."""
    source = orbita_xml.parse(original, sale)
    digest = orbita_xml.digest(original)
    with closing(orbita.connect(Path(root))) as db, db:
        db.execute("BEGIN IMMEDIATE")
        uid, role = orbita.member(db, actor.strip().lower())
        orbita_xml.require(role in ("admin", "accountant"))
        db.execute(
            "CREATE TABLE IF NOT EXISTS local_originals(digest TEXT PRIMARY KEY,original BLOB NOT NULL)"
        )
        db.execute(
            "INSERT OR IGNORE INTO local_originals VALUES(?,?)", (digest, original)
        )
        db.execute(
            "INSERT OR IGNORE INTO xml_registry VALUES(?,?,?,?)",
            (uid, sale, orbita_xml.canonical(source), digest),
        )
        orbita_xml.require(
            orbita_xml.verify(db, uid, source, sale, True) == digest,
            "Originale diverso già registrato",
        )
    return source


def xml_cases(root, actor):
    """List the current version sets for a trusted operator, without original bytes."""
    with closing(orbita.connect(Path(root))) as db, db:
        db.execute("BEGIN")
        uid, _ = orbita.member(db, actor.strip().lower())
        seed, _, _ = orbita.workspace_seed(db, uid, Path(root))
        return orbita.read_books(db, uid, seed).get("xml_cases", [])


def register_trade(root, actor, original, buyer, mode="supplier_direct"):
    """Inspect and retain a domestic supplier invoice or credit in the local register."""
    from modules.trade.ledger import retain

    with closing(orbita.connect(Path(root))) as db, db:
        db.execute("BEGIN IMMEDIATE")
        uid, role = orbita.member(db, actor.strip().lower())
        orbita_xml.require(role in ("admin", "accountant"))
        return retain(db, uid, original, buyer, mode)


def match_trade(items, payment):
    """List candidate item IDs. The caller reviews the business evidence."""
    from modules.trade.ledger import suggest

    return suggest(items, payment)
