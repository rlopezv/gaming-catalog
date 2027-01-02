#!/usr/bin/env python3
"""Pasa un deseo de ``data/wishlist.csv`` al catálogo cuando ya se tiene en la mano.

Con los datos del deseo (nombre, plataforma, región, edición, formato, fecha de
lanzamiento, tienda y notas):

- reutiliza el juego de esa plataforma con el mismo título, o crea el juego y su
  ficha de plataforma (calidad ``Low``);
- reutiliza el producto con el mismo nombre, plataforma, región, edición y
  formato (sin edición indicada se entiende ``Standard``), o lo crea con su composición y, si el formato es conocido, su fila
  en ``physical_products.csv`` o ``digital_products.csv``;
- añade la posesión en ``owned.csv`` con la fecha de recepción;
- elimina el deseo.

Los nombres se comparan sin mayúsculas, acentos ni puntuación. Si hay más de un
candidato, no decide: se detiene y los muestra. Un recopilatorio o pack se
indica con ``--games`` y el título de cada juego.

Al final lista las entidades que quedan por curar (producto, juego y ficha de
plataforma con campos vacíos; ``N/D`` cuenta como ya investigado), para
investigarlas a continuación.

Por defecto solo simula y muestra las filas. ``--apply`` las escribe: añade al
final de cada tabla sin tocar las demás filas y reescribe solo la wishlist.
Después ejecuta ``tools/validate_data.py`` y ``tools/build_markdown.py``.

Uso:

    python3 tools/receive_wish.py "ANNO 117: Pax Romana"
    python3 tools/receive_wish.py wish-ps5-5494ba8fc25b --date 2026-12-28 --apply
    python3 tools/receive_wish.py "Castlevania Requiem" \\
        --games "Castlevania: Symphony of the Night" "Castlevania: Rondo of Blood"
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from new_id import make_id  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

WRITE_ORDER = [
    "games",
    "game_platforms",
    "products",
    "product_games",
    "physical_products",
    "digital_products",
    "owned",
]

STANDARD = "Standard"


class ReceiveError(Exception):
    pass


def normalized(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(c for c in value if not unicodedata.combining(c)).casefold()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value).split())


def text(value) -> str:
    return (value or "").strip()


def load(data_dir: Path):
    schema = json.loads((data_dir / "schema.json").read_text(encoding="utf-8"))
    tables = {}
    for name, spec in schema.items():
        path = data_dir / spec["file"]
        with path.open(encoding="utf-8-sig", newline="") as stream:
            tables[name] = list(csv.DictReader(stream))
    return schema, tables


def find_wish(wishlist, query):
    by_id = [row for row in wishlist if row["wish_id"] == query]
    if by_id:
        return by_id[0]
    by_name = [row for row in wishlist if normalized(row["product_name"]) == normalized(query)]
    if len(by_name) == 1:
        return by_name[0]
    if not by_name:
        raise ReceiveError(f"no hay ningún deseo con ID o nombre «{query}»")
    listing = "\n".join(f"  {r['wish_id']}  {r['product_name']} ({r['platform']})" for r in by_name)
    raise ReceiveError(f"hay varios deseos llamados «{query}»; indica el ID:\n{listing}")


def plan_reception(tables, wish, games=None, date=None, condition=""):
    """Devuelve {tabla: [filas nuevas]} y la lista de reutilizados, sin escribir."""
    platform = text(wish["platform"])
    name = text(wish["product_name"])
    if not platform or not name:
        raise ReceiveError(f"{wish['wish_id']}: el deseo necesita product_name y platform")
    titles = games or [name]
    taken = {key: {row[next(iter(row))] for row in rows} for key, rows in tables.items()}
    new = defaultdict(list)
    reused = []

    products = {row["product_id"]: row for row in tables["products"]}
    gp_platforms = defaultdict(set)
    for row in tables["game_platforms"]:
        gp_platforms[row["game_id"]].add(row["platform"])
    for row in tables["product_games"]:
        product = products.get(row["product_id"])
        if product:
            gp_platforms[row["game_id"]].add(product["platform"])

    game_ids = []
    for title in titles:
        matches = [
            g for g in tables["games"]
            if normalized(g["title"]) == normalized(title) and platform in gp_platforms[g["game_id"]]
        ]
        if len(matches) > 1:
            listing = "\n".join(f"  {g['game_id']}  {g['title']}" for g in matches)
            raise ReceiveError(f"varios juegos «{title}» en {platform}; resuélvelo a mano:\n{listing}")
        if matches:
            game_id = matches[0]["game_id"]
            reused.append(f"juego {game_id} ({matches[0]['title']})")
            if not any(
                r["game_id"] == game_id and r["platform"] == platform for r in tables["game_platforms"]
            ):
                new["game_platforms"].append(new_game_platform(game_id, platform, taken))
        else:
            game_id = make_id("game", f"{platform} {title}", taken["games"])
            taken["games"].add(game_id)
            new["games"].append({"game_id": game_id, "title": title, "developer": ""})
            new["game_platforms"].append(new_game_platform(game_id, platform, taken))
        game_ids.append(game_id)

    # Sin edición indicada = edición estándar.
    key = (text(wish["region"]), text(wish["edition"]) or STANDARD, text(wish["format"]))
    product_matches = [
        p for p in tables["products"]
        if p["platform"] == platform
        and normalized(p["product_name"]) == normalized(name)
        and tuple(text(p[f]) for f in ("region", "edition", "format")) == key
    ]
    if len(product_matches) > 1:
        listing = "\n".join(f"  {p['product_id']}" for p in product_matches)
        raise ReceiveError(f"varios productos iguales a «{name}»; resuélvelo a mano:\n{listing}")
    if product_matches:
        product_id = product_matches[0]["product_id"]
        reused.append(f"producto {product_id}")
    else:
        region, edition, fmt = key
        product_id = make_id("product", f"{platform} {name} {region} {edition}", taken["products"])
        taken["products"].add(product_id)
        new["products"].append({
            "product_id": product_id,
            "product_name": name,
            "platform": platform,
            "region": region,
            "edition": edition,
            "release_date": text(wish["release_date"]),
            "format": fmt,
            "publisher": "",
            "distributor": "",
            "distributor_es": "",
            "release_type": "Compilation" if len(game_ids) > 1 else "Single",
            "information_quality": "Low",
        })
        role = "included_game" if len(game_ids) > 1 else "standalone_game"
        for game_id in game_ids:
            new["product_games"].append({"product_id": product_id, "game_id": game_id, "role": role})
        if fmt == "Physical":
            new["physical_products"].append({"product_id": product_id})
        elif fmt == "Digital":
            new["digital_products"].append({"product_id": product_id})

    notes = "; ".join(
        part for part in (
            f"Tienda: {text(wish['store'])}" if text(wish["store"]) else "",
            text(wish["notes"]),
        ) if part
    )
    new["owned"].append({
        "owned_id": make_id("owned", f"{platform} {name}", taken["owned"]),
        "product_id": product_id,
        "acquired_date": date or dt.date.today().isoformat(),
        "condition": condition,
        "notes": notes,
    })
    return new, reused, curation_targets(tables, new, platform, game_ids, product_id)


def curation_targets(tables, new, platform, game_ids, product_id):
    """Entidades del alta que aún necesitan curación: [(entity_type, id, motivo)]."""
    products = {r["product_id"]: r for r in tables["products"] + new.get("products", [])}
    games = {r["game_id"]: r for r in tables["games"] + new.get("games", [])}
    targets = []
    product = products[product_id]
    # Solo los campos vacíos: N/D ya se investigó y no se encontró.
    missing = [f for f in ("release_date", "format", "publisher", "distributor") if not text(product.get(f))]
    if missing:
        targets.append(("product", product_id, "faltan " + ", ".join(missing)))
    for game_id in game_ids:
        if not text(games[game_id].get("developer")):
            targets.append(("game", game_id, "falta developer"))
        for gp in tables["game_platforms"] + new.get("game_platforms", []):
            if gp["game_id"] != game_id or gp["platform"] != platform:
                continue
            missing = [f for f in ("main_story_hours", "metacritic", "opencritic") if not text(gp.get(f))]
            if missing:
                targets.append(("game_platform", gp["game_platform_id"], "faltan " + ", ".join(missing)))
    return targets


def new_game_platform(game_id, platform, taken):
    gp_id = make_id("gp", game_id, taken["game_platforms"])
    taken["game_platforms"].add(gp_id)
    return {
        "game_platform_id": gp_id,
        "game_id": game_id,
        "platform": platform,
        "main_story_hours": "",
        "metacritic": "",
        "opencritic": "",
        "information_quality": "Low",
    }


def apply(data_dir, schema, tables, wish, new):
    for name in WRITE_ORDER:
        rows = new.get(name)
        if not rows:
            continue
        spec = schema[name]
        with (data_dir / spec["file"]).open("a", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=spec["columns"], lineterminator="\n", restval="")
            writer.writerows(rows)
    spec = schema["wishlist"]
    remaining = [row for row in tables["wishlist"] if row["wish_id"] != wish["wish_id"]]
    with (data_dir / spec["file"]).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=spec["columns"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(remaining)


def report(schema, wish, new, reused, targets, applied):
    print(f"Deseo {wish['wish_id']}: {wish['product_name']} ({wish['platform']})")
    for item in reused:
        print(f"  reutiliza {item}")
    for name in WRITE_ORDER:
        rows = new.get(name)
        if not rows:
            continue
        print(f"  {schema[name]['file']}: +{len(rows)}")
        for row in rows:
            print("    " + ",".join(row.get(c, "") for c in schema[name]["columns"]))
    print(f"  wishlist.csv: -1 ({wish['wish_id']})")
    if targets:
        print("Para curar:")
        for entity_type, entity_id, reason in targets:
            print(f"  {entity_type} {entity_id} ({reason})")
    if not applied:
        print("Simulación: nada escrito. Repite con --apply para escribir.")
    else:
        print("Escrito. Ejecuta tools/validate_data.py y tools/build_markdown.py.")


def main(argv=None, data_dir: Path = DATA) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("wish", help="wish_id o product_name exacto del deseo")
    parser.add_argument("--date", help="fecha de recepción YYYY-MM-DD (por defecto, hoy)")
    parser.add_argument("--condition", default="", help="estado de la copia")
    parser.add_argument("--games", nargs="+", help="títulos de los juegos si es un pack")
    parser.add_argument("--apply", action="store_true", help="escribir los cambios")
    args = parser.parse_args(argv)
    if args.date:
        try:
            dt.date.fromisoformat(args.date)
        except ValueError:
            parser.error("--date debe ser YYYY-MM-DD")
    try:
        schema, tables = load(data_dir)
        wish = find_wish(tables["wishlist"], args.wish)
        new, reused, targets = plan_reception(tables, wish, args.games, args.date, args.condition)
    except ReceiveError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if args.apply:
        apply(data_dir, schema, tables, wish, new)
    report(schema, wish, new, reused, targets, args.apply)
    return 0


if __name__ == "__main__":
    sys.exit(main())
