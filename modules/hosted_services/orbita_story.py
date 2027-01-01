"""Private, versioned business events. A shared event has a single history."""

from collections import defaultdict
import json
from urllib.parse import urlencode

from fastapi import HTTPException
from . import orbita_play as play

MONTHS = "Gennaio Febbraio Marzo Aprile Maggio Giugno Luglio Agosto Settembre Ottobre Novembre Dicembre".split()
GALACTIC = [
    (
        "2026",
        "La cartoleria",
        "Galactic vende carta e articoli per ufficio. Emette due fatture. Gli incassi arrivano a gennaio dell’anno successivo.",
        "anno2026",
    ),
    (
        "2027",
        "Le mele caramellate",
        "Al mercatino di Natale, accanto alla cartoleria, fanno la loro comparsa le mele caramellate.",
        "anno2027",
    ),
    (
        "2028",
        "Apple pie per gli americani",
        "Galactic compra mele italiane e tedesche, zucchero e farina. Comincia a vendere torte di mele negli Stati Uniti.",
        "anno2028",
    ),
    (
        "2029",
        "La fabbrica e il portafoglio titoli",
        "Alla produzione delle torte si affiancano gli investimenti finanziari. Nel giornale si possono seguire gli acquisti dei titoli e i movimenti di banca.",
        "titoli",
    ),
    (
        "2030",
        "Le cheesecake le fa Bilbao",
        "Per vendere cheesecake bisogna costruire un’altra fabbrica? Galactic affida la produzione a Bilbao.",
        "anno2030",
    ),
    (
        "2031",
        "Una società negli Stati Uniti e una pasticceria in Francia",
        "L’espansione all’estero porta Galactic a confrontarsi con due nuovi investimenti.",
        "anno2031",
    ),
]
NAPOLI = [
    (
        "2030",
        "I primi due locali",
        "Antonio e Salvatore Esposito hanno aperto la prima pizzeria ai Navigli nel 2018. A marzo del 2030 aprono la seconda a Isola.",
        "storia",
    ),
    (
        "2031",
        "La terza pizzeria",
        "A luglio apre Porta Romana. Gli impasti arrivano dai Navigli e la farina si compra per tutte e tre le sedi. Quanto rende il nuovo locale?",
        "conti",
    ),
    (
        "2032-01",
        "Il passaggio di consegne",
        "Il commercialista va in pensione. A gennaio si riparte dai saldi di dicembre e dalle fatture che restano da pagare.",
        "storia",
    ),
    (
        "2032-02",
        "I pagamenti di febbraio",
        "Un bonifico può saldare più fatture. E una nota di credito può ridurre la somma che compare sull’estratto conto.",
        "",
    ),
    (
        "2032-03",
        "La polizza e la causa",
        "Una polizza assicurativa e una controversia con il condominio richiedono di stabilire quali costi competono all’esercizio.",
        "",
    ),
    (
        "2032-04",
        "Arrivano nuovi elementi",
        "Le informazioni ricevute ad aprile cambiano la valutazione della polizza e della causa. Si chiariscono anche i trasferimenti tra i locali.",
        "",
    ),
    (
        "2032-05",
        "La verifica dei mesi precedenti",
        "Il nuovo contabile riesamina le registrazioni dei mesi precedenti e corregge gli errori che individua.",
        "",
    ),
    (
        "2032-06",
        "Galactic si interessa a Napoli 1926",
        "I fratelli Esposito pensano di aprire una quarta pizzeria. Galactic valuta l’acquisto della società. I conti del semestre servono per la due diligence.",
        "brera",
    ),
    (
        "2032-07",
        "Quanto è rimasto in magazzino?",
        "Le tre pizzerie fanno l’inventario. Dai consumi vanno distinti gli scarti e i pasti del personale.",
        "",
    ),
    (
        "2032-08",
        "Due fornitori, lo stesso numero di fattura",
        "Officine Nord e Alba Tessili hanno emesso fatture con lo stesso numero. Un pagamento copre una fattura, una nota di credito e parte di un’altra fattura.",
        "",
    ),
    (
        play.PERIOD,
        "La contabilità di settembre",
        "Le tre pizzerie hanno chiuso il mese. Alcuni bonifici pagano fatture di agosto.",
        "",
    ),
]


def caption(period):
    return (
        period if len(period) == 4 else MONTHS[int(period[5:]) - 1] + " " + period[:4]
    )


