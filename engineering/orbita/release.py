"""Manual, SHA-bound deployment. Never called by CI or by the monitor."""

import json, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path("engineering").resolve()))
from factory import candidate, revision, monitor


def approve(sha, previous):
    phrase = f"release {sha} from {previous}"
    if (
        not sys.stdin.isatty()
        or input(f"Human approval required. Type {phrase} to publish: ") != phrase
    ):
        raise SystemExit("Release not approved")


def release():
    profile = json.loads(Path("engineering/orbita/profile.json").read_text())
    sha = revision()
    candidate("orbita", profile)
    if revision() != sha:
        raise SystemExit("Candidate changed")
    previous = subprocess.check_output(
        ["ssh", "myserver", "cd /root/jupyter/app_files && git rev-parse HEAD"],
        text=True,
    ).strip()
    import re

    if not re.fullmatch("[0-9a-f]{40}", previous):
        raise ValueError("Invalid previous revision")
    if sha == previous:
        raise SystemExit("Already deployed")
    subprocess.run(["git", "diff", "--stat", previous, sha], check=True)
    rid = "terminal"
    if len(sys.argv) == 3 and sys.argv[1] == "--mobile":
        import mobile_gate

        rid = mobile_gate.approve(sha, previous, sys.argv[2])
    else:
        approve(sha, previous)
    if revision() != sha:
        raise SystemExit("Candidate changed")
    deploy(previous, sha, rid)
    monitor("orbita", profile)
    if rid != "terminal":
        mobile_gate.status(rid, "Rilascio completato. Controlli pubblici superati.")


def deploy(previous, sha, rid):
    subprocess.run(
        ["ssh", "myserver", "bash", "-s", "--", previous, sha, rid],
        text=True,
        input="""set -eu
exec 9<>/var/lib/mparanza-maintenance/deployment.lock
flock -w 30 9
cd /root/jupyter/app_files
test "$(git rev-parse HEAD)" = "$1"
git diff --quiet HEAD
git fetch origin main
test "$(git rev-parse origin/main)" = "$2"
git merge-base --is-ancestor "$1" "$2"
/opt/mparanza_api_env/bin/python - <<'CHECK'
import sqlite3
db=sqlite3.connect('file:caches/review_brief_jobs/jobs.sqlite3?mode=ro',uri=True)
if db.execute("SELECT count(*) FROM review_brief_jobs WHERE status='running'").fetchone()[0]:
    raise SystemExit('Jobs active')
CHECK
oldmask=$(umask)
umask 077
dir="$HOME/.local/share/mparanza-release"
mkdir -p "$dir"
if test "$3" != terminal; then
  test "$dir/request.json" -ef "$dir/$3.request"
  test -f "$dir/$3"
  test "$(date +%s)" -lt "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["expires"])' "$dir/request.json")"
  mkdir "$dir/$3.used"
fi
printf 'Orbita previous=%s next=%s approval=%s\\n' "$1" "$2" "$3" >> "$dir/orbita-releases.log"
umask "$oldmask"
git merge --ff-only "$2"
sudo -n /usr/bin/systemctl restart pdp-review.service
systemctl is-active pdp-review.service
""",
        check=True,
    )


if __name__ == "__main__":
    release()
