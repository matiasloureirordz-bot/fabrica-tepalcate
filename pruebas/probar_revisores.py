"""Los ojos y los oídos notan lo que está mal, corrigen el sonido y nunca detienen el video.  Uso: python -m unittest pruebas/probar_revisores.py"""
import subprocess, sys, tempfile, unittest, wave
from pathlib import Path
from unittest import mock
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fabrica import animacion, revisores, supervisores  # noqa: E402

SR, W, H = 44100, 216, 384
G = {"formato": "comedia", "escenas": [{"habla": q, "texto": t} for q, t in (("tepalcate", "hola mamá"), ("mama", "hola hijo"), ("tepalcate", "me prestas"))]}
LINEA = [{"palabras": [{"texto": "a", "inicio": a, "fin": a + 1.2}], "inicio": a - 0.2, "fin": a + 1.6} for a in (0.3, 2.1, 3.9)]
AJUSTES = {"efectos_de_sonido": {"activos": True, "volumen": 0.6}, "sonido": {"cama": True}}
ESTANDARES = [{"id": i, "area": "x", "regla": k, "clave": k} for i, k in enumerate(("voz_entendible", "voz_sobre_fondo", "volumen_parejo", "sin_tirones"))]


def guarda(ruta, x):
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def voz(volumenes=(0.3, 0.3, 0.3)):
    """Algo parecido a una voz: un tono con armónicos que sube y baja, una vez por frase."""
    x = np.zeros(int(5.6 * SR))
    for (l, v) in zip(LINEA, volumenes):
        t = np.arange(int(1.2 * SR)) / SR
        fase = 2 * np.pi * np.cumsum(170 * 2 ** (0.4 * np.sin(2 * np.pi * 1.7 * t))) / SR
        i = int(l["palabras"][0]["inicio"] * SR)
        x[i:i + len(t)] += sum(np.sin(k * fase) / k for k in range(1, 6)) * np.hanning(len(t)) ** 0.2 * v
    return x


def cuadros(n=168, fps=30, rep=None, destello=None, quieto=None):
    """Una franja que se mueve sobre un fondo con textura."""
    base = np.random.default_rng(1).integers(60, 160, (H // 8, W * 2 // 8), np.uint8).repeat(8, 0).repeat(8, 1)
    out = []
    for i in range(n):
        k = int(i * 24 / 30) if rep else min(i, quieto) if quieto else i
        q = np.roll(base, -3 * k, axis=1)[:, :W]
        out.append(np.full((H, W), 255, np.uint8) if i == destello else q)
    return np.stack(out)


def video(ruta, v, audio, fps=30):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-i", str(audio), "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(ruta)], input=v.tobytes(), check=True)


def plan(**k):
    return {"total": 5.6, "sfx": [], "formato": "comedia", "pausas": [], "tomas": [{"ini": 0.0, "fin": 5.6}],
            "escenas": [{"ini": l["inicio"], "fin": l["fin"], "escenario": "sala", "palabras": [(w["inicio"], w["fin"]) for w in l["palabras"]]} for l in LINEA], **k}


