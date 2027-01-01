#!/usr/bin/env python3
"""Prepare a non-destructive migration from the legacy catalog CSVs to data/."""

import argparse
import csv
import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "data" / "schema.json"
SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
LEGACY_GAMES = ROOT / "games"
LEGACY_WISHLIST = ROOT / "wishlist.csv"
QUALITY = {"Alta": "High", "Media": "Medium", "Baja": "Low"}
FORMAT = {"Físico": "Physical", "Digital": "Digital"}
RELEASE_TYPE = {"Juego Único": "Single", "Recopilatorio": "Compilation"}
REGION_ALIASES = {
    "EUR-GER": "EUR-DE",
    "EUR-ITA": "EUR-IT",
    "EUT-IT": "EUR-IT",
}


def clean(value):
    return (value or "").strip()


def canonical_region(value):
    value = clean(value)
    return REGION_ALIASES.get(value, value)


def normalized(value):
    return " ".join(clean(value).casefold().split())


def stable_id(prefix, parts):
    raw = json.dumps(parts, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    slug = unicodedata.normalize("NFKD", str(parts[0] if isinstance(parts, list) else parts))
    slug = "".join(c for c in slug if not unicodedata.combining(c)).casefold()
    slug = re.sub(r"[^a-z0-9]+", "-", slug).strip("-")[:36] or "item"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]
    return f"{prefix}-{slug}-{digest}"


def source_files():
    return sorted(LEGACY_GAMES.glob("*.csv"))


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def canonical_date(value, location, warnings):
    value = clean(value)
    if not value:
        return ""
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        warnings.append(
            f"{location}: fecha no válida {value!r}; campo destino vacío, "
            "valor original accesible en el CSV fuente"
        )
        return ""


