"""Que los videos no se parezcan: python pruebas/probar_variedad.py"""
import collections, sys, tempfile, unittest, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fabrica import variedad as V


class Variedad(unittest.TestCase):
    def test_reparto(self):
        lista = []
        for _ in range(100):
            q = V._el_que_toca(V.SALAS, lista, V.PESO)
            self.assertNotIn(q, lista[:2])
            lista.insert(0, q)
        n = collections.Counter(lista)
        self.assertEqual(set(n), set(V.SALAS))
        self.assertGreater(min(n[q] for q in n if V.PESO[q] == 3), 2 * max(n[q] for q in n if V.PESO[q] == 1))

    def test_versiones_y_guion(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "historial").mkdir()
            for k in (1, 2, 3, 1):
                g = V.elegir({"sala": "banco", "cliente": "toro"}, Path(d))
                self.assertEqual((g["sala"], g["cliente"], g["version"]), ("banco", "toro", k))
                n = len(list((Path(d) / "historial").iterdir()))
                (Path(d) / "historial" / f"{n}.json").write_text(json.dumps({"protagonista": "pugberto", **g}), encoding="utf-8")

    def test_pesos(self):
        self.assertEqual(set(V.PESO), set(V.SALAS))


if __name__ == "__main__":
    unittest.main()
