"""Rebuild the Napoli asset experiment from an unchanged IMU ledger."""

from __future__ import annotations
import csv, json, sqlite3, sys, tempfile, shutil
from pathlib import Path
from contextlib import closing
import studio
from modules.hosted_services import orbita_local, orbita_assets

__all__ = ["opening", "execute", "read"]


def read(root):
    with closing(
        sqlite3.connect(
            (root.resolve() / "state.sqlite3").as_uri() + "?mode=ro", uri=True
        )
    ) as db:
        rev, lines = db.execute("select revision,payload from state").fetchone()
        return (
            rev,
            json.loads(lines),
            json.loads(db.execute("select metadata from books").fetchone()[0]),
            db.execute("select email from members where id=1").fetchone()[0],
        )


def execute(root, action, data):
    rev, _, _, actor = read(root)
    return orbita_local.execute(
        root,
        actor,
        dict(
            workspace=1,
            revision=rev,
            event_id=f"cespiti-{rev}",
            action=action,
            data=data,
        ),
    )


def opening():
    assets = []
    with Path("Documenti/Cespiti.csv").open(encoding="utf-8-sig") as stream:
        for r in csv.DictReader(stream, delimiter=";"):
            if r["anno"] == "2031":
                assets.append(
                    dict(
                        id=r["cespite"],
                        site=r["sede"],
                        name=r["categoria"],
                        service=r["entrata"],
                        cost=int(r["costo"]),
                        opening=int(r["fondo_finale"]),
                        life=int(r["netto"]) * 12 // int(r["quota"]),
                        residual=0,
                        account="IM",
                        fund="FA",
                        expense="AM",
                    )
                )
    assets.extend(json.loads(Path("Documenti/Navigli.json").read_text()))
    return dict(
        date="2032-06-30",
        assets=assets,
        closing="2031-03184",
        existing={
            "NAV/FA": "LAB923867",
            "ISO/FA": "LAB923877",
            "POR/FA": "LAB923887",
            "NAV/FAM": "LAB923908",
        },
        source="Cespiti.csv 2031 e Navigli.json",
        reason="Ripresa al netto delle quote pregresse. Mesi residui dal netto e dalla quota annuale. Terreno separato.",
    )
