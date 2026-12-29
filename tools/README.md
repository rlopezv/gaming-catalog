# Tools

Utilidades sin dependencias (solo Python 3 estándar).

- **`validate.py`** — valida todos los CSV contra `schema.json`: cabeceras, fechas ISO,
  números en rango, valores controlados y coherencia de los CSV legacy.

  ```sh
  python3 tools/validate.py
  ```

- **`validate_data.py`** — valida el modelo normalizado de `data/`: cabeceras,
  claves, referencias, dominios, fechas y coherencia físico/digital.

  ```sh
  python3 tools/validate_data.py
  ```

- **`new_id.py`** — genera un ID libre para una fila nueva de `data/`
  (`game`, `gp`, `product`, `owned`, `wish`) con la forma de los existentes:
  `<prefijo>-<slug>-<12 hex aleatorios>`. No escribe nada; lo usa el comando
  `/registrar-juego` de opencode al dar de alta deseos y compras.

  ```sh
  python3 tools/new_id.py game --platform PS5 --title "Astro Bot"
  python3 tools/new_id.py gp --game-id game-ps5-astro-bot-0123456789ab
  ```

- **`receive_wish.py`** — pasa un deseo de `data/wishlist.csv` al catálogo
  cuando ya se tiene en la mano: reutiliza o crea juego, ficha de plataforma,
  producto y detalle físico/digital, añade la posesión y elimina el deseo. Por
  defecto simula; `--apply` escribe. `--games` indica los juegos de un pack.

  ```sh
  python3 tools/receive_wish.py "ANNO 117: Pax Romana"
  python3 tools/receive_wish.py wish-ps5-5494ba8fc25b --date 2026-12-28 --apply
  ```

- **`colecciones.py`** — catálogos `retro`, `evercade`, `myarcade` y
  `reediciones` de `data/`: los valida (lo llama `validate_data.py`), genera
  su página (lo llama `build_markdown.py`) y crea IDs:
  `python3 tools/colecciones.py id retro consolas "Game Boy Pocket"`.

- **`pending.py`** — lista, por producto poseído de una plataforma, los campos
  de producto, juego y ficha de plataforma vacíos (sin investigar) o en `N/D`
  (investigado, no encontrado), para completarlos a mano. `--copy` añade EAN,
  soporte e idioma de la caja.

  ```sh
  python3 tools/pending.py PS5
  python3 tools/pending.py SWITCH --copy
  ```

- **`import_wishlist.py`** — importa la hoja «Deseos» de `.data/gamelist.ods`
  a `data/wishlist.csv`. Con tienda, `Purchased` si ya ha salido y `Reserved`
  si no; 31/12/AAAA se
  importa sin fecha y con «Previsto AAAA». No importa lo repetido ni lo que ya
  está en el catálogo, que lista para revisar (`--include-owned` lo fuerza).
  Simula por defecto; `--apply` escribe.

  ```sh
  python3 tools/import_wishlist.py
  python3 tools/import_wishlist.py --apply
  ```

- **Pruebas de herramientas** — no hacen búsquedas ni peticiones web:

  ```sh
  python3 -m unittest discover -s tools/tests -v
  ```

- **`stats.py`** — resumen rápido: nº de juegos y medias de duración/notas por plataforma,
  y consolas por tipo.

  ```sh
  python3 tools/stats.py
  ```

- **`build_markdown.py`** — genera vistas publicables de la colección y la lista de deseados
  desde el modelo normalizado de `data/`. Los archivos generados no se editan a mano.

  ```sh
  python3 tools/build_markdown.py
  ```

- **`migrate_legacy_catalog.py`** — prepara el nuevo modelo relacional desde los CSV actuales.
  Por defecto solo simula; `--apply` escribe en `data/` sin tocar las fuentes legacy.

  ```sh
  python3 tools/migrate_legacy_catalog.py
  python3 tools/migrate_legacy_catalog.py --apply --output /tmp/catalog-v2
  ```

- **`import_games.py`** — importa `Switch`, `Switch2`, `Digital`, `PS4` y `PS5` desde
  `.data/gamelist.ods`. Por defecto solo simula; escribe únicamente con `--apply`.
  Expande los juegos listados en celdas multilinea como filas de pack, asigna calidad
  `Baja`, une nombres multilínea de desarrolladores/publishers/distribuidores con `; `
  y manda a `wishlist.csv` las filas de PS4 sin región.

  ```sh
  python3 tools/import_games.py
  python3 tools/import_games.py --apply
  ```

Las vistas Markdown se regeneran desde las tablas de `data/`; no edites manualmente
los archivos generados en `docs/catalogo/`.
