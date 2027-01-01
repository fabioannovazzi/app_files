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
    seeds = {
        name: (root / name).read_bytes()
        for name in ("galactic.json", "napoli.json")
        if (root / name).exists()
    }
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in seeds.items()}
    digest = hashes.get("galactic.json")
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
            from .orbita_registry import workspace

            expected = {}
            if copy.execute(
                "SELECT 1 FROM sqlite_master WHERE name='orbita_companies'"
            ).fetchone():
                for rowid, seed in copy.execute("SELECT id,seed FROM orbita_companies"):
                    expected[workspace(rowid)] = hashlib.sha256(
                        seed.encode()
                    ).hexdigest()
                    cfg = json.loads(seed)[6]["ledger"]
                    if (
                        cfg.get("template")
                        and hashes.get(cfg["template"] + ".json") != cfg["origin"]
                    ):
                        raise ValueError("Seed mismatch")
            for wid, checksum in copy.execute(
                "SELECT DISTINCT workspace,seed FROM workspace_events"
            ):
                if checksum != expected.get(wid, digest):
                    raise ValueError("Seed mismatch")
    for name, raw in seeds.items():
        if raw != (root / name).read_bytes():
            raise ValueError("Seed changed during backup")
        (destination / name).write_bytes(raw)
    (destination / "manifest.json").write_text(
        json.dumps(
            {
                "seed_sha256": digest,
                "templates": hashes,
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


def call(root, actor, tool, arguments):
    """Same tool catalogue and transaction semantics as MCP, without HTTP."""
    from . import orbita_grants, orbita_play

    root = Path(root)
    if tool not in orbita_play.TOOLS:
        raise ValueError("Unknown accounting tool")
    with orbita_grants.session(write=True, root=root) as db:
        return orbita_play.run(db, actor.strip().lower(), tool, arguments, root=root)


def initialize(root, owner):
    """Create a new local-only workspace for a trusted operator, never adopt existing data."""
    root = Path(root)
    owner = owner.strip().lower()
    if not owner or "@" not in owner:
        raise ValueError("Owner email required")
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    with (root / "state.sqlite3").open("xb"):
        pass
    with closing(orbita.connect(root)) as db, db:
        db.execute("UPDATE members SET email=? WHERE id=1", (owner,))
