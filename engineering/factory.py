"""Shared product gates. Public verification never opens private workspaces."""

import datetime as dt
import glob, json, re, subprocess, sys, time, urllib.request
from pathlib import Path


def run(*cmd):
    subprocess.run(cmd, check=True, timeout=900)


def verify(profile):
    files = []
    for pattern in profile["suite"]:
        found = sorted(glob.glob(pattern))
        if not found:
            raise RuntimeError("Empty test selection " + pattern)
        files.extend(found)
    run(sys.executable, "-m", "pytest", "-q", "-o", "addopts=", *files)
    run(sys.executable, "engineering/mutate.py", *profile["mutations"])


def read(url):
    with urllib.request.urlopen(url, timeout=12) as r:
        if r.status != 200 or r.geturl() != url:
            raise RuntimeError("unexpected response")
        return r.read(500000).decode()


def probe(profile, fetch=read):
    results = []
    for label, url, expected in profile["checks"]:
        start = time.monotonic()
        try:
            body = fetch(url)
            if isinstance(expected, dict):
                obj = json.loads(body)
                ok = all(obj.get(k) == v for k, v in expected.items())
            else:
                ok = expected in body
            state = "ok" if ok else "contract"
        except Exception as e:
            state = type(e).__name__
        results.append(
            dict(name=label, state=state, ms=round(1000 * (time.monotonic() - start)))
        )
    return results


def monitor(product, profile):
    out = Path("outputs/factory") / product
    out.mkdir(parents=True, exist_ok=True)
    for attempt in range(3):
        checks = probe(profile)
        row = dict(
            time=dt.datetime.now(dt.timezone.utc).isoformat(),
            product=product,
            checks=checks,
        )
        print(json.dumps(row), flush=True)
        with (out / "health.jsonl").open("a") as f:
            f.write(json.dumps(row) + "\n")
        if checks and all(x["state"] == "ok" for x in checks):
            return
        if attempt < 2:
            time.sleep(5)
    raise RuntimeError(
        "Persistent health failure. Review health.jsonl and recovery runbook."
    )


def revision():
    if subprocess.check_output(["git", "status", "--porcelain"]).strip():
        raise RuntimeError("A clean release checkout is required")
    return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()


def candidate(product, profile):
    sha = revision()
    verify(profile)
    for script in profile["private"]:
        run(sys.executable, script)
    monitor(product, profile)
    if revision() != sha:
        raise RuntimeError("Checkout changed during verification")
    print("Verified candidate", sha, "awaiting human approval")


def incident(product, slug):
    if not re.fullmatch("[a-z][a-z0-9_]{2,60}", slug):
        raise ValueError("Use a short non-sensitive identifier")
    path = Path("tests") / f"test_{product}_incident_{slug}.py"
    with path.open("x") as f:
        f.write(
            f'def test_{slug}():\n    """Replace with a synthetic reproduction and the accounting invariant."""\n    raise AssertionError("Incident needs a reproducer and verified fix")\n'
        )
    print(path)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    product, action, *args = sys.argv[1:]
    if not re.fullmatch("[a-z]+", product):
        raise ValueError(product)
    profile = json.loads((Path(__file__).parent / product / "profile.json").read_text())
    if action == "verify":
        verify(profile)
    elif action == "candidate":
        candidate(product, profile)
    elif action == "monitor":
        monitor(product, profile)
    elif action == "monitor-local":
        try:
            monitor(product, profile)
        except Exception:
            subprocess.run(
                [
                    "/usr/bin/osascript",
                    "-e",
                    'display notification "Three public checks failed. Inspect the local health log." with title "'
                    + product.title()
                    + ' Factory"',
                ],
                check=False,
            )
            raise
    elif action == "incident":
        incident(product, *args)
    else:
        raise ValueError(action)
