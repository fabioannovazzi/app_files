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


def test_september_handover_across_interfaces():
    from modules.hosted_services import orbita_play as play

    rows = []

    def pair(day, key, value, other, title="Movimento"):
        voucher = str(len(rows))
        rows.extend(
            [[day, voucher, key, title, value], [day, voucher, other, title, -value]]
        )

    pair("2031-12-31", "B1", -36876184, "UT", "HQ | SP | Chiusura")
    pair("2031-12-31", "MG", -5100000, "UT", "HQ | SP | Chiusura")
    pair("2032-07-31", "MG", 806817, "VR")
    pair("2032-08-31", "B1", -10088386, "DF")
    base = list(rows)
    pair("2032-09-30", "B1", 19798730, "RI")
    pair("2032-09-30", "MG", -5089917, "VR")
    pair("2032-10-01", "B1", -1500000, "DF")
    s = book(rows, base_rows=base, accounts={}, revision=1, name="Test", url="")
    docs = play.sources(s)
    assert docs["EC01"]["apertura"] == 26787798
    assert docs["EC01"]["chiusura"] == 46586528
    assert docs["MAG09"]["inizio"] == 5906817
    for code, initial, final in [("MG", 5906817, 816900), ("B1", 26787798, 46586528)]:
        for day, expected in [("29", initial), ("30", final)]:
            q = play.Accounts(company="napoli", account=code, as_of="2032-09-" + day)
            line = play.query(s, q, "get_accounts")["items"][0]
            assert line["opening_cents"] == initial
            assert (
                line["cents"]
                == expected
                == initial + line["debit_cents"] - line["credit_cents"]
            )
        ledger = report(s, "mastrini", "2032", "09", code)
        assert ledger["rows"][-1][1] == final
    s["rows"].append(["2032-08-31", "x", "B1", "Rettifica", 500])
    assert play.sources(s) == docs


def test_opening_posted_once_and_galactic_adjustments():
    from modules.hosted_services.orbita_balances import project, galactic_openings

    rows = [
        ["2031-12-31", "1", "CA", "HQ | SP | Chiusura", -100],
        ["2032-01-01", "2", "CA", "HQ | AP | Apertura", 100],
    ]
    assert project(book(rows), "2032-09").start["CA"] == 100
    extra = [["2031-12-31", "3", "RI", "Extra", -40] + [None] * 5 + [True]]
    seed = [[], {}, {"CA": 100, "3545090": -100}, {}, {}, ["RI"]]
    s = book([extra[0]], company="galactic", extra=extra, carry=seed[2])
    assert (
        galactic_openings(seed, extra)["2032"]
        == project(s, "2032").start
        == {"CA": 100, "3545090": -140}
    )
