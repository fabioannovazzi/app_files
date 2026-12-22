from __future__ import annotations
import argparse
import hashlib
import json
import os
import secrets
import sqlite3
import sys
import tempfile
import threading
import webbrowser
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


from contextlib import closing

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "ui"
sys.path.insert(0, str(ROOT / "scripts"))
import change_requests as changes


class Studio:
    def __init__(self, home=None):
        self.home = home or Path.home() / ".local/share/vera/accounting-studio"
        self.home.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.lock = threading.Lock()
        self.pending = {}
        self.db = self.home / "accounting-feedback.sqlite3"
        with closing(sqlite3.connect(self.db)) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS feedback(id INTEGER PRIMARY KEY AUTOINCREMENT, report TEXT, receipt TEXT)"
            )
        self.db.chmod(0o600)

    def feedback(self, x):
        op = x["op"]
        with closing(sqlite3.connect(self.db)) as db, db:
            if op == "save":
                observed, expected, steps = [
                    x[k].strip() for k in ("observed", "expected", "steps")
                ]
                require(
                    all(0 < len(v) <= 900 for v in (observed, expected, steps))
                    and observed != expected,
                    "Compilare i tre campi con una modifica specifica.",
                )
                report = dict(
                    schema_version=2,
                    title="Accounting Studio · Correzione contabile",
                    observed=observed,
                    expected=expected,
                    reproduction=[steps],
                    diagnostics=dict(
                        runtime="Vera · Accounting Studio",
                        operation="Mese titoli",
                        evidence=[observed],
                        missing_reasons={
                            "occurred_at": "Orario del problema non indicato."
                        },
                    ),
                )
                changes._validate_problem_request(report)
                db.execute(
                    "INSERT INTO feedback(report) VALUES (?)", (json.dumps(report),)
                )
            elif op != "list":
                n = x["id"]
                row = db.execute(
                    "SELECT report,receipt FROM feedback WHERE id=?", (n,)
                ).fetchone()
                require(row is not None, "Bozza assente")
                report = json.loads(row[0])
                if op == "preview" and not row[1]:
                    token = secrets.token_urlsafe(24)
                    self.pending[n] = (token, report)
                    return dict(token=token, report=report)
                if op == "delete" and not row[1]:
                    db.execute("DELETE FROM feedback WHERE id=?", (n,))
                    self.pending.pop(n, None)
                else:
                    if op == "submit" and not row[1]:
                        pair = self.pending.pop(n, None)
                        require(
                            pair
                            and x.get("confirm") is True
                            and pair == (x.get("token"), report),
                            "Rivedi la correzione prima di inviarla.",
                        )
                        with tempfile.TemporaryDirectory(dir=self.home) as tmp:
                            path = Path(tmp) / "request.json"
                            path.write_text(json.dumps(report), encoding="utf8")
                            result = changes.submit_problem(ROOT, path)
                    elif op == "refresh" and row[1]:
                        result = changes.lookup_requests(
                            ROOT, [json.loads(row[1])["change_request_id"]]
                        )[0]
                    else:
                        raise ValueError("Azione non disponibile.")
                    receipt = {
                        key: result.get(key)
                        for key in (
                            "change_request_id",
                            "status",
                            "disposition",
                            "fixed_version",
                            "needs_info_question",
                        )
                    }
                    db.execute(
                        "UPDATE feedback SET receipt=? WHERE id=?",
                        (json.dumps(receipt), n),
                    )
            return dict(
                notes=[
                    dict(
                        id=i, report=json.loads(r), receipt=json.loads(c) if c else None
                    )
                    for i, r, c in db.execute("SELECT * FROM feedback ORDER BY id DESC")
                ]
            )

    def dispatch(self, x):
        with self.lock:
            if x["op"] in ("list", "preview", "save", "delete", "submit", "refresh"):
                return self.feedback(x)
            try:
                return monthrun(self, x)
            except ValueError:
                raise
            except Exception as exc:
                raise ValueError(
                    "Verificare formato, campi obbligatori e saldi dei file."
                ) from exc


import csv, io, base64, zipfile, re, calendar
from decimal import Decimal as D, ROUND_HALF_UP
from datetime import datetime, date
from collections import Counter


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def cents(x):
    return int((D(str(x or 0)) * 100).quantize(D("1"), ROUND_HALF_UP))


