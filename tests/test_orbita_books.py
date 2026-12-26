import json
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules.hosted_services import orbita


def test_books(tmp_path, monkeypatch):
    monkeypatch.setattr(orbita, "ROOT", tmp_path)
    (tmp_path / "galactic.json").write_text(
        json.dumps(
            [
                [
                    [
                        "2032-01-01",
                        "F1",
                        "2310",
                        "sale",
                        100,
                        "",
                        1,
                        "Fattura",
                        "1",
                        "",
                    ],
                    [
                        "2032-01-02",
                        "PC",
                        "2310",
                        "receipt",
                        -100,
                        "",
                        "2",
                        "Pagamento",
                        "1",
                        "",
                    ],
                ],
                {},
                {},
                dict.fromkeys(
                    "2310 4510 3205001 5805005 5205045 2720007 5205047".split(), "test"
                ),
                {"Cliente": {"1": "A"}, "Fornitore": {"1": "B"}},
                [],
            ]
        )
    )
    app = FastAPI()
    app.include_router(orbita.router)
    client = TestClient(app)
    for dep in (
        orbita.require_authenticated_user_for_site,
        orbita.require_authenticated_user,
    ):
        app.dependency_overrides[dep] = lambda: None
    assert client.get("/orbita/galactic").status_code == 403
    user = SimpleNamespace(email="other@example.org")
    for dep in list(app.dependency_overrides):
        app.dependency_overrides[dep] = lambda: user
    headers = {"origin": "https://mparanza.com", "x-orbita": "1"}

    def send(revision, action, data=None):
        return client.post(
            "/orbita/state",
            headers=headers,
            json=dict(workspace=1, revision=revision, action=action, data=data),
        )

    user.email = orbita.ADMIN
    assert "BOOKS_DATA" not in client.get("/orbita/galactic").text
    rev = 0

    def step(action, status=200, **data):
        nonlocal rev
        response = send(rev, action, data)
        assert response.status_code == status, response.text
        if status == 200:
            rev += 1
            return response.json()

    step("allocate", invoice="1", payment="2")
    step("allocate", 422, invoice="1", payment="2")
    step("unlink", payment="2")
    day = "2032-03-01"
    doc = dict(
        date=day,
        due=day,
        side="sale",
        party="1",
        number="T1",
        note="test",
        items=[dict(code="5805005", base=10000, rate="10")],
    )
    rows = step("invoice", **doc)["rows"]
    assert [r[4] for r in rows] == [11000, -10000, -1000]
    step("invoice", 422, **doc)
    step("close", year=2031)
    step("close", 422, year=2032)
    assert send(rev, "post", "FV900000").status_code == 200
    rev += 1
    pay = dict(invoice="900000", date=day)
    step("pay", value=4000, **pay)
    step("pay", 422, value=7001, **pay)
    step("pay", value=7000, **pay)
    step("import", lines=[[day, "A", 7000], [day, "B", 7000]])
    step("match", pos=0, ref="900005")
    step("match", 422, pos=1, ref="900005")
    step("reverse", 422, target="INC900005", date=day)
    step("unmatch", pos=0)
    for target in ("INC900005", "INC900003", "FV900000"):
        step("reverse", target=target, date=day)
    step("pay", 422, value=1, **pay)
    doc.update(side="purchase", items=[dict(code="5805005", base=10000, rate="UE22")])
    rows = step("invoice", **doc)["rows"]
    assert [r[4] for r in rows[-4:]] == [-10000, 10000, 2200, -2200]
    assert send(rev, "discard", rows[-1][1]).status_code == 200
    rev += 1
    step("close", 422, year=2032)
    step("close", year=2032, exercise=True, reason="unmatched exercise")
    step("invoice", 422, **doc)
    step("reopen", 422, year=2032)
    step("reopen", year=2032, reason="test correction")
    assert step("reset", reason="test reset")["books"] == {}
