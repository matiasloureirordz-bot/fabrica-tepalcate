"""Los efectos son grabaciones, van parejos y no truenan; y si falta un archivo la fábrica sigue.  Uso: python -m unittest pruebas/probar_sonidos.py"""
import sys, tempfile, unittest
from pathlib import Path
from unittest import mock
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fabrica import animacion, comedia, sonidos  # noqa: E402

SR = sonidos.SR
CODIGO = {"gota"}                                          # el único que se quedó hecho por código
USADOS = ["pop", "salto", "ding", "moneda", "tic", "golpe", "hoja", "whoosh", "caja", "tictac", "papel", "notificacion", "llaves", "candado", "puerta", "pasos", "boom"] + [g[1] for g in comedia.GAGS.values()] + ["redoble"]


def fuerza(x):
    k = int(SR * 0.08)
    x = np.pad(x, (0, k))
    return float(np.sqrt(np.convolve(x ** 2, np.ones(k) / k, mode="valid").max()))


class Pruebas(unittest.TestCase):
    def test_todos_tienen_grabacion_limpia(self):
        for n in USADOS:
            self.assertTrue(sonidos.tomas(n), f"falta {n}")
            for i in range(len(sonidos.tomas(n))):
                x = sonidos.efecto(n, i)
                self.assertTrue(np.isfinite(x).all())
                self.assertGreater(len(x), SR * 0.015)
                self.assertLess(np.abs(x).max() / sonidos.FUERZA, 0.99, f"{n} está quemado")
                self.assertLess(max(abs(x[0]), abs(x[-1])), 0.02, f"{n} truena en la orilla")

    def test_van_parejos(self):
        f = {n: 20 * np.log10(fuerza(sonidos.efecto(n))) for n in USADOS if n != "tic"}
        chicos, chistes = ("papel", "hoja", "whoosh", "llaves", "moneda", "ding", "caja", "silbato"), ("telenovela", "trombon", "redoble", "toquido")
        self.assertLess(max(f[n] for n in chicos), f["golpe"] - 5, f)      # antes el papel sonaba más fuerte que un golpe
        self.assertLess(max(f[n] for n in chistes) - min(f[n] for n in chistes), 6, f)

    def test_se_turnan_las_tomas(self):
        self.assertFalse(np.array_equal(animacion._sonido("golpe", 0), animacion._sonido("golpe", 1)))
        self.assertTrue(np.array_equal(animacion._sonido("golpe", 0), animacion._sonido("golpe", len(sonidos.tomas("golpe")))))

    def test_sin_la_carpeta_sigue_por_codigo(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(sonidos, "CARPETA", Path(t)):
            sonidos.tomas.cache_clear()
            for n in USADOS + sorted(CODIGO):
                self.assertGreater(np.abs(animacion._sonido(n)).max(), 0.05, n)
            self.assertGreater(np.abs(comedia.musica(3, [(1, 2)])).max(), 0.05)
        sonidos.tomas.cache_clear()

    def test_la_musica_da_la_vuelta_y_calla_sin_tronar(self):
        for n in ("cumbia", "suspenso"):
            x = sonidos.musica(n, 45)
            self.assertEqual(len(x), 45 * SR)
            largo = len(sonidos._leer(sonidos.CARPETA / f"musica-{n}.flac"))
            self.assertLess(abs(x[largo] - x[largo - 1]), 0.12, "se nota la vuelta")
        m = comedia.musica(6, [(2, 4)])
        self.assertLess(np.abs(m[int(2.1 * SR):int(3.99 * SR)]).max(), 1e-6)
        self.assertGreater(np.abs(m[int(4.1 * SR):]).max(), 0.05)

    def test_los_efectos_ceden_a_la_voz(self):
        x = sonidos.ceder(np.ones(3 * SR), [(1, 1.5), (1.6, 2)])
        self.assertAlmostEqual(x[SR // 2], 1, 3)
        self.assertLess(x[int(1.55 * SR)], 0.6)            # entre palabra y palabra no vuelve a subir
        self.assertAlmostEqual(x[int(2.6 * SR)], 1, 3)

    def test_todo_esta_en_licencias(self):
        t = (sonidos.CARPETA / "LICENCIAS.md").read_text(encoding="utf-8")
        for f in sonidos.CARPETA.glob("*.flac"):
            self.assertIn(f.stem if f.stem.startswith("musica-") else f.stem.rsplit("-", 1)[0], t)


if __name__ == "__main__":
    unittest.main()
