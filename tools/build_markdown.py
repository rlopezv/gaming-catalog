#!/usr/bin/env python3
"""Generate publishable Markdown views from the normalized data/ CSV tables.

The output depends only on data/ (never on the current date), so local runs
and the GitHub Action produce identical files. Free-text ``notes`` columns are
never published.
"""

import argparse
import csv
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import colecciones  # noqa: E402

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
    return {"Physical": "Físico", "Digital": "Digital", "N/D": "N/D"}.get(value or "", "")


def display_hours(value):
    """«10.0» → «10»; «13.5» se queda igual."""
    if value.endswith(".0"):
        return value[:-2]
    return value


GAME_TYPE_LABELS = {"Remaster": "remaster", "Remake": "remake", "Port": "port", "Expanded": "versión ampliada"}


def type_mark(game):
    """Marca del tipo de juego (IGDB) tras el nombre: « _(remaster)_»; nada si es el original."""
    label = GAME_TYPE_LABELS.get((game or {}).get("game_type", ""))
    return f" _({label})_" if label else ""


def igdb_name(name, game):
    """Nombre enlazado a su ficha de IGDB; con asterisco si la ficha es la del juego original."""
    url = (game or {}).get("igdb_url", "")
    if not url:
        return name
    star = r"\*" if (game or {}).get("igdb_original") else ""
    return f"[{name}{star}]({url})"


def score_label(row, field):
    """Nota con la plataforma original entre paréntesis si viene de otra versión: «96 (PS3)»."""
    value = row.get(field, "")
    origin = row.get("score_platform", "")
    if field != "main_story_hours" and origin and value not in ("", "N/D"):
        return tbd_label(value, origin)
    return tbd_label(value)


def tbd_label(value, origin=""):
    """«82 tbd» → «82 (tbd)»: media de menos de 4 críticas; con origen, «82 (tbd, PS3)»."""
    notes = [origin] if origin else []
    if value.endswith(" tbd"):
        value = value[:-4]
        notes.insert(0, "tbd")
    return f"{value} ({', '.join(notes)})" if notes else value


def game_metrics(game_id, platform, metrics):
    """Horas, Metacritic y OpenCritic de un juego en una plataforma."""
    variants = metrics.get((game_id, platform), [])
    values = []
    for field in ("main_story_hours", "metacritic", "opencritic"):
        distinct = sorted({score_label(row, field) for row in variants if row.get(field, "")})
        rendered = " / ".join(distinct)
        values.append(display_hours(rendered) if field == "main_story_hours" else rendered)
    return values


def build_data():
    games = {row["game_id"]: row for row in read_table("games.csv")}
    game_platform_rows = read_table("game_platforms.csv")
    metrics = defaultdict(list)
    for row in game_platform_rows:
        metrics[(row["game_id"], row["platform"])].append(row)

    products = {row["product_id"]: row for row in read_table("products.csv")}
    product_games = defaultdict(list)
    # Juegos incluidos que no están en el soporte y se descargan.
    downloads = set()
    for row in read_table("product_games.csv"):
        product_games[row["product_id"]].append(row["game_id"])
        if row.get("role") == "download_game":
            downloads.add((row["product_id"], row["game_id"]))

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
        "downloads": downloads,
        "owned_counts": owned_counts,
        "physical": physical,
        "digital": digital,
        "wishlist": wishlist,
        "owned_by_game": owned_by_game,
    }


HEADER = "<!-- Generado automáticamente por tools/build_markdown.py desde data/. No editar a mano. -->"
PLATFORM_NAMES = {"PS4": "PlayStation 4", "PS5": "PlayStation 5", "PSVITA": "PlayStation Vita",
                  "SWITCH": "Nintendo Switch",
                  "SWITCH2": "Nintendo Switch 2"}
AVAILABILITY = {"OutOfPrint": "Descatalogado", "DigitalOnly": "Solo digital"}
STATUS = {"Reserved": "Reservado", "Purchased": "Comprado"}
LETTER_INDEX_FROM = 40


def platform_name(platform):
    return PLATFORM_NAMES.get(platform, platform)


def row(*cells):
    return "| " + " | ".join(md(cell) for cell in cells) + " |"


