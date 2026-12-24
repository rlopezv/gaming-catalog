---
description: Investiga y cura entidades concretas por ID, o una tanda de productos y métricas Low de una plataforma.
---

Revisa el modelo vigente en `data/` según `data/schema.json`. Si las tablas normalizadas no existen o están vacías, detente: no migres ni sobrescribas nada automáticamente.

Aplica las skills `catalogo-juegos`, `investigacion-juegos` y `edicion-csv`. Si los argumentos (`$ARGUMENTS`) son uno o varios IDs (`product-…`, `game-…`, `gp-…`), la cola son exactamente esas entidades. Si no, para la plataforma `$1`, crea una cola con las entidades `products` y `game_platforms` de calidad `Low` que tengan campos vacíos (`N/D` ya está investigado); ordena por título visible e ID y procesa hasta `$2` entidades únicas (por defecto 10). Para un producto, revisa sus datos de lanzamiento y detalles físico/digital; para un juego, el desarrollador; para `game_platforms`, duración y puntuaciones. Usa `product_games.csv` para mantener el contexto de packs y no dupliques un mismo ID en la tanda. Descubre fuentes con SearXNG y confirma cada dato en la página original.

Antes de escribir, presenta los IDs y cambios propuestos, las fuentes consultadas y las incertidumbres; espera aprobación. Al escribir, ajusta `information_quality` de cada entidad a la certeza conseguida; no hay tabla de evidencias. Después, ejecuta `python3 tools/validate_data.py` y `python3 tools/build_markdown.py`; resume el resultado, los campos que quedaron en `N/D` y las entidades que sigan en calidad `Low`. No edites los CSV legacy ni regeneres IDs.
