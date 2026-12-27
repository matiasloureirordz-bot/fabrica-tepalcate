"""La mirada baja la nota cuando la imagen se echa a perder, y no castiga a la que está bien.  Uso: python -m unittest pruebas/probar_mirada.py"""
import io, subprocess, sys, tempfile, unittest
from pathlib import Path
import numpy as np
import yaml
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fabrica import mirada  # noqa: E402

W, H, FPS, N = 360, 640, 24, 40
TOMAS = [{"nombre": f"toma {k + 1}", "ini": k * N / FPS, "fin": (k + 1) * N / FPS, "lugar": "sala"} for k in range(4)]


def escenario(k):
    """Un cuarto dibujado con cosas de colores, distinto en cada toma."""
    az = np.random.default_rng(k + 3)
    im = Image.new("RGB", (W * 2, H), (196, 170, 140))
    d = ImageDraw.Draw(im)
    for _ in range(150):
        x, y, r = int(az.integers(0, W * 2)), int(az.integers(0, H)), int(az.integers(10, 60))
        c = tuple(int(q) for q in az.integers(20, 245, 3))
        d.ellipse((x, y, x + r, y + r), c, (20, 16, 12), 2) if az.random() < 0.5 else d.rectangle((x, y, x + r, y + r), c, (20, 16, 12), 2)
    return im


def pelicula(ruta, cambio=lambda im, k, i: im, corre=lambda i: 3 * i, crf=14):
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p", str(ruta)], stdin=subprocess.PIPE)
    for k in range(4):
        fondo = escenario(k)
        for i in range(N):
            x = corre(i)
            p.stdin.write(cambio(fondo.crop((x, 0, x + W, H)), k, i).tobytes())
    p.stdin.close()
    p.wait()
    return ruta


def ruido(im, k, i):
    x = np.asarray(im).astype(np.int16) + np.random.default_rng(k * 99 + i).normal(0, 16, (H, W, 1)).astype(np.int16)
    return Image.fromarray(np.clip(x, 0, 255).astype(np.uint8))


def gris(im, k, i):
    return Image.blend(im.convert("L").convert("RGB"), im, 0.08)


def comprimido(im, k, i):
    b = io.BytesIO()
    im.save(b, "JPEG", quality=10)
    return Image.open(b).convert("RGB")


class Pruebas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.t = Path(t.name)
        cls.sano = pelicula(cls.t / "sano.mp4")
        cls.bien = cls.notas(cls.sano)

    @staticmethod
    def notas(v, tomas=TOMAS, **k):
        return {(q["clave"], q["escena"]): q for q in mirada.mirar(v, tomas, **k)}

    def test_un_video_sano_pasa_todo(self):
        self.assertEqual([(c, q["valor"], q["detalle"]) for c, q in self.bien.items() if q["pasa"] is False], [])

    def test_cada_falla_la_nota_su_criterio(self):
        casos = {"exposicion": dict(cambio=lambda im, k, i: im.point(lambda v: v * 0.2)), "contraste": dict(cambio=lambda im, k, i: im.point(lambda v: 110 + v * 0.12)),
                 "color_vivo": dict(cambio=gris), "nitidez": dict(cambio=lambda im, k, i: im.filter(ImageFilter.GaussianBlur(5))), "grano": dict(cambio=ruido),
                 "luz_estable": dict(cambio=lambda im, k, i: im.point(lambda v: v * (0.86 if i % 2 else 1))), "tomas_con_vida": dict(corre=lambda i: 0),
                 "camara_suave": dict(corre=lambda i: 3 * i + (i % 2) * 9), "color_parejo": dict(cambio=lambda im, k, i: Image.merge("RGB", [c.point(lambda v, g=g: v * g) for c, g in zip(im.split(), (1, 0.85, 0.6) if k == 2 else (1, 1, 1))])),
                 "sin_cuadritos": dict(cambio=comprimido)}
        for clave, como in casos.items():
            with self.subTest(clave):
                q = self.notas(pelicula(self.t / f"{clave}.mp4", **como))[clave, None]
                self.assertLess(q["nota"], self.bien[clave, None]["nota"] - 1.5, (q, self.bien[clave, None]))
                self.assertFalse(q["pasa"], q)

    def test_cada_criterio_tiene_su_regla_y_no_pisa_otra(self):
        reglas = yaml.safe_load((Path(__file__).resolve().parent.parent / "estandares.yaml").read_text(encoding="utf-8"))
        claves = [e["clave"] for e in reglas]
        self.assertEqual(sorted({c for c in claves if claves.count(c) > 1}), [])
        self.assertEqual([c for c, escena in self.bien if escena is None and c not in claves], [])

    def test_las_letras(self):
        l = lambda **k: [{"texto": "hola mamá", "ini": 0.2, "fin": 1.0, "caja": (0.2, 0.7, 0.8, 0.76), **k}]
        q = self.notas(self.sano, letras=l())
        self.assertTrue(q["letras_con_tiempo", None]["pasa"] and q["letras_en_zona", None]["pasa"])
        self.assertFalse(self.notas(self.sano, letras=l(fin=0.3))["letras_con_tiempo", None]["pasa"])
        self.assertFalse(self.notas(self.sano, letras=l(caja=(0.2, 0.93, 0.8, 0.99)))["letras_en_zona", None]["pasa"])
        liso = pelicula(self.t / "liso.mp4", cambio=lambda im, k, i: Image.new("RGB", (W, H), (150, 150, 150)))
        self.assertFalse(self.notas(liso, letras=l())["letras_se_leen", None]["pasa"])

    def test_la_receta_arregla_y_no_toca_lo_sano(self):
        self.assertEqual(mirada.receta(self.bien.values()), {})
        v = pelicula(self.t / "oscuro.mp4", cambio=lambda im, k, i: im.point(lambda v: v * 0.3) if k == 1 else im)
        r = mirada.receta(self.notas(v).values())
        self.assertEqual(list(r), ["toma 2"])
        self.assertGreater(r["toma 2"]["gama"], 1.1)
        self.assertLessEqual(r["toma 2"]["gama"], 1.5)

    def test_sin_tomas_las_encuentra_sola(self):
        self.assertEqual(len(mirada.cortes_de(self.sano)), 4)
        self.assertTrue(mirada.mirar(self.sano))


if __name__ == "__main__":
    unittest.main()
