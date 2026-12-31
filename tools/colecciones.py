#!/usr/bin/env python3
"""Catálogos de hardware y colecciones fuera del catálogo de juegos.

Cada catálogo es una carpeta de ``data/`` (``retro``, ``evercade``,
``myarcade``, ``reediciones``, ``emulacion``) con las mismas cuatro tablas,
descritas en ``data/colecciones.json`` (más las columnas propias de cada
catálogo en ``extra_columns``):

- ``modelos.csv``: modelos de hardware y sus datos técnicos (familia, modelo,
  fabricante, número de modelo, año, resolución, soporte, juegos integrados).
- ``consolas.csv``: las unidades, cada una de un modelo.
- ``juegos.csv``: cartuchos, UMD o tarjetas sueltos.
- ``contenido.csv``: los juegos que contiene un modelo (integrados) o un juego
  (recopilatorio, cartucho con varios juegos).

``owned`` dice si se tiene (``Yes``), si es un deseo (``Wish``) o si ni se
tiene ni se busca (``No``: sirve para tener la serie completa). Solo un deseo
puede estar reservado o comprado (``status``) con su ``store``, como la wishlist.

Este módulo valida los catálogos, genera su página Markdown y crea IDs:

    python3 tools/colecciones.py id retro consolas "Game Boy Pocket"
"""

from __future__ import annotations

import csv
import json
import re
import sys
import unicodedata
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SCHEMA_FILE = "colecciones.json"
ND = "N/D"
PREFIX = {"modelos": "model", "consolas": "unit", "juegos": "game"}
COMPLETE = {"Complete": "Completa", "Boxed": "En caja", "Loose": "Sin caja", ND: ND}
STATUS = {"Reserved": "Reservado", "Purchased": "Comprado"}


def schema(data_dir: Path = DATA) -> dict:
    return json.loads((data_dir / SCHEMA_FILE).read_text(encoding="utf-8"))


def columns(spec: dict, catalog: str, name: str) -> list[str]:
    """Columnas de una tabla en un catálogo: las comunes más las propias del catálogo
    (``extra_columns``, como ``refurbished`` y ``mods`` en retro), delante de ``owned``."""
    base = list(spec["tables"][name]["columns"])
    extra = spec.get("extra_columns", {}).get(catalog, {}).get(name, [])
    at = base.index("owned") if "owned" in base else len(base)
    return base[:at] + extra + base[at:]


def text(value) -> str:
    return (value or "").strip()


def load(catalog: str, data_dir: Path = DATA, spec: dict | None = None):
    """{tabla: filas} de un catálogo y la lista de errores de cabecera."""
    spec = spec or schema(data_dir)
    tables, errors = {}, []
    for name, table in spec["tables"].items():
        path = data_dir / catalog / table["file"]
        rel = f"data/{catalog}/{table['file']}"
        if not path.exists():
            errors.append(f"{rel}: falta el archivo")
            tables[name] = []
            continue
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            expected = columns(spec, catalog, name)
            if reader.fieldnames != expected:
                errors.append(f"{rel}: cabecera distinta\n  esperada: {expected}\n  actual:   {reader.fieldnames}")
                tables[name] = []
                continue
            tables[name] = list(reader)
    return tables, errors


DATE_RE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")


