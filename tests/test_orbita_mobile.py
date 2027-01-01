import json
from fastapi.testclient import TestClient
from modules.hosted_services import mobile_release as m
from fastapi import FastAPI


def test_one_decision(tmp_path, monkeypatch):
    path = tmp_path / "request.json"
    monkeypatch.setattr(m, "MANIFEST", path)
    monkeypatch.setattr(m, "STATE", tmp_path)
    owner = "fabio@mparanza.com"
    manifest = dict(
        id="test",
        owner=owner,
        previous="1" * 40,
        sha="2" * 40,
        expires=3000000000,
        title="Test",
        scope="",
        passed="",
        risks="",
    )
    path.write_text(json.dumps(manifest))
    site = FastAPI()
    site.include_router(m.app)
    client = TestClient(site, base_url=m.ORIGIN, follow_redirects=False)
    url = m.PATH + "?rid=test"
    data = dict(digest=m.fingerprint(path.read_bytes()), decision="approve")

    def post():
        return client.post(url, data=data, headers={"Origin": m.ORIGIN})

    monkeypatch.setattr(m, "identity", lambda req: None)
    assert client.get(url).status_code == 303 and post().status_code == 403
    monkeypatch.setattr(m, "identity", lambda req: "someone@example.org")
    assert client.get(url).status_code == 403 and post().status_code == 403
    monkeypatch.setattr(m, "identity", lambda req: owner)
    assert "Approva" in client.get(url).text
    # no-referrer makes Chromium submit an opaque Origin on a form POST.
    assert client.get(url).headers["referrer-policy"] == "same-origin"
    for origin in ("null", "https://example.org"):
        assert client.post(url, data=data, headers={"Origin": origin}).status_code == 403
    assert client.post(url, data=data).status_code == 403
    assert client.get(m.PATH + "?rid=other").status_code == 404
    path.write_text(json.dumps(dict(manifest, sha="3" * 40)))
    assert post().status_code == 403
    path.write_text(json.dumps(dict(manifest, expires=1)))
    data.update(digest=m.fingerprint(path.read_bytes()))
    assert post().status_code == 410
    path.write_text(json.dumps(manifest))
    data.update(digest=m.fingerprint(path.read_bytes()))
    assert not (tmp_path / "test").exists()
    assert post().status_code == 303
    data.update(decision="reject")
    assert post().status_code == 409
    assert json.loads((tmp_path / "test").read_text())["action"] == "approve"
    assert "Approvata" in client.get(url).text

    path.write_text(json.dumps(dict(manifest, id="second")))
    data.update(digest=m.fingerprint(path.read_bytes()))
    url = m.PATH + "?rid=second"
    assert post().status_code == 303
    assert "Respinta" in client.get(url).text
    data.update(decision="approve")
    assert post().status_code == 409


def test_mobile_gate():
    from engineering.orbita.mobile_gate import valid, OWNER

    m = dict(previous="1" * 40, sha="2" * 40, id="a" * 32)
    receipt = dict(**m, action="approve", actor=OWNER, at=100, digest="d")
    m.update(created=90, expires=110, owner=OWNER)
    assert valid(m, "d", receipt, 101)
    for key, val in dict(
        previous="3" * 40,
        sha="3" * 40,
        id="b" * 32,
        action="reject",
        digest="bad",
        actor="other",
        at=89,
    ).items():
        assert not valid(m, "d", receipt | {key: val}, 101)
    assert not valid(m, "d", receipt, 110)