def save(db, uid, role, model):
    if role not in ("admin", "accountant"):
        raise HTTPException(403)
    payload = model.model_dump(exclude={"version"})
    companies = set(model.companies)
    if (
        len(companies) != len(model.companies)
        or not model.title.strip()
        or not model.facts.strip()
    ):
        raise HTTPException(422, "Verifica aziende, titolo e fatti")
    if any(
        not name.strip() or not text.strip() or len(name) > 160
        for name, text in model.documents.items()
    ):
        raise HTTPException(422, "Verifica i documenti")
    previous = db.execute(
        "SELECT version,payload,seeds FROM play_chapters WHERE uid=? AND chapter=? ORDER BY version DESC LIMIT 1",
        (uid, model.chapter),
    ).fetchone()
    current = previous[0] if previous else 0
    if previous and set(json.loads(previous[1])["companies"]) != companies:
        raise HTTPException(409, "Le aziende del capitolo non possono cambiare")
    books = {c: play.snapshot(db, uid, c) for c in companies}
    seeds = {c: s["seed"] for c, s in books.items()}
    if previous and json.loads(previous[2]) != seeds:
        raise HTTPException(409, "I libri collegati al capitolo sono cambiati")
    if model.version != current:
        if (
            previous
            and model.version + 1 == current
            and json.loads(previous[1]) == payload
        ):
            return dict(chapter=model.chapter, version=current, replayed=True)
        raise HTTPException(409, "Rileggi la storia prima di aggiornare il capitolo")
    refs = {c + "|" + play.reference(r) for c, s in books.items() for r in s["rows"]}
    if set(model.entries) - refs:
        raise HTTPException(422, "Verifica azienda, data e protocollo delle scritture")
    db.execute(
        "INSERT INTO play_chapters(uid,chapter,version,payload,seeds) VALUES(?,?,?,?,?)",
        (
            uid,
            model.chapter,
            current + 1,
            json.dumps(payload),
            json.dumps(seeds),
        ),
    )
    return dict(chapter=model.chapter, version=current + 1, replayed=False)


def timeline(db, uid, s, notes):
    company = s["company"]
    chapters = []
    counts = defaultdict(set)
    for r in s["rows"]:
        for period in (r[0][:4], r[0][:7]):
            counts[period].add(play.reference(r))
    stories = {"napoli": NAPOLI, "galactic": GALACTIC}.get(company, ())
    slug = "napoli-1926" if company == "napoli" else "galactic-apple-factory"
    for period, title, facts, anchor in stories:
        chapters.append(
            dict(
                chapter="base-" + period,
                period=period,
                title=title,
                facts=facts,
                story=(
                    f"/static/shared/vera/{slug}/index.html#{anchor}" if anchor else ""
                ),
                exercise=company == "napoli" and period == play.PERIOD,
                companies=[company],
            )
        )
    if company == "napoli":
        next(c for c in chapters if c["period"] == "2032-06")["companies"] = [
            "galactic",
            "napoli",
        ]
    if company == "galactic":
        chapters.append(
            dict(
                chapter="base-2032-06",
                period="2032-06",
                title="Le pizzerie dei fratelli Esposito",
                facts="Galactic valuta l’acquisto di Napoli 1926 e chiede di esaminare i conti del primo semestre.",
                companies=["galactic", "napoli"],
            )
        )
    versions = defaultdict(list)
    for key, version, payload, seeds, created in db.execute(
        "SELECT chapter,version,payload,seeds,created FROM play_chapters WHERE uid=? ORDER BY version DESC",
        (uid,),
    ):
        if json.loads(seeds).get(company) != s["seed"]:
            continue
        versions[key].append(
            dict(json.loads(payload), version=version, created=created)
        )
    for history in versions.values():
        chapters.append(dict(history[0], previous=history[1:]))
    covered = {c["period"] for c in chapters}
    for period in counts:
        if len(period) == 7 and period not in covered and period[:4] not in covered:
            chapters.append(
                dict(
                    chapter="month-" + period,
                    period=period,
                    title="Movimenti del mese",
                    facts="",
                    companies=[company],
                )
            )
    for c in chapters:
        period = c["period"]
        c["label"] = caption(period)
        c["count"] = len(counts[period])
        c["notes"] = [
            dict(ref=k, title=notes[k][0]["title"], follow=notes[k][0]["follow_up"])
            for k in sorted(counts[period])
            if notes.get(k)
        ]
        c["url"] = (
            play.BASE
            + "?"
            + urlencode(dict(company=company, view="storia", chapter=c["chapter"]))
            + "#capitolo"
        )
    return sorted(
        chapters,
        key=lambda c: (c["period"], c.get("created", ""), c["chapter"]),
        reverse=True,
    )


def read(db, uid, model):
    s = play.snapshot(db, uid, model.company)
    chapters = timeline(db, uid, s, play.notes(db, uid, s))
    if model.chapter:
        return dict(chapters=[c for c in chapters if c["chapter"] == model.chapter])
    return dict(
        chapters=[
            {
                k: v
                for k, v in c.items()
                if k
                not in (
                    "previous",
                    "notes",
                    "entries",
                    "documents",
                    "evidence",
                    "facts",
                    "task",
                    "decision",
                    "follow_up",
                )
            }
            for c in chapters
        ]
    )
