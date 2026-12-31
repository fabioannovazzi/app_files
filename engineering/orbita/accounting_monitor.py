"""Mac only. Use the user's registered Orbita MCP connection. No model turns."""

import datetime as dt
import hashlib, json, os, subprocess, sys, time
from pathlib import Path

READS = {"list_companies", "get_accounts", "get_journal", "get_operation"}
CONFIG = Path(__file__).resolve().parent / "local.json"


def identity(email):
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()


class Fault(Exception):
    pass


def require(ok, label):
    if not ok:
        raise Fault(label)


def check(call, expected):
    listing = call("list_companies")
    require(identity(listing["workspace_email"]) == expected, "wrong_workspace")
    companies = {item["company"]: item for item in listing["companies"]}
    for name in ["galactic", "napoli"]:
        require(name in companies, "company_missing")
        revision = companies[name]["revision"]

        def read(tool, **args):
            data = call(tool, company=name, **args)
            require(identity(data["workspace_email"]) == expected, "wrong_workspace")
            if tool != "get_operation":
                require(data["company"] == name, "wrong_company")
                require(data["revision"] == revision, "revision_changed")
            return data

        header = read("get_journal", limit=1)
        require(header["total"] == companies[name]["posted_lines"] > 0, "journal_count")
        row = header["items"][0]
        ref = row["ref"]
        voucher = read("get_operation", ref=ref)
        lines = voucher["lines"]
        require(
            voucher["ref"] == ref
            and len(lines) >= 2
            and all(x[0] + "|" + x[1] == ref and type(x[4]) is int for x in lines),
            "voucher_identity",
        )
        require(
            any(x[2] == row["account"] and x[4] == row["cents"] for x in lines)
            and sum(x[4] for x in lines) == 0,
            "voucher_balance",
        )
        accounts = {}
        as_of = companies[name]["latest_date"]
        total = None
        for page in range(100):
            batch = read("get_accounts", as_of=as_of, limit=100, offset=len(accounts))
            if total is None:
                total = batch["total"]
            require(total == batch["total"] and batch["items"], "pagination")
            for r in batch["items"]:
                require(
                    r["account"] not in accounts and r["as_of"] == as_of,
                    "account_identity",
                )
                a, d, c, b = [
                    r[k]
                    for k in ["opening_cents", "debit_cents", "credit_cents", "cents"]
                ]
                require(
                    all(type(v) is int for v in (a, d, c, b))
                    and min(d, c) >= 0
                    and a + d - c == b,
                    "account_math",
                )
                accounts[r["account"]] = (a, d - c, b)
            if len(accounts) >= total:
                break
        require(
            len(accounts) == total and row["account"] in accounts, "chart_incomplete"
        )
        require(all(sum(col) == 0 for col in zip(*accounts.values())), "trial_balance")


def invoke(config):
    with subprocess.Popen(
        [config["codex"], "app-server"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    ) as p:
        try:

            def rpc(method, **params):
                obj = dict(method=method, params=params)
                if method != "initialized":
                    obj["id"] = 1
                print(json.dumps(obj), file=p.stdin, flush=True)
                if "id" not in obj:
                    return
                for line in p.stdout:
                    data = json.loads(line)
                    if data.get("id") == 1:
                        require("result" in data, "codex_rpc")
                        return data["result"]
                raise Fault("codex_closed")

            rpc(
                "initialize",
                clientInfo=dict(name="orbita_health", version="1"),
                capabilities=dict(experimentalApi=True),
            )
            rpc("initialized")
            tid = rpc(
                "thread/start",
                ephemeral=True,
                cwd=os.getcwd(),
                sandbox="read-only",
                approvalPolicy="never",
            )["thread"]["id"]

            def call(tool, **kw):
                require(tool in READS, "read_only")
                result = rpc(
                    "mcpServer/tool/call",
                    threadId=tid,
                    server="orbita",
                    tool=tool,
                    arguments=kw,
                )
                require(not result.get("isError"), "mcp_read")
                return result.get("structuredContent") or json.loads(
                    result["content"][0]["text"]
                )

            check(call, config["workspace"])
        finally:
            p.terminate()


def monitor():
    for attempt in range(3):
        start = time.monotonic()
        try:
            p = subprocess.run(
                [sys.executable, "-I", __file__, "worker"],
                timeout=90,
                capture_output=True,
                text=True,
            )
            state = p.stdout.strip() if p.returncode == 0 else "worker_failed"
            if not state.isidentifier() or len(state) > 36:
                state = "invalid_result"
        except subprocess.TimeoutExpired:
            state = "timeout"
        row = dict(
            time=dt.datetime.now(dt.timezone.utc).isoformat(),
            state=state,
            ms=round(1000 * (time.monotonic() - start)),
        )
        with (CONFIG.parent / "accounting.jsonl").open("a") as f:
            f.write(json.dumps(row) + "\n")
        if state == "ok":
            return
        if state == "wrong_workspace":
            break
        if attempt < 2:
            time.sleep(10)
    subprocess.run(
        [
            "/usr/bin/osascript",
            "-e",
            'display notification "Inspect the private accounting monitor log and Codex connection." with title "Orbita accounting check failed"',
        ],
        check=False,
    )
    sys.exit(1)


if __name__ == "__main__":
    if sys.argv[1:] == ["worker"]:
        try:
            invoke(json.loads(CONFIG.read_text()))
        except Fault as exc:
            print(str(exc))
        except Exception:
            print("connection_or_schema")
        else:
            print("ok")
    elif sys.argv[1:] == ["monitor"]:
        monitor()
    elif sys.argv[1:] == ["setup"]:
        import shutil, plistlib

        root = Path.home() / "Library/Application Support/OrbitaFactory/accounting"
        root.mkdir(exist_ok=True, parents=True, mode=0o700)
        label = "com.mparanza.orbita.accounting-health"
        plist = Path.home() / "Library/LaunchAgents" / (label + ".plist")
        if plist.exists():
            raise FileExistsError(plist)
        email = sys.stdin.readline().strip()
        exe = shutil.which("codex")
        if "@" not in email or not exe:
            raise SystemExit("Expected registered email on stdin and Codex CLI on PATH")
        script = root / "accounting_monitor.py"
        shutil.copyfile(__file__, script)
        (root / "local.json").write_text(
            json.dumps(dict(codex=exe, workspace=identity(email)))
        )
        with (root / "agent.plist").open("wb") as f:
            plistlib.dump(
                dict(
                    Label=label,
                    StartInterval=1800,
                    RunAtLoad=True,
                    WorkingDirectory=str(root),
                    ProgramArguments=["/usr/bin/python3", "-I", str(script), "monitor"],
                    ProcessType="Background",
                ),
                f,
            )
        print("Prepared locally. Test worker before installing agent.")
