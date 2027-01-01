"""Run the recovered regression suites on disposable copies of pinned ledgers."""

import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

VAULT = (
    Path.home()
    / "Library/Application Support/OrbitaFactory/phase1-20261231-233053/phase1-private.zip"
)
SHA = "350d55f42a940279d53eddcb208a0fc5d3d275919e357616755195c9f268d77e"
ROOT = Path(__file__).resolve().parents[2]
TESTS = ROOT / "engineering/orbita/specialists"


def run():
    archive = Path(os.getenv("ORBITA_SPECIALIST_ARCHIVE", str(VAULT)))
    with archive.open("rb") as f, tempfile.TemporaryDirectory() as work:
        if hashlib.sha256(f.read()).hexdigest() != SHA:
            raise ValueError("Unexpected Orbita recovery archive")
        (Path(work) / "static").symlink_to(ROOT / "static", target_is_directory=True)
        with ZipFile(f) as z:
            (Path(work) / "sample.xml").write_bytes(
                z.read("contabilita.QPoAhpMr/runtime/Documenti/Allegato_sollecito.xml")
            )
            for name in z.namelist():
                for prefix, paths in [
                    (
                        "banktests.MSyYst6o/",
                        ("Base/", "Giugno/", "Documenti/", "azioni.json"),
                    ),
                    ("recon.jkDFOR/napoli/banche/", ("Fonti/", "Inizio/")),
                ]:
                    rel = name.removeprefix(prefix)
                    if (
                        name != rel
                        and rel.startswith(paths)
                        and ".." not in Path(rel).parts
                    ):
                        target = Path(work) / rel
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(z.read(name))
        subprocess.run(
            [
                sys.executable,
                "-m",
                "unittest",
                "discover",
                "-s",
                str(TESTS),
                "-p",
                "tests_*.py",
            ],
            cwd=work,
            env=dict(os.environ, PYTHONPATH=str(ROOT)),
            check=True,
        )


if __name__ == "__main__":
    run()