def sheet(payload, name=None):
    import openpyxl

    raw = base64.b64decode(payload, validate=True)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(
            sum(i.file_size for i in z.infolist()) < 30000000, "Excel troppo grande"
        )
    book = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, keep_links=False)
    sh = book[name] if name else book.active
    require(
        (sh.max_column or 1) <= 80 and (sh.max_row or 1) <= 20000,
        "Dimensioni fuori limite",
    )
    return list(sh.values)


import os, unicodedata


def clean(v):
    return str(v if v is not None else "").strip()


def norm(v):
    return re.sub("[^a-z0-9]", "", unicodedata.normalize("NFKD", clean(v)).lower())


def number(v, sep=","):
    if isinstance(v, (int, float, D)):
        return D(str(v))
    t = clean(v).replace(" ", "")
    if not t:
        return D(0)
    group = "." if sep == "," else ","
    require(
        re.fullmatch(
            r"[+-]?(?:\d+|\d{1,3}(?:"
            + re.escape(group)
            + r"\d{3})+)(?:"
            + re.escape(sep)
            + r"\d+)?",
            t,
        ),
        "Formato numerico non valido. Verificare il separatore decimale.",
    )
    return D(t.replace(group, "").replace(sep, "."))


def source(payload, tab=""):
    raw = base64.b64decode(payload, validate=True)
    if raw[:2] == b"PK":
        return sheet(payload, tab)
    try:
        s = raw.decode("utf-8-sig")
    except UnicodeError:
        s = raw.decode("cp1252")
    first = max(s.splitlines()[:30], key=lambda r: max(r.count(c) for c in ";,\t"))
    sep = max(";\t,", key=first.count)
    rows = list(csv.reader(io.StringIO(s), delimiter=sep))
    require(
        0 < len(rows) <= 20000 and all(len(r) <= 100 for r in rows),
        "Dimensioni CSV non valide",
    )
    return rows


def readplan(payload, identity=None):
    rows = source(payload)
    label = clean(rows[0][0])
    require(
        label and (not identity or label == identity),
        "Azienda diversa dal profilo. Controllare la prima riga del piano.",
    )
    h = next(
        (
            i
            for i, r in enumerate(rows[:20])
            if len(r) > 5 and norm(r[1]) == "nome" and norm(r[5]) == "saldo"
        ),
        None,
    )
    require(
        h is not None and h > 0,
        "Usare il Piano dei conti di Contabilità in Cloud, con azienda in A1 e saldo in F.",
    )
    plan = {}
    for r in rows[h + 1 :]:
        if len(r) < 6 or not re.fullmatch(r"\d{7}", clean(r[0])):
            continue
        c = clean(r[0])
        require(c not in plan and clean(r[5]), "Saldo assente o conto duplicato " + c)
        plan[c] = (clean(r[1]), cents(number(r[5])))
    require(plan, "Nessun conto a sette cifre nel piano")
    return label, plan


def savejson(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj), encoding="utf8")
    tmp.chmod(0o600)
    tmp.replace(path)


def validisin(k):
    if not re.fullmatch("[A-Z]{2}[A-Z0-9]{9}[0-9]", k):
        return False
    digits = "".join(str(int(c, 36)) for c in k)[::-1]
    return (
        sum(sum(map(int, str(int(c) * (1 + i % 2)))) for i, c in enumerate(digits)) % 10
        == 0
    )


