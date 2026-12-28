"""Los lugares realistas se turnan y cada uno tiene sus fotos. python -m unittest pruebas/probar_lugares_reales.py"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from fabrica import lugares_reales as lugares  # noqa: E402


class Lugares(unittest.TestCase):
    def test_nunca_se_repite_hasta_dar_la_vuelta(self):
        with tempfile.TemporaryDirectory() as d:
            d, salio = Path(d), []
            for i in range(27):
                salio.append(lugares.escoger({"titulo": f"video {i}"}, {}, d))
                (d / f"2027-01-{i + 1:02d}-video.json").write_text(json.dumps({"lugar": salio[-1]}))
            n = len(lugares.CIUDAD)
            for i in range(len(salio) - n + 1):
                self.assertEqual(len(set(salio[i:i + n])), n)

    def test_el_guion_manda(self):
        self.assertEqual(lugares.escoger({"titulo": "x", "lugar": "playa"}, {}, Path("no-existe")), "playa")

    def test_combina_con_la_sala(self):
        nada = Path("no-existe")
        self.assertEqual(lugares.escoger({"titulo": "x", "sala": "playa"}, {}, nada), "playa")
        self.assertEqual(lugares.escoger({"titulo": "x", "sala": "azotea"}, {}, nada), "noche")
        self.assertIn(lugares.escoger({"titulo": "x", "sala": "juzgado"}, {}, nada), lugares.CIUDAD)
        self.assertIsNone(lugares.escoger({"titulo": "x", "sala": "playa"}, {"imagen": {"realista": {"lugares": ["noche"]}}}, nada))

    def test_solo_los_de_ajustes(self):
        a = {"imagen": {"realista": {"lugares": ["noche", "inventado"]}}}
        self.assertEqual(lugares.escoger({"titulo": "x", "lugar": "inventado"}, a, Path("no-existe")), "noche")

    def test_cada_lugar_tiene_sus_fotos(self):
        for k, d in lugares.LUGARES.items():
            for fin in ("jpg", "hdr") if d else ():
                self.assertTrue((RAIZ / "texturas" / "lugares" / f"{k}.{fin}").exists(), f"{k}.{fin}")

    def test_lo_que_pide_mira_queda_de_frente(self):
        x, y, z = lugares._hacia(0.3, 0, 0.3)
        self.assertAlmostEqual(x, 0)
        self.assertAlmostEqual(y, 1)


if __name__ == "__main__":
    unittest.main()
