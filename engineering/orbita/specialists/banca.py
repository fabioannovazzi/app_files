"""Local trusted bank client for a selected simulator copy."""

from __future__ import annotations
import json, sqlite3, sys
from pathlib import Path
from contextlib import closing
import studio
from modules.hosted_services import orbita_bank as bank

__all__ = ["state", "execute"]


def state(root: Path) -> dict:
    with closing(
        sqlite3.connect(
            (root.resolve() / "state.sqlite3").as_uri() + "?mode=ro", uri=True
        )
    ) as db:
        revision, rows = db.execute("select revision,payload from state").fetchone()
        books = db.execute("select metadata from books").fetchone()[0]
        return dict(revision=revision, rows=json.loads(rows), books=json.loads(books))


def execute(root: Path, revision: int, event_id: str, action: str, data: dict) -> dict:
    with closing(
        sqlite3.connect(
            (root.resolve() / "state.sqlite3").as_uri() + "?mode=ro", uri=True
        )
    ) as db:
        actor = db.execute("select email from members where id=1").fetchone()[0]
    return studio.orbita_local.execute(
        root,
        actor,
        dict(
            workspace=1, revision=revision, event_id=event_id, action=action, data=data
        ),
    )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    s = state(root)
    if sys.argv[2] == "statement":
        print(bank.statement(s["books"], s["rows"]))
    else:
        print(
            json.dumps(
                {
                    k: bank.report(s["books"], s["rows"], k)
                    for k in s["books"]["cashbook"]["accounts"]
                },
                ensure_ascii=False,
                indent=2,
            )
        )
