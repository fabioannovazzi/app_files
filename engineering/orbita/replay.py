"""Check only pinned synthetic books. Do not open any real workspace."""

import csv, hashlib, io, json, sys, tempfile, zipfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from modules.hosted_services import (
    orbita,
    orbita_play as play,
    orbita_grants as grants,
    orbita_reports as reports,
)
from modules.hosted_services.orbita_balances import project, income_accounts

VAULT = Path.home() / "Library/Application Support/OrbitaFactory/archive-v1.zip"
MANIFEST = "8a96049b0cb8be0db2ada2ae3e5eb9481845ea783f4d44cccabc95b93b6271a4"


def ledger(rows, count, entries):
    sums = Counter()
    for d, v, _, _, amount, *_ in rows:
        assert type(amount) == int
        sums[d, v] += amount
    assert len(rows) == count and len(sums) == entries and not any(sums.values())


def replay(z):
    manifest = z.read("manifest.json")
    assert hashlib.sha256(manifest).hexdigest() == MANIFEST
    hashes = json.loads(manifest)
    assert len(hashes) == 734 and len(z.namelist()) == 735
    for name, digest in hashes.items():
        assert hashlib.sha256(z.read(name)).hexdigest() == digest
    for name in ["napoli.json", "galactic.json"]:
        (orbita.ROOT / name).write_bytes(z.read(name))
    with grants.session(True) as db:
        db.execute(
            "INSERT INTO members(id,email,role,active) VALUES(2,'replay@example.org','accountant',1)"
        )
        db.execute("INSERT INTO state VALUES(2,0,'[]')")
        gal = play.snapshot(db, 2, "galactic")
        ledger(gal["rows"], 4970, 1698)
        assert sum(max(0, x[4]) for x in gal["rows"]) == 25439003571
        for year in range(2026, 2032):
            assert sum(project(gal, str(year)).balances.values()) == 0
        s = play.snapshot(db, 2, "napoli")
        ledger(s["rows"], 23992, 7210)
        for case, expected, correct in [
            ("", 17511984, 17511984),
            ("audit31/", 14884052, 17511984),
            ("auditB/", 17601984, 17929119),
        ]:
            rows = json.loads(z.read(case + "napoli.json"))["rows"]
            b = dict(s, rows=rows, full_rows=rows)
            assert (
                reports.workspace(b, {}, {}, "ce", "2031", "", "", "", "", 1, "", "")[
                    "result"
                ]
                == expected
            )
            if case:
                keys = json.loads(z.read(case + "key.json"))
                assert len(keys) == 9
                for voucher, _, clean, bad in keys:
                    assert [r for r in rows if r[1] == voucher] == bad
                    rows = [r for r in rows if r[1] != voucher] + clean
                if case == "audit31/":
                    rows = [r for r in rows if r[1] != "2031-01855B"]
                balances = project(dict(b, rows=rows), "2031").balances
                assert -sum(balances.get(k, 0) for k in income_accounts(b)) == correct
        assert play.sources(s) == json.loads(z.read("september/documents.json"))
        rev = s["revision"]
        decisions = list(
            csv.reader(
                io.StringIO(z.read("september/decisions.csv").decode("utf-8-sig")),
                delimiter=";",
            )
        )[1:]
        assert {a[0] for a in decisions} == set(play.DOCS) and len(decisions) == 31
        for key, _, action, actual, _, status, reason, target, posted in decisions:
            assert (
                status == "OK"
                and actual == action
                and json.loads(target) == json.loads(posted)
            )
            args = dict(
                company="napoli",
                document_id=key,
                revision=rev,
                action=action,
                reason=reason,
                lines=[dict(account=k, cents=v) for k, v in json.loads(target).items()],
            )
            rev = play.run(db, "replay@example.org", "record_document", args)[
                "revision"
            ]
            assert play.run(db, "replay@example.org", "record_document", args)[
                "replayed"
            ]
    with grants.session() as db:
        final = play.snapshot(db, 2, "napoli")
        assert final["rows"][:23992] == s["rows"]
        rows = final["rows"][23992:]
        ledger(rows, 81, 27)
        assert sum(max(r[4], 0) for r in rows) == 72927257
        snap = play.documents(db, 2)
        assert (
            snap["bank_B1_cents"] == 46586528
            and snap["inventory_closing_cents"] == 816900
        )
        assert snap["inventory_difference_cents"] == snap["bank_difference_cents"] == 0
        assert play.snapshot(db, 2, "galactic")["rows"] == gal["rows"]
    print(
        "Archive v1 verified. Both companies, two blind audits and September replay passed."
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(VAULT) as z:
        orbita.ROOT = Path(tmp)
        replay(z)