def multi(value):
    """Varias empresas separadas por «;» → una por línea dentro de la celda."""
    return "<br>".join(part.strip() for part in (value or "").split(";") if part.strip())


def distributor_cell(product):
    """Distribuidor de la caja y, en las paneuropeas, el de España debajo."""
    cell = multi(product.get("distributor", ""))
    spanish = (product.get("distributor_es") or "").strip()
    if spanish:
        cell = "<br>".join(part for part in (cell, f"España: {multi(spanish)}") if part)
    return cell


def edition_label(value):
    """La edición estándar no se muestra: solo las especiales."""
    return "" if value == "Standard" else value


def letter(name):
    first = normalized_name(name)[:1]
    return first.upper() if first.isalpha() else "0-9"


def by_platform(data):
    groups = defaultdict(list)
    for product_id, count in data["owned_counts"].items():
        product = data["products"].get(product_id)
        if product:
            groups[product["platform"]].append((product, count))
    for entries in groups.values():
        entries.sort(key=lambda item: (normalized_name(item[0]["product_name"]), item[0]["product_id"]))
    return groups


def is_digital(product):
    return product.get("format") == "Digital"


def page_name(platform, digital):
    return f"{platform.lower()}{'-digital' if digital else ''}.md"


def download_of(product, data):
    """Tipos de contenido que hay que descargar de un producto físico, en orden alfabético;
    vacío si el soporte lo trae todo o no se sabe."""
    value = data["physical"].get(product["product_id"], {}).get("download_content", "").strip()
    if value in ("", "No", "N/D"):
        return ""
    return "; ".join(sorted(part.strip() for part in value.split(";") if part.strip()))


def box_checked(product, data):
    """El producto físico se ha revisado con una foto de su caja."""
    return bool(data["physical"].get(product["product_id"], {}).get("box_photo", "").strip())


def link(text, target):
    return f"[{text}]({target})"


def make_index(data, groups):
    wishes = data["wishlist"]
    pending = sum(1 for w in wishes if w.get("status"))
    lines = [
        HEADER,
        "# Catálogo de videojuegos",
        "",
        "| Plataforma | Físico | Digital | Juegos | Con descarga | Caja revisada |",
        "|---|--:|--:|--:|--:|--:|",
    ]
    for platform in sorted(groups):
        entries = groups[platform]
        digital = sum(1 for product, _ in entries if is_digital(product))
        physical = len(entries) - digital
        games = {g for product, _ in entries for g in data["product_games"].get(product["product_id"], [])}
        physical_cell = link(str(physical), page_name(platform, False)) if physical else "0"
        digital_cell = link(str(digital), page_name(platform, True)) if digital else "0"
        downloads = sum(1 for product, _ in entries if not is_digital(product) and download_of(product, data))
        checked = sum(1 for product, _ in entries if not is_digital(product) and box_checked(product, data))
        lines.append(f"| {platform_name(platform)} | {physical_cell} | {digital_cell} | {len(games)} | {downloads} "
                     f"| {checked} |")
    lines += [
        "",
        "«Con descarga»: productos físicos cuyo disco o cartucho no trae todo el contenido gratuito. "
        "«Caja revisada»: productos físicos cuyos datos se han comprobado con una foto de la caja.",
        "",
        f"**[Lista de deseos](deseados.md)**: {len(wishes)} juegos, "
        f"{pending} de ellos reservados o comprados pendientes de recibir.",
        "",
        "Las tablas se generan desde `data/` con cada push.",
        "",
    ]
    return "\n".join(lines)


def make_collections_index(collections):
    lines = ["", "## Otras colecciones", "", "| Colección | Consolas | Cartuchos | Juegos | Deseos |", "|---|--:|--:|--:|--:|"]
    for catalog, title, counts in collections:
        lines.append(f"| {link(title, catalog + '.md')} | {counts['consolas']} | {counts['cartuchos']} | {counts['juegos']} | {counts['deseos']} |")
    return "\n".join(lines) + "\n"