def locate(self, x):
    root = self.home / "titoli"
    root.mkdir(exist_ok=True, mode=0o700, parents=True)
    if x["op"] == "monthProfiles":
        ls = []

        for p in sorted(root.glob("p-*/stato.json")):
            st = json.loads(p.read_text(encoding="utf8"))
            ls.append([p.parent.name, st["company"] + " · " + st["portfolio"]])
        return {"profiles": ls}
    if x["op"] == "monthCreate":
        company, plan = readplan(x.get("before"))
        tag = clean(x["portfolio"])
        require(0 < len(tag) <= 60, "Indicare un nome per il portafoglio")
        key = (
            "p-"
            + hashlib.sha256((company + "|" + tag.casefold()).encode()).hexdigest()[:24]
        )
        loc = root / key
        require(not (loc / "stato.json").exists(), "Portafoglio già presente")
        cfg = {a: clean(x[a]) for a in ["cash", "gain", "loss", "income"]}
        require(
            len(set(cfg.values())) == 4 and all(c in plan for c in cfg.values()),
            "Servono quattro conti distinti presenti nel piano.",
        )
        prefix = clean(x["prefix"])
        n = clean(x["next"])
        require(
            re.fullmatch("[0-9]{2,6}", prefix)
            and re.fullmatch("[1-9][0-9]{6}", n)
            and n.startswith(prefix),
            "Controllare prefisso e primo codice disponibile",
        )
        require(
            not any(c.startswith(prefix) for c in cfg.values()),
            "Prefisso titoli sovrapposto ai conti di servizio",
        )
        require(
            clean(x["category"]).isdigit()
            and int(x["category"]) > 0
            and int(x["seq"]) >= 1,
            "Verificare categoria e progressivo",
        )
        for p in root.glob("p-*/stato.json"):
            other = json.loads(p.read_text(encoding="utf8"))
            if other["company"] == company:
                require(
                    other["accounts"]["cash"] != cfg["cash"]
                    and not prefix.startswith(other["prefix"])
                    and not other["prefix"].startswith(prefix),
                    "Per la stessa azienda usare liquidità e prefissi titoli distinti.",
                )
        pos = {}
        seen = set()
        for line in x["opening"].splitlines():
            if not line.strip():
                continue
            k, c, q = [v.strip() for v in line.split(";")]
            k = k.upper()
            require(
                validisin(k)
                and c.startswith(prefix)
                and c in plan
                and k in plan[c][0]
                and k not in pos
                and c not in seen
                and q.isdigit()
                and plan[c][1] >= 0
                and bool(int(q)) == bool(plan[c][1]),
                "Apertura incoerente " + c,
            )
            pos[k] = [c, int(q), plan[c][1]]
            seen.add(c)
        for c, (name, b) in plan.items():
            if c.startswith(prefix) and b:
                require(c in seen, "Inserire quantità e ISIN per il conto " + c)
        dt = date.fromisoformat(x["period"] + "-01") - __import__("datetime").timedelta(
            days=1
        )
        st = dict(
            company=company,
            portfolio=tag,
            positions=pos,
            accounts=cfg,
            used=[],
            prefix=prefix,
            next=int(n),
            category=int(x["category"]),
            seq=int(x["seq"]),
            date=dt.isoformat(),
            expected={c: plan[c][1] for c in list(cfg.values()) + list(seen)},
        )
        loc.mkdir(mode=0o700, exist_ok=True)
        savejson(loc / "stato.json", st)
        return {"id": key}
    key = x["profile"]
    require(re.fullmatch("p-[a-f0-9]{24}", key), "Profilo non valido")
    return root / key


