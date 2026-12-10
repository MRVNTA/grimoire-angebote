"""Tests für die Zuordnung: python -m unittest discover scraper"""
import unittest

from zuordnung import zutat_fuer


class Zuordnung(unittest.TestCase):
    def test_passt(self):
        for name, menge, zutat in [
            ("Porree", "Stück", "lauch"),
            ("Speisekürbis „Butternut“", "kg-Preis", "butternut"),
            ("Zwiebeln rot", "1-kg-Netz", "zwiebel_rot"),
            ("Speisekartoffeln La Vie", "1,5-kg-Netz", "kartoffeln"),
            ("Bio-Tofu natur", "400-g-Packung", "tofu"),
            ("Gemüsebrühe", "290-g-Glas", "gemuesebruehe"),
            ("Himbeeren XXL", "1-kg-Beutel", "tk_beeren"),
            ("TK Himbeeren", "500-g-Packg.", "tk_beeren"),
            ("Waldbeeren tiefgefroren", "750-g-Packung", "tk_beeren"),
        ]:
            self.assertEqual(zutat_fuer(name, menge), zutat, name)

    def test_passt_nicht(self):
        for name, menge in [
            ("Grünkohl mit Kasseler und 4 Mettenden", "800-g-Dose"),
            ("Kartoffelsalat", "1-kg-Becher"),
            ("Erdbeeren", "720-ml-Glas"),
            # frische Beeren sind keine TK-Beeren
            ("Erdbeeren", "250-g-Schale"),
            ("Johannisbeeren rot", "125-g-Schale"),
            ("DRISCOLL'S Port./marokk. Himbeeren", "125-g-Packg."),
            ("Heidelbeeren frisch", "500 g"),
            ("Schinken-Zwiebelmettwurst XXL", "250-g-Packung"),
            ("Kräuterbutter", "Rolle"),
            ("Frühlingszwiebeln", "Bund"),
            ("Paprika edelsüß Gewürz", "Dose"),
            ("Ägypt./port. Süßkartoffeln, lose", "kg"),
            ("BONDUELLE Goldmais oder Erbsen & Möhrchen", "9 x 150 - 200-g-Dose"),
            ("IGLO Apfel-Rotkohl", "750-g-Packg."),
            ("NIKLAS Pilze", "300 - 600-g-Packg."),
        ]:
            self.assertIsNone(zutat_fuer(name, menge), name)


if __name__ == "__main__":
    unittest.main()
