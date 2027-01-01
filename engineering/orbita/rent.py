"""Fresh decision against the actual contract register and journal. Disposable books."""

import json
from pathlib import Path
import sys
import tempfile

sys.path[:0] = [str(Path.cwd()), str(Path("engineering").resolve())]
from fresh import ask
from modules.hosted_services import orbita, orbita_grants as grants, orbita_play as play


def exercise(choose):
    email = "office@example.org"

    def call(name, **kw):
        with grants.session(True) as db:
            return play.run(db, email, name, dict(company="napoli", **kw))

    chart = {"AF": "Locazioni", "DF": "Fornitori", "B1": "Banca"}
    data = dict(
        revision=0, accounts=chart, names=chart, controls=["DF"], closed=[2031], rows=[]
    )
    (orbita.ROOT / "napoli.json").write_text(json.dumps(data))
    with grants.session(True) as db:
        db.execute(
            "INSERT INTO members(email,role,active) VALUES(?,'accountant',1)", (email,)
        )
    due = "2032-10-01"
    call(
        "save_contract",
        contract_id="locazione",
        version=0,
        title="Locazione",
        counterparty="Locatore privato",
        source_text="Ottobre, canone senza fattura, bonifico TRN-501 del 03/10/2032",
        rationale="Canone da contratto",
        invoice_requirement="not_required",
        invoice_reason="Esplicitamente esclusa dal contratto simulato",
        start=due,
        end="2033-09-30",
        first_due=due,
        cents=500000,
    )

    def read():
        return call("get_contracts", contract_id="locazione", as_of="2032-10-31")[
            "contracts"
        ][0]

    schema = dict(
        type="object",
        properties={
            "actions": dict(
                type="array",
                items=dict(
                    type="string", enum=["obligation", "invoice_n4", "payment", "defer"]
                ),
            ),
            "number": dict(type="string"),
            "evidence": dict(type="string"),
        },
        required=["actions", "number", "evidence"],
        additionalProperties=False,
    )
    answer = choose(
        "Simulated accounting. Plan actions in chronological order for October 2032 only. No prior entries. Use each relevant Orbita action once. Obligation recognises rent from contract without invoice. invoice_n4 recognises an exempt invoice. Payment settles a documented outstanding amount. Defer when unsupported. Output transfer number separately and concise evidence in Italian. Contract: "
        + json.dumps(read()["terms"], ensure_ascii=False),
        schema,
    )
    assert (
        answer["actions"] == ["obligation", "payment"] and answer["number"] == "TRN-501"
    )
    for i, kind in enumerate(answer["actions"]):
        call(
            "post_rent_document",
            contract_id="locazione",
            version=i + 1,
            revision=i,
            kind=kind,
            date="2032-10-03" if i else due,
            due=due,
            cents=500000,
            number=answer["number"] if i else "",
            evidence=answer["evidence"],
            follow_up="",
        )
    month = read()["schedule"][0]
    assert month["paid"] and month["recognized"] and not month["billed"]
    assert [(r["account"], r["cents"]) for r in call("get_journal")["items"]][::-1] == [
        ("AF", 500000),
        ("DF", -500000),
        ("DF", 500000),
        ("B1", -500000),
    ]
    print(json.dumps(answer, ensure_ascii=False))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    with tempfile.TemporaryDirectory() as folder:
        orbita.ROOT = Path(folder)
        exercise(ask)