def monthrun(self, x):
    root = locate(self, x)
    if isinstance(root, dict):
        return root
    path = root / "stato.json"
    pending = root / "bozza.json"
    require(path.exists(), "Profilo inesistente")
    st = json.loads(path.read_text(encoding="utf8"))
    company = st["company"]
    op = x["op"]
    if op == "monthState":
        draft = (
            json.loads(pending.read_text(encoding="utf8")) if pending.exists() else {}
        )
        if draft.get("from") == st["date"] and draft.get("downloads"):
            return dict(
                draft["last"],
                outputs=draft["downloads"],
                draft=draft["draft"],
                mapping=draft["mapping"],
            )
        return dict(st.get("last", {"date": st["date"]}), mapping=st.get("mapping", {}))
    require(
        op in ("monthInspect", "monthPrepare", "monthDiscard", "monthVerify"),
        "Azione non prevista",
    )
    if op == "monthInspect":
        rows = source(x["book"], x["tab"])
        h = int(x["header"]) - 1
        require(0 <= h < len(rows) - 1, "Riga intestazioni non valida")
        return dict(headers=[clean(v) for v in rows[h]])
    if op == "monthDiscard":
        draft = json.loads(pending.read_text(encoding="utf8"))
        require(
            draft.get("draft") == x["draft"] and draft["from"] == st["date"],
            "Bozza non più attuale",
        )
        pending.replace(root / ("annullata-" + draft["draft"] + ".json"))
        return {}
    if x["op"] == "monthVerify":
        target = json.loads(pending.read_text(encoding="utf8"))
        require(target.get("draft") == x["draft"], "Ricaricare la bozza")
        require(target["from"] == st["date"], "Periodo già chiuso")
        _, plan = readplan(x["after"], company)
        diff = [
            [k, v, plan.get(k, ("", None))[1]]
            for k, v in target["expected"].items()
            if k not in plan or plan[k][1] != v
        ]
        require(not diff, "Scarti nei conti: " + ", ".join(i[0] for i in diff[:12]))
        require(
            all(k in plan[c][0] for k, (c, q, b) in target["positions"].items()),
            "ISIN non corrispondente al conto",
        )
        require(
            not any(
                c.startswith(st.get("prefix", "2930"))
                and b
                and c not in target["expected"]
                for c, (name, b) in plan.items()
            ),
            "Conto titoli inatteso nel piano finale",
        )
        target["last"]["verified"] = len(target["expected"])
        savejson(root / (target["date"] + ".json"), target)
        target.pop("downloads")
        savejson(path, target)
        return target["last"]
    _, plan = readplan(x["before"], company)
    pos = st["positions"]
    cfg = st["accounts"]
    cash = cfg["cash"]
    require(all(c in plan for c in cfg.values()), "Piano incompleto")
    expected = {c: plan[c][1] for c in cfg.values()}
    for k, (c, q, b) in pos.items():
        require(
            c in plan and plan[c][1] == b and k in plan[c][0],
            "Apertura incoerente " + c,
        )
        expected[c] = b
    for c, v in st.get("expected", {}).items():
        require(c in expected and expected[c] == v, "Saldo iniziale diverso " + c)
    require(
        not any(
            c.startswith(st.get("prefix", "2930")) and b and c not in expected
            for c, (name, b) in plan.items()
        ),
        "Conto titoli inatteso nel piano iniziale",
    )
    if pending.exists():
        draft = json.loads(pending.read_text(encoding="utf8"))
        require(
            draft.get("from") != st["date"],
            "Bozza già presente. Riaprire il profilo prima di procedere.",
        )
    mapping = x["mapping"]
    rows = source(x["book"], mapping["tab"])
    header = int(mapping["header"]) - 1
    require(0 <= header < len(rows) - 1, "Riga intestazione non valida")
    heads = list(map(clean, rows[header]))
    keys = "date isin title cur kind side qty price fx tax fee net retention type ref".split()
    cols = mapping["cols"]
    required = "date isin side qty net ref".split()
    require(all(cols.get(i) for i in required), "Completare i campi obbligatori")
    usedcols = [v for v in cols.values() if v]
    require(
        len(set(usedcols)) == len(usedcols)
        and all(heads.count(v) == 1 for v in usedcols),
        "Colonne duplicate o cambiate. Rileggere le intestazioni.",
    )
    actions = {
        clean(mapping[t]).upper(): s
        for t, s in [("buy", "A"), ("sell", "V"), ("div", "D")]
    }
    require(len(actions) == 3 and "" not in actions, "Indicare tre causali distinte")

    def convert(r, idx):
        def val(k):
            return r[heads.index(cols[k])] if cols.get(k) else None

        def dec(k):
            return number(val(k), mapping["decimal"])

        dt = val("date")
        if not isinstance(dt, datetime):
            dt = datetime.strptime(clean(dt), mapping["format"])
        k = clean(val("isin")).upper()
        require(validisin(k), f"Riga {idx} · ISIN non valido")
        action = actions.get(clean(val("side")).upper())
        require(action, f"Riga {idx} · causale non riconosciuta")
        typ = clean(val("type")).upper()
        if action == "D":
            require(
                not typ or typ == "DIVIDENDO", f"Riga {idx} · verificare il dividendo"
            )
            require(
                actions.get("+") != "D" or typ == "DIVIDENDO",
                f"Riga {idx} · accredito generico",
            )
        kind = "SP" if action == "D" else "CV"
        require(
            not cols.get("kind") or clean(val("kind")).upper() == kind,
            f"Riga {idx} · tipo non coerente",
        )
        cur = clean(val("cur")).upper() if cols.get("cur") else "EUR"
        require(
            re.fullmatch("[A-Z]{3}", cur) and (cur == "EUR" or dec("fx") > 0),
            f"Riga {idx} · cambio mancante",
        )
        require(
            dec("tax") >= 0
            and dec("fee") >= 0
            and (action != "D" or not (dec("tax") or dec("fee"))),
            f"Riga {idx} · oneri da verificare",
        )
        net = dec("net")
        if mapping.get("signed") and action == "A":
            net = -net
        return (
            dt,
            k,
            clean(val("title")),
            cur,
            kind,
            "+" if action == "D" else action,
            dec("qty"),
            dec("price"),
            dec("fx") or 1,
            dec("tax"),
            dec("fee"),
            net,
            dec("retention"),
            "DIVIDENDO" if action == "D" else typ,
            clean(val("ref")),
        )

    start = date.fromisoformat(st["date"])
    mo = start.month % 12 + 1
    yr = start.year + (start.month == 12)
    end = date(yr, mo, calendar.monthrange(yr, mo)[1])
    lines = []
    new = []
    summary = []
    prev = start
    for idx, r in enumerate(rows[header + 1 :], header + 2):
        if not any(r):
            continue
        (
            dt,
            k,
            title,
            cur,
            kind,
            sign,
            q,
            price,
            fx,
            tax,
            fee,
            net,
            withholding,
            typ,
            ref,
        ) = convert(r, idx)
        err = "Riga " + str(idx) + " · "
        require(
            isinstance(dt, datetime) and prev <= dt.date() <= end and dt.date() > start,
            err + "periodo o ordine date non valido",
        )
        prev = dt.date()
        require(
            re.fullmatch("[A-Z]{2}[A-Z0-9]{9}[0-9]", str(k))
            and ref
            and not withholding,
            err + "ISIN, riferimento o ritenuta da verificare",
        )
        token = hashlib.sha256(str(ref).encode()).hexdigest()
        require(token not in st["used"], err + "movimento duplicato")
        st["used"].append(token)
        require(
            isinstance(q, (int, float, D)) and int(q) == q and q > 0 and cents(net) > 0,
            err + "quantità o netto non validi",
        )
        q = int(q)
        v = cents(net)
        gain = 0
        sold = 0
        require(not re.search(r"[\r\n]", title), err + "titolo non valido")
        if k not in pos:
            require(
                kind == "CV"
                and sign == "A"
                and title
                and not any(k in y[0] for y in plan.values()),
                err + "nuovo titolo da verificare",
            )
            while str(st["next"]) in plan:
                st["next"] += 1
            c = str(st["next"])
            st["next"] += 1
            require(
                len(c) == 7 and c.startswith(st.get("prefix", "2930")),
                err + "gruppo esaurito",
            )
            pos[k] = [c, 0, 0]
            expected[c] = 0
            new.append(
                [
                    c,
                    (k + " - " + str(title))[:75],
                    2,
                    "",
                    "",
                    "Dare",
                    "",
                    "",
                    "",
                    0,
                    st.get("category", 9),
                    0,
                    "",
                    "",
                ]
            )
        c, held, cost = pos[k]
        if kind == "CV" and sign in ("A", "V"):
            require(
                fx
                and fx > 0
                and price
                and price > 0
                and cur
                and (cur != "EUR" or fx == 1),
                err + "cambio o prezzo mancante",
            )
            gross = cents(D(str(price)) * q / D(str(fx)))
            charges = cents(tax) + cents(fee)
            require(
                gross + (charges if sign == "A" else -charges) == v,
                err + "netto EUR non coerente con cambio e oneri",
            )
            if sign == "A":
                pair = {c: v, cash: -v}
                held += q
                cost += v
                label = "Acquisto"
            else:
                require(q <= held, err + "vendita oltre giacenza")
                sold = int((D(cost) * q / held).quantize(D("1"), ROUND_HALF_UP))
                gain = v - sold
                pair = {cash: v, c: -sold}
                held -= q
                cost -= sold
                label = "Vendita"
                if gain:
                    pair[cfg["gain" if gain > 0 else "loss"]] = -gain
        else:
            require(
                kind == "SP"
                and sign == "+"
                and typ == "DIVIDENDO"
                and q == held
                and cur == "EUR",
                err + "causale da chiarire",
            )
            pair = {cash: v, cfg["income"]: -v}
            label = "Dividendo"
            gain = v
        pos[k] = [c, held, cost]
        require(sum(pair.values()) == 0, err + "squadratura")
        n = st["seq"]
        st["seq"] += 1
        for code, val in pair.items():
            expected[code] += val
            lines.append(
                [
                    n,
                    dt.strftime("%d/%m/%Y"),
                    code,
                    "",
                    "",
                    f"VERA-{n} {label} {k} qta {q}",
                    f"{val/100:.2f}".replace(".", ","),
                    "",
                    "",
                ]
            )
        require(expected[cash] >= 0, err + "liquidità insufficiente")
        summary.append([idx, n, label, k, q, v, sold, gain, held, cost])
    require(summary, "File vuoto")
    last = dict(
        date=end.isoformat(),
        rows=summary,
        new=[r[:2] for r in new],
        cash=expected[cash],
        stock=sum(p[2] for p in pos.values()),
        count=len(lines),
        result=sum(r[7] for r in summary),
    )
    last["journal"] = lines
    target = dict(st, date=last["date"], expected=expected, last=last)
    target["from"] = st["date"]
    outputs = {}
    for file, header, items in [
        (
            "Conti",
            "NumeroConto;Nome;Tipo;TotalFrom;CodiceIVA;DareAvere;Contropartita;TransferOpeningTo;Centro di responsabilità;CentroDiResponsabilitàObbligatorio;CategoriaConto;SpostaNellaCategoriaContrappostaSeSaldoNegativo;Codice1;Codice2",
            new,
        ),
        (
            "PrimaNota",
            "N° Registrazione*;Data Registrazione*;N° Conto*;Codice IVA;CDR;Annotazione registrazione;Importo*;Valuta;Importo (in Euro)",
            lines,
        ),
    ]:
        if not items:
            continue
        buf = io.StringIO()
        buf.write(header + "\r\n")
        csv.writer(
            buf,
            delimiter=";",
            quoting=csv.QUOTE_ALL if file == "Conti" else csv.QUOTE_MINIMAL,
        ).writerows(items)
        outputs[file] = base64.b64encode(buf.getvalue().encode("cp1252")).decode()
    target.update(mapping=mapping, downloads=outputs, draft=secrets.token_hex(10))
    savejson(pending, target)
    return dict(last, outputs=outputs, draft=target["draft"])


