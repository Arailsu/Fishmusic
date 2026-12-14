import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import tema  # noqa: E402


class TesteTema(unittest.TestCase):
    def test_misturar(self):
        self.assertEqual(tema.misturar("#000000", "#ffffff", 0), "#000000")
        self.assertEqual(tema.misturar("#000000", "#ffffff", 1), "#ffffff")
        self.assertEqual(tema.misturar("#000000", "#ffffff", 0.5), "#808080")
        self.assertEqual(tema.misturar("#000000", "#ffffff", 7), "#ffffff")     # limita t

    def test_degrade_com_varias_paradas(self):
        paradas = ["#ff0000", "#00ff00", "#0000ff"]
        self.assertEqual(tema.cor_degrade(paradas, 0), "#ff0000")
        self.assertEqual(tema.cor_degrade(paradas, 0.5), "#00ff00")
        self.assertEqual(tema.cor_degrade(paradas, 1), "#0000ff")
        self.assertEqual(tema.cor_degrade(["#123456"], 0.7), "#123456")

    def test_rgb_para_hex_limita_valores(self):
        self.assertEqual(tema.rgb_para_hex(300, -5, 128.4), "#ff0080")

    def test_clarear_e_escurecer(self):
        self.assertGreater(tema.hex_para_rgb(tema.clarear("#336699"))[0], 0x33)
        self.assertLess(tema.hex_para_rgb(tema.escurecer("#336699"))[0], 0x33)

    def test_todas_as_cores_sao_hex_validos(self):
        for nome, valor in vars(tema).items():
            if nome.isupper() and isinstance(valor, str):
                tema.hex_para_rgb(valor)
            if nome.startswith("DEGRADE_"):
                for cor in valor:
                    tema.hex_para_rgb(cor)


if __name__ == "__main__":
    unittest.main()
