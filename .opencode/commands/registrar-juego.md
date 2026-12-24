---
description: Añade a la wishlist un deseo, una reserva o una compra pendiente de recibir; o da de alta y cura en el catálogo lo que ya se ha recibido.
---

Petición del usuario: $ARGUMENTS

Revisa el modelo vigente en `data/` según `data/schema.json`. Si las tablas normalizadas no existen o están vacías, detente: no migres ni sobrescribas nada automáticamente.

Aplica la skill `altas-coleccion`. Decide por la petición qué es: un **deseo** (fila de `data/wishlist.csv` con `status` vacío), una **reserva** (`status` = `Reserved` y la tienda en `store`), una **compra** pendiente de recibir (`status` = `Purchased` y la tienda), una **recepción** (ya lo tiene en la mano: se da de alta en el catálogo con `python3 tools/receive_wish.py` y después se curan las entidades que lista) o una **cancelación**. Si falta el nombre o la plataforma, o no está claro si ya lo tiene en la mano, pregunta.

Antes de un deseo, una reserva o una compra, avisa si ya lo tiene o si ya está en la wishlist; en la wishlist guarda solo lo que diga el usuario, sin buscar en la web. En una recepción, tras el alta, pregunta al usuario los datos de su copia y aplica las skills `investigacion-juegos` y `edicion-csv` para curar el resto con fuentes.

Antes de escribir, enseña las filas, la simulación de `receive_wish.py` o los valores propuestos con sus fuentes, y espera aprobación. Después ejecuta `python3 tools/validate_data.py` y `python3 tools/build_markdown.py` y resume lo que ha cambiado. No edites los CSV legacy ni regeneres IDs existentes.
