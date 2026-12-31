#!/usr/bin/env python3
"""Importa la hoja «Deseos» de ``.data/gamelist.ods`` a ``data/wishlist.csv``.

Columnas que usa la hoja: ``Juego``, ``Plataforma``, ``Estado`` (tienda donde
se reservó o compró),
``Fecha salida`` y la columna siguiente (``Descatalogado``, ``Digital Only``).
El resto de columnas (métricas, enlaces, precio) no se importa.

Reglas:

- con tienda, ``status`` es ``Purchased`` si el juego ya ha salido y
  ``Reserved`` si aún no ha salido o no tiene fecha; sin tienda, vacío;
- plataformas con erratas («Swittch2», «Swiitch») se normalizan;
- una fecha 31/12/AAAA significa «sin fecha concreta»: se deja vacía y se
  anota «Previsto AAAA»;
- el formato es ``Physical``; la región queda vacía hasta recibirlo;
- no se importa lo que ya está en la wishlist ni lo repetido en la hoja;
- lo que ya está en el catálogo (``owned.csv``) en el mismo formato o en
  formato desconocido no se importa: se lista para revisarlo. Con
  ``--include-owned "Nombre"`` se importa igualmente. Si solo se tiene en otro
  formato (por ejemplo, digital), se importa con la nota «Ya tienes: digital».

Por defecto solo simula. ``--apply`` añade las filas al final de la wishlist.

    python3 tools/import_wishlist.py
    python3 tools/import_wishlist.py --include-owned "Aggelos 2" --apply
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import zipfile
from datetime import date
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_markdown import normalized_name  # noqa: E402
from new_id import make_id  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SOURCE = ROOT / ".data" / "gamelist.ods"
SHEET = "Deseos"

NS = {
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
}
T = "{%s}" % NS["table"]
O = "{%s}" % NS["office"]

PLATFORMS = {
    "switch": "SWITCH", "swiitch": "SWITCH", "swich": "SWITCH",
    "switch2": "SWITCH2", "swittch2": "SWITCH2", "switch 2": "SWITCH2",
    "ps5": "PS5", "ps4": "PS4",
    "psvita": "PSVITA", "ps vita": "PSVITA", "vita": "PSVITA",
}
FORMAT_LABELS = {"Physical": "física", "Digital": "digital"}
AVAILABILITY = {"descatalogado": "OutOfPrint", "digital only": "DigitalOnly", "digitalonly": "DigitalOnly"}


def read_sheet(path: Path, sheet: str = SHEET) -> list[list[tuple[str, str]]]:
    """Filas de la hoja como listas de (texto, fecha ISO de la celda o '')."""
    with zipfile.ZipFile(path) as archive:
        root = ET.fromstring(archive.read("content.xml"))
    for table in root.findall(".//table:table", NS):
        if table.get(T + "name") != sheet:
            continue
        rows = []
        for row in table.findall("table:table-row", NS):
            cells = []
            for cell in row:
                if cell.tag.rsplit("}", 1)[-1] not in ("table-cell", "covered-table-cell"):
                    continue
                text = "\n".join("".join(p.itertext()) for p in cell.findall(".//text:p", NS))
                iso = (cell.get(O + "date-value") or "")[:10]
                repeat = min(int(cell.get(T + "number-columns-repeated", "1")), 20)
                cells.extend([(text, iso)] * repeat)
            if any(text.strip() for text, _ in cells):
                rows.append(cells)
        return rows
    raise ValueError(f"no existe la hoja «{sheet}» en {path}")


def cell(row, index):
    return row[index] if index < len(row) else ("", "")


def convert(rows, existing_keys, owned_keys, include_owned=(), today=None):
    """Devuelve (filas nuevas, coincidencias con el catálogo, avisos)."""
    header = [text.strip() for text, _ in rows[0]]
    col = {name: header.index(name) for name in ("Juego", "Plataforma", "Estado", "Fecha salida")}
    availability_col = col["Fecha salida"] + 1
    include = {normalized_name(name) for name in include_owned}
    today = today or date.today().isoformat()
    new, owned, warnings, seen = [], [], [], set(existing_keys)
    for line_no, row in enumerate(rows[1:], start=2):
        name = " ".join(cell(row, col["Juego"])[0].split())
        raw_platform = cell(row, col["Plataforma"])[0].strip()
        platform = platform_code(raw_platform)
        if not name:
            continue
        if not platform:
            warnings.append(f"fila {line_no}: plataforma desconocida «{raw_platform}» en «{name}»; no se importa")
            continue
        key = (platform, normalized_name(name))
        date_text, iso = cell(row, col["Fecha salida"])
        notes = []
        release = iso
        if iso.endswith("-12-31"):
            release = ""
            notes.append(f"Previsto {iso[:4]}")
        elif not iso and date_text.strip() and date_text.strip().upper() != "TBA":
            warnings.append(f"fila {line_no}: fecha no reconocida «{date_text}» en «{name}»; se deja vacía")
        raw_availability = " ".join(cell(row, availability_col)[0].split()).casefold()
        availability = AVAILABILITY.get(raw_availability, "")
        if raw_availability and not availability:
            warnings.append(f"fila {line_no}: disponibilidad «{raw_availability}» desconocida en «{name}»")
        store = cell(row, col["Estado"])[0].strip()
        status = ""
        if store:
            status = "Purchased" if release and release <= today else "Reserved"
        entry = {
            "product_name": name,
            "platform": platform,
            "region": "",
            "edition": "",
            "format": "Physical",
            "release_date": release,
            "availability": availability,
            "status": status,
            "store": store,
            "notes": "; ".join(notes),
        }
        if key in existing_keys:
            warnings.append(f"fila {line_no}: «{name}» ({platform}) ya está en la wishlist; no se importa")
            continue
        if key in seen:
            warnings.append(f"fila {line_no}: «{name}» ({platform}) repetido en la hoja; no se importa")
            continue
        seen.add(key)
        holdings = owned_keys.get(key, [])
        same_format = [label for label, fmt in holdings if fmt in ("", entry["format"])]
        if same_format and key[1] not in include:
            owned.append((entry, same_format))
            continue
        other = sorted({FORMAT_LABELS[fmt] for _, fmt in holdings if fmt and fmt != entry["format"]})
        if other:
            notes.append("Ya tienes: " + ", ".join(other))
            entry["notes"] = "; ".join(notes)
        new.append(entry)
    return new, owned, warnings


def platform_code(raw):
    return PLATFORMS.get(" ".join(raw.casefold().split()), "")


def load_table(data_dir, schema, name):
    with (data_dir / schema[name]["file"]).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def owned_index(data_dir, schema):
    """{(plataforma, nombre normalizado): [(producto poseído, formato)]}."""
    products = {r["product_id"]: r for r in load_table(data_dir, schema, "products")}
    games = {r["game_id"]: r for r in load_table(data_dir, schema, "games")}
    contents = {}
    for r in load_table(data_dir, schema, "product_games"):
        contents.setdefault(r["product_id"], []).append(r["game_id"])
    index = {}
    for r in load_table(data_dir, schema, "owned"):
        product = products.get(r["product_id"], {})
        names = {product.get("product_name", "")}
        names |= {games.get(g, {}).get("title", "") for g in contents.get(r["product_id"], [])}
        for name in names - {""}:
            key = (product.get("platform", ""), normalized_name(name))
            label = product.get("product_name", "")
            if r.get("acquired_date"):
                label += f" (adquirido {r['acquired_date']})"
            item = (label, product.get("format", ""))
            index.setdefault(key, [])
            if item not in index[key]:
                index[key].append(item)
    return index


def main(argv=None, data_dir: Path = DATA) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--include-owned", nargs="+", default=[], metavar="NOMBRE",
                        help="importar también estos aunque ya estén en el catálogo")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)

    schema = json.loads((data_dir / "schema.json").read_text(encoding="utf-8"))
    wishlist = load_table(data_dir, schema, "wishlist")
    existing = {(w["platform"], normalized_name(w["product_name"])) for w in wishlist}
    new, owned, warnings = convert(
        read_sheet(args.source), existing, owned_index(data_dir, schema), args.include_owned
    )
    taken = {w["wish_id"] for w in wishlist}
    for entry in new:
        entry["wish_id"] = make_id("wish", entry["platform"], taken)
        taken.add(entry["wish_id"])

    columns = schema["wishlist"]["columns"]
    print(f"Nuevas filas para wishlist.csv: {len(new)} "
          f"({sum(1 for e in new if e['status'] == 'Reserved')} reservadas, "
          f"{sum(1 for e in new if e['status'] == 'Purchased')} compradas)")
    for entry in new:
        print("  " + ",".join(entry[c] for c in columns))
    print(f"\nYa en el catálogo, sin importar ({len(owned)}): revisa si ya los tienes en la mano")
    for entry, labels in owned:
        extra = ", ".join(p for p in (entry["store"] and f"tienda {entry['store']}",
                                      entry["release_date"] and f"sale {entry['release_date']}") if p)
        print(f"  {entry['product_name']} ({entry['platform']}){' — ' + extra if extra else ''}"
              f" → catálogo: {'; '.join(labels)}")
    if warnings:
        print("\nAvisos:")
        for warning in warnings:
            print("  " + warning)
    if args.apply and new:
        with (data_dir / schema["wishlist"]["file"]).open("a", encoding="utf-8", newline="") as stream:
            csv.DictWriter(stream, columns, lineterminator="\n").writerows(new)
        print("\nEscrito. Ejecuta tools/validate_data.py y tools/build_markdown.py.")
    elif not args.apply:
        print("\nSimulación: nada escrito. Repite con --apply para escribir.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
