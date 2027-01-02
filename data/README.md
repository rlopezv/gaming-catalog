# Modelo CSV normalizado

Los CSV de este directorio son la fuente vigente para la colección normalizada
y las vistas Markdown. `games/` y el `wishlist.csv` de la raíz se conservan como
fuentes legacy de la migración; no los edites durante la curación normal.

El contrato está en `schema.json`. Las tablas se relacionan por identificadores:

- `games.csv`: identidad del juego, una fila por juego.
- `game_platforms.csv`: datos dependientes de plataforma, incluidas duración y
  puntuaciones.
- `products.csv`: lanzamiento comercial concreto en una plataforma y región.
- `product_games.csv`: composición del producto; un producto normal enlaza un
  juego y un pack enlaza varios.
- `physical_products.csv` y `digital_products.csv`: atributos específicos de
  cada formato. El formato vacío en `products.csv` representa un dato todavía
  no confirmado; no se debe inferir ni crear una fila de detalles.
- `owned.csv`: productos que se poseen.
- `wishlist.csv`: deseos y compras pendientes de recibir, por nombre; no
  enlaza con las demás tablas.

`platform` usa los códigos `PS4`, `PS5`, `SWITCH` y `SWITCH2`. `region` usa
`ASIA`, `EUR`, `EUR-DE`, `EUR-ES`, `EUR-FR`, `EUR-IT`, `EUR-UK`, `JPN`, `RF` o
`USA`; se permite vacío cuando la región se desconoce. `EUR` es una región
general y no equivale a una edición identificada con país (por ejemplo,
`EUR-ES`).

Los identificadores de las tablas puente no se basan en el título visible.
Publisher, distribuidor y fecha pertenecen al producto/región. Barcode,
soporte e idioma de carátula pertenecen al producto físico; tienda, ID y URL
pertenecen al producto digital.

La wishlist es una lista de nombres con la información básica para catalogar
el producto cuando llegue. No enlaza con el catálogo, porque lo deseado o
comprado puede no tener todavía edición anunciada ni ficha. Sus columnas
`product_name`, `platform`, `region`, `edition`, `format` y `release_date` se
llaman como en `products.csv` porque, al recibirlo,
`tools/receive_wish.py` las copia al catálogo: reutiliza o crea juego,
producto y detalle físico/digital, añade la posesión (con `store` y `notes`
en sus notas) y elimina el deseo.

## Diccionario de campos

Las cabeceras deben coincidir exactamente con `schema.json`. Un campo vacío
indica un dato aún sin investigar; `N/D` (no disponible), un dato que se
investigó y no se pudo averiguar, o en el que las fuentes no coinciden. Ninguno
de los dos se completa por inferencia. `N/D` se admite en cualquier campo salvo
IDs, referencias, `title`, `product_name`, `platform`, `release_type`, `role` e
`information_quality`.

Un valor terminado en ` [*]` («PLAION [*]») es un dato probable pendiente de
confirmar: por ejemplo, el distribuidor sacado de una regla aún sin verificar.
Solo se admite en `publisher`, `distributor`, `distributor_es` y `developer`; se publica tal
cual y `tools/pending.py` lo lista para confirmarlo.

### `games.csv` — identidad del juego

| Campo | Significado |
|---|---|
| `game_id` | Identificador estable del juego. |
| `title` | Título del juego, independiente de la edición comercial. |
| `developer` | Desarrollador o desarrolladores. |
| `game_type` | Tipo de juego según IGDB: vacío si es el juego original; `Remaster` (mismo juego con mejoras técnicas), `Remake` (rehecho desde cero), `Port` (llevado a otra plataforma sin cambios de peso) o `Expanded` (versión ampliada con contenido nuevo, como un Final Mix o una Royal). |
| `igdb_url` | Ficha del juego en IGDB (`https://www.igdb.com/games/<slug>`), como referencia comunitaria. Si tu versión no tiene ficha propia (clásicos dentro de colecciones), la del juego original. |
| `igdb_original` | `Yes` si `igdb_url` es la ficha del juego original y no la de esta versión; vacío si es la suya. El catálogo lo marca con un asterisco tras el enlace. |

### `game_platforms.csv` — datos del juego por plataforma

