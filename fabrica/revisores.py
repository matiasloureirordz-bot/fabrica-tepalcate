"""Los revisores: oídos y ojos que miden el video terminado, corrigen solos el sonido y ponen calificaciones de 0 a 10.

`todo(...)` corre al final de cada video. Lo que mide y su límite están en estandares.yaml (reglas 66 en adelante).
Las calificaciones van en el informe y son lo que usa la fábrica para aprender. También sirve suelto:

  python -m fabrica.revisores cualquier-video.mp4"""
import difflib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from . import animacion, comedia, encuadre, mirada, numeros, voz as voz_mod
from .notas import nota

OIDO = 16000
ANCHO = 216             # tamaño en que se mira: basta para ver brincos, y así es rápido
BRINCO = 26             # cambio promedio (de 0 a 255) de un cuadro a otro que ya es otra imagen
VUELTAS = 3             # cuántas veces se corrige solo el sonido
ARRIBA = 14.5           # decibeles que la voz debe ir arriba de la música y los efectos (en radio y tele se usan de 12 a 20)
PACIENCIA = 600         # segundos que se espera al oído automático


def _corre(*orden):
    return subprocess.run([str(x) for x in orden], capture_output=True, check=True).stdout


# ------------------------------------------------------------------ oídos
def onda(archivo, sr=OIDO):
    return np.frombuffer(_corre("ffmpeg", "-v", "error", "-i", archivo, "-map", "0:a:0", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"), np.float32).copy()


def nivel(x, k):
    """Volumen (raíz del promedio de cuadrados) en pedacitos de k muestras."""
    n = len(x) // k
    return np.sqrt((x[:n * k].reshape(n, k).astype(np.float64) ** 2).mean(axis=1)) if n else np.zeros(1)


def _db(x):
    return 20 * np.log10(np.maximum(x, 1e-7))


def tono(x, sr=OIDO):
    """La melodía de la voz: el tono de cada 16 ms donde hay voz clara, en Hz."""
    k, salto, a, b = 1024, 256, sr // 500, sr // 65
    if len(x) < k + b:
        return np.zeros(0)
    v = np.lib.stride_tricks.sliding_window_view(x, k + b)[::salto].astype(np.float64)
    fuerza = np.sqrt((v[:, :k] ** 2).mean(axis=1))
    v = v[fuerza > max(0.01, fuerza.max() * 0.1)]
    if not len(v):
        return np.zeros(0)
    # YIN: qué tan distinto es un pedazo de sí mismo corrido `t` muestras
    n = 2 * (k + b)
    F = np.fft.rfft(v, n)
    cruz = np.fft.irfft(F * np.conj(np.fft.rfft(v[:, :k], n)), n)[:, :b]
    s = np.cumsum(np.pad(v ** 2, ((0, 0), (1, 0))), axis=1)
    d = np.maximum(0, s[:, k:k + 1] + (s[:, k:k + b] - s[:, :b]) - 2 * cruz)
    d[:, 0] = 1
    d[:, 1:] *= np.arange(1, b) / np.maximum(1e-9, np.cumsum(d[:, 1:], axis=1))
    out = []
    for q in d:
        bajo = np.flatnonzero(q[a:] < 0.15)
        if len(bajo):
            t = a + bajo[0]
            while t + 1 < b and q[t + 1] < q[t]:
                t += 1
            out.append(sr / t)
    return np.array(out)


def vida(x, melodia=False):
    """Cuánto sube y baja la voz, en semitonos. Una voz plana se queda en 2 o 3. `x` puede ser el audio o su melodía ya medida."""
    f = x if melodia else tono(x)
    if len(f) < 12:
        return None
    st = 12 * np.log2(f / np.median(f))
    st = st[np.abs(st) < 14]                               # más de una octava de golpe casi siempre es error del medidor
    return float(np.percentile(st, 90) - np.percentile(st, 10)) if len(st) >= 12 else None


def tronidos(x, sr=48000):
    """Segundos donde la onda pega un salto imposible: el 'clic' de un corte mal hecho. Un golpe de verdad no salta de una muestra a otra."""
    d, k, out = np.abs(np.diff(x, 2)), sr // 200, []
    if len(d) < 4 * k:
        return []
    for corre in (0, k // 2):                              # dos cuadrículas, por si el clic cae justo en la orilla de una
        n = (len(d) - corre) // k
        v = d[corre:corre + n * k].reshape(n, k)
        pico, comun = v.max(axis=1), np.median(v, axis=1)
        vecinos = np.maximum(np.roll(pico, 1), np.roll(pico, -1))
        solo = (v > pico[:, None] * 0.3).sum(axis=1) <= 6
        sigue = np.array([np.median(comun[i + 1:i + 5]) if i + 1 < n else 0.0 for i in range(n)])      # un platillo sigue sonando agudo después del golpe; un clic no
        antes = np.array([np.median(comun[max(0, i - 4):i]) if i else 0.0 for i in range(n)])
        out += [float((corre + i * k) / sr) for i in np.flatnonzero((pico > 0.4) & (pico > 40 * comun) & (pico > 3 * vecinos) & solo & ~((sigue > 3 * antes) & (sigue > 0.002)))]
    out.sort()
    return [round(t, 2) for i, t in enumerate(out) if i == 0 or t - out[i - 1] > 0.02]


def volumen(video):
    r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", str(video), "-map", "0:a:0", "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"], capture_output=True, text=True).stderr
    i, pico = re.findall(r"I:\s+(-?[\d.]+) LUFS", r), re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", r)
    return (float(i[-1]) if i else None), (float(pico[-1]) if pico else None)


def escuchar(pedazos):
    """Lo que un oído automático entiende de cada pedazo de audio (16 kHz). Corre aparte y con límite de tiempo: si la descarga del oído se atora, el video no se queda esperando."""
    with tempfile.TemporaryDirectory() as tmp:
        np.savez(Path(tmp) / "pedazos.npz", *pedazos)
        r = subprocess.run([sys.executable, "-W", "ignore", "-m", "fabrica.revisores", "--escuchar", str(Path(tmp) / "pedazos.npz")], cwd=Path(__file__).resolve().parent.parent, capture_output=True, text=True, timeout=PACIENCIA, check=True)
    return json.loads(r.stdout.strip().splitlines()[-1])


def _transcribir(archivo):
    from faster_whisper import WhisperModel
    m, x = WhisperModel("small", device="cpu", compute_type="int8"), np.load(archivo)
    return [" ".join(s.text for s in m.transcribe(x[k], language="es", beam_size=3, condition_on_previous_text=False)[0]) for k in x.files]


def _una_vez(escucha):
    """Si el oído automático falla, no se le vuelve a preguntar en este video."""
    falla = []

    def oir(pedazos):
        if falla:
            raise falla[0]
        try:
            return escucha(pedazos)
        except Exception as ex:
            falla.append(ex)
            raise
    return oir


def parecido(guion, oido):
    """0 a 1. Compara letra por letra, sin acentos ni signos ni espacios: 'arre meda' cuenta como 'arremeda'."""
    a, b = ("".join(voz_mod._normal(w) for w in numeros.con_letra(t).split()) for t in (guion, oido))
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() if a and b else 0.0


def frases(g, linea):
    """Cada frase con quién la dice y cuándo suena."""
    return [{"nombre": f"frase {i + 1}", "quien": comedia.quien(e), "texto": e["texto"], "a": l["palabras"][0]["inicio"], "b": l["palabras"][-1]["fin"]}
            for i, (e, l) in enumerate(zip(g["escenas"], linea)) if l["palabras"]]


def _oidos(video, fr, audio, carpeta, escucha=escuchar):
    """Lo que se oye. `audio` es la voz sola; en `carpeta` están las pistas de efectos y música con que se mezcló."""
    vol, pico = volumen(video)
    if vol is None:
        return [nota("oidos", "volumen_final", None, "el video no tiene sonido")]
    clics = tronidos(onda(video, 48000))
    r = [nota("oidos", "volumen_final", abs(vol + 16), f"{vol} LUFS; TikTok pide cerca de -16", mal=6, bien=0.5, limite=3, crudo=vol, unidad="LUFS"),
         nota("oidos", "sin_distorsion", pico, f"el punto más fuerte llega a {pico} dB", mal=0.5, bien=-1, limite=-0.1, unidad="dB"),
         nota("oidos", "sin_tronidos", len(clics), "ninguno" if not clics else "en el segundo " + ", ".join(map(str, clics[:4])), mal=3, bien=0, limite=0, unidad="tronidos")]
    if not fr:
        return r
    x, v = onda(video), onda(audio)

    def pedazo(y, f, antes=0.0, despues=0.0):
        return y[max(0, int((f["a"] - antes) * OIDO)):max(1, int((f["b"] + despues) * OIDO))]
    # 1. ¿se entiende cada frase? Se compara con la voz sola: así se sabe si la culpa es de la música o de cómo la dijo
    try:
        oido = escucha([np.pad(pedazo(y, f, 0.1, 0.15), OIDO // 3) for y in (x, v) for f in fr])
        claras, malas = [], []
        for f, t, sola in zip(fr, oido, oido[len(fr):]):
            c, antes = parecido(f["texto"], t), parecido(f["texto"], sola)
            q = nota("oidos", "frase_entendible", c, f"se oye: {' '.join(t.split())[:80]}", mal=0.3, bien=0.95, limite=min(0.6, antes - 0.1), unidad="parecido con el guion", escena=f["nombre"], segundo=f["a"])
            r.append(q)
            claras.append(c)
            malas += [] if q["pasa"] else [f["nombre"]]
        r.append(nota("oidos", "voz_entendible", float(np.mean(claras)), "todas las frases se entienden con la música encima" if not malas else "no se entiende: " + ", ".join(malas), mal=0.4, bien=0.95, unidad="parecido con el guion", pasa=not malas))
    except Exception as ex:
        r.append(nota("oidos", "voz_entendible", None, f"no se pudo transcribir ({type(ex).__name__})"))
    # 2. ¿la voz está por encima de la música y los efectos?
    pistas = [onda(p) for p in (Path(carpeta) / "efectos.wav", Path(carpeta) / "cama.wav") if p.exists()]
    if pistas:
        fondo = np.zeros(max(map(len, pistas)))
        for p in pistas:
            fondo[:len(p)] += p
        sobra = {}
        for f in fr:
            a, b = nivel(pedazo(v, f), 800), nivel(pedazo(fondo, f), 800)
            n = min(len(a), len(b))
            hay = a[:n] > a.max() * 0.15
            sobra[f["nombre"]] = float(np.percentile((_db(a[:n]) - _db(b[:n]))[hay], 25)) if hay.any() else 0.0
            r.append(nota("oidos", "frase_sobre_fondo", sobra[f["nombre"]], "la voz contra la música y los efectos", mal=0, bien=14, limite=6, unidad="dB", escena=f["nombre"], segundo=f["a"]))
        peor = min(sobra, key=sobra.get)
        r.append(nota("oidos", "voz_sobre_fondo", sobra[peor], f"la más tapada es la {peor} ({sobra[peor]:.0f} dB)", mal=0, bien=14, limite=6, unidad="dB"))
    # 3. ¿todas las frases salen al mismo volumen?
    fuerte = {}
    for f in fr:
        q = nivel(pedazo(v, f), 800)
        fuerte[f["nombre"]] = float(_db(np.sqrt((q[q >= q.max() * 0.2] ** 2).mean())))
    medio = float(np.median(list(fuerte.values())))
    for f in fr:
        d = fuerte[f["nombre"]] - medio
        r.append(nota("oidos", "frase_volumen", abs(d), f"{d:+.1f} dB contra las demás", mal=9, bien=1, limite=5, crudo=d, unidad="dB", escena=f["nombre"], segundo=f["a"]))
    peor = max(fuerte, key=lambda k: abs(fuerte[k] - medio))
    r.append(nota("oidos", "volumen_parejo", abs(fuerte[peor] - medio), f"la más distinta es la {peor} ({fuerte[peor] - medio:+.1f} dB)", mal=9, bien=1, limite=5, unidad="dB"))
    # 4. ¿la voz sube y baja, o suena plana?
    canta = {f["nombre"]: tono(pedazo(v, f, 0.02, 0.05)) for f in fr}
    vidas = {k: vida(m, True) for k, m in canta.items()}
    vidas = {k: s for k, s in vidas.items() if s is not None}
    if vidas:
        r += [nota("oidos", "frase_viva", vidas[f["nombre"]], "cuánto sube y baja el tono", mal=1, bien=9, limite=2.5, unidad="semitonos", escena=f["nombre"], segundo=f["a"]) for f in fr if f["nombre"] in vidas]
    # una frase de tres palabras no alcanza para juzgar: la nota sale de todo lo que dice cada personaje
    dichas = [f["quien"] for f in fr]
    hablan = [q for q in dict.fromkeys(dichas) if dichas.count(q) > 1] or list(dict.fromkeys(dichas))
    quienes = {q: vida(np.concatenate([canta[f["nombre"]] for f in fr if f["quien"] == q]), True) for q in hablan}
    quienes = {q: s for q, s in quienes.items() if s is not None}
    if quienes:
        peor = min(quienes, key=quienes.get)
        r.append(nota("oidos", "voz_viva", quienes[peor], f"la que menos cambia de tono es la de {peor} ({quienes[peor]:.0f} semitonos)", mal=2, bien=9, limite=3.5, unidad="semitonos"))
    return r


def recetar(plan, notas, fr):
    """Qué se puede corregir en el sonido sin volver a dibujar. Lo deja en plan["correccion"] y regresa lo que hizo."""
    por, hizo = {f["nombre"]: f for f in fr}, []
    c = plan.setdefault("correccion", {"baja": [], "voz": []})
    tapada = {q["escena"]: q["valor"] for q in notas if q["clave"] == "frase_sobre_fondo"}
    bajadas = set()
    for q in notas:
        f = por.get(q["escena"])
        if f is None or q["nota"] is None:
            continue
        a, b = round(f["a"] - 0.05, 3), round(f["b"] + 0.05, 3)
        no_se_entiende = q["clave"] == "frase_entendible" and q["pasa"] is False and tapada.get(f["nombre"], 99) < 20
        if (q["clave"] == "frase_sobre_fondo" and q["valor"] < ARRIBA - 0.4 or no_se_entiende) and f["nombre"] not in bajadas:
            antes = next((k for i, j, k in c["baja"] if (i, j) == (a, b)), 1)
            falta = 6 if no_se_entiende else ARRIBA - q["valor"]
            if antes > 0.1:
                c["baja"] = [t for t in c["baja"] if (t[0], t[1]) != (a, b)] + [(a, b, round(max(0.1, antes * 10 ** (-falta / 20)), 3))]
                bajadas.add(f["nombre"])
                hizo.append(("baja", f["nombre"]))
        elif q["clave"] == "frase_volumen" and abs(q["valor"]) > 0.9:
            antes = next((k for i, j, k in c["voz"] if (i, j) == (a, b)), 1)
            c["voz"] = [t for t in c["voz"] if (t[0], t[1]) != (a, b)] + [(a, b, round(float(np.clip(antes * 10 ** (-q["valor"] / 20), 0.4, 2.5)), 3))]
            hizo.append(("voz", f["nombre"]))
    return hizo

# ------------------------------------------------------------------ ojos
class Vista:
    """El video en chiquito y en gris, y cuánto cambia de un cuadro a otro."""

    def __init__(self, video):
        w, h, fps = _corre("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate", "-of", "csv=p=0", video).decode().strip().split(",")[:3]
        a, b = fps.split("/")
        self.video, self.fps, self.w = video, float(a) / float(b), ANCHO
        self.h = int(round(ANCHO * int(h) / int(w) / 2)) * 2
        self.v = np.frombuffer(_corre("ffmpeg", "-v", "error", "-i", video, "-vf", f"scale={self.w}:{self.h}:flags=area", "-f", "rawvideo", "-pix_fmt", "gray", "-"), np.uint8).reshape(-1, self.h, self.w)
        # cambia[i]: diferencia entre el cuadro i-1 y el i. Se mide aparte sin la franja de los subtítulos, que cambian a cada rato
        self.cambia, self.sin_letras = np.zeros(len(self.v)), np.zeros(len(self.v))
        fuera = np.ones(self.h, bool)
        fuera[int(self.h * 0.64):int(self.h * 0.82)] = False
        for i in range(1, len(self.v)):
            q = np.abs(self.v[i].astype(np.int16) - self.v[i - 1]).mean(axis=1)
            self.cambia[i], self.sin_letras[i] = q.mean(), q[fuera].mean()
        self.luz = self.v.reshape(len(self.v), -1).mean(axis=1)

    def alrededor(self, i, r=6):
        """Lo que se mueve normalmente cerca del cuadro i, sin contarlo a él."""
        q = np.r_[self.cambia[max(1, i - r):max(1, i - 1)], self.cambia[i + 2:i + r + 1]]
        return float(np.median(q)) if len(q) else 0.0

    def brincos(self):
        """Cuadros donde la imagen cambia de golpe a otra."""
        return [i for i in range(1, len(self.v)) if self.cambia[i] > BRINCO and self.cambia[i] > 3.5 * self.alrededor(i)
                and self.cambia[i] >= max(self.cambia[max(1, i - 2)], self.cambia[min(len(self.v) - 1, i + 2)])]

    def destellos(self):
        """Uno a tres cuadros que se iluminan, se apagan o muestran otra cosa, y luego todo regresa a como estaba."""
        out, n = [], len(self.v)
        for i in range(1, n - 1):
            if self.cambia[i] < BRINCO:
                continue
            for k in (1, 2, 3):
                if i + k < n and self.cambia[i + k] > BRINCO * 0.8 and np.abs(self.v[i + k].astype(np.int16) - self.v[i - 1]).mean() < 0.35 * self.cambia[i]:
                    out.append(i)
                    break
        return [i for j, i in enumerate(out) if j == 0 or i - out[j - 1] > 4]

    def congelado(self, quieta=lambda i: False, limite=0.3):
        """(cuadros seguidos sin moverse, dónde empiezan). `quieta(i)` dice qué cuadros sí deben estar quietos, como una tarjeta."""
        peor, seguidos, donde = 0, 0, 0
        for i in range(1, len(self.v)):
            seguidos = seguidos + 1 if self.sin_letras[i] < limite and not quieta(i) else 0
            if seguidos > peor:
                peor, donde = seguidos, i - seguidos
        return peor, donde

    def tirones(self):
        """Parte de los cuadros en movimiento que salen repetidos: el video se ve a brinquitos."""
        malos = [i for i in range(2, len(self.v) - 1) if min(self.cambia[i - 1], self.cambia[i + 1]) > 2.5 and self.cambia[i] < 0.1 * min(self.cambia[i - 1], self.cambia[i + 1])]
        return len(malos) / max(1, len(self.v)), malos


def _ojos(video, plan=None, letras=()):
    """Lo que se ve. Con el plan se sabe qué cambios de imagen son cortes a propósito."""
    v = Vista(video)
    tomas = (plan or {}).get("tomas") or []
    cortes = [t["ini"] for t in tomas] + [e["ini"] for e in (plan or {}).get("escenas", [])]
    golpes = [(e["ini"] + e["t_gag"] - 0.1, e["fin"] + 0.1) for e in (plan or {}).get("escenas", []) if e.get("gag") == "telenovela"]     # sus tres acercamientos son el chiste
    planeado = lambda i: any(abs(i / v.fps - c) <= 0.2 for c in cortes) or any(a <= i / v.fps <= b for a, b in golpes)
    seg = lambda c: ", ".join(f"{i / v.fps:.1f}" for i in c[:4])
    des, (rep, malos), (lar, donde) = [i for i in v.destellos() if not planeado(i)], v.tirones(), v.congelado()
    plastilina = (plan or {}).get("tresd", {}).get("fps", 30) < 24
    r = [nota("ojos", "sin_destellos", len(des), "ninguno" if not des else f"en el segundo {seg(des)}", mal=2, bien=0, limite=0, unidad="destellos"),
         nota("ojos", "sin_tirones", None if plastilina else rep * 100, "estilo plastilina: los cuadros se repiten a propósito" if plastilina else "corre parejo" if rep < 0.02 else f"cuadros repetidos, empieza en el segundo {seg(malos[:1])}", mal=15, bien=0, limite=4, unidad="% de cuadros"),
         nota("ojos", "sin_congelar", lar / v.fps, "nunca se congela" if lar < v.fps / 3 else f"lo más quieto dura {lar / v.fps:.1f} s, desde el segundo {donde / v.fps:.1f}", mal=3, bien=0.3, limite=1.2, unidad="segundos")]
    if tomas:
        extra = [i for i in v.brincos() if not planeado(i)]
        r.append(nota("ojos", "sin_brincos", len(extra), "ninguno" if not extra else f"en el segundo {seg(extra)}", mal=3, bien=0, limite=0, unidad="brincos"))
    return r + mirada.mirar(video, _tomas(plan) if tomas else None, letras)


def _tomas(plan):
    """Las tomas como las pide la mirada. Donde la cámara tiembla o brinca a propósito no se le exige ir suave."""
    es = plan["escenas"]
    return [{"nombre": f"toma {k + 1}", "ini": t["ini"], "fin": t["fin"], "agitada": t.get("camara") in ("temblor", "telenovela"),
             "lugar": es[t.get("escena", 0)].get("escenario") if t.get("cosa", "cochi") == "cochi" else None} for k, t in enumerate(plan["tomas"])]


def letras_de(cards, ajustes):
    """Los subtítulos con su lugar en la pantalla."""
    return [{"texto": c["texto"], "ini": c["inicio"], "fin": c["fin"], "caja": encuadre.caja_sub(c["texto"], c.get("altura", float(ajustes["subtitulos"]["altura"])), ajustes)} for c in cards]


def _total(notas):
    """Para comparar dos versiones: primero cuántas cosas fallan, luego el promedio."""
    v = [q for q in notas if q["nota"] is not None]
    return (-sum(q["pasa"] is False for q in v), sum(q["nota"] for q in v) / max(1, len(v)))


def todo(video, g, linea, plan, audio, ajustes, carpeta, escucha=None, letras=(), filmar=None):
    """Mide el video, corrige la luz y el sonido, y vuelve a medir. Se queda con la mejor versión.
    `filmar(destino)` vuelve a armar el video desde sus cuadros con plan["grado"]; sin eso la imagen solo se califica.
    Regresa {"notas", "corregido", "avisos"}. Si un revisor se descompone, el video sale igual y queda el aviso."""
    video, carpeta, fr, sale = Path(video), Path(carpeta), frases(g, linea), {"notas": [], "corregido": [], "avisos": []}
    try:
        notas = _ojos(video, plan, letras)
        pide = {str(int(k.split()[1]) - 1): v for k, v in mirada.receta(notas).items()}
        if pide and filmar:
            plan["grado"] = pide
            try:
                nuevo = Path(filmar(carpeta / "otra-luz.mp4"))
                otras = _ojos(nuevo, plan, letras)
                if _total(otras) > _total(notas):
                    nuevo.replace(video)
                    notas = otras
                    for clave, dice in (("gama", "aclaró las tomas oscuras"), ("filo", "le dio definición a las tomas borrosas")):
                        cuales = [str(int(k) + 1) for k, v in pide.items() if clave in v]
                        sale["corregido"] += [f"{dice} (tomas {', '.join(cuales)})"] if cuales else []
                else:
                    plan.pop("grado")
            except Exception as ex:                          # lo que ya servía no se pierde por querer mejorarlo
                plan.pop("grado", None)
                sale["avisos"].append(f"No se pudo corregir la luz ({type(ex).__name__}); quedó como estaba.")
            (carpeta / "otra-luz.mp4").unlink(missing_ok=True)
        sale["notas"] += notas
    except Exception as ex:
        sale["avisos"].append(f"Los ojos no pudieron revisar ({type(ex).__name__}: {str(ex)[:100]}).")
    otro, escucha = carpeta / "otro-sonido.mp4", _una_vez(escucha or escuchar)
    try:
        notas, arreglos = _oidos(video, fr, audio, carpeta, escucha), []
        for _ in range(VUELTAS):
            antes = {k: list(v) for k, v in (plan.get("correccion") or {}).items()}
            hizo = recetar(plan, notas, fr)
            if not hizo:
                break
            try:
                animacion.remezclar(plan, audio, ajustes, video, otro, carpeta)
                otras = _oidos(otro, fr, _voz_corregida(plan, audio, carpeta), carpeta, escucha)
            except Exception as ex:                          # lo que ya servía no se pierde por querer mejorarlo
                otras = None
                sale["avisos"].append(f"No se pudo corregir el sonido ({type(ex).__name__}); quedó como estaba.")
            if otras is None or _total(otras) <= _total(notas):
                plan["correccion"] = antes
                break
            otro.replace(video)
            notas = otras
            arreglos += [x for x in hizo if x not in arreglos]
        sale["notas"] += notas
        sale["corregido"] += _contar(arreglos)
    except Exception as ex:
        sale["avisos"].append(f"Los oídos no pudieron revisar ({type(ex).__name__}: {str(ex)[:100]}).")
    otro.unlink(missing_ok=True)
    return sale


def _contar(hizo):
    """Lo que corrigió, dicho en pocas líneas."""
    dice = {"baja": "apartó la música y los efectos para que la voz se oiga clara", "voz": "emparejó el volumen de la voz"}
    cuales = lambda k: ", ".join(n for q, n in hizo if q == k)
    return [f"{t} ({'en todo el video' if cuales(k).count('frase') > 8 else cuales(k)})" for k, t in dice.items() if any(q == k for q, _ in hizo)]


def _voz_corregida(plan, voz, carpeta):
    """La voz sola con los mismos cambios de volumen que se oyen en el video."""
    tramos = animacion._correccion(plan, "voz")
    if not tramos:
        return voz
    sale = Path(carpeta) / "voz-corregida.wav"
    _corre("ffmpeg", "-y", "-v", "error", "-i", voz, "-af", animacion.volumenes(tramos), sale)
    return sale


TITULO = {"oidos": "Oídos", "ojos": "Ojos"}


def informe(r):
    """Renglones para el informe."""
    f = ["## Ojos y oídos (de 0 a 10)", ""]
    for quien, titulo in TITULO.items():
        q = [x for x in r["notas"] if x["revisor"] == quien and x["escena"] is None and x["nota"] is not None]
        if q:
            peor = min(q, key=lambda x: x["nota"])
            f.append(f"- {titulo}: {np.mean([x['nota'] for x in q]):.1f}. Lo más flojo: {peor['clave'].replace('_', ' ')}, {peor['detalle']}")
    f += [f"- Se corrigió solo: {x}" for x in r["corregido"]] + [f"- {x}" for x in r["avisos"]]
    return f + [""]


if __name__ == "__main__":
    if sys.argv[1] == "--escuchar":
        print(json.dumps(_transcribir(sys.argv[2])))
        sys.exit()
    for q in _ojos(sys.argv[1]) + _oidos(sys.argv[1], [], None, "."):
        print(f"{q['revisor']:6} {q['clave']:16} {q['nota']}  {q['detalle']}")
