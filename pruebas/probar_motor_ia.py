"""Fallas provocadas del motor de IA, sin gastar crédito ni llamar a nadie.  Uso: python -m unittest pruebas/probar_motor_ia.py"""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fabrica import modelo, motor_ia, supervisores  # noqa: E402
import yaml  # noqa: E402

AN, AL, FPS = 216, 384, 24


def cuadro(k, n, boca=True, color=(217, 119, 43)):
    """Un cochinito de prueba: avanza un poquito cada cuadro y abre y cierra la boca."""
    im = Image.new("RGB", (AN, AL), (240, 210, 190))
    d = ImageDraw.Draw(im)
    for j in range(8):
        d.rectangle((j * 30, 0, j * 30 + 12, AL), fill=(226, 180, 150))
    x = 28 + 14 * k / n
    d.ellipse((x, 110, x + 150, 270), fill=color)
    d.ellipse((x + 35, 150, x + 60, 175), fill=(255, 255, 255))
    d.ellipse((x + 90, 150, x + 115, 175), fill=(255, 255, 255))
    d.ellipse((x + 50, 172, x + 100, 212), fill=(236, 150, 74))
    d.ellipse((x + 62, 184, x + 70, 200), fill=(40, 10, 10))
    d.ellipse((x + 80, 184, x + 88, 200), fill=(40, 10, 10))
    alto = 3 + (10 * abs(np.sin(k * 0.9)) if boca else 0)
    d.ellipse((x + 58, 226 - alto, x + 92, 226 + alto), fill=(40, 10, 10))
    return np.asarray(im)


def video(cuadros, ancho=AN, alto=AL):
    with tempfile.NamedTemporaryFile(suffix=".mp4") as f:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ancho}x{alto}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "12",
                        "-pix_fmt", "yuv444p", f.name], input=np.stack(cuadros).tobytes(), check=True)
        return Path(f.name).read_bytes()


def plan():
    tomas = [dict(n=n, cosa=c, plano=p, camara="quieta", emocion="sorpresa", escena=e, ini=i, fin=f, **x) for n, c, p, e, i, f, x in (
        (0, "television", "medio", 0, 0.0, 1.0, {}), (1, "cochi", "primer_plano", 0, 1.0, 3.0, {}), (2, "mama", "primer_plano", 1, 3.0, 5.0, {}),
        (3, "mama", "medio", 2, 5.0, 7.0, {"reparto": ["tepalcate", "mama"]}), (4, "cochi", "detalle", 3, 7.0, 7.5, {}), (5, "abuela", "general", 3, 7.5, 9.0, {"entra": "abuela"}),
        (6, "cochi", "primer_plano", 4, 9.0, 11.0, {}))]
    escenas = [dict(habla="tepalcate", texto="Hola", ini=0.0), dict(habla="mama", texto="¿Cuánto?", ini=3.0), dict(habla="mama", texto="Doce mil", ini=5.0, cuenta="1 x 2 = 2"),
               dict(habla="abuela", texto="Mija", ini=7.0), dict(habla="tepalcate", texto="¡Ay!", ini=9.0, gag="desmayo", t_gag=1.0)]
    return {"total": 11.0, "tomas": tomas, "escenas": escenas, "tresd": {"fps": FPS, "ancho": AN}}


