#!/usr/bin/env python3
"""Valida los CSV de la colección contra schema.json. Solo librería estándar.

Uso:  python3 tools/validate.py
Sale con código 1 si hay errores (apto para pre-commit / CI).
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((ROOT / "schema.json").read_text(encoding="utf-8"))
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")

errors = []
warnings = []


def check_file(path, spec):
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames or []
        if cols != spec["columns"]:
            errors.append(
                f"{path}: cabecera no coincide con el esquema\n"
                f"    esperado:   {spec['columns']}\n"
                f"    encontrado: {cols}"
            )
            return
        for i, row in enumerate(reader, start=2):  # linea 1 = cabecera
            loc = f"{path}:{i}"
            key = spec.get("key")
            if key and not (row.get(key) or "").strip():
                errors.append(f"{loc}: '{key}' vacío")
            for col in spec.get("dates_iso", []):
                v = (row.get(col) or "").strip()
                if v and not ISO.match(v):
                    errors.append(f"{loc}: '{col}'='{v}' no es ISO AAAA-MM-DD")
            for col, rng in spec.get("numeric", {}).items():
                v = (row.get(col) or "").strip()
                if v == "":
                    continue
                try:
                    n = float(v)
                except ValueError:
                    errors.append(f"{loc}: '{col}'='{v}' no es numérico")
                    continue
                if "min" in rng and n < rng["min"]:
                    errors.append(f"{loc}: '{col}'={v} por debajo de {rng['min']}")
                if "max" in rng and n > rng["max"]:
                    errors.append(f"{loc}: '{col}'={v} por encima de {rng['max']}")
            for col, allowed in spec.get("enums", {}).items():
                v = (row.get(col) or "").strip()
                if v and v not in allowed:
                    warnings.append(f"{loc}: '{col}'='{v}' no está en la lista permitida")
            if "Incluido en un pack" in row:
                incluido = (row.get("Incluido en un pack") or "").strip()
                identificador = (row.get("Identificador") or "").strip()
                titulo = (row.get("Título") or "").strip()
                tipo = (row.get("Tipo de Lanzamiento") or "").strip()
                if incluido == "No" and identificador != titulo:
                    errors.append(
                        f"{loc}: si no está incluido en un pack, 'Identificador' debe coincidir con 'Título'"
                    )
                if incluido == "Sí" and tipo != "Recopilatorio":
                    errors.append(
                        f"{loc}: incluido en un pack pero 'Tipo de Lanzamiento' no es 'Recopilatorio'"
                    )


def main():
    for spec in SCHEMA.values():
        for path in sorted(ROOT.glob(spec["path_glob"])):
            check_file(path, spec)
    for w in warnings:
        print("AVISO ", w)
    for e in errors:
        print("ERROR ", e)
    print(f"\n{len(errors)} errores, {len(warnings)} avisos.")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
