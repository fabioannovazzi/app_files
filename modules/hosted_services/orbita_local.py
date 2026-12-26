"""Offline commands for an operator with direct access to a private simulator copy."""

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from . import orbita


def execute(root, actor, command):
    """Actor comes from the trusted local caller. Never expose this as a route."""
    root = Path(root)
    if not (root / "state.sqlite3").is_file() or not command.get("event_id"):
        raise ValueError("Existing workspace and event_id required")
    result = orbita.apply_command(root, actor.strip().lower(), command)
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
