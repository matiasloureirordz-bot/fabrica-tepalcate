"""Las acciones y cómo se acomodan: python pruebas/probar_acciones.py"""
import copy, json, math, sys, tempfile, unittest
from pathlib import Path
RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ), str(RAIZ / "pruebas")]
from fabrica import acciones as A, ambiente, comedia, grabados as G, puestas, variedad
from probar_ambiente import AJ, plan as base


def plan(que, puesta="lado", titulo="x"):
    p = dict(base("parque"), puesta=puesta)
    g = {"titulo": titulo, "accion": que, "escenas": [{} for _ in range(10)]}
    if que in A.FUERTES:
        p["escenas"][6].update(gag=que, t_gag=2.5, fin=p["escenas"][6]["ini"] + 2.5 + A.FUERTES[que][1])
        for a, b in zip(p["escenas"][6:], p["escenas"][7:]):
            d = a["fin"] - b["ini"]
            b.update(ini=b["ini"] + d, fin=b["fin"] + d, palabras=[[x + d, y + d] for x, y in b["palabras"]])
        p["total"] = p["escenas"][-1]["fin"]
    ambiente.planear(p, g, AJ)
    return p


class Acciones(unittest.TestCase):
    def test_nadie_se_teletransporta_ni_se_encima(self):
        for que in {**A.DE_PASO, **A.FUERTES}:
            for pu in A.PLANAS if que in A.FUERTES else puestas.PUESTAS:
                p = plan(que, pu)
                self.assertEqual(len(p["acciones"]), 1, (que, pu))
                a = p["acciones"][0]
                antes = None
                for n in range(int(p["total"] * 30)):
                    t = n / 30
                    q = [A.sitio(p, x, t) for x in ("tepalcate", "terco")]
                    golpe = que in A.FUERTES and t > a["ini"] + A.CHOCA.get(que, a["dur"] + A.VUELA - 0.05) - A.VUELA      # ahí manda acciones3d
                    if antes and not golpe:
                        for i, j in zip(q, antes):
                            self.assertLess(math.dist(i[:2], j[:2]), 0.22 if que in A.FUERTES else 0.16, (que, pu, t))
                            self.assertLess(abs((i[2] - j[2] + math.pi) % (2 * math.pi) - math.pi), 0.80 if que in A.FUERTES else 0.55, (que, pu, t))
                    if not golpe:
                        self.assertGreater(math.dist(q[0][:2], q[1][:2]), 0.85, (que, pu, t))
                    antes = q

    def test_se_agarran_de_veras(self):
        """En el jalón las manos se tocan, los brazos alcanzan y los pies plantados no patinan."""
        import numpy as np
        for clip, de, a, ag in (("jalon", 0.35, 3.65, ("i", "i", 0.78, 2.72)), ("forcejeo", 0.45, 3.4, ("i", "i", 0.72, 2.72))):
            for eje in (0.0, math.pi, 0.6, -2.4):
                q = G.prepara(clip, de, a, eje, (0.0, 0.0), 0.0, ag)
                m = [next(k[-1] for k in x if k.startswith("agarra")) for x in q]
                puntos = [G._mundo(x, l) for x, l in zip(q, m)]
                i, j = 30, 75
                self.assertLess(np.linalg.norm(puntos[0] - puntos[1], axis=1)[i:j].max(), 0.22, (clip, eje))
                for x, l in zip(q, m):
                    largo = np.linalg.norm(x["mano" + l] - G.HOMBRO * (-1 if l == "i" else 1, 1, 1), axis=1)
                    self.assertLess(np.median(largo[i:j]), 1.05, (clip, eje))
                    self.assertGreater(np.cos(x["giro"]).mean(), -0.1, (clip, eje))      # ninguno le da la espalda a la cámara

    def test_los_golpes_llegan_y_duelen(self):
        """Cada golpe toca al otro (o de veras falla), al que le pegan se le va la cabeza, y el último es de quien gana."""
        import numpy as np
        for nombre, eje, lado in ((n, e, x) for n in G.GOLPES for e in (0.0, math.pi) for x in (1, -1)):
            q = G.pelea(nombre, eje, (0.0, -0.55), lado)
            lista = G.GOLPES[nombre]
            self.assertEqual(lista[-1][1], 0)
            self.assertEqual({k for _, k, _, en in lista if en != "falla"}, {0, 1})
            for x in q:
                self.assertGreater(np.cos(x["giro"] + x["tronco"][:, 2]).min(), 0.2)      # nadie da la espalda a la cámara
                self.assertLess(np.linalg.norm(np.diff(x["xy"], axis=0), axis=1).max(), 0.2)
            for t0, k, _, en in lista:
                i, a, b = round(t0 * 30), q[k], q[1 - k]
                if en != "cara":
                    continue
                centro = G._pie(b)[i] + G.E * G._marcos(b)[i] @ G.CABEZOTA[0]
                hombros = {m: np.linalg.norm(a["mano" + m][i] - G.HOMBRO * (-1 if m == "i" else 1, 1, 1)) for m in "id"}
                cerca = min("id", key=lambda m: np.linalg.norm(G._mundo(a, m)[i] - centro))
                self.assertLess(np.linalg.norm(G._mundo(a, cerca)[i] - centro), 0.95, (nombre, eje, t0))
                self.assertLess(hombros[cerca], 1.30, (nombre, eje, t0))
                self.assertGreater(np.abs(b["cab"][i + 2] - b["cab"][i - 1]).max(), 0.18, (nombre, eje, t0))

    def test_el_que_se_resbala_cae_y_ahi_se_queda(self):
        p = plan("resbalon")
        a = p["acciones"][0]
        self.assertGreater(A.tirado(p, a["quien"], a["ini"] + 0.6)[0][2][2], 0.8)      # de pie
        for u in (1.6, 2.4, a["dur"] - 0.05):
            R, _, z, w = A.tirado(p, a["quien"], a["ini"] + u)
            self.assertLess(R[2][2], 0.6)
            self.assertGreater(z, 0.4)
            self.assertGreater(w, 0.95)

    def test_no_estorban_y_suenan(self):
        for que in A.DE_PASO:
            p = plan(que)
            a = p["acciones"][0]
            for s in p["ambiente"]["sucesos"]:
                self.assertTrue(a["ini"] + a["dur"] <= s["ini"] or a["ini"] >= s["ini"] + s["dur"])
            self.assertIn("paso", [s[1] for s in p["sfx"]])
        for n in ("paso", "tela", "manazo", "trancazo", "panzazo", "finta", "vuela", "estampa", "cristal", "rechina", "camara_cae"):
            self.assertGreater(abs(ambiente.sonido(n)).max(), 0.1)

    def test_solo_en_ciertos_videos_y_combinadas(self):
        with tempfile.TemporaryDirectory() as d:
            h = Path(d) / "historial"
            h.mkdir()
            salio = []
            for k in range(60):
                g = variedad.elegir({}, Path(d))
                salio.append((g["accion"], g["puesta"], g["sala"], g["cliente"]))
                if g["accion"] in A.FUERTES:
                    self.assertIn(g["puesta"], A.PLANAS)
                (h / f"2027-{k:03d}.json").write_text(json.dumps(g))
            ac = [x[0] for x in salio]
            self.assertTrue(12 <= ac.count("ninguna") <= 35, ac.count("ninguna"))
            self.assertEqual(set(ac), set(A.PESO))
            self.assertEqual({x[1] for x in salio}, set(puestas.PUESTAS))
            self.assertFalse(any(a in A.FUERTES and b in A.FUERTES for a, b in zip(ac, ac[1:])))
            self.assertLess(sum(x[1] in ("banquito", "estrado") for x in salio), 15)
            self.assertGreater(len(set(salio)), 57)

    def test_se_coloca_en_los_guiones(self):
        for f in sorted((RAIZ / "guiones/pendientes").glob("*.json")):
            g0 = json.loads(f.read_text(encoding="utf-8"))
            for que in A.FUERTES:
                g = copy.deepcopy(g0)
                if not any(e.get("gag") in A.FUERTES for e in g["escenas"]):
                    g["accion"] = que
                comedia.ordenar(g)
                esc = g["escenas"]
                self.assertEqual(sum(e.get("gag") in A.FUERTES for e in esc), 1, f.name)
                self.assertFalse(any(comedia.silencio(a) and comedia.silencio(b) for a, b in zip(esc, esc[1:])), f.name)
                self.assertGreaterEqual(len({e["gag"] for e in esc if e.get("gag")}), 2, (f.name, que))

    def test_el_subtitulo_no_se_queda_durante_el_pleito(self):
        from fabrica import subtitulos
        w = lambda t, a, b: {"texto": t, "inicio": a, "fin": b}
        linea = [{"inicio": 0, "fin": 7.0, "palabras": [w("¿Cuánto", 0, 0.5), w("pagaron?", 0.5, 1.0)]}, {"inicio": 7.0, "fin": 10.0, "palabras": [w("Mucho.", 7.0, 7.5)]}]
        c = subtitulos.lineas(linea)
        self.assertAlmostEqual(c[0]["fin"], 1.35)
        self.assertAlmostEqual(c[-1]["fin"], 9.94)      # el último se queda hasta el final


if __name__ == "__main__":
    unittest.main()
