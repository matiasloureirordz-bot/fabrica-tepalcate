"""La mirada: juzga la calidad de la imagen de un video terminado, como lo haría un editor con buen ojo.

`mirar(video, tomas, ...)` regresa calificaciones de 0 a 10. Sirve para las dos fábricas y para cualquier video.
No usa modelos ni internet: mide los cuadros. Lo que ve:

  luz         exposicion, contraste, luz_estable
  color       color_vivo, color_parejo
  definición  nitidez, grano, sin_cuadritos
  cámara      camara_suave, tomas_con_vida, cortes_con_impulso, cortes_sin_salto
  ritmo       arranque_movido, siempre_algo_nuevo, encuadres_variados
  letras      letras_con_tiempo, letras_en_zona, letras_se_leen

Los límites salen de medir videos virales, videos propios buenos y videos echados a perder a propósito (pruebas/probar_mirada.py)."""
import subprocess

import numpy as np

from .notas import nota

ANCHO = 216                              # tamaño en que se ve el movimiento
ZONA = (0.05, 0.07, 0.95, 0.80)          # izquierda, arriba, derecha y abajo: fuera de aquí TikTok pone sus botones y la descripción
BRILLO = 60                              # brillo medio (de 0 a 255) desde el que una toma se ve bien iluminada en un celular
SUBS = (0.52, 0.80)                      # franja donde van los subtítulos; no se cuenta para juzgar la imagen


def _corre(*orden):
    return subprocess.run([str(x) for x in orden], capture_output=True, check=True).stdout


def _gris(x):
    return x[..., 0] * 0.299 + x[..., 1] * 0.587 + x[..., 2] * 0.114


