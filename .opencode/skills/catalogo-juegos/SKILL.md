---
name: Catálogo de juegos
description: Modelo normalizado de juegos, productos, plataformas, packs, posesiones y deseos del catálogo.
---

# Modelo del catálogo

La fuente vigente es `data/*.csv`, definida por `data/schema.json`. Los CSV de
`games/` y `wishlist.csv` son las fuentes legacy de la migración: no los edites
durante la curación normal.

## Entidades y relaciones

- `games.csv`: juego dentro de una identidad de plataforma. No unas
  automáticamente títulos iguales entre plataformas; resuelve esas identidades
  solo cuando una fuente lo confirme.
- `game_platforms.csv`: duración y puntuaciones asociadas al juego y plataforma.
  Si ya existen variantes en conflicto, no las sobrescribas ni las fusiones sin
  resolver la discrepancia.
- `products.csv`: lanzamiento comercial concreto; contiene región, edición,
  fecha, formato, publisher, distribuidor y calidad.
- `product_games.csv`: composición del producto. Un producto individual enlaza
  un juego; un pack enlaza varios. No dupliques productos para representar cada
  componente del pack.
- `physical_products.csv` y `digital_products.csv`: detalles específicos del
  medio. Mantén como máximo una de estas extensiones por producto y créala solo
  cuando `products.format` esté confirmado.
- `owned.csv`: lo que se tiene en la mano. `wishlist.csv`: deseos, reservas
  y compras pendientes de recibir, por nombre y sin enlace con juegos ni
  productos; al recibirlo, `tools/receive_wish.py` lo pasa al catálogo. Ver
  skill `altas-coleccion`.
- `legacy_map.csv`: conserva las referencias
  a los CSV originales; no lo regeneres ni lo edites durante una curación.

## Reglas

- Trata `data/schema.json` como autoridad para cabeceras, claves, referencias y
  valores permitidos.
- Conserva los identificadores existentes y las relaciones. No derives nuevos
  IDs del título visible.
- Nunca infieras el formato por la región, el publisher o el aspecto de una
  edición.
- Publisher y distribuidor son datos separados. La editora es la de la edición (la de la caja) y el distribuidor sale de las reglas de `distribuidores.csv` o, sin regla, solo de una fuente que lo confirme: ver «Editora y distribuidor» en la skill `investigacion-juegos`.
- Si el usuario no indica edición, es la estándar: `edition` = `Standard`.
- Vacío significa «aún sin investigar». Si se investigó y no se pudo averiguar
  (o las fuentes no se ponen de acuerdo), escribe `N/D`; así no se vuelve a
  buscar. `N/D` no se admite en IDs, referencias, `title`, `product_name`,
  `platform`, `release_type`, `role` ni `information_quality`.
- Un dato probable pero sin confirmar (en `publisher`, `distributor` o
  `developer`) se escribe con ` [*]` al final: ver «Datos por confirmar» en la
  skill `investigacion-juegos`.
- No escribas valores no confirmados. La calidad es `High`, `Medium` o
  `Low` y refleja la certeza de la entidad, no el número de campos llenos.
