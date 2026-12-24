# Consolas

Una fila por consola física. Agrupadas por tipo, un CSV por grupo:

- **`tradicionales.csv`** — sobremesa, portátiles e híbridas con juegos en cartucho/disco (PS5, Switch, SNES real…). Sus juegos están en `games/`.
- **`evercade.csv`** — hardware Evercade. Sus cartuchos van en `games/evercade.csv`.
- **`dedicadas.csv`** — aparatos con juegos integrados de fábrica: reediciones (SNES Classic…), mini-recreativas (Astro City, My Arcade…), mini-ordenadores (C64, Spectrum…) y mini-portátiles (Game Gear Micro…). No tienen entrada en `games/`.

Los tres comparten columnas; tu script puede concatenarlos para stats globales de hardware. Los valores de `Tipo` están en `schema.json`.
