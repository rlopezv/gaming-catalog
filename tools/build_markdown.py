#!/usr/bin/env python3
"""Generate publishable Markdown views from the normalized data/ CSV tables.

The output depends only on data/ (never on the current date), so local runs
and the GitHub Action produce identical files. Free-text ``notes`` columns are
never published.
"""

import argparse
import csv
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DEFAULT_OUTPUT = ROOT / "docs" / "catalogo"


def read_table(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def md(value):
    return (value or "").replace("|", r"\|").replace("\r", " ").replace("\n", " ").strip()


def normalized_name(value):
    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(c for c in value if not unicodedata.combining(c)).casefold()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value).split())


def owned_names(data):
    """Nombres normalizados (producto y juegos incluidos) de lo poseído, por plataforma."""
    names = defaultdict(set)
    for product_id in data["owned_counts"]:
        product = data["products"].get(product_id, {})
        platform = product.get("platform", "")
        keys = {normalized_name(product.get("product_name"))}
        for game_id in data["product_games"].get(product_id, []):
            keys.add(normalized_name(data["games"].get(game_id, {}).get("title")))
        for key in keys - {""}:
            names[(platform, key)].add(product_id)
    return names


def display_format(value):
    return {"Physical": "Físico", "Digital": "Digital", "N/D": "N/D"}.get(value or "", "Sin confirmar")


def metric_summary(game_ids, platform, games, metrics):
    parts = []
    for game_id in game_ids:
        game = games.get(game_id, {})
        variants = metrics.get((game_id, platform), [])
        if not variants:
            parts.append(game.get("title", game_id) + ": sin métricas")
            continue
        columns = (
            ("main_story_hours", "duración"),
            ("metacritic", "MC"),
            ("opencritic", "OC"),
        )
        values = []
        for field, label in columns:
            distinct = sorted({row.get(field, "") for row in variants if row.get(field, "")})
            if distinct:
                rendered = "/".join(distinct)
                is_hours = field == "main_story_hours" and rendered != "N/D"
                values.append(f"{rendered} h" if is_hours else f"{label} {rendered}")
        suffix = " (variantes)" if len(variants) > 1 else ""
        parts.append(f"{game.get('title', game_id)}: {', '.join(values) or 'sin métricas'}{suffix}")
    return "; ".join(parts)


def build_data():
    games = {row["game_id"]: row for row in read_table("games.csv")}
    game_platform_rows = read_table("game_platforms.csv")
    metrics = defaultdict(list)
    for row in game_platform_rows:
        metrics[(row["game_id"], row["platform"])].append(row)

    products = {row["product_id"]: row for row in read_table("products.csv")}
    product_games = defaultdict(list)
    for row in read_table("product_games.csv"):
        product_games[row["product_id"]].append(row["game_id"])

    owned_counts = Counter(row["product_id"] for row in read_table("owned.csv"))
    physical = {row["product_id"]: row for row in read_table("physical_products.csv")}
    digital = {row["product_id"]: row for row in read_table("digital_products.csv")}
    wishlist = read_table("wishlist.csv")

    owned_by_game = defaultdict(set)
    for product_id, count in owned_counts.items():
        product = products.get(product_id, {})
        for game_id in product_games.get(product_id, []):
            owned_by_game[game_id].add(product_id)

    return {
        "games": games,
        "metrics": metrics,
        "products": products,
        "product_games": product_games,
        "owned_counts": owned_counts,
        "physical": physical,
        "digital": digital,
        "wishlist": wishlist,
        "owned_by_game": owned_by_game,
    }


def make_index(data):
    by_platform = defaultdict(list)
    for product_id, count in data["owned_counts"].items():
        product = data["products"].get(product_id)
        if product:
            by_platform[product["platform"]].append((product, count))

    lines = [
        "<!-- Generado automáticamente por tools/build_markdown.py desde data/. No editar a mano. -->",
        "# Catálogo de videojuegos",
        "",
        "Vistas generadas desde el modelo CSV normalizado de `data/`.",
        "",
        "| Plataforma | Productos poseídos | Copias/licencias | Calidad baja | Vista |",
        "|---|---:|---:|---:|---|",
    ]
    for platform, entries in sorted(by_platform.items()):
        low = sum(product.get("information_quality") == "Low" for product, _ in entries)
        copies = sum(count for _, count in entries)
        lines.append(
            f"| {md(platform)} | {len(entries)} | {copies} | {low} "
            f"| [{md(platform)}]({platform.lower()}.md) |"
        )
    lines.extend(["", "[Juegos deseados](deseados.md)", ""])
    return "\n".join(lines), by_platform


def physical_digital_details(product_id, data):
    physical = data["physical"].get(product_id)
    if physical is not None:
        values = [display_format("Physical")]
        for field, label in (("carrier", "Soporte"), ("barcode", "EAN/UPC")):
            if physical.get(field):
                values.append(f"{label}: {physical[field]}")
        if physical.get("cover_language"):
            values.append(f"Carátula: {physical['cover_language']}")
        return "; ".join(values)

    digital = data["digital"].get(product_id)
    if digital is not None:
        values = [display_format("Digital")]
        if digital.get("storefront"):
            values.append(f"Tienda: {digital['storefront']}")
        if digital.get("store_product_id"):
            values.append(f"ID: {digital['store_product_id']}")
        if digital.get("availability"):
            values.append(f"Disponibilidad: {digital['availability']}")
        return "; ".join(values)

    return display_format("")