def validate(data_dir: Path = DATA):
    """(errores, avisos) de todos los catálogos."""
    spec = schema(data_dir)
    errors, warnings = [], []
    for catalog in spec["catalogs"]:
        tables, header_errors = load(catalog, data_dir, spec)
        errors += header_errors
        keys = {}
        for name, table in spec["tables"].items():
            key = table["key"]
            fields = key if isinstance(key, list) else [key]
            seen = set()
            for line, row in enumerate(tables[name], start=2):
                where = f"data/{catalog}/{table['file']}:{line}"
                value = tuple(text(row.get(f)) for f in fields)
                if value in seen:
                    errors.append(f"{where}: clave repetida {value}")
                seen.add(value)
                for field in table["required"]:
                    if not text(row.get(field)):
                        errors.append(f"{where}: falta {field}")
                for field, allowed in spec["enums"].items():
                    if field in row and text(row[field]) not in allowed:
                        errors.append(f"{where}: {field} «{row[field]}» no está en {allowed}")
                for field in spec["dates"]:
                    v = text(row.get(field))
                    if v and v != ND and not DATE_RE.match(v):
                        errors.append(f"{where}: {field} «{v}» no es AAAA, AAAA-MM ni AAAA-MM-DD")
                for field in spec["years"]:
                    v = text(row.get(field))
                    if v and v != ND and not re.fullmatch(r"\d{4}", v):
                        errors.append(f"{where}: {field} «{v}» no es un año")
                for field in spec["integers"]:
                    v = text(row.get(field))
                    if v and v != ND and not v.isdigit():
                        errors.append(f"{where}: {field} «{v}» no es un número")
                if "owned" in row and text(row["owned"]) != "Wish" and text(row.get("status")):
                    errors.append(f"{where}: lo que no es un deseo no lleva status")
            keys[name] = {text(r[table["key"]]) for r in tables[name]} if not isinstance(table["key"], list) else set()
        for line, row in enumerate(tables["consolas"], start=2):
            if text(row["model_id"]) not in keys["modelos"]:
                errors.append(f"data/{catalog}/consolas.csv:{line}: model_id desconocido {row['model_id']}")
        parents = keys["modelos"] | keys["juegos"]
        for line, row in enumerate(tables["contenido"], start=2):
            if text(row["parent_id"]) not in parents:
                errors.append(f"data/{catalog}/contenido.csv:{line}: parent_id desconocido {row['parent_id']}")
        families = {text(m["family"]) for m in tables["modelos"]}
        for line, row in enumerate(tables["juegos"], start=2):
            if text(row["family"]) not in families:
                warnings.append(f"data/{catalog}/juegos.csv:{line}: familia sin modelos «{row['family']}»")
    return errors, warnings


# --- IDs -------------------------------------------------------------------

def slugify(value: str) -> str:
    slug = unicodedata.normalize("NFKD", value)
    slug = "".join(c for c in slug if not unicodedata.combining(c)).casefold()
    return re.sub(r"[^a-z0-9]+", "-", slug).strip("-")[:36].strip("-") or "item"


def make_id(catalog: str, table: str, source: str, taken: set[str]) -> str:
    while True:
        candidate = f"{catalog}-{PREFIX[table]}-{slugify(source)}-{uuid.uuid4().hex[:12]}"
        if candidate not in taken:
            taken.add(candidate)
            return candidate


# --- Markdown --------------------------------------------------------------

def md(value) -> str:
    return text(value).replace("|", "\\|").replace("\n", " ")


def row(*cells) -> str:
    return "| " + " | ".join(md(c) for c in cells) + " |"


def details(titles) -> str:
    if not titles:
        return ""
    return f"<details><summary>{len(titles)}</summary>{'<br>'.join(md(t) for t in titles)}</details>"


def situation(item: dict) -> str:
    """Columna «Colección»: Sí si se tiene; Deseado, Reservado o Comprado (y la tienda) si es un
    deseo; vacía si solo está para completar la serie."""
    if item["owned"] == "Yes":
        return "Sí"
    if item["owned"] != "Wish":
        return ""
    state = STATUS.get(item["status"], "Deseado")
    return f"{state} ({item['store']})" if item["store"] else state


def unit_columns(spec: dict, catalog: str, units: list, models: dict, content: dict) -> list:
    """(cabecera, celda) de la tabla de unidades: las comunes y las propias del catálogo (con su
    etiqueta de ``labels``). Se omiten las columnas vacías en todo el catálogo, salvo Modelo y
    Colección."""
    labels = spec.get("labels", {})
    model_extra = spec.get("extra_columns", {}).get(catalog, {}).get("modelos", [])
    unit_extra = spec.get("extra_columns", {}).get(catalog, {}).get("consolas", [])
    yes = lambda v: "Sí" if v == "Yes" else v
    cols = [("Modelo", lambda u, m: m["model"]), ("Colección", lambda u, m: situation(u)),
            ("Fabricante", lambda u, m: m["manufacturer"]), ("Nº modelo", lambda u, m: m["model_number"]),
            ("Año", lambda u, m: m["release_year"])]
    cols += [(labels.get(f, f), lambda u, m, f=f: m[f]) for f in model_extra]
    cols += [("Resolución", lambda u, m: m["resolution"]), ("Soporte", lambda u, m: m["media"]),
             ("Color", lambda u, m: u["color"]), ("Edición", lambda u, m: u["edition"]),
             ("Región", lambda u, m: u["region"]), ("Estado", lambda u, m: COMPLETE.get(u["complete"], u["complete"]))]
    cols += [(labels.get(f, f), lambda u, m, f=f: yes(u[f])) for f in unit_extra]
    cols += [("Integrados", lambda u, m: details(content.get(m["model_id"], [])) or text(m["builtin_games_count"]))]
    pairs = [(u, models[u["model_id"]]) for u in units if u["model_id"] in models]
    return [c for i, c in enumerate(cols) if i < 2 or any(text(c[1](u, m)) for u, m in pairs)]