def make_platform(platform, entries, data, digital):
    if digital:
        title = f"{platform_name(platform)} · Digital"
        summary = f"{len(entries)} productos digitales."
        downloads = 0
        other = link("Ver ediciones físicas", page_name(platform, False))
        columns = ["Juego", "Edición", "Región", "Salida", "Desarrollador", "Editora", "Horas", "MC", "OC"]
    else:
        unknown = sum(1 for product, _ in entries if not product.get("format"))
        title = f"{platform_name(platform)} · Físico"
        summary = f"{len(entries)} productos físicos"
        summary += (f", {unknown} de ellos sin formato confirmado (se consideran físicos)" if unknown else "")
        downloads = sum(1 for product, _ in entries if download_of(product, data))
        verb = "necesita" if downloads == 1 else "necesitan"
        summary += (f"; {downloads} {verb} descarga para tener todo su contenido gratuito" if downloads else "")
        checked = sum(1 for product, _ in entries if box_checked(product, data))
        summary += f". Revisados con la caja: {checked} de {len(entries)}."
        other = link("Ver catálogo digital", page_name(platform, True))
        columns = ["Juego", "Edición", "Región", "Salida", "Desarrollador", "Editora", "Distribuidor", "Descarga",
                   "Horas", "MC", "OC"]
    has_other = any(is_digital(p) != digital for p, _ in data["platform_groups"][platform])
    lines = [HEADER, f"# {title}", "", summary, ""]
    if has_other:
        lines += [other, ""]
    lines += [
        "Edición vacía = estándar. Horas = historia principal (HowLongToBeat).",
        "Los recopilatorios muestran debajo, con ↳, los juegos que incluyen.",
        "El nombre enlaza a su ficha de IGDB; con asterisco (Nombre\\*), la ficha es la del juego original "
        "porque esta versión no tiene ficha propia. En cursiva tras el nombre, el tipo según IGDB "
        "(remaster, remake, port, versión ampliada); una nota como «96 (PS3)» es de la versión original, "
        "y «82 (tbd)» es la media de menos de 4 críticas, sin nota oficial de Metacritic.",
    ]
    if not digital:
        lines.append("Descarga = contenido gratuito que no está en el disco o cartucho y hay que descargar.")
    lines += [
        "",
    ]
    sections = defaultdict(list)
    for product, count in entries:
        sections[letter(product["product_name"])].append((product, count))
    letters = sorted(sections, key=lambda key: (key == "0-9", key))
    use_letters = len(entries) >= LETTER_INDEX_FROM
    if use_letters:
        lines += [" · ".join(f"[{key}](#{key.lower()})" for key in letters), ""]

    table_head = [
        "| " + " | ".join(columns) + " |",
        "|" + "|".join("--:" if c in ("Horas", "MC", "OC") else "---" for c in columns) + "|",
    ]
    # En las filas ↳ de un recopilatorio: vacías hasta el desarrollador y tras él.
    before_dev = columns.index("Desarrollador") - 1
    after_dev = len(columns) - columns.index("Desarrollador") - 4
    if not use_letters:
        lines += table_head
    for key in letters:
        if use_letters:
            lines += [f"## {key}", ""] + table_head
        for product, count in sections[key]:
            product_id = product["product_id"]
            game_ids = sorted(
                set(data["product_games"].get(product_id, [])),
                key=lambda game_id: normalized_name(data["games"].get(game_id, {}).get("title", game_id)),
            )
            name = product["product_name"]
            count_mark = f" (×{count})" if count > 1 else ""
            def developer(game_id):
                return multi(data["games"].get(game_id, {}).get("developer", ""))

            head = [edition_label(product.get("edition", "")), product.get("region", ""),
                    product.get("release_date", "")]
            tail = [multi(product.get("publisher", ""))]
            if not digital:
                tail += [distributor_cell(product), download_of(product, data)]
            if len(game_ids) == 1:
                game = data["games"].get(game_ids[0])
                name = igdb_name(name, game) + count_mark + type_mark(game)
                lines.append(row(name, *head, developer(game_ids[0]), *tail,
                                 *game_metrics(game_ids[0], platform, data["metrics"])))
                continue
            # El recopilatorio muestra sus propias notas; cada juego, las suyas.
            lines.append(row(f"**{name}{count_mark}**", *head, "", *tail, "",
                             tbd_label(product.get("metacritic", "")), product.get("opencritic", "")))
            for game_id in game_ids:
                game = data["games"].get(game_id)
                title_ = igdb_name((game or {}).get("title", game_id), game) + type_mark(game)
                if (product_id, game_id) in data["downloads"]:
                    title_ += " (descarga)"
                lines.append(row(f"↳ {title_}", *([""] * before_dev), developer(game_id),
                                 *([""] * after_dev), *game_metrics(game_id, platform, data["metrics"])))
        if use_letters:
            lines.append("")
    lines += ["", "[← Volver al catálogo](README.md)", ""]
    return "\n".join(lines)


