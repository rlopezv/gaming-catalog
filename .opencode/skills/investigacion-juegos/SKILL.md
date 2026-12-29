---
name: Investigación de juegos
description: Verifica datos de juegos con fuentes actuales y específicas de plataforma y región, y ajusta la calidad de la información según la certeza conseguida.
---

# Investigación para el catálogo normalizado

Investiga los campos vacíos o dudosos de las entidades de `data/` (no los que
ya tienen `N/D`, salvo que el usuario lo pida) y comprueba
cada dato antes de escribirlo. Usa el MCP de SearXNG del proyecto
(`searxng_search`) para descubrir fuentes. Los fragmentos del buscador sirven
para localizar fuentes, no para confirmar un dato cuando se puede abrir la
página original.

Las fuentes se consultan para verificar, no se registran: no hay tabla de
evidencias. La confianza conseguida queda en `information_quality` de cada
entidad, y las fuentes se enseñan al usuario en la propuesta antes de escribir.

## Ranking de fuentes (`fuentes.csv`)

`fuentes.csv`, junto a esta skill, ordena las fuentes de cada campo: una fila
por campo, ámbito (región o `todas`) y fuente, con su `rango` (1 = la primera
que se consulta), y cuántas veces acertó o falló. No se registra nada por
juego.

- **Consulta:** empieza por el rango 1 del campo y del ámbito del producto
  (primero el de su región, luego `todas`). Para una fecha o un dato de
  edición física, contrasta al menos dos fuentes; las noticias solo sirven
  para localizar.
- **Aprendizaje:** cuando el usuario confirma o corrige un dato, suma un
  acierto a las fuentes que daban el valor bueno y un fallo a las que daban
  otro. Si una fuente acumula más fallos que aciertos, o una de rango inferior
  acierta más, intercambia sus rangos. Anota en `nota` lo que se aprenda del
  acceso (bloqueos, campos que no muestra).
- **Acceso:** la columna `acceso` dice cómo llegar al dato (patrón de URL,
  qué texto buscar, si hay que pedírselo al usuario). Síguela; si falla o
  descubres un camino mejor, corrígela en el momento.
- **Región:** el ámbito manda. Fecha, editora, distribuidor y edición física
  de un producto se buscan en fuentes de su `region` (EUR-ES → tiendas y
  distribuidores españoles; EUR-UK → británicos; USA → norteamericanos…). Si
  no hay filas para esa región, añádelas al descubrir fuentes.
- **Fuente nueva:** añádela al final de su campo con 0 aciertos y 0 fallos.

Las secciones siguientes explican qué ofrece cada fuente; el orden lo manda
`fuentes.csv`.

## Fuentes por campo

- **Título y desarrollador (`games.csv`):** MobyGames para créditos y juegos
  antiguos; IGDB para juegos, plataformas, compañías y lanzamientos. Wikipedia
  puede servir para contrastar, en especial cuando hay varios estudios, pero no
  debe ser la única fuente si existe una fuente mejor.
- **Duración (`game_platforms.csv`):** HowLongToBeat, categoría `Main Story`.
  Respeta las diferencias por plataforma.
- **Metacritic (`game_platforms.csv`):** nota de críticos para la plataforma
  concreta.
- **OpenCritic (`game_platforms.csv`):** usa `Top Critic Average`, no
  `Critics Recommend`. Suele ser una nota común a varias plataformas.
- **Fecha, edición, publisher y distribuidor (`products.csv`):** MobyGames
  Releases puede desglosar lanzamientos por país, publisher, distribuidor y
  códigos de producto. IGDB aporta lanzamientos por región/plataforma; GameTDB
  es útil para Nintendo y PEGI puede confirmar presencia y publisher en Europa.
  Prioriza siempre la página oficial o una fuente específica de la región.
  Las fechas física y digital pueden diferir: son productos separados; no
  copies una fecha entre formatos.
- **Formato y lanzamiento próximo (`products.csv`):** anuncios oficiales del
  publisher y fichas de tiendas oficiales. IGDB puede ayudar a localizar
  cambios de fecha, pero confirma el dato con el anuncio o la tienda.
- **Producto físico (`physical_products.csv`):** la propia copia es la mejor
  fuente para EAN, soporte, idioma de carátula, distribuidor y otros datos
  impresos: pregúntaselos al usuario. Redump es útil para juegos en disco,
  seriales y región. PriceCharting puede ayudar a localizar UPC/EAN, pero es
  colaborativo y suele estar centrado en EE. UU.
- **Producto digital (`digital_products.csv`):** la tienda oficial; guarda la
  URL de la ficha en `product_url`. El ID suele estar en la URL (por ejemplo,
  ID de PlayStation Store); contrástalo con GameTDB cuando corresponda.

Los datos cuya fuente es el usuario —su copia física, su justificante de
compra o reserva— no se investigan: los dicta él y se escriben tal cual. No
los cambies por tu cuenta.

La API, cobertura y condiciones de uso de servicios externos pueden cambiar.
No uses scrapers no oficiales, no eludas bloqueos ni envíes credenciales
personales.

## Editora y distribuidor

- **Editora (`publisher`):** la de esa edición, tal como figura en la caja de
  su región; no la del juego ni la de la versión digital. Ejemplo: Jusant PS5
  físico en Europa → `Pix'n Love Games` (el juego es de Don't Nod). En un
  producto digital, la editora de la tienda oficial. El estudio va en
  `games.developer`.
- **Distribuidor (`distributor`):** la empresa que lo pone en las tiendas de
  la región del producto, con el nombre de la matriz, no de la filial
  («SONY INTERACTIVE ESPAÑA S.A.» → `Sony Interactive Entertainment`; «NACON
  GAMING ESPAÑA, S.L.» → `Nacon`).
- **Nunca deduzcas que el distribuidor es la editora.** A menudo no lo es (2K
  o Atari usan a veces Meridiem en España, pero no siempre). Escríbelo solo si
  lo confirma una fuente de la región: el «Proveedor» de la ficha de GAME.es,
  el catálogo de un distribuidor (si el juego está en la web de Meridiem,
  Tesura, Selecta o PLAION, lo distribuye ese) o una noticia del lanzamiento
  físico en esa región. Si no, `N/D`.

## Calidad de la información

`information_quality` de cada entidad resume la certeza de sus datos:

- **High:** confirmados con la copia del usuario, la web del publisher, la
  tienda oficial de la plataforma o una entrada verificada de Redump.
- **Medium:** confirmados con MobyGames, IGDB, GameTDB, HowLongToBeat,
  Metacritic, OpenCritic o PEGI.
- **Low:** sin confirmar, o solo con minoristas, wikis sin referencias o foros.

Una fuente de esta lista no hace fiable cualquier dato: una ficha oficial es
preferible a una base secundaria para fechas, región y disponibilidad. Si los
campos de una entidad tienen distinta certeza, usa la más baja de los campos
importantes.

## Reglas

- Un dato que no encuentres en ninguna fuente fiable se escribe `N/D` (no
  disponible), no se deja vacío: vacío significa «aún sin investigar».
- Si dos fuentes fiables discrepan, busca una fuente primaria o específica de
  la edición. Si sigue sin resolverse, escribe `N/D` y explícalo al
  usuario; no elijas una cifra o fecha arbitrariamente.
- No atribuyas a un producto puntuaciones de otra plataforma o juego.
- En los packs, investiga cada juego contenido para métricas y el producto
  pack para datos de edición, región y distribución.
- No infieras región, publisher, distribuidor ni fecha a partir de una edición
  de otro territorio.
