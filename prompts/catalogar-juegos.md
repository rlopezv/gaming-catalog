# Prompt: catalogar juegos

Actúa como catalogador. A partir del título (o foto de la caja) que te dé, genera la fila
para `games/<plataforma>.csv` siguiendo `schema.json`.

## Columnas (en este orden)
`Identificador, Título, Región, Edición, Tipo de Lanzamiento, Incluido en un pack, Fecha de Lanzamiento, Formato, Desarrollador, Publisher, Distribuidor, Duración, Metacritic, Opencritic, Calidad de información`

## Valores controlados
- **Tipo de Lanzamiento**: Juego Único · Recopilatorio
- **Incluido en un pack**: Sí · No
- **Formato**: Físico · Digital
- **Calidad de información**: Alta · Media · Baja

## Reglas
1. **Una fila por juego jugable.** Juego incluido en un pack → `Identificador` es el nombre del pack y `Incluido en un pack` es `Sí`. Juego individual → `Identificador` es igual a `Título` y `Incluido en un pack` es `No`.
2. **Fecha de Lanzamiento** en esa plataforma, en ISO `AAAA-MM-DD`. **Verifícala**; no la inventes.
3. **Duración**: horas de la historia principal según HowLongToBeat, número con punto decimal (`15.5`). Sin `~` ni `h`.
4. **Metacritic** y **Opencritic**: número sobre 100, sin `/100`. En OpenCritic usa el **Top Critic Average**, no el % Recommended.
5. Dato que no sepas con seguridad → **vacío**. No rellenes de memoria. Usa `Calidad de información` para valorar la certeza global de la fila: `Alta`, `Media` o `Baja`.
6. Textos sin comas.

## Salida
Indica el archivo destino (`games/<plataforma>.csv`) y las filas en CSV **sin cabecera**, listas para pegar, en el orden de columnas indicado.