| Campo | Significado |
|---|---|
| `game_platform_id` | Identificador del registro de juego y plataforma. |
| `game_id` | Juego al que corresponden estos datos; referencia `games.game_id`. |
| `platform` | Plataforma de esta ficha. |
| `main_story_hours` | Duración estimada de la historia principal, en horas. |
| `metacritic` | Nota de Metacritic del juego en esta plataforma, sobre 100. En un recopilatorio solo si Metacritic puntúa ese juego por separado; no se copia la nota del pack. Si la ficha de la plataforma tiene de 1 a 3 críticas (Metacritic no da Metascore), media simple redondeada con sufijo: `82 tbd`; solo si no hay nota propia ni, en remasters y ports, nota del original. |
| `opencritic` | Nota Top Critic Average de OpenCritic, sobre 100, con el mismo criterio. |
| `score_platform` | Vacío si las notas son de esta plataforma. Si esta versión (remaster, port) no tiene nota propia, plataforma de la versión original de la que salen `metacritic` y `opencritic` (`PS3`, `PS2`, `NES`…); se elige la del mismo fabricante o, si no, la ficha con más críticas. El catálogo la muestra como «96 (PS3)». |
| `information_quality` | Confianza global: `High`, `Medium` o `Low`. |

### `products.csv` — edición o lanzamiento comercial

Cada fila representa un producto concreto. Si las versiones física y digital
tienen distinta fecha de publicación, deben ser productos separados, cada uno
con su `format` y `release_date`; no se debe copiar la fecha de una versión a la
otra. También se mantienen separadas las regiones o ediciones que correspondan
a productos distintos.

| Campo | Significado |
|---|---|
| `product_id` | Identificador estable de la edición/producto. |
| `product_name` | Nombre comercial del producto o pack. |
| `platform` | Plataforma del producto. |
| `region` | Región de esta edición. |
| `edition` | Nombre o variante de la edición; `Standard` si no es una edición especial. |
| `release_date` | Fecha de lanzamiento de este producto, en formato `YYYY-MM-DD`. |
| `format` | `Physical` o `Digital`; vacío si no está confirmado. |
| `publisher` | Editora de esta edición, la que figura en la caja de su región (puede no ser la del juego ni la de la versión digital). |
| `distributor` | Distribuidor en la región del producto, con el nombre de su entidad en esa región. Sale de las reglas por editora y fecha de `.opencode/skills/investigacion-juegos/distribuidores.csv`; sin regla, solo si una fuente lo confirma (nunca se deduce de la editora). |
| `distributor_es` | Solo en productos `EUR`: distribuidor en España de la edición paneuropea, cuando también se distribuyó aquí. Vacío = sin investigar; `N/D` = investigado y sin distribuidor español conocido. En `EUR-ES` el distribuidor español va en `distributor`. |
| `release_type` | `Single` para un juego o `Compilation` para un recopilatorio. |
| `metacritic` | Solo en recopilatorios: nota de Metacritic del pack en esta plataforma, si la tiene (o `NN tbd`, con el mismo criterio que en los juegos). En un `Single` la nota va en `game_platforms.csv`. |
| `opencritic` | Solo en recopilatorios: nota Top Critic Average de OpenCritic del pack, si la tiene. |
| `information_quality` | Confianza global: `High`, `Medium` o `Low`. |

### `product_games.csv` — juegos incluidos en cada producto

| Campo | Significado |
|---|---|
| `product_id` | Producto al que pertenece la relación; referencia `products.product_id`. |
| `game_id` | Juego incluido; referencia `games.game_id`. |
| `role` | `standalone_game` para el juego individual, `included_game` para un juego incluido en un pack y `download_game` para uno incluido que no está en el soporte y se descarga (Final Fantasy X-2 HD en el cartucho de Switch de X/X-2). Se publica con «(descarga)». |

La pareja `product_id` + `game_id` es única.

### `physical_products.csv` — detalles de producto físico