def make_dataset():
    warnings = []
    legacy = []
    for path in source_files():
        platform = path.stem.upper()
        for line_no, row in enumerate(read_rows(path), start=2):
            title = clean(row.get("Título"))
            if not title:
                warnings.append(f"{path.relative_to(ROOT)}:{line_no}: fila sin título omitida")
                continue
            legacy.append({
                "source_file": path.relative_to(ROOT).as_posix(),
                "source_row": str(line_no),
                "platform": platform,
                "row": row,
            })

    games_by_key = {}
    developers_by_key = defaultdict(set)
    game_id_by_source = {}
    for entry in legacy:
        row = entry["row"]
        key = (entry["platform"], normalized(row.get("Título")))
        game_id = stable_id("game", key)
        game_id_by_source[(entry["source_file"], entry["source_row"])] = game_id
        games_by_key[key] = {
            "game_id": game_id,
            "title": clean(row.get("Título")),
            "developer": "",
        }
        developers_by_key[key].update(
            name.strip() for name in clean(row.get("Desarrollador")).split(";")
            if name.strip()
        )
    for key, game in games_by_key.items():
        game["developer"] = "; ".join(sorted(developers_by_key[key], key=str.casefold))

    game_platform_rows = {}
    game_platform_id_by_source = {}
    for entry in legacy:
        row = entry["row"]
        source_key = (entry["source_file"], entry["source_row"])
        game_id = game_id_by_source[source_key]
        quality = QUALITY.get(clean(row.get("Calidad de información")), "")
        raw_metrics = (
            clean(row.get("Duración")),
            clean(row.get("Metacritic")),
            clean(row.get("Opencritic")),
            quality,
        )
        metric_key = (game_id, *raw_metrics)
        gp_id = stable_id("gp", metric_key)
        game_platform_rows[gp_id] = {
            "game_platform_id": gp_id,
            "game_id": game_id,
            "platform": entry["platform"],
            "main_story_hours": raw_metrics[0],
            "metacritic": raw_metrics[1],
            "opencritic": raw_metrics[2],
            "information_quality": quality,
        }
        game_platform_id_by_source[source_key] = gp_id

    product_rows = {}
    product_game_pairs = set()
    physical_rows = {}
    digital_rows = {}
    owned_rows = {}
    legacy_map_rows = []
    source_product_keys = defaultdict(list)

    for entry in legacy:
        row = entry["row"]
        source_key = (entry["source_file"], entry["source_row"])
        legacy_identifier = clean(row.get("Identificador")) or clean(row.get("Título"))
        raw_format = clean(row.get("Formato"))
        region = canonical_region(row.get("Región"))
        product_key = (
            entry["platform"],
            normalized(legacy_identifier),
            region,
            clean(row.get("Edición")),
            clean(row.get("Fecha de Lanzamiento")),
            raw_format,
            clean(row.get("Publisher")),
            clean(row.get("Distribuidor")),
            clean(row.get("Tipo de Lanzamiento")),
        )
        product_id = stable_id("product", product_key)
        source_product_keys[product_id].append(entry)

        product_rows[product_id] = {
            "product_id": product_id,
            "product_name": legacy_identifier,
            "platform": entry["platform"],
            "region": region,
            "edition": clean(row.get("Edición")),
            "release_date": canonical_date(
                row.get("Fecha de Lanzamiento"),
                f"{entry['source_file']}:{entry['source_row']}",
                warnings,
            ),
            "format": FORMAT.get(raw_format, ""),
            "publisher": clean(row.get("Publisher")),
            "distributor": clean(row.get("Distribuidor")),
            "release_type": RELEASE_TYPE.get(clean(row.get("Tipo de Lanzamiento")), ""),
            "information_quality": QUALITY.get(clean(row.get("Calidad de información")), ""),
        }
        if raw_format and raw_format not in FORMAT:
            warnings.append(
                f"{entry['source_file']}:{entry['source_row']}: formato desconocido "
                f"{raw_format!r}; queda vacío"
            )
        game_id = game_id_by_source[source_key]
        role = (
            "included_game"
            if clean(row.get("Incluido en un pack")) == "Sí"
            else "standalone_game"
        )
        product_game_pairs.add((product_id, game_id, role))

        # A pack is one owned product, even though its legacy representation
        # contains one row for each included game. Standalone duplicate rows are
        # kept as separate ownership records in case they are multiple copies.
        is_pack = clean(row.get("Incluido en un pack")) == "Sí"
        owned_id = (
            stable_id("owned-pack", product_id)
            if is_pack
            else stable_id("owned", [entry["source_file"], entry["source_row"]])
        )
        owned_rows[owned_id] = {
            "owned_id": owned_id,
            "product_id": product_id,
            "acquired_date": "",
            "condition": "",
            "notes": "",
        }
        add_legacy_map(
            legacy_map_rows, entry, "game", game_id_by_source[source_key],
            "Migrated; cross-platform identity is not inferred.",
        )
        add_legacy_map(
            legacy_map_rows, entry, "game_platform",
            game_platform_id_by_source[source_key],
            "Metric values retained as a distinct source variant.",
        )
        add_legacy_map(
            legacy_map_rows, entry, "product", product_id,
            "Legacy product fields retained; empty format remains unknown.",
        )
        add_legacy_map(
            legacy_map_rows, entry, "owned", owned_id,
            "Assumed owned because the source is the collection catalog.",
        )

    # Attach a legacy source row to a generated physical/digital detail record
    # only when its medium is explicitly known. Unknown media is not guessed.
    for product_id, entries in source_product_keys.items():
        product = product_rows[product_id]
        if product["format"] == "Physical":
            physical_rows[product_id] = {
                "product_id": product_id,
                "barcode": "",
                "download_content": "",
                "cover_language": "",
                "box_photo": "",
                "notes": "",
            }
        elif product["format"] == "Digital":
            digital_rows[product_id] = {
                "product_id": product_id,
                "storefront": "",
                "store_product_id": "",
                "product_url": "",
                "availability": "",
                "notes": "",
            }

    game_rows = list(games_by_key.values())
    game_platform_rows = list(game_platform_rows.values())
    product_game_rows = [
        {"product_id": product_id, "game_id": game_id, "role": role}
        for product_id, game_id, role in sorted(product_game_pairs)
    ]

    wishlist_rows = []
    wishlist_path = LEGACY_WISHLIST
    if wishlist_path.exists():
        for line_no, row in enumerate(read_rows(wishlist_path), start=2):
            title = clean(row.get("Título"))
            if not title:
                continue
            if title.casefold().startswith("(ejemplo)"):
                warnings.append(f"wishlist.csv:{line_no}: ejemplo excluido de la migración")
                continue
            platform = clean(row.get("Plataforma")).upper()
            wish_id = stable_id("wish", [platform, normalized(title), line_no])
            wishlist_rows.append({
                "wish_id": wish_id,
                "product_name": title,
                "platform": platform,
                "region": "",
                "edition": clean(row.get("Edición deseada")),
                "format": FORMAT.get(clean(row.get("Formato")), ""),
                "release_date": canonical_date(
                    row.get("Fecha de Lanzamiento"),
                    f"{wishlist_path.name}:{line_no}",
                    warnings,
                ),
                "notes": clean(row.get("Notas")),
            })
            add_legacy_map(
                legacy_map_rows,
                {
                    "source_file": wishlist_path.name,
                    "source_row": str(line_no),
                },
                "wishlist",
                wish_id,
                "Migrated; the wish keeps the title as product_name and has no game reference.",
            )

    output = {
        "games": game_rows,
        "game_platforms": game_platform_rows,
        "products": list(product_rows.values()),
        "product_games": product_game_rows,
        "physical_products": list(physical_rows.values()),
        "digital_products": list(digital_rows.values()),
        "owned": list(owned_rows.values()),
        "wishlist": wishlist_rows,
        "legacy_map": legacy_map_rows,
    }

    validate_dataset(output)
    title_platforms = defaultdict(set)
    title_platform_rows = defaultdict(list)
    for entry in legacy:
        key = (entry["platform"], normalized(entry["row"].get("Título")))
        title_platforms[key[1]].add(entry["platform"])
        title_platform_rows[key].append(entry["row"])
    for title, platforms in sorted(title_platforms.items()):
        if len(platforms) > 1:
            warnings.append(
                f"título repetido en {', '.join(sorted(platforms))}: {title!r}; "
                "se mantuvieron identidades separadas"
            )
    conflict_fields = {
        "Desarrollador": "developers",
        "Duración": "main_story_hours",
        "Metacritic": "metacritic",
        "Opencritic": "opencritic",
    }
    for (platform, title), rows in sorted(title_platform_rows.items()):
        if len(rows) < 2:
            continue
        conflicts = []
        for source_field, target_field in conflict_fields.items():
            values = sorted({
                clean(row.get(source_field))
                for row in rows
                if clean(row.get(source_field))
            }, key=str.casefold)
            if len(values) > 1:
                conflicts.append(f"{target_field}={values}")
        if conflicts:
            warnings.append(
                f"variantes en {platform} para {title!r}: {'; '.join(conflicts)}; "
                "se conservaron separadas"
            )
    return output, warnings


