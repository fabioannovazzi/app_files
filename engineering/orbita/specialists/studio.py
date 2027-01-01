from pathlib import Path
import sys, json, sqlite3

root = Path(__file__).resolve().parent
from modules.hosted_services import orbita_local


from modules.hosted_services.orbita_balances import galactic_openings


def stato():
    db = sqlite3.connect((root / "libri/state.sqlite3").as_uri() + "?mode=ro", uri=True)
    rev, rows = db.execute("SELECT revision,payload FROM state WHERE id=1").fetchone()
    books = db.execute("SELECT metadata FROM books WHERE id=1").fetchone()[0]
    db.close()
    seed = json.loads((root / "libri/galactic.json").read_text())
    from modules.hosted_services.orbita_continuity import chart

    chart(seed, json.loads(books))
    return dict(
        revision=rev,
        rows=json.loads(rows),
        books=json.loads(books),
        openings=galactic_openings(seed, json.loads(rows)),
    )


def esegui(revision, event_id, action, data):
    return orbita_local.execute(
        root / "libri",
        "studio@example.invalid",
        dict(
            workspace=1, revision=revision, event_id=event_id, action=action, data=data
        ),
    )


def prospetto(comune, anno):
    from modules.hosted_services.orbita_imu import statement

    return statement(stato()["books"], comune, anno)
