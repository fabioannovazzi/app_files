"""Manually reviewed, de-identified method samples. No private register access."""

from .orbita_history import require

_SAMPLES = [
    {
        "key": "M01",
        "title": "Ammortamento lineare mensile",
        "scope": "Piano mensile a quote costanti. Input già validati, mesi indicizzati, importi interi.",
        "source": 'import calendar\nfrom datetime import date\nRecord = dict\ndef end(index: int) -> str:\n    """Return the last day of an indexed month."""\n    y, m = divmod(index, 12)\n    return date(y, m + 1, calendar.monthrange(y, m + 1)[1]).isoformat()\n\ndef schedule(p: Record) -> list[Record]:\n    """Round cumulative depreciation half up in cents to avoid drift."""\n    base = p["cost"] - p["opening"] - p["residual"]\n    n = p["life"]\n    previous = p["opening"]\n    result = []\n    for i in range(1, n + 1):\n        total = p["opening"] + (2 * base * i + n) // (2 * n)\n        result.append(\n            dict(\n                date=end(p["start"] + i - 1),\n                amount=total - previous,\n                fund=total,\n                net=p["cost"] - total,\n            )\n        )\n        previous = total\n    return result',
        "sha256": "7f37fe73921ff7de47a29df8ec3318bb5aaa69bffdda1cc0aff637b1cd823b33",
    },
    {
        "key": "M02",
        "title": "Calendario fiscale",
        "scope": "Esercizio identificato dall’anno iniziale. Intervallo di dodici mesi.",
        "source": 'from datetime import date, timedelta\ndef fiscal(cfg, stamp):\n    return int(stamp[:4]) - (int(stamp[5:7]) < cfg.get("start_month", 1))\n\ndef bounds(cfg, year):\n    month = cfg.get("start_month", 1)\n    return (\n        date(year, month, 1).isoformat(),\n        (date(year + 1, month, 1) - timedelta(days=1)).isoformat(),\n    )',
        "sha256": "4832cd018ab58c434d45bea547bd11fd4d5b94879f1b83839dec9248a25964fd",
    },
    {
        "key": "M03",
        "title": "Costo ammortizzato",
        "scope": "Prestito a tasso fisso, intervalli annuali interi e quote capitale positive. Importi in centesimi. Verificare applicabilità e fonti per ogni pratica.",
        "source": "from decimal import Decimal as D, localcontext, ROUND_HALF_UP\ndef piano(nominale, costo, tasso, quote, anno):\n    with localcontext() as ctx:\n        ctx.prec = 50\n        r = D(tasso)\n        if not quote or sum(quote) != nominale or min(quote)<=0 or not 0<=costo<nominale or r<0:\n            raise ValueError(\"Controllare capitale, rate, tasso e costo\")\n        def cent(x):\n            return int(x.to_integral_value(rounding=ROUND_HALF_UP))\n        residuo = nominale\n        pagamenti = []\n        for q in quote:\n            pagamenti.append(q + cent(r*residuo))\n            residuo -= q\n        netto = nominale-costo\n        def va(i):\n            return sum(p/(1+i)**k for k,p in enumerate(pagamenti,1))\n        lo,hi = D(0),D(1)\n        while va(hi)>netto:\n            hi *= 2\n        for _ in range(180):\n            mid = (lo+hi)/2\n            if va(mid)>netto:\n                lo=mid\n            else:\n                hi=mid\n        i = (lo+hi)/2\n        assert abs(va(i)-netto)<D('1e-30')\n        libro = netto\n        righe = []\n        for k,(q,p) in enumerate(zip(quote,pagamenti),1):\n            calcolato = cent(i*libro)\n            onere = calcolato if k<len(quote) else p-libro\n            fine = libro+onere-p\n            residuo = nominale-sum(quote[:k])\n            righe.append(dict(anno=anno+k, apertura=libro, capitale=q, interessi=p-q,\n                              rata=p, onere=onere, quota_costo=onere-(p-q),\n                              rettifica_arrotondamento=onere-calcolato,\n                              debito=fine, nominale=residuo))\n            libro = fine\n        assert libro==0 and sum(x['quota_costo'] for x in righe)==costo\n        return dict(netto=netto,tie=str(i),piano=righe,\n                    totali={a:sum(x[a] for x in righe) for a in\n                            ('capitale','interessi','rata','onere','quota_costo')})",
        "sha256": "7052a57d5226957788526d70e7babcc45b74561dbb7877218ccb17f537b3ebf3",
    },
    {
        "key": "M04",
        "title": "Arrotondamento di costi unitari",
        "scope": "Frazioni positive, arrotondamento alla più vicina unità.",
        "source": "from fractions import Fraction\ndef rounded(x: Fraction) -> int:\n    return (2 * x.numerator + x.denominator) // (2 * x.denominator)",
        "sha256": "1731c352c04348cf86610b35e00002c9fab73e7905f4507b59c7327562b078b9",
    },
    {
        "key": "M05",
        "title": "Debiti a costo ammortizzato",
        "scope": "Rate equidistanti, frequenza variabile, preammortamento e tassi a scalini. Sperimentale.",
        "source": '''"""Prestiti a periodi uguali, importi in centesimi, tassi annui in punti base."""
from decimal import Decimal as D, localcontext, ROUND_HALF_UP
from datetime import date
import json

def cent(x):
    return int(x.to_integral_value(rounding=ROUND_HALF_UP))

def piano(nominale, costo, frequenza, rate):
    with localcontext() as ctx:
        ctx.prec = 55
        if not all(type(x) is int for x in (nominale,costo,frequenza)) or not (0<=costo<nominale and frequenza>0):
            raise ValueError("parametri iniziali")
        residuo, data = nominale, date.min
        righe = []
        for giorno, quota, bp in rate:
            if not (date.fromisoformat(giorno)>data and type(quota) is type(bp) is int
                    and bp>=0 and 0<=quota<=residuo and residuo>0):
                raise ValueError("piano non valido")
            data = date.fromisoformat(giorno)
            cedola = cent(D(residuo)*bp/(10000*frequenza))
            residuo -= quota
            righe.append(dict(data=giorno, capitale=quota, interessi=cedola,
                              pagamento=quota+cedola, nominale_finale=residuo))
        if residuo:
            raise ValueError("rimborso incompleto")
        netto = nominale-costo
        def va(r):
            return sum(x['pagamento']/(1+r)**i for i,x in enumerate(righe,1))
        lo, hi = D(0), D(1)
        while va(hi)>netto:
            hi *= 2
        for _ in range(170):
            mid = (lo+hi)/2
            if va(mid)>netto:
                lo = mid
            else:
                hi = mid
        r = lo if va(lo)==netto else (lo+hi)/2
        if abs(va(r)-netto)>D('1e-18'):
            raise ArithmeticError("VA")
        saldo = D(netto)
        anni = {}
        for x in righe:
            prima = cent(saldo)
            saldo = saldo*(1+r)-x['pagamento']
            onere = cent(saldo)+x['pagamento']-prima
            x.update(apertura=prima, C17=onere, rettifica=onere-x['interessi'], chiusura=cent(saldo))
            anno = anni.setdefault(x['data'][:4],dict(capitale=0,interessi=0,pagamento=0,C17=0,rettifica=0))
            for k in anno:
                anno[k] += x[k]
        totali = {k:sum(a[k] for a in anni.values()) for k in anno}
        if cent(saldo) or totali['rettifica']!=costo:
            raise ArithmeticError("quadratura")
        return dict(netto=netto,tie_periodo=format(r,'.16f'),tie_annuo=format((1+r)**frequenza-1,'.16f'),
                    righe=righe,anni=anni,totali=totali)
''',
        "sha256": "23216e9afd07e525da9cbffc76ab9ad4dabec1a92f5c17c2057f913be7c1c086",
    },
    {
        "key": "M06",
        "title": "Debiti a costo ammortizzato con date irregolari",
        "scope": "Proposta sperimentale da revisionare. Alternativa a M05. Erogazione unica alla pari, cedole semplici ACT e rendimento composto ACT con divisori fissi distinti. Tassi annui predeterminati non negativi, chiusure solari.",
        "source": '''"""Prestiti a date irregolari, una sola erogazione alla pari, esercizi solari.
Unità intere minime di moneta, tassi semplici in punti base, basi ACT fisse.
Ogni riga termina una cedola. Nessuna indicizzazione o opzione.
"""
from datetime import date
from decimal import Decimal as D, localcontext, ROUND_HALF_UP

def cent(x):
    return int(x.to_integral_value(rounding=ROUND_HALF_UP))

def valida(x, minimo=0):
    if type(x) is not int or x < minimo:
        raise ValueError("intero fuori dominio")
    return x

def piano(inizio, nominale, costo, rate, base_cedola=360, base_tir=365):
    with localcontext() as ctx:
        ctx.prec = 60
        origine = prec = date.fromisoformat(inizio)
        residuo = valida(nominale, 1)
        netto = nominale - valida(costo)
        if netto <= 0 or not rate:
            raise ValueError("netto o piano non valido")
        divisore = 10000 * valida(base_cedola, 1)
        anno = valida(base_tir, 1)
        def frazione(a, b):
            return D((b-a).days)/anno
        def cedola(c, bp, gg):
            return (2*c*bp*gg + divisore)//(2*divisore)
        flussi = {}
        for data, quota, bp in rate:
            fine = date.fromisoformat(data)
            if fine <= prec or not residuo or valida(quota) > residuo:
                raise ValueError("ordine o capitale non valido")
            gg = (fine-prec).days
            interesse = cedola(residuo, valida(bp), gg)
            flussi[fine] = dict(data=fine.isoformat(), giorni=gg, bp=bp,
                                iniziale=residuo, capitale=quota, cedola=interesse,
                                pagamento=quota+interesse, residuo=residuo-quota)
            residuo -= quota
            prec = fine
        if residuo:
            raise ValueError("capitale non estinto")
        def va(t, data=origine):
            return sum((v['pagamento']/(1+t)**frazione(data,d)
                        for d,v in flussi.items() if d>data), D(0))
        def tir(valore):
            lo, hi = D(0), D(1)
            if va(lo) == valore:
                return lo
            while va(hi) > valore:
                hi *= 2
            for _ in range(190):
                mid = (hi+lo)/2
                if va(mid)>valore:
                    lo = mid
                else:
                    hi = mid
            r = (lo+hi)/2
            if abs(va(r)-valore)>D("1e-18"):
                raise ArithmeticError("radice non verificata")
            return r
        t = tir(netto)
        tagli = {date(y,12,31) for y in range(origine.year, fine.year+1)}
        saldi, anni = [], []
        precedente = stacco = origine
        valore = D(netto)
        apertura = netto
        residuo = nominale
        pagato = interessi = rimborso = maturato_prec = 0
        for d in sorted(set(flussi) | tagli):
            f = flussi.get(d, {})
            uscita = f.get('pagamento',0)
            prima = cent(valore)
            valore = valore*(1+t)**frazione(precedente,d)-uscita
            if abs(valore-va(t,d))>D("1e-16"):
                raise ArithmeticError("discordanza con il VA residuo")
            saldo = cent(valore)
            onere = saldo+uscita-prima
            saldi.append(dict(data=d.isoformat(), giorni=(d-precedente).days,
                              apertura=prima, onere=onere, pagato=uscita, saldo=saldo))
            pagato += uscita
            if f:
                residuo = f['residuo']
                stacco = d
                interessi += f['cedola']
                rimborso += f['capitale']
            if d in tagli:
                bp = next((v['bp'] for k,v in flussi.items() if k>d),0)
                maturato = cedola(residuo,bp,(d-stacco).days)
                competenza = interessi + maturato - maturato_prec
                ce = saldo + pagato - apertura
                anni.append(dict(anno=d.year, apertura=apertura, capitale=rimborso,
                                 cedole_pagate=interessi, pagato=pagato, nominale=residuo,
                                 cedola_maturata_non_pagata=maturato, interessi_nominali=competenza,
                                 rettifica=ce-competenza, onere=ce, saldo=saldo))
                apertura, maturato_prec = saldo, maturato
                pagato = interessi = rimborso = 0
            precedente = d
        totale = sum(x['pagamento'] for x in flussi.values())
        if (saldo or sum(a['rettifica'] for a in anni)!=costo or
            sum(a['onere'] for a in anni)!=totale-netto):
            raise ArithmeticError("mancata quadratura")
        return dict(valore_iniziale=netto, tir=str(t), tir_senza_costo=str(tir(nominale)),
                    va_iniziale=cent(va(t)), rate=list(flussi.values()), movimenti=saldi,
                    esercizi=anni, totale_rate=totale, totale_cedole=totale-nominale,
                    totale_oneri=totale-netto)
''',
        "sha256": "3687005f2f4d8ff607719b9ccd2310f7345453c15ba0263f01ff04c031807611",
    },
]


def catalogue(key=None):
    if key is None:
        return [
            dict(key=x["key"], title=x["title"], scope=x["scope"], sha256=x["sha256"])
            for x in _SAMPLES
        ]
    item = next((x for x in _SAMPLES if x["key"] == key), None)
    require(item is not None, "Unknown method")
    return dict(item)
