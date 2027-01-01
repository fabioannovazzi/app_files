"""Print advisory priorities in JSON for a trusted local Orbita simulation."""

import argparse
from contextlib import redirect_stdout
import json
import os
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("member")
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if not (root / "state.sqlite3").is_file():
        parser.error("Existing simulation required")
    os.chdir(Path(__file__).resolve().parents[2])
    sys.path.insert(0, os.getcwd())
    with redirect_stdout(sys.stderr):
        from modules.hosted_services import (
            orbita,
            orbita_grants,
            orbita_play,
            orbita_work,
        )

        if root == orbita.ROOT.resolve():
            parser.error("Specify an isolated simulation")
        orbita.ROOT = root
        with orbita_grants.session() as db:
            uid, _ = orbita.member(db, args.member.strip().lower())
            decision = orbita_work.triage(
                db, uid, orbita_play.companies(db, uid), orbita_work.work_date(db, uid)
            )
    print(json.dumps(decision, ensure_ascii=False))


if __name__ == "__main__":
    main()
