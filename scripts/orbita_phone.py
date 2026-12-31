"""Run python3 scripts/orbita_phone.py EMAIL on the computer with Codex configured."""

import json
import subprocess
import sys
import time
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import urlopen

BASE = "https://mparanza.com/orbita"


def post(action, **data):
    with urlopen(
        BASE + "/device/" + action, data=urlencode(data).encode(), timeout=15
    ) as r:
        return json.load(r)


def connect(proc, email):
    url = next(
        line.strip()
        for line in proc.stdout
        if line.startswith(BASE + "/oauth/authorize?")
    )
    q = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
    if (
        q["client_id"] != "orbita-codex"
        or q["code_challenge_method"] != "S256"
        or q.get("resource", BASE + "/mcp") != BASE + "/mcp"
    ):
        raise RuntimeError("Unexpected OAuth configuration")
    uri = q["redirect_uri"]
    pair = post("start", email=email, challenge=q["code_challenge"], callback=uri)
    print(BASE + "/device", pair["user_code"], "valid for 10 minutes", flush=True)
    deadline = time.monotonic() + pair["expires_in"]
    while time.monotonic() < deadline and proc.poll() is None:
        time.sleep(5)
        response = post("poll", device_code=pair["device_code"])
        if "code" in response:
            callback = (
                uri + "?" + urlencode(dict(code=response["code"], state=q["state"]))
            )
            proc.communicate(callback + "\n", timeout=40)
            if proc.returncode:
                raise RuntimeError("Codex could not finish OAuth login")
            print("Codex connected")
            return
    raise RuntimeError("Pairing expired")


if __name__ == "__main__":
    with subprocess.Popen(
        ["codex", "mcp", "login", "orbita", "--no-browser", "--scopes", "orbita"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    ) as p:
        try:
            connect(p, sys.argv[1])
        finally:
            if p.poll() is None:
                p.terminate()
