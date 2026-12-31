#!/usr/bin/env python3
"""Importa filas de las hojas seleccionadas de .data/gamelist.ods a los CSV.

Por defecto solo muestra un resumen. Usa --apply para escribir los cambios.
Solo requiere la biblioteca estándar de Python.
"""
import argparse
import csv
import json
import os
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / ".data" / "gamelist.ods"
SCHEMA = json.loads((ROOT / "schema.json").read_text(encoding="utf-8"))
TABLE_NS = "urn:oasis:names:tc:opendocument:xmlns:table:1.0"
TEXT_NS = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
NS = {"table": TABLE_NS, "text": TEXT_NS}
T = f"{{{TABLE_NS}}}"
GAME_COLUMNS = SCHEMA["games"]["columns"]
WISHLIST_COLUMNS = SCHEMA["wishlist"]["columns"]
SHEETS = {
    "Switch": "switch",
    "Switch2": "switch2",
    "Digital": "switch",
    "PS4": "ps4",
    "PS5": "ps5",
}
WARNINGS = []


def cell_value(cell):
    return "\n".join("".join(p.itertext()) for p in cell.findall(".//text:p", NS))


def sheet_rows(path):
    """Devuelve las filas de cada hoja expandiendo celdas repetidas."""
    with zipfile.ZipFile(path) as archive:
        root = ET.fromstring(archive.read("content.xml"))
    result = {}
    for table in root.findall(".//table:table", NS):
        name = table.get(T + "name", "")
        if name not in SHEETS:
            continue
        rows = []
        for row in table.findall("table:table-row", NS):
            values = []
            for cell in row:
                if cell.tag.rsplit("}", 1)[-1] not in (
                    "table-cell", "covered-table-cell"
                ):
                    continue
                value = cell_value(cell)
                repeat = min(int(cell.get(T + "number-columns-repeated", "1")), 100)
                values.extend([value] * repeat)
            while values and values[-1] == "":
                values.pop()
            if any(value.strip() for value in values):
                rows.append(values)
        result[name] = rows
    missing = set(SHEETS) - set(result)
    if missing:
        raise ValueError(f"Faltan hojas en el ODS: {', '.join(sorted(missing))}")
    return result


def value(row, headers, name, default=""):
    index = headers.get(name)
    return row[index].strip() if index is not None and index < len(row) else default


def multiline(value):
    return [part.strip() for part in value.splitlines() if part.strip()]


def flatten_names(value):
    """Conserva nombres multilínea en una celda sin saltos de línea."""
    return "; ".join(multiline(value))


def iso_date(value, sheet_name, title):
    value = value.strip()
    if not value:
        return ""
    for pattern in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, pattern).date().isoformat()
        except ValueError:
            pass
    WARNINGS.append(f"{sheet_name}: fecha no reconocida para {title!r}: {value!r}; se deja vacía")
    return ""


def row_game(title, region="", edition="", launch_type="Juego Único",
             in_pack="No", release="", fmt="", developer="", publisher="",
             distributor="", duration="", metacritic="", opencritic="",
             identifier=None):
    title = title.strip()
    return {
        "Identificador": (identifier or title).strip(),
        "Título": title,
        "Región": region.strip(),
        "Edición": edition.strip(),
        "Tipo de Lanzamiento": launch_type,
        "Incluido en un pack": in_pack,
        "Fecha de Lanzamiento": release.strip(),
        "Formato": fmt.strip(),
        "Desarrollador": developer.strip(),
        "Publisher": publisher.strip(),
        "Distribuidor": distributor.strip(),
        "Duración": duration.strip(),
        "Metacritic": metacritic.strip(),
        "Opencritic": opencritic.strip(),
        "Calidad de información": "Baja",
    }


def per_game(values, count):
    """No atribuye valores de pack a juegos individuales si no están alineados."""
    parts = multiline(values)
    return parts if len(parts) == count else [""] * count


def from_header_sheet(name, rows):
    header = rows[0]
    headers = {column.strip(): i for i, column in enumerate(header) if column.strip()}
    imported = []
    for source_row in rows[1:]:
        title = value(source_row, headers, "Nombre") or value(source_row, headers, "Título")
        if not title:
            continue
        region = value(source_row, headers, "Zona") or value(source_row, headers, "Región")
        edition = value(source_row, headers, "Edición")
        publisher = flatten_names(value(source_row, headers, "Publisher"))
        developer = flatten_names(
            value(source_row, headers, "Desarrollador")
            or value(source_row, headers, "Developer")
        )
        distributor = flatten_names(value(source_row, headers, "Distribuidor"))
        duration = value(source_row, headers, "Duración")
        metacritic = value(source_row, headers, "Metacritic")
        opencritic = value(source_row, headers, "Opencritic") or value(source_row, headers, "OpenCritic")
        release = iso_date(
            value(source_row, headers, "Fecha lanzamiento")
            or value(source_row, headers, "Fecha de lanzamiento"),
            name, title,
        )
        pack_field = "Cotiene" if name == "Switch" else "Juegos incluidos"
        contents = multiline(value(source_row, headers, pack_field))
        titles = contents or [title]
        is_pack = bool(contents)
        durations = per_game(duration, len(titles)) if is_pack else [duration]
        metas = per_game(metacritic, len(titles)) if is_pack else [metacritic]
        opens = per_game(opencritic, len(titles)) if is_pack else [opencritic]
        if not is_pack:
            for label, raw, target in (
                ("Duración", duration, durations),
                ("Metacritic", metacritic, metas),
                ("Opencritic", opencritic, opens),
            ):
                if len(multiline(raw)) > 1:
                    WARNINGS.append(
                        f"{name}: {label} tiene varias líneas para {title!r}, "
                        "pero no hay lista de juegos incluidos; se deja vacío"
                    )
                    target[0] = ""

        # En la hoja "Digital", la edición indica que se posee en digital.
        fmt = ""
        if name == "Digital" and edition.casefold() == "digital":
            fmt, edition = "Digital", ""
        for i, game_title in enumerate(titles):
            imported.append(row_game(
                game_title, region, edition,
                "Recopilatorio" if is_pack else "Juego Único",
                "Sí" if is_pack else "No", fmt=fmt,
                release=release,
                developer=developer, publisher=publisher, distributor=distributor,
                duration=durations[i], metacritic=metas[i], opencritic=opens[i],
                identifier=title if is_pack else game_title,
            ))
    return imported