class Pruebas(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.plan, self.n = plan(), 48
        self.addCleanup(self.tmp.cleanup)
        p = mock.patch.object(motor_ia.modelo if hasattr(motor_ia, "modelo") else modelo, "disponible", return_value=False)
        p.start()
        self.addCleanup(p.stop)

    def pedido(self, tomas=(1, 2), tope=0.6, reintentos=1):
        out = {"fps": FPS, "ancho": AN, "alto": AL, "huella": motor_ia.huella(self.plan), "tope": tope, "reintentos": reintentos, "tomas": [], "blender": {"0": "enseña una cosa"}}
        for n in tomas:
            tk = self.plan["tomas"][n]
            a = round(tk["ini"] * FPS)
            for cual, k in (("primera", 0), ("ultima", self.n - 1)):
                Image.fromarray(cuadro(k, self.n)).save(self.dir / f"t{n}-{cual}.png")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=300:duration=2", "-ar", "44100", "-ac", "1", str(self.dir / f"t{n}.wav")], check=True)
            out["tomas"].append({"n": n, "cuadros": [a, a + self.n - 1], "fotos": [f"t{n}-primera.png", f"t{n}-ultima.png"], "voz": f"t{n}.wav", "texto": "x", "callado": False,
                                 "boca": [0.42, 0.57, 0.62, 0.61], "gente": ["tepalcate"], "frase": "Hola"})
        return out

    def bueno(self, **k):
        return video([cuadro(j, self.n, **k) for j in range(self.n)])

    # ---- reparto
    def test_reparto(self):
        cajas = [{"n": t["n"], "cajas": []} for t in self.plan["tomas"]]
        ops = motor_ia.opciones({"motor_ia": {"activo": True}})
        si, no = motor_ia.repartir(self.plan, cajas, ops)
        self.assertEqual([t["n"] for t in si], [1, 2])
        self.assertEqual(set(no), {0, 3, 4, 5, 6})
        cajas[1]["cajas"] = [{"clase": "texto", "caja": [0, 0, 1, 1]}]
        self.assertEqual([t["n"] for t in motor_ia.repartir(self.plan, cajas, ops)[0]], [2])
        self.plan["tomas"][2]["motor"] = "3d"
        self.assertEqual(motor_ia.repartir(self.plan, cajas, ops)[0], [])

    def test_en_los_cortos_no_cuentan_los_viajes_de_la_camara(self):
        self.plan["corta"] = True
        for k, seg in zip(self.plan["tomas"][3:], (4.3, 6.3, 7.5, 9.0)):       # la toma de mamá queda de 1.3 s: quieta, menos de 0.9
            k["ini"] = seg
        self.plan["tomas"][2]["fin"] = 4.3
        si, no = motor_ia.repartir(self.plan, [], motor_ia.opciones({"motor_ia": {"activo": True}}))
        self.assertEqual([t["n"] for t in si], [1])
        self.assertIn("sin los viajes", no[2])
        desde, hasta = motor_ia.quieta(self.plan, si[0])
        self.assertTrue(1.2 < desde < 1.45 and 2.75 < hasta < 2.95, (desde, hasta))

    def test_tope_de_tomas(self):
        si, no = motor_ia.repartir(self.plan, [], motor_ia.opciones({"motor_ia": {"tomas_max": 1}}))
        self.assertEqual(len(si), 1)
        self.assertIn("ya eran 1", " ".join(no.values()))

    def test_apagado_por_omision(self):
        self.assertFalse(motor_ia.opciones({})["activo"])

    # ---- clips
    def test_todo_bien(self):
        out = motor_ia.producir(self.pedido(), self.dir, lambda x, s, p: (self.bueno(), 12.0, 40.0 if x["n"] == 1 else 0.0))
        self.assertEqual([t["n"] for t in out["tomas"]], [1, 2])
        self.assertAlmostEqual(out["gasto"], (25 + 64) * motor_ia.PRECIO, places=3)
        self.assertTrue(out["avisos"])                      # sin Gemini se avisa que nadie los vio
        cuadros = self.dir / "cuadros"
        ia = motor_ia.leer(self.dir, self.plan)
        self.assertEqual(motor_ia.poner(self.dir, cuadros, ia), 96)
        self.assertEqual(sorted(int(f.stem) for f in cuadros.glob("*.png")), list(range(24, 120)))
        self.assertEqual(Image.open(cuadros / "00024.png").size, (AN, AL))
        self.assertTrue(all(r["ok"] for r in supervisores.clips_ia(ia, yaml.safe_load((motor_ia.RAIZ / "estandares.yaml").read_text()))))
        self.assertIn("| 2 |", "\n".join(motor_ia.informe(ia, self.plan)))
        self.assertEqual(motor_ia.resumen(ia)["tomas"], [2, 3])

    def malo(self, clip, regla):
        p = self.pedido((1,), reintentos=0)
        (self.dir / "c.mp4").write_bytes(clip)
        self.assertIn(regla, motor_ia.revisar(self.dir / "c.mp4", p["tomas"][0], p, self.dir)[1])

    def test_clip_roto(self):
        self.malo(b"esto no es un video", 64)

    def test_clip_corto(self):
        self.malo(video([cuadro(j, self.n) for j in range(20)]), 64)

    def test_otro_tamano(self):
        self.malo(video([c[:, :200] for c in (cuadro(j, self.n) for j in range(self.n))], 200), 64)

    def test_congelado(self):
        self.malo(video([cuadro(0 if j < 40 else j, self.n) for j in range(self.n)]), 61)

    def test_otro_color(self):
        self.malo(video([cuadro(j, self.n, color=(60, 160, 60) if 15 < j < 35 else (217, 119, 43)) for j in range(self.n)]), 60)

    def test_brinco(self):
        self.malo(video([np.roll(cuadro(j, self.n), 60 if j == 20 else 0, axis=1) for j in range(self.n)]), 61)

    def test_boca_cerrada(self):
        self.malo(self.bueno(boca=False), 62)

    def test_reintento(self):
        semillas = []

        def animar(x, s, p):
            semillas.append(s)
            return (self.bueno() if len(semillas) > 1 else b"roto"), 10.0, 0.0
        out = motor_ia.producir(self.pedido((1,)), self.dir, animar)
        self.assertEqual((len(out["tomas"]), out["tomas"][0]["vuelta"], len(set(semillas))), (1, 2, 2))

    def test_siempre_malo_va_a_blender(self):
        out = motor_ia.producir(self.pedido((1,)), self.dir, lambda x, s, p: (b"roto", 10.0, 0.0))
        self.assertEqual((out["tomas"], out["intentos"]), ([], 2))
        self.assertIn("roto", out["blender"]["1"])

    def test_modal_caido(self):
        def animar(x, s, p):
            raise RuntimeError("no hay crédito https://modal.com/apps/nombre-de-la-cuenta/x")
        with mock.patch("builtins.print") as pr:
            out = motor_ia.producir(self.pedido((1, 2)), self.dir, animar)
        self.assertEqual((out["tomas"], out["intentos"]), ([], 2))
        self.assertEqual({x["n"] for x in out["rechazadas"]}, {1, 2})
        self.assertNotIn("nombre-de-la-cuenta", str(pr.mock_calls))

    def test_tope_de_gasto(self):
        out = motor_ia.producir(self.pedido((1, 2), tope=0.12), self.dir, lambda x, s, p: (self.bueno(), 60.0, 0.0))
        self.assertEqual(len(out["tomas"]), 1)
        self.assertIn("tope", out["blender"]["2"])
        self.assertLessEqual(out["gasto"], 0.12)

    def test_se_corta_a_la_mitad(self):
        def animar(x, s, p):
            if x["n"] == 2:
                raise KeyboardInterrupt
            return self.bueno(), 5.0, 0.0
        with self.assertRaises(KeyboardInterrupt):
            motor_ia.producir(self.pedido(), self.dir, animar)
        ia = motor_ia.leer(self.dir, self.plan)
        self.assertEqual([t["n"] for t in ia["tomas"]], [1])
        self.assertIn("2", ia["blender"])

    def test_gemini_rechaza(self):
        with mock.patch.object(modelo, "disponible", return_value=True), mock.patch.object(modelo, "ver", return_value={"tomas": [{"n": 1, "bien": True}, {"n": 2, "bien": False, "razon": "tres ojos"}]}):
            out = motor_ia.producir(self.pedido(), self.dir, lambda x, s, p: (self.bueno(), 5.0, 0.0))
        self.assertEqual([t["n"] for t in out["tomas"]], [1])
        self.assertIn("tres ojos", out["blender"]["2"])
        self.assertEqual(out["avisos"], [])

    def test_gemini_caido(self):
        with mock.patch.object(modelo, "disponible", return_value=True), mock.patch.object(modelo, "ver", side_effect=RuntimeError("429")):
            out = motor_ia.producir(self.pedido(), self.dir, lambda x, s, p: (self.bueno(), 5.0, 0.0))
        self.assertEqual(len(out["tomas"]), 2)
        self.assertTrue(out["avisos"])

    def test_revision_que_truena(self):
        with mock.patch.object(motor_ia, "revisar", side_effect=ZeroDivisionError):
            out = motor_ia.producir(self.pedido((1,), reintentos=0), self.dir, lambda x, s, p: (self.bueno(), 5.0, 0.0))
        self.assertEqual(out["tomas"], [])
        self.assertIn("no se pudo revisar", out["blender"]["1"])
        self.assertEqual(motor_ia.opciones({"motor_ia": {"reintentos": 99}})["reintentos"], len(motor_ia.SEMILLAS) - 1)

    # ---- después
    def test_clips_de_otro_video(self):
        motor_ia.producir(self.pedido(), self.dir, lambda x, s, p: (self.bueno(), 5.0, 0.0))
        self.plan["tomas"][3]["fin"] = 7.2
        self.assertIsNone(motor_ia.leer(self.dir, self.plan))

    def test_ia_json_danado(self):
        (self.dir / "ia.json").write_text("{", encoding="utf-8")
        self.assertIsNone(motor_ia.leer(self.dir, self.plan))
        self.assertIsNone(motor_ia.leer(self.dir / "no-existe", self.plan))

    def test_clip_perdido_al_montar(self):
        motor_ia.producir(self.pedido(), self.dir, lambda x, s, p: (self.bueno(), 5.0, 0.0))
        ia = motor_ia.leer(self.dir, self.plan)
        (self.dir / ia["tomas"][0]["clip"]).unlink()
        self.assertEqual(motor_ia.poner(self.dir, self.dir / "cuadros", ia), 48)
        self.assertEqual([t["n"] for t in ia["tomas"]], [2])

    def test_gasto_del_mes(self):
        import datetime
        (self.dir / "historial").mkdir()
        for nombre, x in (("2026-12-01-a", {"motor_ia": {"gasto": 0.4}}), ("2026-12-02-b", {"motor_ia": None}), ("2026-12-03-c", {}), ("2026-11-30-d", {"motor_ia": {"gasto": 9}})):
            (self.dir / "historial" / f"{nombre}.json").write_text(json.dumps(x), encoding="utf-8")
        (self.dir / "historial" / "2026-12-04-e.json").write_text("{roto", encoding="utf-8")
        with mock.patch.object(motor_ia, "RAIZ", self.dir):
            self.assertEqual(motor_ia.gastado_en_el_mes(datetime.date(2026, 12, 26)), 0.4)

    def test_sin_llave(self):
        r = subprocess.run(["bash", str(motor_ia.RAIZ / ".github/scripts/animar.sh"), "x"], capture_output=True, text=True, env={"PATH": os.environ["PATH"]})
        self.assertEqual(r.returncode, 0)
        self.assertIn("falta la llave", r.stdout)


if __name__ == "__main__":
    unittest.main()
