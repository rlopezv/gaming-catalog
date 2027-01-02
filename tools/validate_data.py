#!/usr/bin/env python3
"""Validate the normalized CSV tables in data/ against data/schema.json."""

import csv
import re
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SCHEMA = json.loads((DATA / "schema.json").read_text(encoding="utf-8"))
# Marcador para un dato investigado que no se ha podido averiguar. Vacío = aún
# sin investigar. No se admite en claves, referencias ni en estos campos:
UNKNOWN = "N/D"
NO_UNKNOWN = {"title", "product_name", "platform", "release_type", "information_quality", "role"}
# Sufijo para un dato probable pendiente de confirmar («PLAION [*]»). Solo en
# los campos de texto libre de empresas:
TO_CONFIRM = "[*]"
CONFIRMABLE = {"publisher", "distributor", "distributor_es", "developer"}
errors = []
warnings = []


def text(value):
    return (value or "").strip()


def load_tables():
    tables = {}
    for name, spec in SCHEMA.items():
        path = DATA / spec["file"]
        if not path.exists():
            errors.append(f"{path.relative_to(ROOT)}: falta el archivo")
            tables[name] = []
            continue
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != spec["columns"]:
                errors.append(
                    f"{path.relative_to(ROOT)}: cabecera distinta\n"
                    f"  esperada: {spec['columns']}\n"
                    f"  actual:   {reader.fieldnames}"
                )
                tables[name] = []
                continue
            tables[name] = list(reader)
    return tables


def validate_rows(tables):
    indexes = {}
    for name, rows in tables.items():
        spec = SCHEMA[name]
        key = spec.get("key")
        key_fields = key if isinstance(key, list) else [key] if key else []
        seen = set()
        for line_no, row in enumerate(rows, start=2):
            location = f"data/{spec['file']}:{line_no}"
            if key_fields:
                value = tuple(text(row.get(field)) for field in key_fields)
                if any(not part for part in value):
                    errors.append(f"{location}: clave primaria vacía ({key_fields})")
                elif value in seen:
                    errors.append(f"{location}: clave primaria duplicada {value}")
                seen.add(value)

            for field, value in row.items():
                if text(value) == UNKNOWN and (
                    field in key_fields or field in spec.get("references", {}) or field in NO_UNKNOWN
                ):
                    errors.append(f"{location}: {field} no admite {UNKNOWN}")
                if TO_CONFIRM in text(value):
                    if field not in CONFIRMABLE:
                        errors.append(f"{location}: {field} no admite {TO_CONFIRM}")
                    elif not text(value).endswith(" " + TO_CONFIRM) or text(value) == TO_CONFIRM or text(value).count(TO_CONFIRM) > 1:
                        errors.append(f"{location}: {field}={value!r}: {TO_CONFIRM} va una vez, al final y tras un valor")

            for field, allowed in spec.get("enums", {}).items():
                value = text(row.get(field))
                if value and value != UNKNOWN and value not in allowed:
                    errors.append(f"{location}: {field}={value!r} no permitido")

            for field, bounds in spec.get("numeric", {}).items():
                value = text(row.get(field))
                if not value or value == UNKNOWN:
                    continue
                # «82 tbd»: media de 1 a 3 críticas, sin Metascore oficial.
                if bounds.get("tbd") and value.endswith(" tbd"):
                    value = value[:-4]
                    if not value.isdigit():
                        errors.append(f"{location}: {field} tbd debe ser un entero: {row.get(field)!r}")
                        continue
                try:
                    number = float(value)
                except ValueError:
                    errors.append(f"{location}: {field}={value!r} no es numérico")
                    continue
                if "min" in bounds and number < bounds["min"]:
                    errors.append(f"{location}: {field} por debajo de {bounds['min']}")
                if "max" in bounds and number > bounds["max"]:
                    errors.append(f"{location}: {field} por encima de {bounds['max']}")

            for field in spec.get("dates_iso", []):
                value = text(row.get(field))
                if value and value != UNKNOWN:
                    try:
                        date.fromisoformat(value)
                    except ValueError:
                        errors.append(f"{location}: {field}={value!r} no es una fecha ISO válida")

        if isinstance(key, str):
            indexes[name] = {text(row.get(key)) for row in rows if text(row.get(key))}

    for name, rows in tables.items():
        spec = SCHEMA[name]
        for line_no, row in enumerate(rows, start=2):
            location = f"data/{spec['file']}:{line_no}"
            for field, reference in spec.get("references", {}).items():
                value = text(row.get(field))
                if not value:
                    continue
                target_table, target_field = reference.split(".", 1)
                if SCHEMA[target_table].get("key") != target_field:
                    errors.append(f"{location}: referencia mal definida {field} -> {reference}")
                elif value not in indexes.get(target_table, set()):
                    errors.append(f"{location}: {field}={value!r} no existe en {target_table}")

    validate_relationships(tables, indexes)


# Tipos de contenido gratuito que no está en el soporte (physical_products.download_content).
DOWNLOAD_CONTENT = ("Juegos", "DLC", "Actualización", "Funciones en línea", "Mejora a PS5", "Mejora a Switch 2")


