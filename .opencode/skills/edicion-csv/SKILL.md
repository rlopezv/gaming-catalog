---
name: Edición segura de CSV
description: Actualiza las tablas normalizadas de data/ preservando IDs, relaciones y fuentes legacy.
---

# Edición segura de las tablas normalizadas

Antes de editar:

1. Confirma que las tablas de `data/` existen y tienen datos; consulta
   `data/schema.json` y `data/README.md`.
2. Lee las filas objetivo y sigue sus referencias entre `products`,
   `product_games`, `games` y `game_platforms`.
3. Resume los cambios y sus fuentes; espera aprobación antes de escribir.

Al editar:

- Actualiza las tablas canónicas de `data/`; no edites `games/*.csv` ni el
  `wishlist.csv` legacy.
- Conserva `game_id`, `game_platform_id`, `product_id`, `owned_id` y `wish_id`
  existentes. No reconstruyas las tablas completas para cambiar unas filas.
- Guarda datos de producto en `products.csv`; duración y notas en
  `game_platforms.csv`; composición de packs en `product_games.csv`.
- Al confirmar un formato, actualiza `products.csv` y crea o corrige la fila
  correspondiente en `physical_products.csv` o `digital_products.csv`. No
  dejes ambas extensiones activas para el mismo producto.
- Ajusta `information_quality` de la entidad a la certeza de sus datos.
- Usa fechas ISO, números con punto decimal y el escapado CSV correcto.
- Vacío = sin investigar; `N/D` = investigado y no encontrado. No sustituyas un
  `N/D` sin un dato confirmado.

Después de aprobar y aplicar los cambios:

1. Ejecuta `python3 tools/validate_data.py`.
2. Corrige solo los errores causados por esta tanda.
3. Informa de los IDs afectados, las fuentes, los valores que quedaron en `N/D`
   y el resultado del validador.

`tools/migrate_legacy_catalog.py` es solo para una migración; no lo ejecutes
durante la curación ni uses `--force` para actualizar datos normalizados.