def make_wishlist(data):
    owned = owned_names(data)

    def owned_check(wish):
        key = (wish.get("platform", ""), normalized_name(wish.get("product_name", "")))
        labels = []
        for product_id in sorted(owned.get(key, ())):
            product = data["products"].get(product_id, {})
            fmt = display_format(product.get("format")) or "formato sin confirmar"
            labels.append(f"{product.get('product_name') or product_id} ({fmt.lower()})")
        return "; ".join(labels)

    def sort_key(wish):
        return (wish.get("release_date") or "9999", normalized_name(wish.get("product_name", "")))

    wishes = data["wishlist"]
    pending = sorted((w for w in wishes if w.get("status")), key=sort_key)
    wanted = defaultdict(list)
    for wish in wishes:
        if not wish.get("status"):
            wanted[wish.get("platform", "")].append(wish)

    lines = [
        HEADER,
        "# Lista de deseos",
        "",
        f"{len(wishes)} juegos. Ordenados por fecha de salida; sin fecha, al final.",
        "Edición vacía = estándar. «Ya tienes» avisa si ya hay en la colección algo con ese nombre.",
        "",
        " · ".join(
            [f"[Pendientes de recibir](#pendientes-de-recibir-{len(pending)})"]
            + [f"[{platform_name(p)}](#{platform_name(p).lower().replace(' ', '-')}-{len(wanted[p])})"
               for p in sorted(wanted)]
        ),
        "",
        f"## Pendientes de recibir ({len(pending)})",
        "",
        "| Juego | Plataforma | Estado | Tienda | Salida | Edición | Región |",
        "|---|---|---|---|---|---|---|",
    ]
    for wish in pending:
        lines.append(row(
            wish.get("product_name", ""), platform_name(wish.get("platform", "")),
            STATUS.get(wish.get("status", ""), wish.get("status", "")), wish.get("store", ""),
            wish.get("release_date", ""), edition_label(wish.get("edition", "")), wish.get("region", ""),
        ))
    for platform in sorted(wanted):
        items = sorted(wanted[platform], key=sort_key)
        lines += [
            "",
            f"## {platform_name(platform)} ({len(items)})",
            "",
            "| Juego | Salida | Disponibilidad | Edición | Región | Ya tienes |",
            "|---|---|---|---|---|---|",
        ]
        for wish in items:
            lines.append(row(
                wish.get("product_name", ""), wish.get("release_date", ""),
                AVAILABILITY.get(wish.get("availability", ""), wish.get("availability", "")),
                edition_label(wish.get("edition", "")), wish.get("region", ""), owned_check(wish),
            ))
    lines += ["", "[← Volver al catálogo](README.md)", ""]
    return "\n".join(lines)


def generate(output):
    data = build_data()
    groups = by_platform(data)
    data["platform_groups"] = groups
    pages = {"README.md": make_index(data, groups), "deseados.md": make_wishlist(data)}
    collections = []
    for catalog, title in colecciones.schema(DATA)["catalogs"].items():
        page, counts = colecciones.render(catalog, HEADER, DATA)
        pages[f"{catalog}.md"] = page
        collections.append((catalog, title, counts))
    pages["README.md"] += make_collections_index(collections)
    for platform, entries in groups.items():
        for digital in (False, True):
            subset = [(p, c) for p, c in entries if is_digital(p) == digital]
            if subset:
                pages[page_name(platform, digital)] = make_platform(platform, subset, data, digital)
    output.mkdir(parents=True, exist_ok=True)
    for name, text in pages.items():
        (output / name).write_text(text, encoding="utf-8")
    # Borra páginas generadas antes que ya no corresponden (p. ej. index.md).
    for old in output.glob("*.md"):
        if old.name not in pages and old.read_text(encoding="utf-8").startswith(HEADER):
            old.unlink()
    return len(groups), len(data["owned_counts"]), len(data["wishlist"])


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