def validate_relationships(tables, indexes):
    for row in tables["games"]:
        url = text(row.get("igdb_url"))
        if url and url != UNKNOWN and not re.fullmatch(r"https://www\.igdb\.com/games/[a-z0-9-]+", url):
            errors.append(f"{row['game_id']}: igdb_url={url!r} no es una ficha de IGDB")
        if text(row.get("igdb_original")) and not url:
            errors.append(f"{row['game_id']}: igdb_original sin igdb_url")

    products = {text(row["product_id"]): row for row in tables["products"]}
    for row in tables["products"]:
        # El distribuidor español solo se recoge aparte en las ediciones paneuropeas.
        if text(row.get("distributor_es")) and text(row.get("region")) != "EUR":
            errors.append(f"{row['product_id']}: distributor_es solo se usa en productos EUR")
    physical = {text(row["product_id"]) for row in tables["physical_products"]}
    digital = {text(row["product_id"]) for row in tables["digital_products"]}
    if physical & digital:
        errors.append("Un producto aparece como físico y digital a la vez")

    for product_id, row in products.items():
        media = text(row.get("format"))
        if media == "Physical" and product_id not in physical:
            errors.append(f"{product_id}: falta su fila en physical_products.csv")
        elif media == "Digital" and product_id not in digital:
            errors.append(f"{product_id}: falta su fila en digital_products.csv")
        elif media in ("", UNKNOWN) and (product_id in physical or product_id in digital):
            errors.append(f"{product_id}: tiene detalle de medio pero format no está confirmado")

    contents = {}
    for row in tables["product_games"]:
        contents.setdefault(text(row["product_id"]), set()).add(text(row["game_id"]))
    for product_id, product in products.items():
        member_count = len(contents.get(product_id, set()))
        if member_count == 0:
            errors.append(f"{product_id}: producto sin juegos en product_games.csv")
        if text(product.get("release_type")) == "Single" and member_count != 1:
            errors.append(f"{product_id}: producto Single con {member_count} juegos")
        # Las notas de un juego suelto van en game_platforms; aquí solo las del recopilatorio.
        if text(product.get("release_type")) != "Compilation":
            for field in ("metacritic", "opencritic"):
                if text(product.get(field)):
                    errors.append(f"{product_id}: {field} solo se rellena en recopilatorios")

    # download_content: «No» o tipos de contenido separados por «;». «Juegos» va a la par
    # con los download_game del producto, que dicen cuáles.
    with_download_games = {text(row["product_id"]) for row in tables["product_games"]
                           if text(row.get("role")) == "download_game"}
    for row in tables["physical_products"]:
        product_id = text(row["product_id"])
        photo = text(row.get("box_photo"))
        if photo and not re.fullmatch(r"\d{4}-\d{2}-\d{2}-\d{2}\.(png|jpe?g|heic|webp)", photo):
            errors.append(f"{product_id}: box_photo={photo!r} no sigue el formato AAAA-MM-DD-NN.ext")
        value = text(row.get("download_content"))
        if value in ("", UNKNOWN, "No"):
            parts = []
        else:
            parts = [part.strip() for part in value.split(";")]
            for part in parts:
                if part not in DOWNLOAD_CONTENT:
                    errors.append(f"{product_id}: download_content={part!r} no es uno de {', '.join(DOWNLOAD_CONTENT)}")
        if product_id in with_download_games and "Juegos" not in parts:
            errors.append(f"{product_id}: tiene un download_game pero download_content no incluye «Juegos»")
        if "Juegos" in parts and product_id not in with_download_games:
            errors.append(f"{product_id}: download_content incluye «Juegos» sin ningún download_game")

    platforms_by_game = {}
    for row in tables["game_platforms"]:
        platforms_by_game.setdefault(text(row["game_id"]), set()).add(text(row["platform"]))
        # score_platform: las notas son de la versión original en otra plataforma.
        origin = text(row.get("score_platform"))
        if origin:
            if origin == text(row.get("platform")):
                errors.append(f"{row['game_platform_id']}: score_platform igual a platform; déjalo vacío")
            if not any(text(row.get(f)) not in ("", UNKNOWN) for f in ("metacritic", "opencritic")):
                errors.append(f"{row['game_platform_id']}: score_platform sin ninguna nota numérica")
    for row in tables["product_games"]:
        product = products.get(text(row["product_id"]))
        if not product:
            continue
        game_platforms = platforms_by_game.get(text(row["game_id"]), set())
        if game_platforms and text(product.get("platform")) not in game_platforms:
            errors.append(
                f"{row['product_id']}: el juego no tiene game_platform "
                f"para {product.get('platform')}"
            )

    for line_no, row in enumerate(tables["wishlist"], start=2):
        if not text(row.get("product_name")):
            errors.append(f"data/wishlist.csv:{line_no}: falta product_name")
        if not text(row.get("platform")):
            errors.append(f"data/wishlist.csv:{line_no}: falta platform")
        if text(row.get("store")) and not text(row.get("status")):
            errors.append(
                f"data/wishlist.csv:{line_no}: store requiere status Reserved o Purchased"
            )
    seen_wishes = {}
    for line_no, row in enumerate(tables["wishlist"], start=2):
        key = (text(row.get("platform")), " ".join(text(row.get("product_name")).casefold().split()))
        if key in seen_wishes:
            warnings.append(
                f"data/wishlist.csv:{line_no}: «{text(row.get('product_name'))}» "
                f"({key[0]}) repetido; ya está en la línea {seen_wishes[key]}"
            )
        seen_wishes.setdefault(key, line_no)


def main():
    tables = load_tables()
    validate_rows(tables)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import colecciones

    extra_errors, extra_warnings = colecciones.validate(DATA)
    errors.extend(extra_errors)
    warnings.extend(extra_warnings)
    for warning in warnings:
        print("AVISO ", warning)
    for error in errors:
        print("ERROR ", error)
    print(f"\n{len(errors)} errores, {len(warnings)} avisos.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
