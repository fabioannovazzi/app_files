"""Shared pre-closing projections. Signed integer EUR cents, debit positive."""

from collections import defaultdict
from dataclasses import dataclass

NAPOLI_INCOME = set(
    "RI AC VR PE ON TR AF CM EN LV MA PA SE AM IN FI IT IMU ASS ACC DANNI MENSA SCARTI DIFINV".split()
)
CLOSINGS = (" | CE | Epilogo", " | SP | Chiusura", " | UT | Risultato")


def income_accounts(s):
    return s["income"] or (NAPOLI_INCOME if s["company"] == "napoli" else set())


def opening(s, year, income):
    result = defaultdict(int)
    past = [r for r in s["rows"] if r[0][:4] < year]
    if s["company"] == "napoli":
        # Opening journals already embody the previous year. Otherwise invert the
        # last closing entry, including the profit transferred to equity.
        if any(r[0][:4] == year and " | AP | Apertura" in r[3] for r in s["rows"]):
            return result
        closed = max((r[0] for r in past if r[3].endswith(CLOSINGS[1])), default="")
        for d, _, k, t, v in past:
            if d == closed and t.endswith(CLOSINGS[1]):
                result[k] -= v
            if d > closed:
                result["UT" if k in income else k] += v
    elif year >= "2032" and isinstance(s["carry"], dict) and s["carry"]:
        result.update(s["carry"])
        for r in s["extra"]:
            if r[10] and r[0][:4] == "2031":
                result["3545090" if r[2] in income else r[2]] += r[4]
        for r in past:
            if "2032" <= r[0][:4] < year:
                result["3545090" if r[2] in income else r[2]] += r[4]
    else:
        for d, _, k, t, v in past:
            result["3545090" if k in income else k] += v
    return result


@dataclass
class Projection:
    start: dict
    movements: dict
    balances: dict
    lines: list


def project(s, period, through=None):
    """Window YYYY or YYYY-MM. Apply prior movements exactly once, never future entries."""
    year = period[:4]
    start = opening(s, year, income_accounts(s))
    movements = defaultdict(lambda: [0, 0])
    lines = []
    for row in s["rows"]:
        d, _, k, t, v = row[:5]
        if d[:4] != year or (through and d > through) or d[: len(period)] > period:
            continue
        if s["company"] == "napoli" and t.endswith(CLOSINGS):
            continue
        if not d.startswith(period):
            start[k] += v
        else:
            movements[k][v < 0] += abs(v)
            lines.append(row)
    balances = dict(start)
    for k, (dr, cr) in movements.items():
        balances[k] = start[k] + dr - cr
    return Projection(start, movements, balances, lines)


def galactic_openings(seed, extra):
    """Opening table for the original browser and local mutation responses."""
    ledger = seed[6].get("ledger") if len(seed) > 6 else None
    if ledger:
        # Imported years carry an explicit opening and a formal closing.
        # Include the carry once, only when there is no explicit opening.
        income = set(seed[5])
        years = defaultdict(list)
        for row in [*seed[0], *extra]:
            if len(row) <= 10 or row[10]:
                years[int(row[0][:4])].append(row)
        carry = defaultdict(int)
        result = {}
        for y in sorted({ledger["first_year"], *years, *(year + 1 for year in years)}):
            rows = years.get(y, [])
            if any(len(r) > 7 and r[7] == "APERTURA" for r in rows):
                carry.clear()
            result[str(y)] = dict(carry)
            for r in rows:
                if len(r) > 7 and r[7] == "CHIUSURA":
                    continue
                code = r[2]
                carry[ledger["result"] if code in income else code] += r[4]
        return result
    s = dict(
        company="galactic",
        rows=[r[:5] for r in seed[0]] + [r[:5] for r in extra if r[10]],
        carry=seed[2],
        income=set(seed[5]),
        extra=extra,
    )
    return {
        str(y): dict(opening(s, str(y), income_accounts(s))) for y in range(2026, 2034)
    }
