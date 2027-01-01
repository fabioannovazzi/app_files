"""Produce a checked reverse patch for one reviewed code commit. Never apply it."""

import re, subprocess, sys
from pathlib import Path


def git(*args):
    return subprocess.check_output(["git", *args])


def prepare(sha, product):
    if not re.fullmatch("[a-z]+", product) or not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("Use product name and full commit ID")
    if git("status", "--porcelain"):
        raise RuntimeError("Start with a clean checkout")
    git("merge-base", "--is-ancestor", sha, "HEAD")
    parents = git("rev-list", "--parents", "-n", "1", sha).split()
    if len(parents) != 2:
        raise RuntimeError("Select a single non-merge commit")
    parent = parents[1].decode()
    names = git("diff", "--name-only", "-z", parent, sha).decode().split("\0")[:-1]
    if not names or any(
        Path(n).suffix not in {".py", ".html", ".jinja", ".js", ".css", ".md", ".yml"}
        or "migration" in n.lower()
        for n in names
    ):
        raise RuntimeError("Mixed release or migration. Review manually.")
    patch = git("diff", "--no-ext-diff", sha, parent)
    subprocess.run(["git", "apply", "--check", "-"], input=patch, check=True)
    out = Path("outputs/factory") / product / (sha + ".patch")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(patch)
    print("Review only. No changes applied:", out)


if __name__ == "__main__":
    prepare(sys.argv[2], sys.argv[1])
