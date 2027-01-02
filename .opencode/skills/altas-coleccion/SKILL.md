---
name: Altas en la colección
description: Mantiene la wishlist (deseos, reservas y compras pendientes de recibir); cuando el usuario ya lo tiene en la mano, lo da de alta en el catálogo con tools/receive_wish.py y cura sus datos.
---

# Altas en la colección

`data/wishlist.csv` es la lista de deseos: el nombre de cada juego con la
información básica para catalogarlo cuando llegue. No enlaza con `games.csv`
ni `products.csv`: lo deseado puede no tener todavía edición anunciada ni
ficha.

| Columna | Significado | Al recibirlo pasa a |
|---|---|---|
| `product_name`, `platform` | Nombre y plataforma (obligatorios) | producto y título del juego nuevo |
| `region`, `edition`, `format`, `release_date` | Lo que se sepa | `products.csv` |
| `availability` | `OutOfPrint` (descatalogado) o `DigitalOnly` (sin edición física); vacío si no aplica | — |
| `status` | Vacío = lo quiere; `Reserved` = reservado; `Purchased` = comprado. En ambos casos, pendiente de recibir | — |
| `store` | Tienda de la reserva o la compra; solo con `status` | `owned.notes` |
| `notes` | Libre (por ejemplo «Previsto 2026», precio, fecha del pedido) | `owned.notes` |

Lo dice el usuario: «lo he reservado» → `Reserved`; «lo he comprado» →
`Purchased`, aunque no tenga fecha de llegada. No lo deduzcas. Si la fecha de
lanzamiento es futura, aún no ha salido. El formato por defecto es `Physical`.
Si el usuario no indica edición, es la estándar: en la wishlist la edición
queda vacía y en el catálogo se escribe `Standard` (lo hace `receive_wish.py`).

**Solo se cataloga lo que el usuario tiene en la mano.** Hasta entonces, todo
se queda en la wishlist.

## Añadir un deseo, una reserva o una compra

1. Necesitas nombre y plataforma (`PS4`, `PS5`, `PSVITA`, `SWITCH`, `SWITCH2`); si
   falta alguno, pregunta. Traduce a los dominios de `data/schema.json`
   («España» → `EUR-ES`).
   Si el usuario no da la fecha de lanzamiento, búscala (skill
   `investigacion-juegos`): sirve para saber cuándo comprarlo. Vale la fecha de
   la edición física en la región del deseo (la de su distribuidor o tiendas de
   esa región), no la digital ni la de otra región. Compruébala en la ficha de
   al menos dos tiendas de esa región (en España: GAME, Amazon, El Corte
   Inglés, xtralife) y no solo en noticias: los anuncios se retrasan y una
   noticia antigua puede estar desfasada. Si las fuentes no coinciden, enseña
   cada fecha con su fuente y su fecha de consulta y pregunta al usuario
   antes de escribirla. Una fecha sin día concreto
   («en 2026») va vacía con «Previsto 2026» en `notes`; si no hay edición
   física, `DigitalOnly` con «Digital AAAA-MM-DD». Si no se encuentra, `N/D`.
   El resto de campos, solo si el usuario los da.
2. Busca por nombre en esa plataforma, sin distinguir mayúsculas, acentos ni
   puntuación, y con coincidencias parciales (sin subtítulo o edición):
   - en `wishlist.csv`, si ya está deseado, reservado o comprado, y dónde;
   - en lo que posee (`owned.csv` → `products.csv` → `product_games.csv` →
     `games.csv`).
   Si aparece algo, avisa antes de seguir: una segunda copia o una edición
   distinta deben ser decisión del usuario.
3. Si ya hay una fila para ese nombre y plataforma, actualízala (al
   reservarlo o comprarlo, rellena `status` y `store`). Si no, añade una con `wish_id` de
   `python3 tools/new_id.py wish --platform <PLATAFORMA>`.

La hoja «Deseos» de `.data/gamelist.ods` se importa con
`python3 tools/import_wishlist.py` (simula; `--apply` escribe). La hoja no
distingue reserva de compra: con tienda, el script pone `Purchased` si el
juego ya ha salido y `Reserved` si no; enseña el resultado al usuario para que
lo corrija. Lo que ya está en el catálogo en el mismo formato no se importa: se
lista para que el usuario diga si ya lo tiene.

## Recepción («ya lo tengo», «me ha llegado»)

1. Si no estaba en la wishlist (por ejemplo, comprado en tienda y llevado a
   casa), añádelo primero como `Purchased` con su tienda.
