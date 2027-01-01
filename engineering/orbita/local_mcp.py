"""Trusted single-user stdio adapter for an existing local simulation."""

import json
import os
import secrets
import sys
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace


def main():
    root = Path(sys.argv[1]).resolve(strict=True)
    email = sys.argv[2]
    if not (root / "state.sqlite3").is_file():
        raise SystemExit("Existing simulation required")
    os.chdir(Path(__file__).resolve().parents[2])
    sys.path.insert(0, os.getcwd())
    with redirect_stdout(sys.stderr):
        from modules.hosted_services import (
            orbita,
            orbita_grants as auth,
            orbita_mcp as m,
            orbita_play as play,
        )
    if root == orbita.ROOT.resolve():
        raise SystemExit("Specify an isolated simulation")
    orbita.ROOT = root
    request = SimpleNamespace(
        state=SimpleNamespace(orbita_connection=secrets.token_hex(16))
    )

    def respond(method, params):
        if method == "initialize":
            return dict(
                protocolVersion=params["protocolVersion"],
                capabilities={"tools": {}},
                serverInfo=dict(name="orbita", version="1.0.0"),
                instructions=play.work.MANDATE + " " + m.WORKSPACE_RULE,
            )
        if method == "ping":
            return {}
        if method == "tools/list":
            return {"tools": [m.descriptor(k, *v) for k, v in play.TOOLS.items()]}
        if method == "tools/call":
            name = params["name"]
            if name not in play.TOOLS:
                raise ValueError()
            try:
                with auth.session(True) as db:
                    data = m.workspace_call(
                        db, request, email, name, params.get("arguments", {})
                    )
                    body = json.dumps(data, ensure_ascii=False)
                return dict(
                    content=[dict(type="text", text=body)], structuredContent=data
                )
            except Exception as exc:
                detail = getattr(exc, "detail", None)
                return dict(
                    isError=True,
                    content=[dict(type="text", text=str(detail or type(exc).__name__))],
                )
        raise KeyError()

    for line in sys.stdin:
        reply = {"jsonrpc": "2.0", "id": None}
        try:
            rpc = json.loads(line)
            if "id" not in rpc:
                continue
            reply["id"] = rpc["id"]
            with redirect_stdout(sys.stderr):
                reply["result"] = respond(rpc["method"], rpc.get("params", {}))
        except KeyError:
            reply["error"] = dict(
                code=-32601, message="Unknown method or missing parameter"
            )
        except Exception:
            reply["error"] = dict(
                code=-32603, message="Invalid request or server error"
            )
        print(json.dumps(reply, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
