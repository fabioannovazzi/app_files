"""Synchronise a trusted local operator's document folder with the local ledger."""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from modules.hosted_services.orbita_archive import sync_folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("email")
    parser.add_argument("company")
    parser.add_argument("--date", help="Filing date YYYY-MM-DD, defaults to today")
    parser.add_argument("--watch", action="store_true", help="Repeat every 30 seconds")
    args = parser.parse_args()
    if not (args.root / "state.sqlite3").is_file():
        parser.error("Existing workspace required")
    while True:
        folder, results = sync_folder(args.root, args.email, args.company, args.date)
        print(folder, flush=True)
        for row in results:
            if not row["duplicate"]:
                print(row["document_id"], row["extraction"], flush=True)
        if not args.watch:
            break
        time.sleep(30)


if __name__ == "__main__":
    main()
