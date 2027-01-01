from pathlib import Path
import json
import pytest
import yaml
from engineering.orbita import accounting_monitor as m, backup


def service(broken=None):
    def call(tool, **kw):
        assert tool in m.READS
        if tool == "list_companies":
            return dict(
                workspace_email="test@example.org",
                companies=[
                    dict(
                        company=k, revision=3, latest_date="2031-12-31", posted_lines=2
                    )
                    for k in ("napoli", "galactic")
                ],
            )
        base = dict(
            workspace_email="test@example.org", company=kw["company"], revision=3
        )
        if tool == "get_journal":
            return dict(
                base,
                total=2,
                items=[dict(ref="2031-12-31|ABC", account="CA", cents=500)],
            )
        if tool == "get_operation":
            return dict(
                base,
                ref=kw["ref"],
                lines=[
                    ["2031-12-31", "ABC", "CA", "", 500],
                    [
                        "2031-12-31",
                        "ABC",
                        "SE",
                        "",
                        -501 if broken == "voucher" else -500,
                    ],
                ],
            )
        assert tool == "get_accounts"
        i = kw["offset"]
        value = [500, -500][i]
        return dict(
            base,
            total=2,
            items=[
                dict(
                    account=["CA", "SE"][i],
                    as_of=kw["as_of"],
                    opening_cents=0,
                    debit_cents=max(value, 0),
                    credit_cents=max(-value, 0),
                    cents=value + int(broken == "math"),
                )
            ],
        )

    return call


def test_live_checks():
    m.check(service(), m.identity("test@example.org"))
    with pytest.raises(m.Fault, match="wrong_workspace"):
        m.check(service(), m.identity("other@example.org"))
    for code in ["voucher", "math"]:
        with pytest.raises(m.Fault, match=code):
            m.check(service(code), m.identity("test@example.org"))
    assert m.READS == {"list_companies", "get_accounts", "get_journal", "get_operation"}


def test_wrong_archive_rejected(tmp_path):
    import zipfile

    data = tmp_path / "unexpected.zip"
    with zipfile.ZipFile(data, "w") as z:
        z.writestr("manifest.json", json.dumps({}))
    with pytest.raises(ValueError, match="manifest"):
        backup.validate(data.read_bytes())
    with pytest.raises(ValueError, match="digest"):
        backup.verify("invalid")


def test_full_snapshot_queue():
    path = Path(".github/workflows")
    rules = yaml.safe_load((path / "orbita-factory.yml").read_text())["concurrency"]
    assert rules["cancel-in-progress"] is False
    assert "github.workflow" in rules["group"] and "github.run_id" in rules["group"]
    for name in ["secret-scan", "static-website", "product-release-alignment"]:
        assert (
            yaml.safe_load((path / (name + ".yml")).read_text()).get("concurrency")
            != rules
        )
