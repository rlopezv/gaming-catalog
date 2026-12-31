import csv
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import colecciones  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


class ColeccionesTest(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp())
        shutil.copy(ROOT / "data" / "colecciones.json", self.data / "colecciones.json")
        self.spec = colecciones.schema(self.data)
        for catalog in self.spec["catalogs"]:
            self.write(catalog, {})

    def tearDown(self):
        shutil.rmtree(self.data)

    def write(self, catalog, tables):
        folder = self.data / catalog
        folder.mkdir(exist_ok=True)
        for name, table in self.spec["tables"].items():
            with (folder / table["file"]).open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=colecciones.columns(self.spec, catalog, name),
                                        lineterminator="\n", restval="")
                writer.writeheader()
                writer.writerows(tables.get(name, []))

    def test_valid_catalog(self):
        self.write("retro", {
            "modelos": [dict(model_id="m1", family="Game Boy", model="Game Boy Pocket", manufacturer="Nintendo", release_year="1996")],
            "consolas": [dict(console_id="u1", model_id="m1", owned="Yes", color="Plata", refurbished="Yes",
                              mods="Pantalla IPS")],
            "juegos": [dict(game_id="g1", family="Game Boy", title="Tetris", owned="Wish", status="Purchased",
                            store="Amazon", release_date="1989-06")],
            "contenido": [dict(parent_id="g1", title="Tetris"), dict(parent_id="m1", title="Tetris"),
                          dict(parent_id="m1", title="Dr. Mario")],
        })
        errors, warnings = colecciones.validate(self.data)
        self.assertEqual((errors, warnings), ([], []))
        page, counts = colecciones.render("retro", "<!-- x -->", self.data)
        self.assertEqual(counts, {"consolas": 1, "cartuchos": 0, "juegos": 2, "deseos": 1})
        self.assertIn("| Modelo | Colección | Fabricante | Año | Color | Reacondicionada | Modificaciones | Integrados |", page)
        self.assertIn("| Game Boy Pocket | Sí | Nintendo | 1996 | Plata | Sí | Pantalla IPS | <details>", page)
        self.assertIn("| Tetris | Comprado (Amazon) |", page)

    def test_retro_only_columns(self):
        self.assertIn("refurbished", colecciones.columns(self.spec, "retro", "consolas"))
        self.assertNotIn("refurbished", colecciones.columns(self.spec, "evercade", "consolas"))
        self.write("evercade", {
            "modelos": [dict(model_id="m1", family="Evercade", model="VS", manufacturer="Blaze")],
            "consolas": [dict(console_id="u1", model_id="m1", owned="Yes")],
        })
        page, _ = colecciones.render("evercade", "<!-- x -->", self.data)
        self.assertNotIn("Reacondicionada", page)

    def test_model_extra_columns(self):
        self.write("emulacion", {
            "modelos": [dict(model_id="m1", family="Anbernic", model="RG35XX", manufacturer="Anbernic",
                             release_year="2022", resolution="3,5\" 640×480 (4:3)", media="2× microSD",
                             cpu="Actions ATM7039S", ram="256 MB", form_factor="Vertical")],
            "consolas": [dict(console_id="u1", model_id="m1", owned="Yes")],
        })
        self.assertEqual(colecciones.validate(self.data), ([], []))
        page, counts = colecciones.render("emulacion", "<!-- x -->", self.data)
        self.assertEqual(counts["consolas"], 1)
        self.assertIn("| Modelo | Colección | Fabricante | Año | Procesador | Memoria | Formato | Resolución | Soporte |", page)
        self.assertNotIn("Integrados", page)

    def test_errors(self):
        self.write("evercade", {
            "modelos": [dict(model_id="m1", family="Evercade", model="VS", manufacturer="Blaze")],
            "consolas": [dict(console_id="u1", model_id="m2", owned="Yes", status="Reserved")],
            "juegos": [dict(game_id="g1", family="Otra", title="X", owned="Si", release_date="31/01")],
            "contenido": [dict(parent_id="nadie", title="Y")],
        })
        errors, warnings = colecciones.validate(self.data)
        text = "\n".join(errors)
        for expected in ("model_id desconocido", "no lleva status", "owned «Si»", "release_date «31/01»", "parent_id desconocido"):
            self.assertIn(expected, text)
        self.assertEqual(len(warnings), 1)


if __name__ == "__main__":
    unittest.main()