| Campo | Significado |
|---|---|
| `product_id` | Producto físico; referencia `products.product_id`. |
| `barcode` | Código de barras EAN/UPC, si se conoce. |
| `download_content` | Qué contenido gratuito no está en el disco o cartucho y hay que descargar. Uno o varios tipos separados por «;»: `Juegos` (juegos de un pack; cuáles, en `product_games` con rol `download_game`), `DLC` (incluido en la edición, con código en la caja o no), `Actualización` (actualizaciones gratuitas que añaden contenido), `Funciones en línea` (el juego está completo en el soporte, pero la caja avisa de una descarga obligatoria para jugar en línea, por ejemplo «Descarga necesaria (aprox. 400 MB): funciones en línea»), `Mejora a PS5` o `Mejora a Switch 2` (mejora gratuita de plataforma). `No` si el soporte lo trae todo. No cuentan los parches de corrección ni el contenido de pago. El soporte no se guarda: es disco en PS4 y PS5, cartucho en Switch y Switch 2 y tarjeta en PS Vita. |
| `cover_language` | Idiomas principales de la carátula, separados por «; » (por ejemplo «Inglés; Francés»). |
| `box_photo` | Foto de la caja con la que se revisó el producto: `AAAA-MM-DD-NN.ext`, guardada en `.data/covers/processed/` (no se publica). Una foto puede tener varios productos. Vacío = sin revisar con la caja. |
| `notes` | Observaciones adicionales del producto físico. |

### `digital_products.csv` — detalles de producto digital

| Campo | Significado |
|---|---|
| `product_id` | Producto digital; referencia `products.product_id`. |
| `storefront` | Tienda o storefront donde se ofrece. |
| `store_product_id` | Identificador del producto dentro de esa tienda. |
| `product_url` | URL directa a la ficha del producto. |
| `availability` | Disponibilidad conocida en la tienda. |
| `notes` | Observaciones adicionales del producto digital. |

### `owned.csv` — posesiones

| Campo | Significado |
|---|---|
| `owned_id` | Identificador de esta posesión o copia. |
| `product_id` | Producto poseído; referencia `products.product_id`. |
| `acquired_date` | Fecha de adquisición, en formato `YYYY-MM-DD`. |
| `condition` | Estado de conservación o condición de la copia. |
| `notes` | Notas sobre esta posesión concreta. |

### `wishlist.csv` — deseos

| Campo | Significado |
|---|---|
| `wish_id` | Identificador del deseo. |
| `product_name` | Nombre de lo que se quiere, tal como se conoce (normalmente el del producto). Texto libre; no referencia otras tablas. Obligatorio. |
| `platform` | Plataforma. Obligatorio. |
| `region` | Región de la edición que se quiere o se ha comprado. |
| `edition` | Edición que se quiere o se ha comprado; vacío = estándar (al recibirlo se escribe `Standard`). |
| `format` | `Physical` o `Digital`, si se conoce. |
| `release_date` | Fecha de lanzamiento, si se conoce, en formato `YYYY-MM-DD`. Sin día concreto, vacía y «Previsto AAAA» en `notes`. |
| `availability` | `OutOfPrint` (descatalogado) o `DigitalOnly` (sin edición física); vacío si no aplica. |
| `status` | Vacío = se quiere; `Reserved` = reservado; `Purchased` = comprado. Ambos, pendientes de recibir: al recibirlo, la fila sale de la wishlist. |
| `store` | Tienda de la reserva o la compra; solo con `status`. |
| `notes` | Notas adicionales sobre el deseo. |

`product_name` y `platform` son obligatorios. La hoja «Deseos» de
`.data/gamelist.ods` se importa con `tools/import_wishlist.py`. La vista `deseados.md` avisa si
ya se posee en esa plataforma un producto con ese nombre o que incluya un juego
con ese título.

### Calidad de la información

No hay tabla de fuentes por campo. Cada entidad curada (`products`,
`game_platforms`) guarda en `information_quality` la certeza de sus datos:
`High` (copia propia, publisher o tienda oficial), `Medium` (bases de datos
como MobyGames, IGDB, HowLongToBeat, Metacritic u OpenCritic) o `Low` (sin
confirmar).

### `legacy_map.csv` — trazabilidad de la migración

| Campo | Significado |
|---|---|
| `source_file` | Archivo CSV de origen. |
| `source_row` | Número de fila de origen. |
| `entity_type` | Tipo de entidad de destino. |
| `entity_id` | Identificador de la entidad creada o relacionada. |
| `notes` | Decisiones o aclaraciones de la migración. |

## Migración desde el catálogo legacy

`tools/migrate_legacy_catalog.py` convierte `games/*.csv` y `wishlist.csv` en
estas tablas. Por defecto solo simula; `--apply` escribe los CSV de destino y
nunca modifica los archivos legacy. Si ya hay tablas de destino, se niega a
sobrescribirlas salvo que se indique `--force`.