def add_legacy_map(target, entry, entity_type, entity_id, notes):
    target.append({
        "source_file": entry["source_file"],
        "source_row": entry["source_row"],
        "entity_type": entity_type,
        "entity_id": entity_id,
        "notes": notes,
    })


def validate_dataset(dataset):
    """Check primary/composite keys, foreign keys, and media-specific rows."""
    for table, rows in dataset.items():
        for line_no, row in enumerate(rows, start=1):
            for field, allowed in SCHEMA[table].get("enums", {}).items():
                value = clean(row.get(field))
                if value and value not in allowed:
                    raise ValueError(
                        f"{table}:{line_no}: {field}={value!r} no permitido; "
                        f"valores válidos: {', '.join(allowed)}"
                    )

    for table, rows in dataset.items():
        key = SCHEMA[table].get("key")
        if not key:
            continue
        fields = key if isinstance(key, list) else [key]
        seen = set()
        for line_no, row in enumerate(rows, start=1):
            value = tuple(clean(row.get(field)) for field in fields)
            if any(not item for item in value):
                raise ValueError(f"{table}:{line_no}: clave vacía ({fields})")
            if value in seen:
                raise ValueError(f"{table}:{line_no}: clave duplicada {value}")
            seen.add(value)

    indexes = {}
    for table, rows in dataset.items():
        key = SCHEMA[table].get("key")
        if isinstance(key, str):
            indexes[table] = {clean(row.get(key)) for row in rows}

    for table, rows in dataset.items():
        for row in rows:
            for field, target in SCHEMA[table].get("references", {}).items():
                value = clean(row.get(field))
                if not value:
                    continue
                target_table, target_field = target.split(".", 1)
                target_key = SCHEMA[target_table].get("key")
                if target_key != target_field or value not in indexes[target_table]:
                    raise ValueError(
                        f"{table}: referencia inválida {field}={value!r} -> {target}"
                    )

    products = {row["product_id"]: row for row in dataset["products"]}
    physical = {row["product_id"] for row in dataset["physical_products"]}
    digital = {row["product_id"] for row in dataset["digital_products"]}
    if physical & digital:
        raise ValueError("Un producto no puede ser físico y digital a la vez")
    for product_id, row in products.items():
        if row["format"] == "Physical" and product_id not in physical:
            raise ValueError(f"Faltan detalles físicos para {product_id}")
        if row["format"] == "Digital" and product_id not in digital:
            raise ValueError(f"Faltan detalles digitales para {product_id}")
        if not row["format"] and (product_id in physical or product_id in digital):
            raise ValueError(f"Formato desconocido con detalle de medio en {product_id}")

    platform_games = {
        (row["game_id"], row["platform"])
        for row in dataset["game_platforms"]
    }
    for relation in dataset["product_games"]:
        product = products[relation["product_id"]]
        if (relation["game_id"], product["platform"]) not in platform_games:
            raise ValueError(
                f"El producto {relation['product_id']} enlaza un juego sin ficha "
                f"para {product['platform']}"
            )


