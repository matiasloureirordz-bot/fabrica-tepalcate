"""Lo aprendido llega al guionista, y si el archivo falta o está roto la fábrica sigue igual.  Uso: python -m unittest pruebas/probar_lecciones.py"""
import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fabrica import fabricar, modelo  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent


class Pruebas(unittest.TestCase):
    def test_llega_al_guionista(self):
        import yaml
        ajustes = yaml.safe_load((RAIZ / "ajustes.yaml").read_text(encoding="utf-8"))
        ajustes["guion"].update(corta=True)
        ajustes.setdefault("corta", {}).setdefault("tomas", [14, 40])
        with mock.patch.object(modelo, "_pedir", side_effect=lambda p, a, *k: p):
            p = modelo.escribir_guion("", ajustes, RAIZ, formato="comedia")
        self.assertIn("LO QUE LA FÁBRICA YA APRENDIÓ", p)
        self.assertIn("El humor de hoy:", p)

    def test_cambia_de_humor_y_a_veces_prueba(self):
        d = json.loads((RAIZ / "lecciones.json").read_text(encoding="utf-8"))
        hoy = [modelo.lecciones(RAIZ, 740000 + i).split("El humor de hoy: ")[1].split(" (")[0] for i in range(16)]
        self.assertGreaterEqual(len(set(hoy)), 3)
        self.assertTrue(set(hoy) <= set(d["favoritos"]) | set(d["probar"]))
        self.assertTrue(set(d["orden"]) <= {f.name for f in (RAIZ / "guiones" / "pendientes").glob("*.json")})

    def test_archivo_roto_o_sin_archivo(self):
        with tempfile.TemporaryDirectory() as t:
            for malo in (None, "{", "[]", '{"texto": "x"}', '{"texto": "x", "humores": {}, "favoritos": ["nada"], "probar": [], "probar_cada": 4}', '{"texto": "x", "humores": {}, "favoritos": [], "probar": [], "probar_cada": 0}'):
                if malo is not None:
                    (Path(t) / "lecciones.json").write_text(malo)
                self.assertEqual(modelo.lecciones(Path(t)), "", malo)

    def test_orden_de_los_pendientes(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(fabricar, "RAIZ", Path(t)):
            (Path(t) / "guiones" / "pendientes").mkdir(parents=True)
            (Path(t) / "historial").mkdir()
            for n in "abc":
                (Path(t) / "guiones" / "pendientes" / f"{n}.json").write_text(json.dumps({"titulo": n}))
            self.assertEqual(fabricar.siguiente_pendiente().name, "a.json")
            (Path(t) / "lecciones.json").write_text('{"orden": ["c.json", "b.json"]}')
            self.assertEqual(fabricar.siguiente_pendiente().name, "c.json")
            (Path(t) / "historial" / "2027-01-01-c.json").write_text("{}")
            (Path(t) / "historial" / "2027-01-02-b.json").write_text("{}")
            self.assertEqual(fabricar.siguiente_pendiente().name, "a.json")
            (Path(t) / "lecciones.json").write_text('{"orden": 5}')
            self.assertEqual(fabricar.siguiente_pendiente().name, "a.json")


if __name__ == "__main__":
    unittest.main()