def serve(studio):
    base = "/" + secrets.token_urlsafe(32) + "/"
    assets = {
        "": ("accounting.html", "text/html; charset=utf-8"),
        "app.js": ("accounting.js", "text/javascript"),
        "app.css": ("accounting.css", "text/css"),
    }

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, value, status=200, typ="application/json"):
            raw = value if isinstance(value, bytes) else json.dumps(value).encode()
            self.send_response(status)
            self.send_header("Content-Type", typ)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'",
            )
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            asset = assets.get(self.path[len(base) :])
            if (
                self.headers.get("Host") != address
                or not self.path.startswith(base)
                or not asset
            ):
                return self.reply({}, 404)
            self.reply((UI / asset[0]).read_bytes(), typ=asset[1])

        def do_POST(self):
            if (
                self.headers.get("Host") != address
                or self.path != base + "api"
                or self.headers.get("Origin") != "http://" + address
                or self.headers.get_content_type() != "application/json"
            ):
                return self.reply({}, 403)
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 8000000:
                    raise ValueError("Richiesta non valida.")
                x = json.loads(self.rfile.read(size))
                if not isinstance(x, dict):
                    raise TypeError
                if x["op"] == "quit":
                    self.reply({})
                    threading.Thread(target=server.shutdown).start()
                    return
                result = studio.dispatch(x)
            except (OSError, sqlite3.Error, changes.ChangeRequestError):
                return self.reply(
                    {
                        "error": "Operazione non confermata. Controlla la cronologia di Vera prima di riprovare."
                    },
                    503,
                )
            except ValueError as e:
                return self.reply({"error": str(e)}, 400)
            except (KeyError, TypeError):
                return self.reply({"error": "Richiesta non valida."}, 400)
            self.reply(result)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    address = "127.0.0.1:" + str(server.server_port)
    return server, "http://" + address + base


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    app, url = serve(Studio())

    print(url, flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    with app:
        app.serve_forever()
