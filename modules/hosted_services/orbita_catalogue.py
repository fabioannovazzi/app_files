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
