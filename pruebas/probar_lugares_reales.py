"""Los lugares realistas se turnan, combinan con la sala y siempre hay uno a la mano. python -m unittest pruebas/probar_lugares_reales.py"""
import collections
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from fabrica import lugares_reales as lugares  # noqa: E402

NADA = Path("no-existe")


class Lugares(unittest.TestCase):
    def setUp(self):
        self.todos = lugares.lista()

    def test_hay_mas_de_cien_y_mas_de_los_que_mas_se_usan(self):
        self.assertGreaterEqual(len(self.todos), 100)
        n = collections.Counter(d["tipo"] for d in self.todos.values())
        self.assertGreater(min(n["calle"], n["casa"], n["negocio"]), max(n["playa"], n["campo"], n["gimnasio"]))

    def test_ninguno_se_repite_mientras_quede_uno_nuevo(self):
        ciudad = [k for k, d in self.todos.items() if d["tipo"] in lugares.CIUDAD]
        with tempfile.TemporaryDirectory() as d:
            d, salio = Path(d), []
            for i in range(len(ciudad) + 20):
                salio.append(lugares.escoger({"titulo": f"video {i}"}, {}, d))
                (d / f"2027-{i:03d}-video.json").write_text(json.dumps({"lugar": salio[-1]}))
        self.assertEqual(len(set(salio[:len(ciudad)])), len(ciudad))
        self.assertFalse(set(salio[len(ciudad):]) & set(salio[len(ciudad) - 40:len(ciudad)]))      # al dar la vuelta no regresan los recientes
        tipos = [self.todos[x]["tipo"] for x in salio[:60]]
        self.assertFalse([a for a, b in zip(tipos, tipos[1:]) if a == b])

    def test_el_guion_manda(self):
        self.assertEqual(lugares.escoger({"titulo": "x", "lugar": "kiosco"}, {}, NADA), "kiosco")

    def test_combina_con_la_sala_y_con_la_hora(self):
        for sala, tipos in lugares.COMBINA.items():
            for i in range(12):
                for v in (1, 2, 3):
                    k = self.todos[lugares.escoger({"titulo": str(i), "sala": sala, "version": v}, {}, NADA)]
                    self.assertTrue(k["tipo"] in tipos or k["noche"] and "noche" in tipos, (sala, k))
                    if sala in ("azotea", "parque", "camion"):
                        self.assertEqual(bool(k["noche"]), (sala, v) in lugares.DE_NOCHE)

    def test_los_que_no_gustan_no_salen(self):
        a = {"imagen": {"realista": {"sin_lugares": [k for k in self.todos if k != "kiosco"]}}}
        self.assertEqual(lugares.escoger({"titulo": "x"}, a, NADA), "kiosco")
        self.assertIsNone(lugares.escoger({"titulo": "x", "sala": "playa"}, a, NADA))

    def test_sin_internet_sale_uno_de_los_de_siempre(self):
        with mock.patch.object(lugares, "traer", side_effect=OSError("sin internet")):
            for i in range(15):
                self.assertIn(lugares.del_dia({"titulo": str(i), "lugar": "kiosco"}, {}, NADA, NADA), lugares.LUGARES)

    def test_cada_lugar_esta_bien_escrito(self):
        for k, d in self.todos.items():
            if "foto" in d:
                self.assertRegex(d["foto"], r"^[a-z0-9_]+$")
                self.assertTrue(0 <= d["mira"] <= 1, k)
            elif k != "jacarandas":
                for fin in ("jpg", "hdr"):
                    self.assertTrue((RAIZ / "texturas" / "lugares" / f"{k}.{fin}").exists(), f"{k}.{fin}")

    def test_lo_que_pide_mira_queda_de_frente(self):
        x, y, z = lugares._hacia(0.3, 0, 0.3)
        self.assertAlmostEqual(x, 0)
        self.assertAlmostEqual(y, 1)


if __name__ == "__main__":
    unittest.main()