def render(catalog: str, header: str, data_dir: Path = DATA) -> tuple[str, dict]:
    """Página Markdown de un catálogo y sus cifras (sin notas)."""
    spec = schema(data_dir)
    tables, _ = load(catalog, data_dir, spec)
    models = {m["model_id"]: m for m in tables["modelos"]}
    content = {}
    for c in tables["contenido"]:
        content.setdefault(c["parent_id"], []).append(c["title"])
    units = [u for u in tables["consolas"] if u["owned"] == "Yes"]
    games = [g for g in tables["juegos"] if g["owned"] == "Yes"]
    wishes = [r for r in tables["consolas"] + tables["juegos"] if r["owned"] == "Wish"]
    def number(value) -> int:
        return int(value) if text(value).isdigit() else 0

    titles = (sum(len(content.get(u["model_id"], [])) or number(models.get(u["model_id"], {}).get("builtin_games_count"))
                  for u in units)
              + sum(len(content.get(g["game_id"], [])) or number(g["games_count"]) for g in games))
    counts = {"consolas": len(units), "cartuchos": len(games), "juegos": titles, "deseos": len(wishes)}

    lines = [header, f"# {spec['catalogs'][catalog]}", "",
             f"{len(units)} consolas · {len(games)} cartuchos · {titles} juegos · {len(wishes)} deseos", ""]
    all_units, all_games = tables["consolas"], tables["juegos"]
    unit_cols = unit_columns(spec, catalog, all_units, models, content)
    families = sorted({models[u["model_id"]]["family"] for u in all_units if u["model_id"] in models} |
                      {g["family"] for g in all_games}, key=str.casefold)
    for family in families:
        lines += [f"## {md(family)}", ""]
        fam_units = sorted((u for u in all_units if models.get(u["model_id"], {}).get("family") == family),
                           key=lambda u: (models[u["model_id"]]["release_year"] or "9999", models[u["model_id"]]["model"].casefold()))
        if fam_units:
            lines += ["| " + " | ".join(label for label, _ in unit_cols) + " |", "|" + "---|" * len(unit_cols)]
            for u in fam_units:
                m = models[u["model_id"]]
                lines.append(row(*(cell(u, m) for _, cell in unit_cols)))
            lines.append("")
        fam_games = [g for g in all_games if g["family"] == family]
        for line_name in sorted({g["line"] for g in fam_games}, key=str.casefold):
            subset = sorted((g for g in fam_games if g["line"] == line_name),
                            key=lambda g: (int(g["number"]) if g["number"].isdigit() else 9999, g["title"].casefold()))
            if line_name:
                lines += [f"### {md(line_name)}", ""]
            lines += ["| Nº | Título | Colección | Edición | Región | Salida | Juegos | Estado |",
                      "|--:|---|---|---|---|---|---|---|"]
            for g in subset:
                inside = details(content.get(g["game_id"], [])) or text(g["games_count"])
                title = g["title"] + (" (Legacy)" if g["legacy"] == "Yes" else "")
                lines.append(row(g["number"], title, situation(g), g["edition"], g["region"], g["release_date"], inside,
                                 COMPLETE.get(g["complete"], g["complete"])))
            lines.append("")
    return "\n".join(lines), counts


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) == 4 and args[0] == "id":
        _, catalog, table, title = args
        spec = schema()
        tables, _ = load(catalog, DATA, spec)
        key = spec["tables"][table]["key"]
        print(make_id(catalog, table, title, {r[key] for r in tables[table]}))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
