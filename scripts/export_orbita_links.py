"""Extract only synthetic settlement references from a matching Napoli simulation."""

import hashlib
import json
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path


def export(db_path, seed_path):
    data = seed_path.read_bytes()
    seed = json.loads(data)
    with sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        rev, payload, metadata = db.execute(
            "SELECT revision,payload,metadata FROM state JOIN books USING(id) WHERE id=1"
        ).fetchone()
    if (
        rev != seed["revision"]
        or [r[:5] for r in json.loads(payload) if r[10]] != seed["rows"]
    ):
        raise ValueError("Journal does not match")
    meta = json.loads(metadata)
    payments = defaultdict(list)
    for voucher, link in meta["links_by_voucher"].items():
        for key, amount in link["parts"]:
            payments[key].append([voucher, amount])
    items = []
    for key, item in meta["outstanding"].items():
        if item["code"] not in ("DF", "PO", "DL"):
            continue
        items.append(
            [
                item["voucher"],
                item["code"],
                item["amount"],
                item.get("due"),
                item.get("document_no"),
                payments[key],
                item["remaining"],
            ]
        )
    carried = [
        [
            year,
            site,
            no,
            k,
            annual["items"][index][3],
            annual["items"][index][-1],
            payments[f"annual/{year}/{index}"],
        ]
        for year, annual in meta["annual"].items()
        for index, (k, site, no, *_) in enumerate(annual["items"])
        if k in ("PO", "DL", "DF")
    ]
    return dict(carried=carried, seed=hashlib.sha256(data).hexdigest(), items=items)


if __name__ == "__main__":
    print(
        json.dumps(export(Path(sys.argv[1]), Path(sys.argv[2])), separators=(",", ":"))
    )