class Cinta:
    """El video en chiquito y a color, y un cuadro de tamaño real por cada toma."""

    def __init__(self, video, tomas):
        w, h, fps = _corre("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate", "-of", "csv=p=0", video).decode().strip().split(",")[:3]
        a, b = fps.split("/")
        self.video, self.fps, self.W, self.H, self.w = video, float(a) / float(b), int(w), int(h), ANCHO if int(w) < int(h) else ANCHO * 16 // 9
        self.h = int(round(self.w * self.H / self.W / 2)) * 2
        self.v = np.frombuffer(_corre("ffmpeg", "-v", "error", "-i", video, "-vf", f"scale={self.w}:{self.h}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"), np.uint8).reshape(-1, self.h, self.w, 3)
        self.y = np.stack([_gris(f.astype(np.float32)) for f in self.v]).astype(np.uint8)
        self.sin = np.ones(self.h, bool)
        self.sin[int(self.h * SUBS[0]):int(self.h * SUBS[1])] = False
        self.cambia = np.zeros(len(self.y))
        for i in range(1, len(self.y)):
            self.cambia[i] = np.abs(self.y[i][self.sin].astype(np.int16) - self.y[i - 1][self.sin]).mean()
        self.tomas = []
        for k, t in enumerate(tomas):
            a, b = max(0, round(t["ini"] * self.fps)), min(len(self.y), round(t["fin"] * self.fps))
            if b - a >= 4:
                self.tomas.append({**t, "nombre": t.get("nombre") or f"toma {k + 1}", "a": a, "b": b, "medio": (a + b) // 2})
        self.grandes = self._grandes()

    def _grandes(self):
        """El cuadro de en medio de cada toma, en gris y a tamaño real (hasta 60 tomas)."""
        ts = self.tomas[:: -(-len(self.tomas) // 60) or 1]
        n = sorted({t["medio"] for t in ts})
        if not n:
            return {}
        x = np.frombuffer(_corre("ffmpeg", "-v", "error", "-i", self.video, "-vf", "select='" + "+".join(f"eq(n,{i})" for i in n) + "'", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"), np.uint8)
        return dict(zip(n, x.reshape(-1, self.H, self.W)))

    def seg(self, i):
        return i / self.fps


def cortes_de(video):
    """Las tomas de un video del que no se sabe nada: donde la imagen cambia de golpe a otra."""
    c = Cinta(video, [])
    p = [0] + [i for i in range(2, len(c.y) - 2) if c.cambia[i] > 18 and c.cambia[i] > 3.5 * np.median(np.r_[c.cambia[max(1, i - 7):i - 1], c.cambia[i + 2:i + 8]]) and c.cambia[i] == c.cambia[max(1, i - 3):i + 4].max()] + [len(c.y)]
    return [{"ini": c.seg(a), "fin": c.seg(b)} for a, b in zip(p, p[1:]) if b > a]


# ------------------------------------------------------------------ luz y color
def _luz(c, t):
    """(brillo medio, parte quemada, parte negra, contraste) en tres cuadros de la toma."""
    q = np.concatenate([c.y[i][c.sin].ravel() for i in np.linspace(t["a"] + 1, t["b"] - 2, 3).astype(int)])
    return float(np.median(q)), float((q > 250).mean()), float((q < 10).mean()), float(np.percentile(q, 97) - np.percentile(q, 3))


def _exposicion(med, quemado, negro):
    """10 = se ve todo; baja si una parte grande está quemada o en negro, o si toda la toma está muy oscura o muy clara."""
    return 10 * max(0.0, 1 - 2.5 * max(0, quemado - 0.03) - 1.5 * max(0, negro - 0.12) - max(0, (BRILLO - med) / BRILLO) - max(0, (med - 205) / 50))


def _viveza(f):
    """Qué tan vivo es el color (Hasler y Süsstrunk): 0 es gris; más de 45, muy colorido."""
    r, g, b = (f[..., k].astype(np.float32) for k in range(3))
    rg, yb = r - g, (r + g) / 2 - b
    return float(np.hypot(rg.std(), yb.std()) + 0.3 * np.hypot(rg.mean(), yb.mean()))


def _tinte(f):
    """El tono de la luz: rojo contra azul y verde contra magenta en las partes poco coloridas (paredes, piso)."""
    x = f.reshape(-1, 3).astype(np.float32)
    y = _gris(x)
    x, y = x[(y > 40) & (y < 235)], y[(y > 40) & (y < 235)]
    if len(x) < 200:
        return None
    u, v = (x[:, 0] - x[:, 2]) / y, (x[:, 1] - (x[:, 0] + x[:, 2]) / 2) / y
    return np.array([np.median(u), np.median(v)])


# ------------------------------------------------------------------ definición
def _nitidez(g):
    """0 a 10. Compara la imagen con una copia desenfocada (Crété y otros, 2007): si casi no cambia, ya estaba borrosa.
    Se mide por cuadritos y cuentan los mejores, para no castigar un fondo desenfocado a propósito."""
    g = g.astype(np.float32)
    H, W = g.shape
    s = np.cumsum(np.pad(g, ((0, 0), (5, 4)), mode="edge"), axis=1)
    b = (s[:, 9:] - s[:, :-9]) / 9
    b = np.pad(b, ((0, 0), (0, W - b.shape[1])), mode="edge")
    d, e = np.abs(np.diff(g, axis=1)), np.abs(np.diff(b, axis=1))
    q = np.maximum(0, d - e)
    n, m = H // 12, W // 8
    out = []
    for i in range(12):
        for j in range(8):
            z = (slice(i * n, (i + 1) * n), slice(j * m, min(W - 1, (j + 1) * m)))
            tot = d[z].sum()
            if tot / d[z].size > 1.0:                      # un pedazo liso no dice nada
                out.append(q[z].sum() / tot)
    return float(np.percentile(out, 80)) if len(out) >= 4 else None


def _cuadritos(g):
    """Cuánto se notan los bloques de 8 x 8 de un video muy comprimido (1 = nada)."""
    g = g.astype(np.float32)
    d = np.abs(np.diff(g, axis=1))
    lisa = d < 12                                          # en las orillas de verdad no se busca
    col = np.array([d[:, k::8][lisa[:, k::8]].mean() for k in range(8)])
    return float(col.max() / max(0.05, np.median(col)))


def _grano(c, t):
    """Ruido que hierve: cuánto cambian de un cuadro a otro las partes que deberían estar quietas."""
    out = []
    for i in range(t["a"] + 2, t["b"] - 2, max(1, (t["b"] - t["a"]) // 6)):
        a, b, d = (c.y[k][c.sin].astype(np.float32) for k in (i - 1, i, i + 1))
        r = np.abs(b - (a + d) / 2)                        # lo que se mueve parejo se cancela; lo que hierve, no
        out.append(np.percentile(r, 40))
    return float(np.median(out)) if out else 0.0


# ------------------------------------------------------------------ cámara
def _paso(a, b, ventana):
    """Cuántos pixeles se movió toda la imagen de un cuadro al otro (correlación de fase, con fracciones de pixel)."""
    A, B = np.fft.rfft2((a - a.mean()) * ventana), np.fft.rfft2((b - b.mean()) * ventana)
    R = A * np.conj(B)
    r = np.fft.irfft2(R / (np.abs(R) + 1e-3), a.shape)
    i, j = np.unravel_index(np.argmax(r), r.shape)

    def fino(m1, m0, p1):
        return 0.0 if m1 + p1 - 2 * m0 == 0 else 0.5 * (m1 - p1) / (m1 + p1 - 2 * m0)
    H, W = r.shape
    y = i + fino(r[i - 1, j], r[i, j], r[(i + 1) % H, j])
    x = j + fino(r[i, j - 1], r[i, j], r[i, (j + 1) % W])
    return (y - H if y > H / 2 else y), (x - W if x > W / 2 else x), float(r[i, j])


def _temblor(c, t):
    """Cuánto brinca la cámara de un cuadro a otro, en milésimas del ancho. Un viaje parejo, aunque sea rápido, da casi cero."""
    a, b = t["a"] + 2, t["b"] - 2
    if b - a < 8:
        return None
    g = c.y[a:b, : int(c.h * SUBS[0]) // 2 * 2].astype(np.float32)[:, ::2, ::2]
    v = np.outer(np.hanning(g.shape[1]), np.hanning(g.shape[2]))
    p = [_paso(x, y, v) for x, y in zip(g, g[1:])]
    bien = [q[:2] for q in p if q[2] > 0.08]
    if len(bien) < 6:
        return None
    acel = np.abs(np.diff(np.array(bien), axis=0)).max(axis=1)
    return float(np.percentile(acel, 75) / g.shape[2] * 1000)


# ------------------------------------------------------------------ ritmo
def _huella(c, i):
    """El cuadro i en 8 x 14 manchas de color: para saber si dos imágenes son, a grandes rasgos, la misma."""
    f = c.v[i][: c.h // 14 * 14, : c.w // 8 * 8].astype(np.float32)
    return f.reshape(14, c.h // 14, 8, c.w // 8, 3).mean(axis=(1, 3))


def _distintas(a, b):
    return float(np.abs(a - b).mean())


# ------------------------------------------------------------------ todo junto
def _lista(ts, dice=lambda t: ""):
    return ", ".join(f"{t['nombre']} ({t['a'] / t['fps']:.0f} s{dice(t)})" for t in ts[:3]) + (f" y {len(ts) - 3} más" if len(ts) > 3 else "")


def medidas(c, letras=()):
    """Los números crudos, toma por toma. `mirar` los convierte en calificaciones."""
    m = {"tomas": []}
    for t in c.tomas:
        med, quemado, negro, contraste = _luz(c, t)
        luz = c.y[t["a"] + 1:t["b"] - 1][:, c.sin].mean(axis=(1, 2)).astype(float)
        g = c.grandes.get(t["medio"])
        m["tomas"].append({**t, "fps": c.fps, "luz": _exposicion(med, quemado, negro), "brillo": med, "quemado": quemado, "negro": negro, "contraste": contraste,
                           "parpadeo": float(np.percentile(np.abs(luz[1:-1] - (luz[:-2] + luz[2:]) / 2), 75)) if len(luz) > 6 else 0.0,
                           "viveza": _viveza(c.v[t["medio"]][c.sin]), "tinte": _tinte(c.v[t["medio"]][: int(c.h * 0.4)]),
                           "nitidez": None if g is None else _nitidez(g[: int(c.H * SUBS[0])]), "cuadritos": None if g is None else _cuadritos(g), "grano": _grano(c, t),
                           "temblor": None if t.get("agitada") else _temblor(c, t), "mueve": float(np.mean(c.cambia[t["a"] + 2:t["b"] - 1])) if t["b"] - t["a"] > 5 else None,
                           "huella": _huella(c, t["medio"])})
    ts = m["tomas"]
    # lo nuevo: cuánto dura, a lo más, la imagen sin cambiar de verdad
    paso, ultima, desde, peor = max(1, round(c.fps / 5)), None, 0, (0.0, 0)
    for i in range(0, len(c.y), paso):
        h = _huella(c, i)
        if ultima is None or _distintas(h, ultima) > 14:
            ultima, desde = h, i
        peor = max(peor, ((i - desde) / c.fps, desde))
    m["sin_novedad"] = peor
    n = round(1.5 * c.fps)
    m["gancho"] = float(np.mean(np.minimum(c.cambia[1:n], 25))), _distintas(_huella(c, 0), _huella(c, min(len(c.y) - 1, n))), float(np.median(c.cambia[n:])) if len(c.y) > n else 0.0
    m["repetidas"] = [b for a, b in zip(ts, ts[1:]) if _distintas(a["huella"], b["huella"]) < 6]
    unicas = []
    for t in ts:
        if all(_distintas(t["huella"], u) > 12 for u in unicas):
            unicas.append(t["huella"])
    m["planos"] = len(unicas)
    m["letras"] = []
    for l in letras:
        i, dura = min(len(c.y) - 1, int((l["ini"] + l["fin"]) / 2 * c.fps)), l["fin"] - l["ini"]
        q = {**l, "por_seg": len(l["texto"].replace(" ", "")) / max(0.04, dura), "dura": dura}
        if l.get("caja"):
            x0, y0, x1, y1 = l["caja"]
            z = c.y[i][max(0, int(y0 * c.h)):int(y1 * c.h) + 1, max(0, int(x0 * c.w)):int(x1 * c.w) + 1]
            q["contraste"] = float(np.percentile(z, 95) - np.percentile(z, 8)) if z.size > 20 else None
            q["fuera"] = max(ZONA[0] - x0, ZONA[1] - y0, x1 - ZONA[2], y1 - ZONA[3], 0.0)
        m["letras"].append(q)
    m["cortes"] = []
    for a, b in zip(ts, ts[1:]):
        if b["a"] - a["b"] > 2 or a.get("quieta") or b.get("quieta"):
            continue
        k = b["a"]
        antes, despues = float(np.median(c.cambia[max(1, k - 8):k - 1])), float(np.median(c.cambia[k + 2:k + 10]))
        x, y = (c.y[i][: int(c.h * 0.62)].astype(np.float32).ravel() for i in (max(0, k - 2), min(len(c.y) - 1, k + 1)))
        seco = c.cambia[max(1, k - 2):k + 3].max() > 3 * max(1.0, antes, despues)
        m["cortes"].append({**b, "antes": antes, "despues": despues, "igual": float(np.corrcoef(x, y)[0, 1]) if seco and x.std() > 1 and y.std() > 1 else 0.0})
    return m


def _nota(clave, valor, detalle, **k):
    return nota("ojos", clave, valor, detalle, **k)


def mirar(video, tomas=None, letras=(), cinta=None):
    """Calificaciones de la imagen. `tomas`: [{"ini", "fin", "nombre"?, "quieta"? (una tarjeta), "agitada"? (tiembla o brinca a propósito), "oscura"? (es de noche a propósito)}].
    `letras`: [{"texto", "ini", "fin", "caja"? (izquierda, arriba, derecha y abajo, de 0 a 1)}]."""
    c = cinta or Cinta(video, tomas or cortes_de(video))
    m = medidas(c, letras)
    ts = [t for t in m["tomas"] if not t.get("quieta")]
    if not ts:
        return []
    r, dura = [], [t["fin"] - t["ini"] for t in ts]
    pesa = lambda clave: float(np.average([t[clave] for t in ts if t[clave] is not None], weights=[d for t, d in zip(ts, dura) if t[clave] is not None]))      # las tomas largas pesan más
    malas = lambda f: [t for t in ts if f(t)]
    pocas = lambda q: sum(t["fin"] - t["ini"] for t in q) <= 0.12 * sum(dura)      # una toma suelta y corta no reprueba el video

    def por_toma(clave, titulo, dato, limite, bueno, dice, mal, bien, unidad, crudo=None):
        """Una nota por toma y la del video. Reprueba si las tomas malas ocupan más de la octava parte."""
        hay = [t for t in ts if t[dato] is not None]
        if not hay:
            return
        for t in hay:
            r.append(_nota(clave, t[dato], titulo, mal=mal, bien=bien, limite=limite, crudo=t[crudo] if crudo else None, unidad=unidad, escena=t["nombre"], segundo=t["ini"]))
        feas = [t for t in hay if (t[dato] < limite if bien > mal else t[dato] > limite)]
        r.append(_nota(clave.replace("toma_", ""), pesa(dato), bueno if not feas else dice + _lista(feas), mal=mal, bien=bien, unidad=unidad, pasa=pocas(feas)))
    # luz
    for t in ts:
        t["luz"] = None if t.get("oscura") else t["luz"]
    por_toma("toma_exposicion", "ni oscura ni quemada", "luz", 7.0, "todas las tomas están bien iluminadas", "oscuras o quemadas: ", 3, 9.8, "brillo, de 255", "brillo")
    por_toma("toma_contraste", "diferencia entre lo claro y lo oscuro", "contraste", 75, "la imagen tiene fuerza", "deslavadas: ", 30, 165, "de 255")
    tiembla = malas(lambda t: t["parpadeo"] > 1.6 and not t.get("agitada"))
    r.append(_nota("luz_estable", pesa("parpadeo"), "la luz no parpadea" if not tiembla else "parpadea en " + _lista(tiembla), mal=2, bien=0.2, unidad="de 255", pasa=pocas(tiembla)))
    # color
    por_toma("toma_color_vivo", "qué tan vivo es el color", "viveza", 18, "los colores se ven vivos", "apagadas: ", 8, 62, "viveza")
    saltos = [(b, float(np.abs(a["tinte"] - b["tinte"]).max())) for a, b in zip(m["tomas"], m["tomas"][1:]) if a["tinte"] is not None and b["tinte"] is not None and a.get("lugar") is not None and a.get("lugar") == b.get("lugar")]
    if saltos:
        feos = [t for t, d in saltos if d > 0.25]
        r.append(_nota("color_parejo", max(d for _, d in saltos), "el tono de la luz no cambia dentro de un mismo lugar" if not feos else "cambia el tono de la luz al entrar a " + _lista(feos), mal=0.6, bien=0.12, unidad="cambio de tono", pasa=len(feos) * 5 <= len(saltos)))
    # definición
    por_toma("toma_nitidez", "qué tan definida se ve", "nitidez", 0.42, "todas las tomas se ven definidas", "borrosas: ", 0.25, 0.62, "definición")
    por_toma("toma_grano", "ruido que hierve", "grano", 3.0, "imagen limpia", "con ruido: ", 5, 0.5, "de 255")
    bloques = [t for t in ts if t["cuadritos"] is not None and t["cuadritos"] > 1.8]
    r.append(_nota("sin_cuadritos", pesa("cuadritos") if any(t["cuadritos"] is not None for t in ts) else None, "no se nota la compresión" if not bloques else "se ven cuadritos en " + _lista(bloques), mal=2.2, bien=1.05, unidad="veces lo normal", pasa=pocas(bloques)))
    # cámara
    tv = [t["temblor"] for t in ts if t["temblor"] is not None]
    if tv:
        r.append(_nota("camara_suave", float(np.median(tv)), "la cámara se mueve pareja" if np.median(tv) <= 5 else "la cámara avanza a brinquitos", mal=9, bien=0.8, limite=5, unidad="milésimas del ancho"))
    muertas = malas(lambda t: t["mueve"] is not None and t["mueve"] < 0.15 and t["fin"] - t["ini"] > 1.2)
    vivas = 1 - sum(t["fin"] - t["ini"] for t in muertas) / sum(dura)
    r.append(_nota("tomas_con_vida", vivas, "en todas las tomas se mueve algo" if not muertas else "se ven como foto: " + _lista(muertas), mal=0.3, bien=1, limite=0.8, unidad="parte del video"))
    if m["cortes"]:
        n, frena = len(m["cortes"]), [t for t in m["cortes"] if t["antes"] > 1.8 and t["despues"] < min(0.9, 0.35 * t["antes"])]
        salta = [{**t, "fps": c.fps} for t in m["cortes"] if t["igual"] > 0.88]
        r.append(_nota("cortes_con_impulso", 1 - len(frena) / n, "el movimiento sigue de una toma a otra" if not frena else "se frena al entrar a " + _lista(frena), mal=0.4, bien=1, limite=0.7, unidad="parte de los cortes"))
        r.append(_nota("cortes_sin_salto", len(salta) / n, "ningún corte parece error" if not salta else "parecen un salto: " + _lista(salta), mal=0.3, bien=0, limite=0.08, unidad="parte de los cortes"))
    # ritmo
    mueve, cambia, _ = m["gancho"]
    r.append(_nota("arranque_movido", (min(1, mueve / 2.5) + min(1, cambia / 11)) / 2, "el primer segundo y medio ya tiene movimiento" if mueve >= 1.2 and cambia >= 5 else "empieza casi quieto", mal=0, bien=1, limite=0.45, unidad="de 1"))
    lapso, i = m["sin_novedad"]
    r.append(_nota("siempre_algo_nuevo", lapso, f"lo más que la imagen pasa sin cambiar son {lapso:.1f} s (desde el segundo {c.seg(i):.0f})", mal=7, bien=2, limite=5.5, unidad="segundos"))
    if len(m["tomas"]) > 3:
        rep = m["repetidas"]
        r.append(_nota("encuadres_variados", m["planos"] / len(m["tomas"]), f"{m['planos']} encuadres distintos en {len(m['tomas'])} tomas" + (f"; casi iguales: {_lista(rep)}" if rep else ""), mal=0.2, bien=0.95, limite=0.35, unidad="parte de las tomas"))
    # letras
    l = m["letras"]
    if l:
        dice = lambda q: ", ".join(f"«{x['texto']}» ({x['ini']:.0f} s)" for x in q[:3])
        rapidas = [x for x in l if x["dura"] < 0.16 or x["por_seg"] > 32]
        r.append(_nota("letras_con_tiempo", len(rapidas) / len(l), "todas se alcanzan a leer" if not rapidas else "muy rápidas: " + dice(rapidas), mal=0.4, bien=0.02, limite=0.1, unidad="parte de los letreros"))
        cajas = [x for x in l if x.get("caja")]
        if cajas:
            fuera, tenues = [x for x in cajas if x["fuera"] > 0.01], [x for x in cajas if x["contraste"] is not None and x["contraste"] < 90]
            r.append(_nota("letras_en_zona", len(fuera) / len(cajas), "ninguna queda debajo de los botones de TikTok" if not fuera else "las tapan los botones de TikTok: " + dice(fuera), mal=0.3, bien=0, limite=0.05, unidad="parte de los letreros"))
            r.append(_nota("letras_se_leen", len(tenues) / len(cajas), "todas resaltan del fondo" if not tenues else "se pierden con el fondo: " + dice(tenues), mal=0.4, bien=0, limite=0.1, unidad="parte de los letreros"))
    return r


def receta(notas):
    """Lo que se arregla sin volver a dibujar ni animar: {toma: {"gama"?, "filo"?}}. gama mayor de 1 aclara; filo va de 0 a 1."""
    out = {}
    for q in notas:
        if q["escena"] is None or q["nota"] is None:
            continue
        if q["clave"] == "toma_exposicion" and 12 < q["valor"] < BRILLO:
            out.setdefault(q["escena"], {})["gama"] = round(min(1.5, float(np.log(q["valor"] / 255) / np.log((BRILLO + 8) / 255))), 3)
        elif q["clave"] == "toma_nitidez" and q["valor"] < 0.56:
            out.setdefault(q["escena"], {})["filo"] = round(float(np.clip((0.62 - q["valor"]) * 3.5, 0.2, 0.9)), 2)
    return out