def make_platform(platform, entries, data):
    lines = [
        "<!-- Generado automáticamente por tools/build_markdown.py desde data/. No editar a mano. -->",
        f"# Colección {md(platform)}",
        "",
        f"Productos poseídos: **{len(entries)}**.",
        "",
        "| Producto / pack | Juegos incluidos | Región | Edición | Formato y detalles | Lanzamiento | Publisher | Distribuidor | Métricas | Calidad |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for product, owned_count in sorted(entries, key=lambda item: item[0]["product_name"].casefold()):
        product_id = product["product_id"]
        game_ids = sorted(
            set(data["product_games"].get(product_id, [])),
            key=lambda game_id: data["games"].get(game_id, {}).get("title", game_id).casefold(),
        )
        titles = [data["games"].get(game_id, {}).get("title", game_id) for game_id in game_ids]
        if owned_count > 1:
            product_label = f"{product['product_name']} (×{owned_count})"
        else:
            product_label = product["product_name"]
        lines.append(
            "| " + " | ".join(
                md(value) for value in (
                    product_label,
                    "; ".join(titles),
                    product.get("region", ""),
                    product.get("edition", ""),
                    physical_digital_details(product_id, data),
                    product.get("release_date", ""),
                    product.get("publisher", ""),
                    product.get("distributor", ""),
                    metric_summary(game_ids, platform, data["games"], data["metrics"]),
                    product.get("information_quality", ""),
                )
            ) + " |"
        )
    lines.extend(["", "[Volver al índice](README.md)", ""])
    return "\n".join(lines)


AVAILABILITY = {"OutOfPrint": "Descatalogado", "DigitalOnly": "Solo digital"}
STATUS = {"Reserved": "Reservado", "Purchased": "Comprado"}


def make_wishlist(data):
    owned = owned_names(data)

    def checks(wish):
        key = (wish.get("platform", ""), normalized_name(wish.get("product_name", "")))
        labels = []
        for product_id in sorted(owned.get(key, ())):
            product = data["products"].get(product_id, {})
            label = product.get("product_name") or product_id
            details = [d for d in (product.get("edition"), display_format(product.get("format"))) if d]
            labels.append(f"Ya poseído: {label} ({', '.join(details)})")
        return "; ".join(labels)

    def sort_key(wish):
        return (wish.get("release_date") or "9999", normalized_name(wish.get("product_name", "")))

    pending = sorted((w for w in data["wishlist"] if w.get("status")), key=sort_key)
    wanted = sorted((w for w in data["wishlist"] if not w.get("status")), key=sort_key)
    lines = [
        "<!-- Generado automáticamente por tools/build_markdown.py desde data/. No editar a mano. -->",
        "# Lista de deseados",
        "",
        "La comprobación de colección compara el nombre, sin mayúsculas, acentos ni puntuación,",
        "con los productos poseídos de la misma plataforma y los juegos que incluyen.",
        "",
        f"## Reservados y comprados, pendientes de recibir ({len(pending)})",
        "",
        "| Producto | Plataforma | Estado | Lanzamiento | Tienda | Edición | Formato | Región | Comprobación de colección |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for wish in pending:
        lines.append("| " + " | ".join(md(v) for v in (
            wish.get("product_name", ""), wish.get("platform", ""),
            STATUS.get(wish.get("status", ""), wish.get("status", "")), wish.get("release_date", ""),
            wish.get("store", ""), wish.get("edition", ""),
            display_format(wish.get("format", "")), wish.get("region", ""), checks(wish),
        )) + " |")
    lines += [
        "",
        f"## Deseados ({len(wanted)})",
        "",
        "| Producto | Plataforma | Lanzamiento | Disponibilidad | Edición | Formato | Región | Comprobación de colección |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for wish in wanted:
        lines.append("| " + " | ".join(md(v) for v in (
            wish.get("product_name", ""), wish.get("platform", ""), wish.get("release_date", ""),
            AVAILABILITY.get(wish.get("availability", ""), wish.get("availability", "")),
            wish.get("edition", ""), display_format(wish.get("format", "")),
            wish.get("region", ""), checks(wish),
        )) + " |")
    lines.extend(["", "[Volver al índice](README.md)", ""])
    return "\n".join(lines)


def generate(output):
    data = build_data()
    index, by_platform = make_index(data)
    output.mkdir(parents=True, exist_ok=True)
    (output / "README.md").write_text(index, encoding="utf-8")
    stale = output / "index.md"  # nombre anterior de la portada
    if stale.exists():
        stale.unlink()
    for platform, entries in by_platform.items():
        (output / f"{platform.lower()}.md").write_text(
            make_platform(platform, entries, data), encoding="utf-8"
        )
    (output / "deseados.md").write_text(make_wishlist(data), encoding="utf-8")
    return len(by_platform), len(data["owned_counts"]), len(data["wishlist"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    output = args.output if args.output.is_absolute() else ROOT / args.output
    counts = generate(output)
    display = output.relative_to(ROOT) if output.is_relative_to(ROOT) else output
    print(
        f"Markdown generado en {display}: {counts[0]} plataformas, "
        f"{counts[1]} productos poseídos, {counts[2]} deseos."
    )


if __name__ == "__main__":
    main()
