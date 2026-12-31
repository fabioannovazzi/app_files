"""Export a simulation's journal and chart only. Do not export users or client files."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

__all__ = ["export"]


def export(root: Path, dest: Path) -> None:
    seed = json.loads((root / "galactic.json").read_bytes())
    with closing(
        sqlite3.connect(
            (root / "state.sqlite3").resolve().as_uri() + "?mode=ro", uri=True
        )
    ) as db:
        db.execute("BEGIN")
        rev, payload = db.execute(
            "SELECT revision,payload FROM state WHERE id=1"
        ).fetchone()
        books = json.loads(
            db.execute("SELECT metadata FROM books WHERE id=1").fetchone()[0]
        )
    rows = [r[:5] for r in json.loads(payload) if r[10]]
    accounts = dict(seed[3])
    names = dict(seed[1])
    for k, v in books["accounts"].items():
        names[k] = v["name"]
        if v["active"]:
            accounts[k] = v["name"]
        else:
            accounts.pop(k, None)
    if not rows or sum(r[4] for r in rows) or any(r[2] not in names for r in rows):
        raise ValueError("Unbalanced or unmapped simulation")
    data = dict(
        revision=rev,
        rows=rows,
        names=names,
        accounts=accounts,
        closed=books["closed"],
        controls=books["ledger"]["controls"],
    )
    with dest.open("xb") as f:
        f.write(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode())
    print(rev, len(rows), hashlib.sha256(dest.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    export(args.root, args.dest)