def oye_bien(pedazos):
    return [e["texto"] for e in G["escenas"]] * (len(pedazos) // 3)


class Pruebas(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.t = Path(t.name)

    def corre(self, p, x=None, v=None, ruido=0.0, escucha=oye_bien, mira=lambda *a: [], **k):
        """Mezcla como la fábrica, con un ruido de fondo del tamaño que se pida, y llama a los revisores."""
        guarda(self.t / "voz.wav", voz() if x is None else x)
        video(self.t / "mudo.mp4", cuadros() if v is None else v, self.t / "voz.wav")
        fondo = np.random.default_rng(2).standard_normal(int(9 * SR)) * ruido
        with mock.patch.object(animacion.comedia, "musica", lambda total, silencios: fondo[: int(total * SR)]), mock.patch.object(revisores.mirada, "mirar", mira):      # la mirada tiene sus propias pruebas
            animacion.remezclar(p, self.t / "voz.wav", AJUSTES, self.t / "mudo.mp4", self.t / "video.mp4", self.t)
            self.antes = (self.t / "video.mp4").read_bytes()
            r = revisores.todo(self.t / "video.mp4", G, LINEA, p, self.t / "voz.wav", AJUSTES, self.t, escucha, **k)
        r["por"] = {q["clave"]: q for q in r["notas"] if q["escena"] is None}
        return r

    def test_un_video_sano_pasa_y_no_se_toca(self):
        r = self.corre(plan(), ruido=0.01)
        self.assertEqual([q["clave"] for q in r["notas"] if q["pasa"] is False and q["clave"] != "volumen_final"], [])
        self.assertEqual((r["corregido"], r["avisos"]), ([], []))
        self.assertEqual(self.antes, (self.t / "video.mp4").read_bytes())

    def test_baja_la_musica_que_tapa_la_voz(self):
        p = plan()
        r = self.corre(p, ruido=0.5)
        self.assertTrue(p["correccion"]["baja"])
        self.assertTrue(any("apartó la música" in x for x in r["corregido"]))
        self.assertTrue(r["por"]["voz_sobre_fondo"]["pasa"], r["por"]["voz_sobre_fondo"])
        self.assertNotEqual(self.antes, (self.t / "video.mp4").read_bytes())
        self.assertFalse((self.t / "otro-sonido.mp4").exists())
        n = lambda f: subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(f)], capture_output=True, text=True).stdout.strip()
        self.assertEqual(n(self.t / "mudo.mp4"), n(self.t / "video.mp4"))      # la imagen no perdió cuadros

    def test_empareja_la_frase_bajita(self):
        p = plan()
        r = self.corre(p, x=voz((0.3, 0.09, 0.3)), ruido=0.005)
        self.assertEqual(len(p["correccion"]["voz"]), 1)
        self.assertGreater(p["correccion"]["voz"][0][2], 2)
        self.assertTrue(r["por"]["volumen_parejo"]["pasa"], r["por"]["volumen_parejo"])

    def test_aclara_la_toma_oscura_y_solo_si_mejora(self):
        mal = lambda v: [revisores.nota("ojos", "toma_exposicion", v, "", mal=10, bien=60, limite=40, escena="toma 1"), revisores.nota("ojos", "exposicion", v, "", mal=10, bien=60, limite=40)]
        for despues, mejora in ((58, True), (20, False)):
            visto, p = [], plan()

            def filmar(sale):
                self.assertGreater(p["grado"]["0"]["gama"], 1)
                video(sale, cuadros() // 2 + 60, self.t / "voz.wav")
                return sale
            r = self.corre(p, mira=lambda *a: visto.append(1) or mal(30 if len(visto) == 1 else despues), filmar=filmar)
            self.assertEqual("grado" in p, mejora)
            self.assertEqual(any("aclaró" in x for x in r["corregido"]), mejora)
            self.assertEqual(self.antes != (self.t / "video.mp4").read_bytes(), mejora)
            self.assertFalse((self.t / "otra-luz.mp4").exists())

    def test_si_no_se_puede_aclarar_el_video_queda_igual(self):
        def filmar(sale):
            raise OSError("sin espacio")
        p = plan()
        r = self.corre(p, mira=lambda *a: [revisores.nota("ojos", "toma_exposicion", 30, "", mal=10, bien=60, limite=40, escena="toma 1")], filmar=filmar)
        self.assertNotIn("grado", p)
        self.assertEqual(len(r["avisos"]), 1)
        self.assertEqual(self.antes, (self.t / "video.mp4").read_bytes())
        self.assertTrue(any(q["clave"] == "toma_exposicion" for q in r["notas"]))

    def test_la_luz_cambia_poco_a_poco_entre_tomas(self):
        p = plan(tomas=[{"ini": 0.0, "fin": 3.0}, {"ini": 3.0, "fin": 5.6}], grado={"1": {"gama": 1.4, "filo": 0.4}})
        g = [animacion._grado(p, t)[0] for t in np.arange(0, 5.6, 1 / 30)]
        self.assertEqual((g[0], g[-1]), (1.0, 1.4))
        self.assertLess(max(np.abs(np.diff(g))), 0.05)
        self.assertEqual(animacion._grado(plan(), 1.0), (1.0, 0.0))
        im = Image.effect_noise((64, 64), 40).convert("RGB").point(lambda v: v // 3)
        self.assertIs(animacion._gradua(im, 1.0, 0.0), im)
        self.assertGreater(np.asarray(animacion._gradua(im, 1.4, 0.0)).mean(), np.asarray(im).mean() + 5)

    def test_no_culpa_a_la_musica_de_una_frase_mal_dicha(self):
        r = self.corre(plan(), ruido=0.01, escucha=lambda p: ["hola mamá", "xx zz", "me prestas"] * (len(p) // 3))
        self.assertTrue(r["por"]["voz_entendible"]["pasa"])
        r = self.corre(plan(), ruido=0.01, escucha=lambda p: ["hola mamá", "xx zz", "me prestas"] + ["hola mamá", "hola hijo", "me prestas"])
        self.assertFalse(r["por"]["voz_entendible"]["pasa"])

    def test_los_ojos_notan_cada_falla(self):
        for clave, k in (("sin_tirones", {"rep": True}), ("sin_destellos", {"destello": 90}), ("sin_congelar", {"quieto": 80})):
            guarda(self.t / "v.wav", voz())
            video(self.t / "malo.mp4", cuadros(**k), self.t / "v.wav")
            por = {q["clave"]: q for q in revisores._ojos(self.t / "malo.mp4", plan())}
            self.assertFalse(por[clave]["pasa"], (clave, por[clave]))
        video(self.t / "malo.mp4", cuadros(rep=True), self.t / "v.wav")
        por = {q["clave"]: q for q in revisores._ojos(self.t / "malo.mp4", plan(tresd={"fps": 12}))}
        self.assertIsNone(por["sin_tirones"]["pasa"])       # el estilo plastilina es a propósito

    def test_el_brinco_de_telenovela_es_a_proposito(self):
        v = cuadros()
        v[90:] = 255 - v[90:]
        guarda(self.t / "v.wav", voz())
        video(self.t / "b.mp4", v, self.t / "v.wav")
        brincos = lambda p: next(q for q in revisores._ojos(self.t / "b.mp4", p) if q["clave"] == "sin_brincos")["pasa"]
        p = plan()
        self.assertFalse(brincos(p))
        p["escenas"][1].update(gag="telenovela", t_gag=0.5)
        self.assertTrue(brincos(p))
        self.assertTrue(brincos(plan(tomas=[{"ini": 0.0, "fin": 3.0}, {"ini": 3.0, "fin": 5.6}])))

    def test_un_revisor_descompuesto_no_detiene_el_video(self):
        def truena(*a):
            raise RuntimeError("sin red")
        r = self.corre(plan(), ruido=0.01, escucha=truena)
        self.assertIsNone(r["por"]["voz_entendible"]["pasa"])
        self.assertNotIn("voz_entendible", [x["regla"] for x in supervisores.ojos_y_oidos(r["notas"], ESTANDARES)])
        with mock.patch.object(revisores, "Vista", truena), mock.patch.object(revisores, "volumen", truena):
            r = self.corre(plan())
        self.assertEqual((r["notas"], len(r["avisos"])), ([], 2))
        self.assertEqual(self.antes, (self.t / "video.mp4").read_bytes())
        revisores.informe(r)
        with mock.patch.object(revisores, "_voz_corregida", truena):
            r = self.corre(plan(), ruido=0.5)
        self.assertTrue(r["por"]["volumen_parejo"]["pasa"])  # las notas que ya tenía no se pierden
        self.assertEqual(self.antes, (self.t / "video.mp4").read_bytes())

    def test_un_oido_atorado_no_deja_esperando_al_video(self):
        with mock.patch.object(revisores, "PACIENCIA", 0.01), mock.patch.object(revisores, "escuchar", wraps=revisores.escuchar) as e:
            r = self.corre(plan(), ruido=0.5, escucha=None)
        self.assertIn("TimeoutExpired", r["por"]["voz_entendible"]["detalle"])
        self.assertEqual(e.call_count, 1)                   # no vuelve a esperar en cada vuelta
        self.assertTrue(r["por"]["voz_sobre_fondo"]["pasa"])

    def test_a_24_cuadros_no_repite_ninguno(self):
        d = self.t / "c"; d.mkdir()
        p = plan(total=1.0, tresd={"fps": 24}, ajustes={"transiciones": False})
        for i in range(24):
            Image.new("RGB", (27, 48), (i * 10, 0, 0)).save(d / f"{i:05d}.png")
        salen = [c[:3] for c in animacion.cuadros_3d(p, d, 24)]
        self.assertEqual((len(salen), len(set(salen))), (24, 24))
        self.assertEqual((animacion.ritmo_3d(30), animacion.ritmo_3d(24), animacion.ritmo_3d(12)), (30, 24, 30))


if __name__ == "__main__":
    unittest.main()