def output_paths(output):
    return {
        name: output / spec["file"]
        for name, spec in SCHEMA.items()
    }


def write_dataset(output, dataset, force=False):
    paths = output_paths(output)
    existing = [path for path in paths.values() if path.exists()]
    if existing and not force:
        names = ", ".join(str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)
                          for p in existing)
        raise FileExistsError(
            f"No se sobrescriben archivos existentes: {names}. Usa --force tras revisarlos."
        )
    output.mkdir(parents=True, exist_ok=True)
    for name, path in paths.items():
        columns = SCHEMA[name]["columns"]
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
            writer.writeheader()
            writer.writerows(dataset[name])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Escribe el dataset de destino")
    parser.add_argument("--output", type=Path, default=ROOT / "data")
    parser.add_argument("--force", action="store_true", help="Permite sobrescribir CSV destino")
    args = parser.parse_args()
    output = args.output if args.output.is_absolute() else ROOT / args.output

    dataset, warnings = make_dataset()
    print("SIMULACIÓN (no se escriben archivos)" if not args.apply else f"APLICANDO en {output}")
    for name, rows in dataset.items():
        print(f"  {SCHEMA[name]['file']}: {len(rows)} filas")
    for warning in warnings:
        print(f"  AVISO: {warning}")

    if args.apply:
        write_dataset(output, dataset, force=args.force)
        print("Migración escrita. Los CSV legacy no se han modificado.")


if __name__ == "__main__":
    main()
