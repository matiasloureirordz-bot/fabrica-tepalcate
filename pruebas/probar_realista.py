"""Pruebas de la calle realista: qué tomas la llevan y que sin ella el video sale igual que antes.
Uso: python -m unittest pruebas/probar_realista.py"""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fabrica import realista

AJUSTES = {"imagen": {"realista": {"activo": True, "segundos_gancho": 3.0, "segundos_final": 3.5}}}


def plan(n=12, dur=1.6, **cambios):
    ts = [{"n": k, "escena": k, "ini": k * dur, "fin": (k + 1) * dur, "cosa": "cochi", "plano": "medio", "camara": "acercar", "fluida": k > 0} for k in range(n)]
    for k, c in cambios.items():
        ts[int(k[1:])].update(c)
    return {"corta": True, "tomas": ts, "escenas": [{"escenario": "casa"} for _ in range(n)]}


afuera = lambda p: [t["n"] for t in p["tomas"] if t.get("realista")]


class Realista(unittest.TestCase):
    def test_solo_gancho_y_final(self):
        p = plan()
        self.assertEqual(realista.marcar(p, AJUSTES), 3)
        self.assertEqual(afuera(p), [0, 10, 11])

    def test_apagada(self):
        p = plan()
        self.assertEqual(realista.marcar(p, {"imagen": {}}), 0)
        self.assertEqual(afuera(p), [])

    def test_no_en_los_largos_ni_en_otro_escenario(self):
        p = plan()
        p["corta"] = False
        self.assertEqual(realista.marcar(p, AJUSTES), 0)
        p = plan()
        for e in p["escenas"]:
            e["escenario"] = "banco"
        self.assertEqual(realista.marcar(p, AJUSTES), 0)

    def test_respeta_cuentas_y_acciones_armadas(self):
        p = plan(t0={"cae": "escritorio"})
        p["escenas"][11]["cuenta"] = "2 x 2 = 4"
        self.assertEqual(realista.marcar(p, AJUSTES), 0)

    def test_nunca_una_toma_larguisima(self):
        self.assertEqual(realista.marcar(plan(dur=6.0), AJUSTES), 0)

    def test_volver_a_marcar_no_acumula(self):
        p = plan()
        realista.marcar(p, AJUSTES)
        self.assertEqual(realista.marcar(p, {"imagen": {"realista": {"activo": False}}}), 0)
        self.assertEqual(afuera(p), [])

    def test_entre_sala_y_calle_no_se_viaja(self):
        p = plan()
        realista.marcar(p, AJUSTES)
        realista.separar(p)
        self.assertEqual([t["n"] for t in p["tomas"] if not t["fluida"]], [0, 1, 10])


    def test_el_grupo_queda_al_centro(self):
        aj, v = {}, [[(-0.1, 0.3, 0.5, 0.7), (0.5, 0.3, 0.8, 0.7)], [], [(0.1, 0.3, 0.9, 0.7)]]
        realista.centrar(aj, v, lambda x: x)
        for a, b in zip(aj["corre"], (-0.15, 0.0, 0.0)):
            self.assertAlmostEqual(a, b)

if __name__ == "__main__":
    unittest.main()
