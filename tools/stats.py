#!/usr/bin/env python3
"""Estadísticas rápidas de la colección. Solo librería estándar.

Uso:  python3 tools/stats.py
"""
import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def avg(values):
    nums = [float(v) for v in values if str(v).strip() != ""]
    return sum(nums) / len(nums) if nums else 0.0


def main():
    print("== Juegos por plataforma ==")
    total = 0
    for path in sorted(ROOT.glob("games/*.csv")):
        rows = read(path)
        total += len(rows)
        if not rows:
            print(f"  {path.stem:10} 0 juegos")
            continue
        dur = avg(r["Duración"] for r in rows)
        mc = avg(r["Metacritic"] for r in rows)
        oc = avg(r["Opencritic"] for r in rows)
        print(f"  {path.stem:10} {len(rows):3} juegos | dur. media {dur:5.1f}h | MC {mc:4.1f} | OC {oc:4.1f}")
    print(f"  {'TOTAL':10} {total:3} juegos")

    print("\n== Consolas por tipo ==")
    tipos = Counter()
    for path in sorted(ROOT.glob("consoles/*.csv")):
        for r in read(path):
            tipos[r.get("Tipo", "?")] += 1
    for tipo, n in tipos.most_common():
        print(f"  {tipo:22} {n}")
    print(f"  {'TOTAL':22} {sum(tipos.values())}")


if __name__ == "__main__":
    main()
