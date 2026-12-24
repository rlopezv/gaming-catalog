#!/usr/bin/env python3
"""Genera un identificador nuevo y libre para una fila de ``data/``.

Sigue la forma de los IDs existentes, ``<prefijo>-<slug>-<12 hex>``. El slug
solo sirve para leer el ID; la parte hexadecimal es aleatoria, de modo que el
ID no depende del título y no cambia aunque el título se corrija después.
Comprueba que el ID no exista ya en su tabla. No escribe nada.

Uso:

    python3 tools/new_id.py game    --platform PS5 --title "Astro Bot"
    python3 tools/new_id.py gp      --game-id game-ps5-astro-bot-0123456789ab
    python3 tools/new_id.py product --platform PS5 --title "Astro Bot" \\
        --region EUR-ES --edition Standard
    python3 tools/new_id.py owned   --platform PS5 --title "Astro Bot"
    python3 tools/new_id.py wish    --platform PS5
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import unicodedata
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

KINDS = {
    # tipo: (prefijo, tabla, columna clave)
    "game": ("game", "games", "game_id"),
    "gp": ("gp", "game_platforms", "game_platform_id"),
    "product": ("product", "products", "product_id"),
    "owned": ("owned", "owned", "owned_id"),
    "wish": ("wish", "wishlist", "wish_id"),
}


def slugify(value: str) -> str:
    slug = unicodedata.normalize("NFKD", value)
    slug = "".join(c for c in slug if not unicodedata.combining(c)).casefold()
    return re.sub(r"[^a-z0-9]+", "-", slug).strip("-")[:36].strip("-") or "item"


def existing_ids(data_dir: Path, table: str, column: str) -> set[str]:
    schema = json.loads((data_dir / "schema.json").read_text(encoding="utf-8"))
    path = data_dir / schema[table]["file"]
    if not path.exists():
        return set()
    with path.open(encoding="utf-8", newline="") as handle:
        return {row[column] for row in csv.DictReader(handle) if row.get(column)}


def slug_source(args: argparse.Namespace) -> str:
    kind = args.kind
    if kind == "gp":
        if not args.game_id:
            raise ValueError("gp necesita --game-id")
        return args.game_id
    if not args.platform:
        raise ValueError(f"{kind} necesita --platform")
    if kind == "wish":
        return args.platform
    if not args.title:
        raise ValueError(f"{kind} necesita --title")
    parts = [args.platform, args.title]
    if kind == "product":
        parts += [args.region or "", args.edition or ""]
    return " ".join(p for p in parts if p)


def make_id(kind: str, source: str, taken: set[str]) -> str:
    """ID libre de ``taken`` para ``kind``; el slug sale de ``source``."""
    prefix = KINDS[kind][0]
    slug = slugify(source)
    while True:
        candidate = f"{prefix}-{slug}-{uuid.uuid4().hex[:12]}"
        if candidate not in taken:
            return candidate


def new_id(args: argparse.Namespace, data_dir: Path = DATA) -> str:
    _, table, column = KINDS[args.kind]
    taken = existing_ids(data_dir, table, column)
    return make_id(args.kind, slug_source(args), taken)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("kind", choices=sorted(KINDS))
    parser.add_argument("--platform")
    parser.add_argument("--title")
    parser.add_argument("--region")
    parser.add_argument("--edition")
    parser.add_argument("--game-id")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        print(new_id(args))
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
