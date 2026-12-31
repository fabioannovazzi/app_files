"""Fresh local Codex session. Only submit synthetic public test inputs."""

import json, subprocess, tempfile
from pathlib import Path


def ask(prompt, schema):
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        (root / "schema.json").write_text(json.dumps(schema))
        cmd = [
            "codex",
            "exec",
            "--ephemeral",
            "--ignore-user-config",
            "--skip-git-repo-check",
            "--sandbox",
            "read-only",
            "--disable",
            "shell_tool",
            "--output-schema",
            "schema.json",
            "-o",
            "answer.json",
            "-",
        ]
        p = subprocess.run(
            cmd,
            input=prompt,
            cwd=root,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            timeout=240,
        )
        if p.returncode:
            raise RuntimeError("Fresh Codex session failed: " + p.stderr[-250:])
        return json.loads((root / "answer.json").read_text())