2. Simula: `python3 tools/receive_wish.py "<nombre o wish_id>" [--date
   AAAA-MM-DD] [--condition "<estado>"]`. La fecha por defecto es hoy. Si es
   un recopilatorio o pack, saca sus juegos de **IGDB** sin preguntar: busca
   el bundle por nombre (`game_type` Bundle) y lista los juegos con
   `where bundles = (<id>)`; pásalos con `--games "<juego 1>" "<juego 2>"`
   usando los títulos de IGDB. Solo si IGDB no tiene el bundle, pregúntalo.
   Comprueba también la región con el criterio EUR / EUR-ES: una caja
   multilingüe paneuropea es `EUR` aunque el deseo diga `EUR-ES`. En una
   `EUR`, `distributor` es el europeo de la caja y el distribuidor español,
   si lo hay, va en `distributor_es`.
3. Si el usuario corrige algo de la copia que tiene (edición, región,
   formato), actualiza antes la fila del deseo y vuelve a simular.
4. Enseña la simulación y espera su aprobación. Después, repite el comando con
   `--apply`. No bloquees el alta por datos que solo se ven en la caja.

El script reutiliza el juego de esa plataforma y el producto con mismo
nombre, región, edición y formato; crea lo que falte con calidad `Low`, añade
la posesión y elimina el deseo. Si encuentra varios candidatos, se detiene:
enséñaselos al usuario y resuélvelo con él.

### Curación del alta

La recepción no termina con el alta: cura a continuación las entidades que el
script lista en «Para curar». Usa los IDs que imprime la ejecución con
`--apply`; los de la simulación son aleatorios y no se escriben.

1. **IGDB primero:** con la API oficial (credenciales en `.data/igdb.env`,
   sin mostrarlas) rellena de cada juego `developer`, `igdb_url` y
   `game_type`, con los criterios de `data/README.md`. No preguntes al
   usuario lo que IGDB ya dice.
2. **Datos de la copia:** EAN (`barcode`), contenido gratuito que no está en
   el soporte (`download_content`) e idioma de la carátula (`cover_language`)
   solo se escriben si el usuario los da o los muestra en una foto; si no,
   quedan vacíos (pendientes de la caja). No insistas en pedirlos.
3. **Investigación:** para el resto de campos vacíos de esas entidades sigue la
   skill `investigacion-juegos`: producto (`release_date`, `publisher`,
   `distributor`; con fecha física y digital separadas), juego (`developer`) y
   ficha de plataforma (`main_story_hours`, `metacritic`, `opencritic`).
   Comprueba cada dato en la fuente original de la plataforma y región de la
   copia: para una edición EUR o EUR-ES, solo fuentes europeas o españolas,
   nunca tiendas de Norteamérica u Oceanía. Si es un producto digital, la
   ficha de la tienda oficial.
4. **Propuesta:** enseña por entidad los valores, la fuente y la confianza de
   cada uno, y lo que quede sin confirmar. Espera aprobación.
5. **Escritura:** aplica los valores aprobados con la skill `edicion-csv` y
   ajusta `information_quality` de cada entidad a la certeza conseguida. Lo que
   se investigó sin poder confirmarlo se escribe `N/D`, para no volver a
   buscarlo.

## Otras colecciones (retro, Evercade, My Arcade, reediciones, emulación)

Se rellenan desde fotos del usuario, no desde su hoja de cálculo. Modelo en
`data/README.md`, «Otras colecciones».

1. Identifica en la foto cada aparato: familia, modelo, color, edición. Lo que
   no se distinga, márcalo y pregúntalo; no lo adivines.
2. Si el modelo no existe en `modelos.csv`, créalo con familia, modelo y
   fabricante; sus datos técnicos (número de modelo, año, resolución, soporte,
   juegos integrados y su lista en `contenido.csv`) se investigan con la skill
   `investigacion-juegos`.
3. Una fila en `consolas.csv` por unidad (`owned` = `Yes`) o en `juegos.csv`
   por cartucho; un deseo lleva `owned` = `Wish` (con `status` y `store` si
   está reservado o comprado) y lo que no se tiene ni se busca, `owned` = `No`
   (se guarda para tener la serie completa). En retro, si la unidad es reacondicionada,
   `refurbished` = `Yes`; sus modificaciones (pantalla IPS, batería, carcasa…)
   van en `mods`.
4. Enseña las filas al usuario antes de escribirlas. IDs con
   `python3 tools/colecciones.py id <catálogo> <tabla> "<nombre>"`.

## Cancelación

- Si sigue queriéndolo: vacía `status` y `store`, y anota en `notes` dónde se
  canceló.
- Si ya no lo quiere: elimina la fila.

## Después de cualquier cambio

Ejecuta `python3 tools/validate_data.py` y `python3 tools/build_markdown.py`.
Resume las filas tocadas y, tras una recepción, lo que quedó sin confirmar:
se puede retomar con `/curar-juegos <ID>`. No edites los CSV legacy (`games/`, `wishlist.csv` raíz) ni
`legacy_map.csv`.
