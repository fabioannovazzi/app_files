import json, sys
from pathlib import Path
import studio
from modules.hosted_services import orbita
from contextlib import closing


def init(root):
    root.mkdir()
    names = {
        "B1": "Banca Ambrosia",
        "TER": "Terreno",
        "FAB": "Fabbricato",
        "FAM": "Fondo ammortamento",
        "RPN": "Patrimonio di apertura",
        "UT": "Risultato",
    }
    seed = [
        [],
        names,
        {},
        names,
        {"Cliente": {}, "Fornitore": {}},
        [],
        {
            "retained": True,
            "company": "N26",
            "ledger": {
                "name": "Napoli 1926 S.r.l. · Sezionale immobiliare",
                "first_year": 2032,
                "result": "UT",
                "banks": ["B1"],
                "controls": [],
            },
        },
    ]
    (root / "galactic.json").write_text(json.dumps(seed))
    with closing(orbita.connect(root)) as db, db:
        db.execute("update members set email='studio@example.invalid' where id=1")
    studio.root = root.parent
    studio.esegui(
        0,
        "opening-2032",
        "journal",
        {
            "entries": [
                dict(
                    date="2032-01-01",
                    lines=[
                        [k, "NAV | Apertura sezionale", v]
                        for k, v in [
                            ("TER", 30000000),
                            ("FAB", 120000000),
                            ("FAM", -49500000),
                            ("RPN", -100500000),
                        ]
                    ],
                )
            ]
        },
    )


if __name__ == "__main__":
    init(Path("Apertura/libri"))