def from_ps4(rows):
    """PS4 carece de cabecera: B=nombre, C=región, D=edición, E=marca PS5."""
    games, wishlist, upgrade_titles = [], [], []
    for source_row in rows:
        title = source_row[1].strip() if len(source_row) > 1 else ""
        if not title or title == "☺️":
            continue
        region = source_row[2].strip() if len(source_row) > 2 else ""
        edition = source_row[3].strip() if len(source_row) > 3 else ""
        ps5_upgrade = source_row[4].strip() if len(source_row) > 4 else ""
        if ps5_upgrade:
            upgrade_titles.append(title)
        if region:
            games.append(row_game(title, region, edition))
        else:
            wishlist.append({
                "Título": title,
                "Plataforma": "PS4",
                "Estado": "Buscando",
                "Fecha de Lanzamiento": "",
                "Edición deseada": edition,
                "Formato": "",
                "Prioridad": "",
                "Notas": "",
            })
    return games, wishlist, upgrade_titles


def read_csv(path, columns):
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != columns:
            raise ValueError(
                f"{path.relative_to(ROOT)} tiene una cabecera distinta.\n"
                f"Esperada: {columns}\nEncontrada: {reader.fieldnames}"
            )
        return list(reader)


def identity(row, columns):
    # La calidad se omite para que reejecutar la importación sea idempotente.
    ignored = {"Calidad de información"}
    return tuple(
        flatten_names(row.get(column) or "")
        if column in {"Desarrollador", "Publisher", "Distribuidor"}
        else (row.get(column) or "").strip()
        for column in columns if column not in ignored
    )


def merge(existing, additions, columns):
    known = {identity(row, columns) for row in existing}
    new = []
    for row in additions:
        key = identity(row, columns)
        if key not in known:
            known.add(key)
            new.append(row)
    return new


def normalize_existing(rows):
    fields = ("Desarrollador", "Publisher", "Distribuidor")
    normalized = []
    changed = 0
    for source_row in rows:
        row = dict(source_row)
        for field in fields:
            before = row.get(field) or ""
            after = flatten_names(before)
            if before != after:
                row[field] = after
                changed += 1
        normalized.append(row)
    return normalized, changed


def write_csv(path, columns, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE, help="Fichero ODS de origen")
    parser.add_argument("--apply", action="store_true", help="Escribe los CSV (por defecto: simulación)")
    args = parser.parse_args()
    source = args.source if args.source.is_absolute() else ROOT / args.source
    sheets = sheet_rows(source)

    additions = {}
    for sheet_name in ("Switch", "Switch2", "Digital", "PS5"):
        additions.setdefault(SHEETS[sheet_name], []).extend(
            from_header_sheet(sheet_name, sheets[sheet_name])
        )
    ps4_games, ps4_wishlist, upgrade_titles = from_ps4(sheets["PS4"])
    additions.setdefault("ps4", []).extend(ps4_games)

    targets = {}
    for platform, rows in additions.items():
        path = ROOT / "games" / f"{platform}.csv"
        existing, normalized_count = normalize_existing(read_csv(path, GAME_COLUMNS))
        fresh = merge(existing, rows, GAME_COLUMNS)
        targets[path] = (
            existing + fresh, len(fresh), len(rows) - len(fresh), normalized_count
        )

    wishlist_path = ROOT / "wishlist.csv"
    wishlist_existing = read_csv(wishlist_path, WISHLIST_COLUMNS)
    wishlist_fresh = merge(wishlist_existing, ps4_wishlist, WISHLIST_COLUMNS)
    targets[wishlist_path] = (
        wishlist_existing + wishlist_fresh, len(wishlist_fresh),
        len(ps4_wishlist) - len(wishlist_fresh), 0,
    )

    mode = "APLICANDO" if args.apply else "SIMULACIÓN (no se escriben archivos)"
    print(f"{mode}: origen {source}")
    for path, (_, added, skipped, normalized_count) in sorted(targets.items()):
        print(
            f"  {path.relative_to(ROOT)}: añadir {added}, ya existentes {skipped}, "
            f"campos multilínea normalizados {normalized_count}"
        )
    if upgrade_titles:
        print("  Actualización gratuita PS5 (dato fuente, no se vuelca al CSV PS4):")
        for title in upgrade_titles:
            print(f"    - {title}")
    for warning in WARNINGS:
        print(f"  AVISO: {warning}")
    if not args.apply:
        print("Revisa el resumen; ejecuta de nuevo con --apply para guardar.")
        return
    for path, (rows, _, _, _) in targets.items():
        columns = WISHLIST_COLUMNS if path == wishlist_path else GAME_COLUMNS
        write_csv(path, columns, rows)


if __name__ == "__main__":
    main()
