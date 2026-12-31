"""Synthetic source documents. Amounts in EUR cents, positive unless explicitly signed."""

from datetime import date
from random import Random

PERIOD = "2032-09"
BRIEF = (
    "Tre pizzerie a Milano. Il fascicolo contiene i movimenti simulati di settembre. "
    "Per luglio e agosto sono disponibili solo esercitazioni parziali. Non presumere saldi iniziali riconciliati. "
    "Per i corrispettivi usa i riepiloghi mensili per sede, con i singoli giorni allegati. "
    "Gli importi IVA sono quelli dichiarati nei documenti della simulazione. "
    "Le distinte allegate ai movimenti bancari si riferiscono allo stesso evento. "
    "Le scritture non appartengono a registri fiscali o scadenziari ufficiali."
)


# Independent handover controls: August bank statement and signed July inventory
# (no August stock movement). Used for standalone fixture generation.
HANDOVER = {"B1": 26787798, "MG": 5906817}


def dossier(opening=None):
    if opening is None:
        opening = HANDOVER
    docs = {}

    def add(key, day, title, **fields):
        docs[key] = dict(id=key, date=f"{PERIOD}-{day:02d}", title=title, **fields)

    rng = Random(192609)
    pos = delivery = cash = 0
    for code, site, base in (
        ("NAV", "Navigli", 2730),
        ("ISO", "Isola", 2480),
        ("POR", "Porta Romana", 2290),
    ):
        days = []
        for day in range(1, 31):
            factor = 134 if date(2032, 9, day).weekday() >= 4 else 88
            gross = (base * factor + rng.randint(-29000, 29000)) // 10 * 10
            coins = gross * rng.randint(17, 25) // 100
            riders = gross * rng.randint(11, 18) // 100
            cards = gross - coins - riders
            tax = (gross + 5) // 11
            days.append(
                dict(
                    giorno=day,
                    contanti=coins,
                    pos=cards,
                    delivery=riders,
                    imponibile=gross - tax,
                    iva10=tax,
                    lordo=gross,
                )
            )
        totals = {k: sum(d[k] for d in days) for k in days[0] if k != "giorno"}
        pos += totals["pos"]
        cash += totals["contanti"]
        delivery += totals["delivery"]
        add("RT-" + code, 30, "Chiusure RT · " + site, totali=totals, chiusure=days)

    def bill(key, day, vendor, no, service, net, rate, due):
        tax = net * rate // 100
        add(
            key,
            day,
            ("Nota di credito" if net < 0 else "Fattura") + " · " + vendor + " · " + no,
            fornitore=vendor,
            numero=no,
            descrizione=service,
            imponibile=net,
            aliquota_percento=rate,
            iva=tax,
            totale=net + tax,
            scadenza=due,
        )

    bill(
        "F01",
        3,
        "Molino Ticino",
        "317",
        "Farine consegnate alle tre sedi, DDT 291–293",
        960000,
        4,
        "2032-09-27",
    )
    bill(
        "F02",
        6,
        "Caseificio Adda",
        "317",
        "Mozzarella, DDT 712–714",
        1540000,
        4,
        "2032-10-06",
    )
    bill(
        "F03",
        9,
        "Orto Lambro",
        "902",
        "Pomodori e basilico, consegna accettata",
        523000,
        4,
        "2032-09-27",
    )
    bill(
        "F04",
        12,
        "Officine Nord",
        "91",
        "Navigli · sostituzione guarnizioni forno, intervento ordinario",
        87000,
        22,
        "2032-10-12",
    )
    bill(
        "NC01",
        14,
        "Molino Ticino",
        "NC31",
        "Reso 12 sacchi fattura 317 del 3 settembre, detrarre dal saldo",
        -36000,
        4,
        "2032-09-27",
    )
    bill(
        "F05",
        16,
        "Alba Tessili",
        "96",
        "Lavanderia mensile, tre sedi",
        162000,
        22,
        "2032-10-16",
    )
    bill(
        "F06",
        18,
        "Dispensa Milano",
        "192",
        "Olio e conserve, consegna completa",
        1198000,
        10,
        "2032-10-18",
    )
    bill(
        "F07",
        20,
        "Birrificio Lario",
        "B53",
        "Birra e bibite, DDT 450",
        834000,
        22,
        "2032-10-20",
    )
    bill(
        "F08",
        22,
        "Energia Ticino",
        "E921",
        "Utenze delle tre sedi, settembre",
        592000,
        22,
        "2032-10-22",
    )
    bill(
        "F09",
        24,
        "Studio Rota",
        "A33",
        "Elaborazione cedolini settembre",
        82000,
        22,
        "2032-10-24",
    )
    bill(
        "F10",
        30,
        "Forno Verde",
        "77",
        "Ingredienti freschi consegnati a settembre",
        1420000,
        10,
        "2032-10-30",
    )
    add(
        "COPIA",
        4,
        "Email · Molino Ticino",
        testo="Vi rimando in PDF la copia di cortesia della 317 del 3 settembre, già trasmessa. Totale EUR 9.984,00.",
    )
    add(
        "PREV",
        17,
        "Preventivo · Officine Nord",
        testo="Nuova impastatrice Isola, EUR 8.900 più IVA. Offerta valida fino al 15 ottobre. Nessun ordine o acconto.",
    )
    add(
        "PAG09",
        30,
        "Prospetto paghe · Studio Rota",
        lordo=6320000,
        ritenute=1620000,
        netto=4700000,
        contributi_azienda=1832800,
        tfr=468000,
        nota="Bonifici stipendi disposti per il 5 ottobre. Contributi e ritenute non ancora versati.",
    )
    add(
        "MAG09",
        30,
        "Verbale d’inventario firmato",
        inizio=opening["MG"],
        finale_per_sede=dict(NAV=320500, ISO=264300, POR=232100),
        nota="Valori di costo. Nessun ammanco segnalato. Totali al netto IVA.",
    )
    add(
        "DDT89",
        29,
        "DDT 89 · Cascina Sud",
        testo="Consegna accettata a Porta Romana. Costo concordato al netto IVA di EUR 1.980,00. La fattura arriverà a ottobre.",
    )
    add(
        "MAIL",
        30,
        "Email · responsabile Isola",
        testo="Il titolare segnala una riparazione pagata con carta personale. Non ci ha ancora fornito ricevuta, data o importo.",
    )

    def bank(key, day, amount, detail, **extra):
        add(
            key,
            day,
            "Banca Ambrosia · " + key,
            movimento=amount,
            causale=detail,
            **extra,
        )

    bank(
        "R901",
        5,
        -30000,
        "Officine Nord, saldo residuo fattura 85 Porta Romana del 4 agosto. Vedi pagamento parziale R801.",
        fattura_saldata="85",
    )
    bank(
        "R902",
        8,
        -61000,
        "Alba Tessili fattura 84 del 7 agosto. La 85 risulta già saldata.",
        fattura_saldata="84",
    )
    bank(
        "R903",
        10,
        -1220000,
        "Canoni settembre Isola e Porta Romana, quietanza allegata. Importo complessivo senza IVA.",
    )
    bank(
        "R904",
        15,
        -366000,
        "Polizza RC annuale, premio unico senza IVA. Copertura 01/10/2032 – 30/09/2033.",
    )
    bank(
        "R905",
        27,
        -960960,
        "Molino Ticino fattura 317 al netto di NC31.",
        fattura_saldata="317",
    )
    bank("R906", 27, -543920, "Orto Lambro 902, saldo.", fattura_saldata="902")
    bank("R907", 29, -4900, "Spese mensili di tenuta conto.")
    bank(
        "R908",
        30,
        cash - 125000,
        "Versamento contanti delle tre sedi. Trattenuti in cassa EUR 1.250 degli incassi del mese.",
    )
    fee = pos * 95 // 10000
    bank(
        "R909",
        30,
        pos - fee,
        "Distinta POS settembre, tre sedi, intero mese.",
        canale="POS",
        lordo=pos,
        commissioni_senza_iva=fee,
    )
    fee = delivery * 15 // 100
    tax = fee * 22 // 100
    bank(
        "R910",
        30,
        delivery - fee - tax,
        "Rendiconto PizzaVia settembre, tutte le sedi. Fattura PV09 trattenuta nel bonifico.",
        canale="Delivery",
        lordo=delivery,
        commissioni=fee,
        iva22=tax,
    )
    movements = {k: d["movimento"] for k, d in docs.items() if "movimento" in d}
    add(
        "EC01",
        30,
        "Estratto conto · Banca Ambrosia",
        apertura=opening["B1"],
        movimenti=movements,
        chiusura=opening["B1"] + sum(movements.values()),
        nota="Riepilogo delle contabili incluse. Credito dei Bastioni senza movimenti nel mese.",
    )
    return dict(sorted(docs.items(), key=lambda pair: pair[1]["date"]))


DOCS = dossier()
