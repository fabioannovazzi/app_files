import json
from pathlib import Path
import pytest
from engineering import factory

profile = json.loads(Path("engineering/orbita/profile.json").read_text())


def test_probe_diagnostics_exclude_contents():
    def failure(url):
        if url.endswith("play"):
            raise TimeoutError("sensitive")
        return '{"data":"sensitive"}'

    results = factory.probe(profile, failure)
    assert [r["state"] for r in results] == ["TimeoutError", "contract", "contract"]
    assert "sensitive" not in str(results)


def test_missing_release_inputs_block(monkeypatch):
    with pytest.raises(RuntimeError):
        factory.verify({"suite": ["tests/absent-*"]})
    monkeypatch.setattr(factory, "revision", lambda: "abc")
    monkeypatch.setattr(factory, "verify", lambda p: None)

    def fail(*cmd):
        raise RuntimeError("No fresh acceptance")

    monkeypatch.setattr(factory, "run", fail)
    with pytest.raises(RuntimeError, match="No fresh"):
        factory.candidate("orbita", profile)


def test_incident_becomes_a_required_test(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("tests").mkdir()
    factory.incident("orbita", "missing_payment")
    assert list(Path(".").glob(profile["suite"][0]))
    with pytest.raises(FileExistsError):
        factory.incident("orbita", "missing_payment")


def test_no_unattended_release(monkeypatch):
    import sys
    from engineering.orbita.release import approve

    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    with pytest.raises(SystemExit):
        approve("new", "old")


def test_rollback_rehearsal(tmp_path, monkeypatch):
    import subprocess
    from engineering.rollback import prepare

    monkeypatch.chdir(tmp_path)

    def git(*args):
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=factory@example.org",
                *args,
            ],
            text=True,
        ).strip()

    git("init", "-q")
    for i in [1, 2]:
        Path("app.py").write_text(f"x={i}\n")
        git("add", "app.py")
        git("commit", "-qm", str(i))
    sha = git("rev-parse", "HEAD")
    prepare(sha, "orbita")
    assert Path("app.py").read_text() == "x=2\n"
    assert "+x=1" in Path(f"outputs/factory/orbita/{sha}.patch").read_text()
