# Prompts

Plantillas para rellenar el repositorio con ayuda de un LLM (Claude u otro).

- **`catalogar-consolas.md`** — de una foto/descripción de aparatos a filas de `consoles/*.csv`.
- **`catalogar-juegos.md`** — de un título/caja a filas de `games/<plataforma>.csv`.

## Flujo

1. Copia el prompt que toque y pégalo en tu LLM junto con la foto o el título.
2. Revisa lo que devuelve (sobre todo fechas y números: deben estar verificados, no inventados).
3. Pega las filas en el CSV correspondiente.
4. Ejecuta `python3 tools/validate.py` antes del commit.

Los valores permitidos viven en `schema.json`: si cambias la taxonomía, cámbiala ahí y refleja el cambio en estos prompts.
