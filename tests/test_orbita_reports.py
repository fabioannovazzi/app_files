from modules.hosted_services import orbita_reports as reports


def book(rows, company="napoli", **kw):
    return (
        dict(
            company=company,
            rows=[r[:5] for r in rows],
            full_rows=rows,
            seed="fixture",
            people={},
            extra=[],
            names={r[2]: r[2] for r in rows},
            income={"RI", "AC"},
            meta={},
            carry={},
        )
        | kw
    )


def report(s, view="bilancio", year="2032", month="", account="", voucher="", day=""):
    return reports.workspace(
        s, {}, {}, view, year, month, account, voucher, "", 1, "", day
    )


def test_cutoff_and_closing_drill_down():
    rows = [
        ["2031-12-12", "1", "CA", "Incasso", 900],
        ["2031-12-12", "1", "RI", "Incasso", -900],
        ["2031-12-31", "2", "RI", "HQ | CE | Epilogo", 900],
        ["2031-12-31", "2", "ZZ", "HQ | CE | Epilogo", -900],
        ["2031-12-31", "3", "ZZ", "HQ | UT | Risultato", 900],
        ["2031-12-31", "3", "UT", "HQ | UT | Risultato", -900],
        ["2031-12-31", "4", "CA", "HQ | SP | Chiusura", -900],
        ["2031-12-31", "4", "UT", "HQ | SP | Chiusura", 900],
        ["2032-01-01", "1", "CA", "Acquisto", -200],
        ["2032-01-01", "1", "AC", "Acquisto", 200],
        ["2032-02-01", "2", "CA", "Acquisto", -100],
        ["2032-02-01", "2", "AC", "Acquisto", 100],
    ]
    s = book(rows)
    assert report(s, "ce", "2031")["result"] == 900
    assert report(s, "sp", "2032", "01")["result"] == -200
    assert report(s, "mastrini", "2032", "02", "CA")["rows"][0][1] == 600
    assert report(s, "giornale", "2031")["count"] == 8
    assert report(s, "giornale", "2031", voucher="1")["rows"][0]["lines"] == rows[:2]
    assert report(s)["stats"][-1][1] == 0


def test_partial_and_unallocated():
    rows = [
        ["2032-01-01", "FC1", "2310", "Vendita", 12200, "", 1, "Fattura", "A", ""],
        ["2032-01-01", "FC1", "RI", "Vendita", -10000, "V022", 2, "Fattura", "", ""],
        [
            "2032-01-01",
            "FC1",
            "5205045",
            "Vendita",
            -2200,
            "V022",
            3,
            "Fattura",
            "",
            "",
        ],
        ["2032-02-02", "PC1", "2310", "Incasso", -2000, "", 4, "Incasso", "A", ""],
        ["2032-02-02", "PC1", "B1", "Incasso", 2000, "", 5, "Incasso", "", ""],
    ]
    s = book(rows, "galactic", meta={"links": {"4": ["1", 2000]}})
    assert report(s, "partite", month="01")["rows"][0][-1] == 12200
    assert report(s, "partite")["rows"][0][-1] == 10200
    assert report(s, "iva")["rows"][0][-3:] == (10000, 0, 2200)
    s["meta"] = {}
    assert report(s, "partite")["rows"][-1][-1] == -2000


def test_published_episode_only_for_matching_lines():
    values, episodes = reports.published()
    assert episodes
    key = "2026-01-01|FAC1"
    group = [[key[:10], "FAC1", code, "", value] for code, value in values["2026-FAC1"]]
    assert any(e["slug"] == "carta" for e in reports.stories({key: group})[key])
    group[0][4] += 1
    assert not reports.stories({key: group})
