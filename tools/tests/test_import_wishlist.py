import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import import_wishlist  # noqa: E402

HEADER = [("Juego", ""), ("Plataforma", ""), ("Estado", ""), ("Fecha salida", "")]


def row(name, platform, store="", date="", iso="", availability=""):
    return [(name, ""), (platform, ""), (store, ""), (date, iso), (availability, "")]


class ConvertTest(unittest.TestCase):
    def convert(self, rows, existing=(), owned=None, include=()):
        return import_wishlist.convert(
            [HEADER] + rows, set(existing), owned or {}, include, today="2026-12-22"
        )

    def test_maps_columns_and_fixes_platform_typos(self):
        new, owned, warnings = self.convert([
            row("Sports Resort", "Swittch2", "fnac", "22/10/2026", "2026-10-22"),
            row("Elementallis", "Swiitch", availability="Digital Only"),
            row("Haak", "Switch", date="15/02/2024", iso="2024-02-15", availability="Descatalogado"),
        ])
        self.assertEqual(warnings, [])
        self.assertEqual(
            [(e["platform"], e["store"], e["release_date"], e["availability"], e["format"]) for e in new],
            [
                ("SWITCH2", "fnac", "2026-10-22", "", "Physical"),
                ("SWITCH", "", "", "DigitalOnly", "Physical"),
                ("SWITCH", "", "2024-02-15", "OutOfPrint", "Physical"),
            ],
        )

    def test_store_means_reserved_or_purchased_by_release(self):
        new, _, _ = self.convert([
            row("Ya salido", "Switch", "fnac", iso="2026-10-22"),
            row("Por salir", "Switch", "amazon", iso="2027-02-25"),
            row("Sin fecha", "Switch", "amazon", iso="2026-12-31"),
            row("Solo deseo", "Switch", iso="2026-10-22"),
        ])
        self.assertEqual([e["status"] for e in new], ["Purchased", "Reserved", "Reserved", ""])

    def test_december_31_means_no_concrete_date(self):
        new, _, _ = self.convert([row("Ruggnar", "Switch", date="TBA", iso="2026-12-31")])
        self.assertEqual((new[0]["release_date"], new[0]["notes"]), ("", "Previsto 2026"))

    def test_skips_existing_repeated_and_owned(self):
        owned_key = ("SWITCH", "aggelos 2")
        new, owned, warnings = self.convert(
            [
                row("Alan Wake", "PS4"),
                row("Control Resonant", "PS5", iso="2026-10-15"),
                row("Control  Resonant", "PS5", iso="2026-12-31"),
                row("Aggelos 2", "Switch", "fnac"),
            ],
            existing={("PS4", "alan wake")},
            owned={owned_key: [("Aggelos 2", "Physical")]},
        )
        self.assertEqual([e["product_name"] for e in new], ["Control Resonant"])
        self.assertEqual([e["product_name"] for e, _ in owned], ["Aggelos 2"])
        self.assertEqual(len(warnings), 2)
        self.assertIn("ya está en la wishlist", warnings[0])
        self.assertIn("repetido en la hoja", warnings[1])

    def test_include_owned_imports_it_anyway(self):
        new, owned, _ = self.convert(
            [row("Aggelos 2", "Switch", "fnac")],
            owned={("SWITCH", "aggelos 2"): [("Aggelos 2", "")]},
            include=["AGGELOS 2"],
        )
        self.assertEqual(([e["store"] for e in new], owned), (["fnac"], []))

    def test_owned_only_in_digital_is_still_a_physical_wish(self):
        new, owned, _ = self.convert(
            [row("Iconoclasts", "Switch", availability="Descatalogado")],
            owned={("SWITCH", "iconoclasts"): [("Iconoclasts", "Digital")]},
        )
        self.assertEqual(owned, [])
        self.assertEqual(new[0]["notes"], "Ya tienes: digital")

    def test_unknown_platform_is_reported(self):
        new, _, warnings = self.convert([row("Algo", "Dreamcast")])
        self.assertEqual(new, [])
        self.assertIn("plataforma desconocida", warnings[0])


if __name__ == "__main__":
    unittest.main()
