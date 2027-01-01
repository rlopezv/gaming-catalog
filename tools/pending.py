#!/usr/bin/env python3
"""Lista lo que falta por curar de lo que se posee en una plataforma.

Recorre los productos poseídos (``owned.csv``) de la plataforma y, para cada
uno, los campos de producto, de sus juegos y de sus fichas de plataforma que
están vacíos (sin investigar), en ``N/D`` (investigado, no encontrado) o
marcados con ``[*]`` (dato probable pendiente de confirmar). Sirve
de lista de trabajo para completarlos a mano, por ejemplo con la caja delante.

Uso:

    python3 tools/pending.py PS5
    python3 tools/pending.py SWITCH --copy   # incluye EAN, descarga e idioma
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
ND = "N/D"
TO_CONFIRM = "[*]"

PRODUCT_FIELDS = ["release_date", "publisher", "distributor"]
COPY_FIELDS = ["barcode", "download_content", "cover_language"]
GAME_FIELDS = ["developer"]
GP_FIELDS = ["main_story_hours", "metacritic", "opencritic"]


def load(name, data_dir):
    with (data_dir / f"{name}.csv").open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def gaps(row, fields):
    """{campo: 'vacío' | 'N/D' | '[*]'} de los campos sin dato o por confirmar."""
    out = {}
    for field in fields:
        value = (row.get(field) or "").strip()
        if not value:
            out[field] = "vacío"
        elif value == ND:
            out[field] = ND
        elif value.endswith(TO_CONFIRM):
            out[field] = TO_CONFIRM
    return out


def collect(platform, data_dir=DATA, copy=False):
    """[(producto, {campo: estado}, [(título, {campo: estado})])] ordenado por nombre."""
    owned = {row["product_id"] for row in load("owned", data_dir)}
    products = [p for p in load("products", data_dir) if p["platform"] == platform and p["product_id"] in owned]
    physical = {row["product_id"]: row for row in load("physical_products", data_dir)}
    games = {row["game_id"]: row for row in load("games", data_dir)}
    metrics = {(row["game_id"], row["platform"]): row for row in load("game_platforms", data_dir)}
    composition = {}
    for row in load("product_games", data_dir):
        composition.setdefault(row["product_id"], []).append(row["game_id"])

    result = []
    for product in sorted(products, key=lambda p: p["product_name"].casefold()):
        own = gaps(product, PRODUCT_FIELDS)
        if copy and product["format"] == "Physical":
            own.update(gaps(physical.get(product["product_id"], {}), COPY_FIELDS))
        per_game = []
        for game_id in composition.get(product["product_id"], []):
            game_gaps = gaps(games.get(game_id, {}), GAME_FIELDS)
            game_gaps.update(gaps(metrics.get((game_id, platform), {}), GP_FIELDS))
            if game_gaps:
                per_game.append((games.get(game_id, {}).get("title", game_id), game_gaps))
        if own or per_game:
            result.append((product, own, per_game))
    return result


def describe(field_gaps):
    return ", ".join(f"{field} ({state})" for field, state in field_gaps.items())


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("platform", choices=["PS4", "PS5", "PSVITA", "SWITCH", "SWITCH2"])
    parser.add_argument("--copy", action="store_true", help="incluir EAN, soporte e idioma de la caja")
    args = parser.parse_args(argv)
    result = collect(args.platform, copy=args.copy)
    for product, own, per_game in result:
        edition = "" if product["edition"] in ("", "Standard") else f" · {product['edition']}"
        print(f"- {product['product_name']}{edition} · {product['region'] or '-'} · {product['format']}")
        if own:
            print(f"    producto: {describe(own)}")
        for title, game_gaps in per_game:
            print(f"    {title}: {describe(game_gaps)}")
    print(f"\n{len(result)} productos con datos pendientes en {args.platform}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
