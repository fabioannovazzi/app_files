import base64, json
from pathlib import Path
import pytest

d = Path(__file__).parent / "fixtures/accounting_studio"


@pytest.fixture
def studio(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(
        str(Path(__file__).resolve().parents[2] / "plugins/vera/scripts")
    )
    import accounting_studio

    return accounting_studio.Studio(tmp_path)


def test_correction(studio, monkeypatch):
    import accounting_studio as mod

    assert "<h1>Accounting Studio</h1>" in (mod.UI / "accounting.html").read_text()
    sent = []

    def send(root, path):
        sent.append(json.loads(path.read_text()))
        return dict(change_request_id="abc", status="received", status_token="secret")

    monkeypatch.setattr(mod.changes, "submit_problem", send)
    run = studio.dispatch
    n = run(
        dict(
            op="save",
            observed="La colonna spese è assente",
            expected="Mostrare le spese",
            steps="Aprire il dettaglio della vendita",
        )
    )["notes"][0]["id"]
    with pytest.raises(ValueError):
        run(dict(op="submit", id=n, confirm=True))
    preview = run(dict(op="preview", id=n))
    assert not sent
    result = run(dict(op="submit", id=n, token=preview["token"], confirm=True))
    assert sent == [preview["report"]] and "secret" not in str(result)
    assert run(dict(op="list"))["notes"][0]["receipt"]["change_request_id"] == "abc"
    with pytest.raises(ValueError):
        run(dict(op="submit", id=n, token=preview["token"], confirm=True))


def test_month(studio):
    pid = ""
    m = dict(header=1)

    def enc(b):
        return base64.b64encode(b).decode()

    def file(n):
        return enc((d / (n + ".csv")).read_bytes())

    def call(op, **kw):
        return studio.dispatch(dict(op="month" + op, profile=pid, **kw))

    def reject(op, **kw):
        try:
            call(op, **kw)
        except ValueError as e:
            print("bloccato", str(e)[:70])
            return
        raise AssertionError

    args = dict(
        before=file("Piano-iniziale"),
        portfolio="Test",
        period="2029-04",
        cash="3205900",
        gain="8715900",
        loss="8820900",
        income="8715901",
        prefix="2950",
        next="2950001",
        seq="500",
        category="9",
        opening="US0378331005;2950001;10",
    )
    pid = call("Create", **args)["id"]
    reject("Create", **args)
    m.update(
        tab="",
        decimal=".",
        format="%Y-%m-%d",
        buy="BUY",
        sell="SELL",
        div="DIV",
        signed=True,
        cols=dict(
            zip(
                "ref date side isin title qty price cur fx fee net".split(),
                call("Inspect", book=file("Banca-B"), header=1, tab="")["headers"],
            )
        ),
    )
    raw = (d / "Banca-B.csv").read_bytes()
    for old, new in [
        (b"B02", b"B01"),
        (b"5,130", b"500,130"),
        (b"BUY", b"FEE"),
        (b"1.10", b"0"),
    ]:
        reject(
            "Prepare", book=enc(raw.replace(old, new)), mapping=m, before=args["before"]
        )
    r = call("Prepare", book=file("Banca-B"), mapping=m, before=args["before"])
    assert (r["result"], r["cash"], r["stock"]) == (10650, 875400, 235250)
    assert call("State")["draft"] == r["draft"]
    reject("Prepare", book=file("Banca-B"), mapping=m, before=args["before"])
    reject("Verify", after=args["before"], draft=r["draft"])
    reject(
        "Verify",
        after=enc((d / "Piano-atteso.csv").read_bytes().replace(b"Frutteto", b"Altro")),
        draft=r["draft"],
    )
    assert call("Verify", after=file("Piano-atteso"), draft=r["draft"])["verified"] == 6
    reject("Verify", after=file("Piano-atteso"), draft=r["draft"])
    assert call("State")["mapping"] == m
