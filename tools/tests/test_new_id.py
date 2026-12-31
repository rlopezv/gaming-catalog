import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import new_id  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


class NewIdTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copy(ROOT / "data" / "schema.json", self.tmp / "schema.json")
        (self.tmp / "games.csv").write_text("game_id,title,developer\n", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def make(self, *argv):
        return new_id.new_id(new_id.parse_args(list(argv)), self.tmp)

    def test_shape_matches_existing_ids(self):
        value = self.make("game", "--platform", "PS5", "--title", "Ōkami HD: Edición")
        self.assertRegex(value, r"^game-ps5-okami-hd-edicion-[0-9a-f]{12}$")

    def test_product_slug_includes_region_and_edition(self):
        value = self.make(
            "product", "--platform", "SWITCH", "--title", "Astral Chain",
            "--region", "EUR-ES", "--edition", "Collector",
        )
        self.assertTrue(value.startswith("product-switch-astral-chain-eur-es-c"))
        self.assertLessEqual(len(re.sub(r"-[0-9a-f]{12}$", "", value)), len("product-") + 36)

    def test_ids_are_unique_even_for_same_title(self):
        first = self.make("owned", "--platform", "PS4", "--title", "Sifu")
        second = self.make("owned", "--platform", "PS4", "--title", "Sifu")
        self.assertNotEqual(first, second)

    def test_missing_arguments_are_rejected(self):
        with self.assertRaises(ValueError):
            self.make("game", "--platform", "PS5")
        with self.assertRaises(ValueError):
            self.make("gp")


if __name__ == "__main__":
    unittest.main()
