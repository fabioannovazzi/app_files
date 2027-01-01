import subprocess, sys, json, tempfile
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from modules.hosted_services import orbita_local as local, orbita_grants as auth

owner = "maker@example.org"
other = "checker@example.org"
with tempfile.TemporaryDirectory() as d:
    root = Path(d) / "books"
    local.initialize(root, owner)
    with auth.session(True, root=root) as db:
        db.execute(
            "insert into members(email,role,active) values(?,'reviewer',1)", (other,)
        )

    def connect(email):
        proc = subprocess.Popen(
            [sys.executable, "engineering/orbita/local_mcp.py", str(root), email],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        check = {}

        def call(tool, **args):
            if tool not in (
                "list_companies",
                "get_calculations",
                "get_blind_calculation",
                "get_engine_assessments",
            ):
                args.update(check)
            msg = dict(
                jsonrpc="2.0",
                id=1,
                method="tools/call",
                params=dict(name=tool, arguments=args),
            )
            print(json.dumps(msg), file=proc.stdin, flush=True)
            reply = json.loads(proc.stdout.readline())["result"]
            if reply.get("isError"):
                raise ValueError(reply["content"][0]["text"])
            return reply["structuredContent"]

        info = call("list_companies")
        check.update(workspace_email=email, workspace_check=info["workspace_check"])
        return call, proc

    make, p = connect(owner)
    review, q = connect(other)
    make("create_company", company="kiln", name="Kiln", first_year=2032)
    make(
        "add_document",
        company="kiln",
        document_id="invoice",
        title="Asset",
        date="2032-01-01",
        content="Cost EUR 100.01. Available January. Three month straight-line simulation.",
    )
    make(
        "run_calculation",
        engine="depreciation",
        company="kiln",
        run_id="jan",
        reviewer=other,
        inputs=dict(plan=dict(start=24384, cost=10001, opening=0, life=3, residual=0)),
        sources=["invoice"],
        assumptions="Uniform flow, cents rounded cumulatively.",
        problem="Calculate depreciation",
        tests="Three instalments sum to cost",
        jurisdiction="TEST",
        framework="Simulation",
        effective="2032-01-01",
    )
    args = dict(office=owner, company="kiln", run_id="jan")
    packet = review("get_blind_calculation", **args)
    assert all(x not in packet for x in ["result", "source_code", "tests"])
    expected = [
        dict(date="2032-" + m, amount=v, fund=f, net=10001 - f)
        for m, v, f in [
            ("01-31", 3334, 3334),
            ("02-29", 3333, 6667),
            ("03-31", 3334, 10001),
        ]
    ]
    reply = review(
        "verify_calculation",
        **args,
        digest=packet["digest"],
        expected=dict(result=expected),
        derivation="Cumulative thirds 3333.67 and 6667.33 cents then full cost",
        suitability="appropriate",
        suitability_basis="Uniform flow assumed for simulation",
        legal="uncertain",
        authority="None supplied",
        legal_basis="No opinion available",
        valid_from="2032-01-01",
        valid_through="2032-12-31",
    )
    assert reply["matches"]
    info = make("get_calculations", company="kiln", run_id="jan")
    assert not info["eligible_for_this_case"] and info["level"] == 1
    print(
        "Separate MCP connections. Three amounts matched. Legal status uncertain. Ineligible for promotion."
    )
    print(
        len(make("get_engine_assessments", company="kiln")["items"]),
        "engine assessments",
    )
    for proc in (p, q):
        proc.stdin.close()
        proc.wait()
