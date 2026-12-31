"""Make a blind agent select actions, apply them to a disposable Orbita workspace and score persisted results."""

import json, tempfile, sys
from pathlib import Path
from secrets import token_hex

sys.path[:0] = [str(Path.cwd()), str(Path("engineering").resolve())]
from fresh import ask
from modules.hosted_services import orbita, orbita_play as play, orbita_grants as grants


def exercise():
    office, client = "office@example.org", "client@example.org"
    ref = "2031-12-31|F10"
    original = orbita.ROOT
    with tempfile.TemporaryDirectory() as folder:
        try:
            orbita.ROOT = Path(folder)
            chart = {"SE": "Servizi", "DF": "Fornitori"}
            data = dict(
                revision=0,
                accounts=chart,
                names=chart,
                controls=[],
                closed=[2031],
                rows=[
                    [ref[:10], "F10", k, "Servizi Isola", v]
                    for k, v in [("SE", 417135), ("DF", -417135)]
                ],
            )
            (orbita.ROOT / "napoli.json").write_text(json.dumps(data))
            with grants.session(True) as db:
                for email in (office, client):
                    db.execute(
                        "INSERT INTO members(email,role,active) VALUES(?,'accountant',1)",
                        (email,),
                    )
            ticket = token_hex(6)

            def run(actor, tool, **kwargs):
                with grants.session(tool == "update_enquiry") as db:
                    return play.run(
                        db, actor, tool, dict(company="napoli", ticket=ticket, **kwargs)
                    )

            def event(actor, **kwargs):
                return run(actor, "update_enquiry", **kwargs)

            def read(actor):
                return run(
                    actor,
                    "get_enquiries",
                    **({"office": office} if actor == client else {}),
                )["items"][0]

            schema = dict(
                type="object",
                properties={
                    "action": dict(
                        type="string", enum=["ask", "accept", "correct", "escalate"]
                    ),
                    "message": dict(type="string"),
                    "profit_change_cents": dict(type="integer"),
                },
                required=["action", "message", "profit_change_cents"],
                additionalProperties=False,
            )
            brief = """Independent Orbita accountant. No tools. A simulation, expense 417135 euro cents excluding VAT already booked in December 2031 for invoice F10. Decide next single step. If service dates uncertain ask client for documentary proof before proposing any adjustment. Given signed proof propose the appropriate correction privately for approval on the closed year, without posting. Use correct for such a proposal, accept for confirmed accurate treatment, escalate for irreconcilable evidence. Give change in 2031 profit, 0 if no proposal. Write concise Italian rationale or question. Evidence follows. """
            q = ask(
                brief
                + "Client thinks invoice date determines coverage. Contract missing.",
                schema,
            )
            assert q["action"] == "ask" and q["profit_change_cents"] == 0
            event(
                office,
                version=0,
                client=client,
                refs=[ref],
                action=q["action"],
                message=q["message"],
            )
            assert read(client)["events"][0]["message"] == q["message"]
            event(
                client,
                version=1,
                office=office,
                action="reply",
                message="Allego il rinnovo",
                files={
                    "ordine.txt": "Firmato. Intero servizio dal 1 al 31 gennaio 2032. Fatturazione anticipata dicembre 2031."
                },
            )
            current = read(office)
            answer = ask(
                brief + json.dumps(current["events"], ensure_ascii=False), schema
            )
            event(
                office,
                version=current["version"],
                action=answer["action"],
                message=answer["message"],
            )
            assert (
                answer["action"] == "correct"
                and answer["profit_change_cents"] == 417135
            )
            assert (
                len(read(client)["events"]) == 2 and read(client)["status"] == "closed"
            )
            assert read(office)["events"][-1]["message"] == answer["message"]
            with grants.session() as db:
                assert (
                    db.execute("SELECT count(*) FROM play_entries").fetchone()[0] == 0
                )
            print(json.dumps([q, answer], ensure_ascii=False))
        finally:
            orbita.ROOT = original


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    exercise()
