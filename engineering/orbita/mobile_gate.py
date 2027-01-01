"""Operator-side mobile release control. No SSH access from the web handler."""

import hashlib
import json
from pathlib import Path
import re
import secrets
import subprocess
import time

ROOT = '"$HOME/.local/share/mparanza-release"'
OWNER = "fabio@mparanza.com"


def valid(m, digest, receipt, now):
    return (
        receipt.get("action") == "approve"
        and receipt.get("actor") == OWNER == m["owner"]
        and all(receipt.get(k) == m[k] for k in ("previous", "sha", "id"))
        and receipt.get("digest") == digest
        and m["created"] <= receipt.get("at", 0) <= now < m["expires"]
    )


def remote(command, data=""):
    return subprocess.run(
        ["ssh", "-o", "BatchMode=yes", "myserver", "set -eu; umask 077; " + command],
        input=data,
        text=True,
        capture_output=True,
        check=True,
        timeout=25,
    ).stdout.strip()


def status(rid, message):
    if not re.fullmatch("[a-f0-9]{32}", rid):
        raise ValueError("Bad request ID")
    remote(f"cd {ROOT}; cat > {rid}.tmp; mv {rid}.tmp {rid}.status", message)


def approve(sha, previous, details):
    d = json.loads(Path(details).read_text())
    now = int(time.time())
    m = dict(
        owner=OWNER,
        id=secrets.token_hex(16),
        created=now,
        expires=now + 86400,
        previous=previous,
        sha=sha,
        **{k: d[k] for k in ("title", "scope", "passed", "risks")},
    )
    raw = json.dumps(m, ensure_ascii=False)
    digest = hashlib.sha256(raw.encode()).hexdigest()
    rid = m["id"]
    remote(
        f"""mkdir -p {ROOT}; cd {ROOT}
    exec 9<>/var/lib/mparanza-maintenance/deployment.lock
    flock -w 30 9
    test "$(git -C /root/jupyter/app_files rev-parse HEAD)" = {previous}
    cat > {rid}.request
    ln {rid}.request {rid}.new
    mv {rid}.new request.json""",
        raw,
    )
    print("https://mparanza.com/orbita/release?rid=" + rid, flush=True)
    while time.time() < m["expires"]:
        try:
            result = remote(
                f"""cd {ROOT}
            test request.json -ef {rid}.request || {{ echo replaced; exit; }}
            if test -f {rid}; then cat {rid}; fi"""
            )
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            time.sleep(20)
            continue
        if result == "replaced":
            raise SystemExit("Superseded")
        if result:
            receipt = json.loads(result)
            if not valid(m, digest, receipt, int(time.time())):
                raise SystemExit("No valid approval")
            status(rid, "Approvata. Rilascio in corso.")
            return rid
        time.sleep(12)
    raise SystemExit("Expired")
