import contextlib
import csv
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import receive_wish  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


class ReceiveWishTest(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp())
        shutil.copy(ROOT / "data" / "schema.json", self.data / "schema.json")
        self.schema = json.loads((self.data / "schema.json").read_text(encoding="utf-8"))
        for spec in self.schema.values():
            (self.data / spec["file"]).write_text(",".join(spec["columns"]) + "\n", encoding="utf-8")
        self.add("games", game_id="game-ps5-sifu-1", title="Sifu")
        self.add("game_platforms", game_platform_id="gp-1", game_id="game-ps5-sifu-1",
                 platform="PS5", information_quality="Low")
        self.add("wishlist", wish_id="wish-1", product_name="ANNO 117: Pax Romana",
                 platform="PS5", region="EUR-ES", format="Physical",
                 store="amazon.es")
        self.add("wishlist", wish_id="wish-2", product_name="SIFU", platform="PS5",
                 region="EUR-ES", format="Digital")
        self.add("wishlist", wish_id="wish-3", product_name="Castlevania Requiem",
                 platform="PS4", store="Alfredo")

    def tearDown(self):
        shutil.rmtree(self.data)

    def add(self, table, **row):
        spec = self.schema[table]
        with (self.data / spec["file"]).open("a", encoding="utf-8", newline="") as f:
            csv.DictWriter(f, spec["columns"], lineterminator="\n", restval="").writerow(row)

    def rows(self, table):
        with (self.data / self.schema[table]["file"]).open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    def run_tool(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = receive_wish.main(list(argv), self.data)
        return code, out.getvalue()

    def test_dry_run_writes_nothing(self):
        before = {t: self.rows(t) for t in self.schema}
        code, out = self.run_tool("wish-1")
        self.assertEqual(code, 0)
        self.assertIn("Simulación", out)
        self.assertEqual(before, {t: self.rows(t) for t in self.schema})

    def test_new_game_creates_catalog_rows_and_removes_wish(self):
        code, _ = self.run_tool("anno 117 pax romana", "--date", "2026-12-28", "--apply")
        self.assertEqual(code, 0)
        game = self.rows("games")[-1]
        self.assertEqual(game["title"], "ANNO 117: Pax Romana")
        self.assertEqual(self.rows("game_platforms")[-1]["game_id"], game["game_id"])
        product = self.rows("products")[-1]
        self.assertEqual(
            (product["platform"], product["region"], product["format"], product["release_type"]),
            ("PS5", "EUR-ES", "Physical", "Single"),
        )
        # Sin edición en el deseo: edición estándar.
        self.assertEqual(product["edition"], "Standard")
        self.assertEqual(self.rows("physical_products")[0]["product_id"], product["product_id"])
        self.assertEqual(self.rows("digital_products"), [])
        owned = self.rows("owned")[0]
        self.assertEqual(
            (owned["product_id"], owned["acquired_date"], owned["notes"]),
            (product["product_id"], "2026-12-28", "Tienda: amazon.es"),
        )
        self.assertEqual([w["wish_id"] for w in self.rows("wishlist")], ["wish-2", "wish-3"])

    def test_existing_game_is_reused(self):
        code, out = self.run_tool("wish-2", "--apply")
        self.assertEqual(code, 0)
        self.assertIn("reutiliza juego game-ps5-sifu-1", out)
        self.assertEqual(len(self.rows("games")), 1)
        self.assertEqual(len(self.rows("game_platforms")), 1)
        self.assertEqual(self.rows("product_games")[0]["game_id"], "game-ps5-sifu-1")
        self.assertEqual(len(self.rows("digital_products")), 1)

    def test_existing_product_is_reused(self):
        self.add("products", product_id="product-sifu", product_name="Sifu", platform="PS5",
                 region="EUR-ES", edition="Standard", format="Digital", release_type="Single",
                 information_quality="Low")
        self.add("product_games", product_id="product-sifu", game_id="game-ps5-sifu-1",
                 role="standalone_game")
        self.add("digital_products", product_id="product-sifu")
        code, out = self.run_tool("wish-2", "--apply")
        self.assertEqual(code, 0)
        self.assertIn("reutiliza producto product-sifu", out)
        self.assertEqual(len(self.rows("products")), 1)
        self.assertEqual(self.rows("owned")[0]["product_id"], "product-sifu")

    def test_explicit_edition_is_kept(self):
        self.add("wishlist", wish_id="wish-ed", product_name="Nioh 3", platform="PS5",
                 region="EUR-ES", edition="Complete Edition", format="Physical")
        code, _ = self.run_tool("wish-ed", "--apply")
        self.assertEqual(code, 0)
        self.assertEqual(self.rows("products")[-1]["edition"], "Complete Edition")

    def test_compilation_with_games(self):
        code, _ = self.run_tool(
            "wish-3", "--games", "Symphony of the Night", "Rondo of Blood", "--apply"
        )
        self.assertEqual(code, 0)
        self.assertEqual(self.rows("products")[0]["release_type"], "Compilation")
        links = self.rows("product_games")
        self.assertEqual([l["role"] for l in links], ["included_game", "included_game"])
        self.assertEqual(len(self.rows("games")), 3)
        # Formato desconocido: sin filas de detalle.
        self.assertEqual(self.rows("physical_products"), [])

    def test_lists_entities_to_curate(self):
        code, out = self.run_tool("wish-2")
        self.assertEqual(code, 0)
        curate = out.split("Para curar:")[1]
        self.assertIn("game game-ps5-sifu-1 (falta developer)", curate)
        self.assertIn("game_platform gp-1 (faltan main_story_hours, metacritic, opencritic)", curate)
        self.assertRegex(curate, r"product product-ps5-sifu-eur-es-standard-[0-9a-f]{12} \(faltan release_date, publisher, distributor\)")

    def test_unknown_marker_is_not_curated_again(self):
        self.add("games", game_id="game-ps5-nd-1", title="Juego ND", developer="N/D")
        self.add("game_platforms", game_platform_id="gp-nd", game_id="game-ps5-nd-1", platform="PS5",
                 main_story_hours="N/D", metacritic="N/D", opencritic="80", information_quality="Medium")
        self.add("wishlist", wish_id="wish-nd", product_name="Juego ND", platform="PS5",
                 format="Physical", release_date="2026-01-01")
        code, out = self.run_tool("wish-nd")
        self.assertEqual(code, 0)
        curate = out.split("Para curar:")[1]
        self.assertNotIn("game game-ps5-nd-1", curate)
        self.assertNotIn("gp-nd", curate)
        self.assertIn("faltan publisher, distributor", curate)

    def test_unknown_wish_fails(self):
        code, out = self.run_tool("No existe")
        self.assertEqual(code, 2)
        self.assertIn("no hay ningún deseo", out)


if __name__ == "__main__":
    unittest.main()
