"""Run each mutant in a separate process. Never edit working or installed code."""

from pathlib import Path
import importlib.util
import json
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET


def mutant(path, before, after, test, report):
    # Compile the altered module in memory before any test imports the package.
    from importlib.machinery import SourceFileLoader

    original = SourceFileLoader.get_code
    path = Path(path).resolve()
    text = path.read_text()
    if text.count(before) != 1:
        raise ValueError(f"Mutation target drift in {path}: {before}")
    source = compile(text.replace(before, after), str(path), "exec")

    def load(loader, name):
        if Path(loader.path).resolve() == path:
            return source
        return original(loader, name)

    SourceFileLoader.get_code = load
    sys.path.insert(0, str(Path.cwd()))
    import pytest

    return pytest.main(["-q", "-o", "addopts=", test, "--junitxml=" + report])


def check(directory, suite, plan):
    for file, old, new, test in json.loads(Path(plan).read_text()):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "result.xml"
            proc = subprocess.run(
                [
                    sys.executable,
                    __file__,
                    str(Path(directory) / file),
                    old,
                    new,
                    suite + "::" + test,
                    str(report),
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            cases = ET.parse(report).findall(".//testcase") if report.exists() else []
            if (
                proc.returncode != 1
                or len(cases) != 1
                or cases[0].get("name") != test
                or cases[0].find("failure") is None
            ):
                raise RuntimeError(
                    f"Surviving or invalid mutant: {file} {old} / {test}\n{proc.stdout[-400:]}{proc.stderr[-400:]}"
                )
            print("Detected", file, old, flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 6:
        sys.exit(mutant(*sys.argv[1:]))
    check(*sys.argv[1:])