La migración conserva un `legacy_map.csv` para rastrear cada fila de origen.
Asigna identidades por título normalizado **dentro de cada plataforma**; los
títulos iguales en distintas plataformas quedan separados para reconciliación
manual. Las variantes de duración o puntuaciones en una misma plataforma se
mantienen como registros distintos de `game_platforms.csv`, enlazados a su fila
de origen.

Al migrar, las regiones legacy `EUR-GER`, `EUR-ITA` y `EUT-IT` se convierten
respectivamente en `EUR-DE`, `EUR-IT` y `EUR-IT`; los CSV legacy no se modifican.

Las filas de componentes de un pack se agrupan como un solo producto poseído y
se enlazan desde `product_games.csv`. Las filas individuales repetidas se
mantienen como posesiones separadas. Los datos vacíos (incluido el formato) no
se infieren; no se crean filas de detalle físico o digital si el formato no es
conocido. Las dos filas de ejemplo de `wishlist.csv` se excluyen.

La migración inicial conserva las identidades por plataforma y no reconcilia
automáticamente títulos iguales entre plataformas. `owned.csv` refleja la
suposición de que cada entrada del antiguo catálogo era algo poseído; revisa
esa suposición si encuentras excepciones. El `legacy_map.csv` permite rastrear
las filas originales durante esa revisión.

Simular y revisar el resumen:

```sh
python3 tools/migrate_legacy_catalog.py
```

Probar la escritura fuera del repositorio:

```sh
python3 tools/migrate_legacy_catalog.py --apply --output /tmp/catalog-v2
```

La migración inicial ya está aplicada. No vuelvas a ejecutarla contra `data/`
con `--force` durante la curación: eso reemplazaría los datos normalizados.
Para una nueva migración, usa antes un directorio temporal:

```sh
python3 tools/migrate_legacy_catalog.py --apply --output /tmp/catalog-v2
```

## Otras colecciones

Fuera del catálogo de juegos hay cinco catálogos con el mismo modelo, uno
por carpeta: `retro/` (portátiles clásicas), `evercade/` (Evercade y Hyper
Mega Tech), `myarcade/` (My Arcade), `reediciones/` (NES mini, PlayStation
Classic, The Spectrum, Neo Geo…) y `emulacion/` (portátiles de emulación,
Raspberry Pi, tablets; solo el inventario, no la gestión de la emulación). Su
esquema está en `colecciones.json` y lo valida `tools/validate_data.py`.

| Tabla | Una fila por | Columnas clave |
|---|---|---|
| `modelos.csv` | modelo de hardware | `family` (Nintendo DS), `model` (DSi XL), `manufacturer`, `model_number`, `release_year`, `resolution`, `media`, `builtin_games_count` |
| `consolas.csv` | unidad | `model_id`, `color`, `edition`, `region`, `condition`, `complete` (`Complete`, `Boxed`, `Loose`); solo en retro, `refurbished` (`Yes` si es reacondicionada) y `mods` (modificaciones, p. ej. «Pantalla IPS») |
| `juegos.csv` | cartucho, UMD o tarjeta | `family`, `line` y `number` (Evercade), `title`, `games_count`, `release_date`, `legacy` |
| `contenido.csv` | juego contenido | `parent_id` (un modelo: juegos integrados; o un juego: recopilatorio) y `title` |

- Los datos técnicos (año, resolución, número de modelo) van en el modelo, no
  en cada unidad; el juego va con la familia, no con el modelo.
- `owned`: `Yes` si se tiene, `Wish` si es un deseo y `No` si ni se tiene ni
  se busca (se guarda para tener la serie completa). Un deseo puede estar
  `Reserved` o `Purchased` (`status`) en una tienda (`store`); al llegar se
  cambia `owned` a `Yes` y se vacían `status` y `store`.
- `region`: `EUR`, `JPN`, `USA`… o `RF` (region free) si la consola no tenía bloqueo regional.
- Las fechas admiten `AAAA`, `AAAA-MM` o `AAAA-MM-DD`; `N/D` como siempre.
- Un catálogo puede tener columnas propias (`extra_columns` en
  `colecciones.json`, con su cabecera en `labels`): retro añade `refurbished` y
  `mods` a `consolas.csv`, y emulación `cpu`, `ram` y `form_factor` a `modelos.csv`.
- En la página se omiten las columnas vacías en todo el catálogo.
- IDs: `python3 tools/colecciones.py id <catálogo> <tabla> "<nombre>"`.
- Cada catálogo genera su página en `docs/catalogo/` (sin notas).
