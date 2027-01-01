"""Fiscal years are labelled by the year of their first day. Tax dates stay civil."""

from datetime import date, timedelta
from collections import defaultdict


def fiscal(cfg, stamp):
    return int(stamp[:4]) - (int(stamp[5:7]) < cfg.get("start_month", 1))


def bounds(cfg, year):
    month = cfg.get("start_month", 1)
    return (
        date(year, month, 1).isoformat(),
        (date(year + 1, month, 1) - timedelta(days=1)).isoformat(),
    )


def carry(cfg, income, rows, year):
    result = defaultdict(int)
    latest = max(
        (
            fiscal(cfg, r[0])
            for r in rows
            if len(r) > 10
            and r[10]
            and r[7] == "APERTURA"
            and fiscal(cfg, r[0]) <= year
        ),
        default=0,
    )
    for r in rows:
        if len(r) > 10 and not r[10]:
            continue
        y = fiscal(cfg, r[0])
        if y > year or y < latest:
            continue
        phase = r[7] if len(r) > 7 else ""
        if y == year:
            if phase == "APERTURA":
                return defaultdict(int)
            continue
        if phase == "CHIUSURA":
            continue
        result[cfg["result"] if r[2] in income else r[2]] += r[4]
    return result
