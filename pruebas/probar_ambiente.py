"""El ambiente y las reacciones: python pruebas/probar_ambiente.py"""
import math, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
from fabrica import ambiente as A, variedad

AJ = {"ambiente": {"activo": True, "sucesos": 1}}


def plan(sala="taqueria", cliente="chuy"):
    esc, tomas = [], []
    for k in range(10):
        a = k * 3.0
        esc.append({"ini": a, "fin": a + 3, "habla": ("terco", "tepalcate")[k % 2], "texto": "hola que tal", "palabras": [[a + 0.1, a + 0.5], [a + 0.5, a + 1.2], [a + 1.2, a + 2.4]]})
        tomas.append({"n": k, "escena": k, "ini": a, "fin": a + 3, "plano": ("general", "primer_plano")[k % 3 == 1], "cosa": "terco"})
    return {"corta": True, "protagonista": "pugberto", "sala": sala, "cliente": cliente, "total": 30.0, "escenas": esc, "tomas": tomas, "sfx": []}


class Ambiente(unittest.TestCase):
    def test_todas_las_salas(self):
        self.assertEqual(set(A.DE_LA_SALA), set(variedad.SALAS))
        self.assertEqual(set(A.TEMPLE) - {"pugberto"}, set(variedad.CLIENTES))
        for sala in variedad.SALAS:
            for k in range(12):
                p = plan(sala)
                r = A.planear(p, {"titulo": f"t{k}"}, AJ)
                self.assertIn(r["clima"], A.DE_LA_SALA[sala])
                self.assertEqual(len(r["sucesos"]), 1)
                s = r["sucesos"][0]
                self.assertTrue(A.SUCESOS[s["que"]][3] is None or sala in A.SUCESOS[s["que"]][3])
                self.assertTrue(3 < s["ini"] < 23)
                self.assertTrue(p["sfx"])

    def test_lo_que_pide_el_guion_y_apagado(self):
        p = plan("azotea")
        g = {"titulo": "x", "clima": "lluvia", "escenas": [{}, {}, {}, {}, {"suceso": "trueno", "suceso_palabra": "que"}] + [{}] * 5}
        r = A.planear(p, g, AJ)
        self.assertEqual((r["clima"], r["sucesos"][0]["que"]), ("lluvia", "trueno"))
        self.assertAlmostEqual(r["sucesos"][0]["ini"], 12.5, 2)
        self.assertNotEqual(A.planear(plan("azotea"), g, AJ, techo=True)["clima"], "lluvia")      # bajo techo no llueve
        self.assertEqual(A.planear(plan(), {"titulo": "x", "suceso": None}, AJ)["sucesos"], [])
        self.assertIsNone(A.planear(p, g, {"ambiente": {"activo": False}}))
        self.assertNotIn("ambiente", p)

    def test_nada_brinca(self):
        """Entre un cuadro y otro (30 por segundo) nada se mueve de golpe, con cualquier clima, suceso y carácter."""
        for clima in A.CLIMAS:
            for que in A.SUCESOS:
                for cliente in ("terco", "chuy", "panda"):
                    p = plan("parque", cliente)
                    A.planear(p, {"titulo": que, "clima": clima, "escenas": [{}] * 4 + [{"suceso": que}] + [{}] * 5}, AJ)
                    for quien, cabeza in (("tepalcate", (-0.78, -1.65, 1.72)), ("terco", (0.8, 0.35, 2.72))):
                        antes = None
                        for n in range(330, 520):
                            r = A.reaccion(p, quien, n / 30, cabeza, 0.0, (0, 0), False, "abajo")
                            x = {"cab": max(map(abs, r["cab"])), "b": r["brinco"]}
                            self.assertLess(x["cab"], 1.2)
                            ahora = [*r["cab"], *r["tronco"], r["corre"], r["brinco"], r["bizco"] / 3] + [r["manos"].get(k, (0,) * 5)[4] * 0.6 for k in (-1, 1)]
                            if antes:
                                salto = max(abs(a - b) for a, b in zip(antes, ahora))
                                self.assertLess(salto, 0.30, f"{clima} {que} {cliente} {quien} cuadro {n}")
                            antes = ahora

    def test_primero_los_ojos(self):
        p = plan()
        A.planear(p, {"titulo": "x", "clima": "calor", "escenas": [{}] * 4 + [{"suceso": "olla"}] + [{}] * 5}, AJ)
        t0 = p["ambiente"]["sucesos"][0]["ini"]
        base = A.reaccion(p, "terco", t0, (0.8, 0.35, 2.72), 0, (0, 0), False, "abajo")
        def cuando(f, cuanto):
            return next(n for n in range(60) if abs(f(A.reaccion(p, "terco", t0 + n / 30, (0.8, 0.35, 2.72), 0, (0, 0), False, "abajo")) - f(base)) > cuanto)
        self.assertLess(cuando(lambda r: r["mira"][1], 12), cuando(lambda r: r["cab"][2], 0.15))

    def test_sonidos(self):
        for _, _, _, _, son in A.SUCESOS.values():
            for _, nombre, _ in son:
                x = A.sonido(nombre)
                self.assertTrue(np.isfinite(x).all() and 0.2 < np.abs(x).max() <= 1.0 and abs(x[-1]) < 0.1, nombre)
        for clima in A.CLIMAS:
            x = A.cama({"ambiente": {"clima": clima}}, A.SR * 2, np.random.default_rng(1))
            self.assertTrue(np.isfinite(x).all() and np.abs(x).max() <= 1.0)


if __name__ == "__main__":
    unittest.main()
