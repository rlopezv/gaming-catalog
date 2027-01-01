import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pending  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


class PendingTest(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp())
        schema = json.loads((ROOT / "data" / "schema.json").read_text(encoding="utf-8"))
        self.columns = {name: spec["columns"] for name, spec in schema.items()}
        self.rows = {name: [] for name in schema}
        self.add("games", game_id="g1", title="Jusant", developer="Don't Nod")
        self.add("games", game_id="g2", title="Stray", developer="")
        self.add("game_platforms", game_platform_id="gp1", game_id="g1", platform="PS5",
                 main_story_hours="5", metacritic="80", opencritic="81")
        self.add("game_platforms", game_platform_id="gp2", game_id="g2", platform="PS5",
                 main_story_hours="", metacritic="N/D", opencritic="83")
        self.add("products", product_id="p1", product_name="Jusant", platform="PS5", format="Physical",
                 release_date="2024-10-31", publisher="Pix'n Love Games", distributor="Meridiem Games")
        self.add("products", product_id="p2", product_name="Stray", platform="PS5", format="Physical",
                 release_date="", publisher="Skybound Games", distributor="N/D")
        self.add("products", product_id="p3", product_name="No poseído", platform="PS5", format="Physical")
        self.add("products", product_id="p4", product_name="Tekken 8", platform="PS5", format="Physical",
                 release_date="2024-01-26", publisher="Bandai Namco Entertainment",
                 distributor="Bandai Namco Entertainment Ibérica [*]")
        self.add("product_games", product_id="p1", game_id="g1")
        self.add("product_games", product_id="p2", game_id="g2")
        self.add("physical_products", product_id="p1", barcode="", download_content="No")
        self.add("owned", owned_id="o1", product_id="p1")
        self.add("owned", owned_id="o2", product_id="p2")
        self.add("owned", owned_id="o4", product_id="p4")
        for name, columns in self.columns.items():
            with (self.data / f"{name}.csv").open("w", encoding="utf-8", newline="") as stream:
                stream.write(",".join(columns) + "\n")
                for row in self.rows[name]:
                    stream.write(",".join(row.get(c, "") for c in columns) + "\n")

    def tearDown(self):
        shutil.rmtree(self.data)

    def add(self, table, **row):
        self.rows[table].append(row)

    def test_lists_empty_and_nd_fields_of_owned_products(self):
        result = pending.collect("PS5", self.data)
        self.assertEqual([p["product_id"] for p, _, _ in result], ["p2", "p4"])
        _, own, per_game = result[0]
        self.assertEqual(own, {"release_date": "vacío", "distributor": "N/D"})
        self.assertEqual(per_game, [("Stray", {"developer": "vacío", "main_story_hours": "vacío", "metacritic": "N/D"})])

    def test_lists_fields_to_confirm(self):
        result = pending.collect("PS5", self.data)
        tekken = [own for p, own, _ in result if p["product_id"] == "p4"][0]
        self.assertEqual(tekken, {"distributor": "[*]"})

    def test_copy_fields_only_with_flag(self):
        result = pending.collect("PS5", self.data, copy=True)
        jusant = [own for p, own, _ in result if p["product_id"] == "p1"][0]
        self.assertEqual(jusant, {"barcode": "vacío", "cover_language": "vacío"})


if __name__ == "__main__":
    unittest.main()
