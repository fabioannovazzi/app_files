"""Copy or check the shared evidence package in an independent Orbita runtime."""

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "plugins/_shared/vendor/modules/vera_documents"


def install(runtime: Path, check: bool = False):
    if runtime.resolve() == ROOT:
        raise ValueError("Use a standalone runtime")
    files = {Path("modules/vera_documents") / p.name: p for p in SOURCE.glob("*.py")}
    worker = Path("modules/hosted_services/orbita_document_worker.py")
    files[worker] = ROOT / worker
    for name, source in files.items():
        target = runtime / name
        if not check:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
        if target.read_bytes() != source.read_bytes():
            raise ValueError(str(name))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runtime", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    install(args.runtime, args.check)
