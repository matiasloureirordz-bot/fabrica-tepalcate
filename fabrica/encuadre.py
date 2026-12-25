"""Encuadre: cuida que lo importante se vea completo y que los subtítulos no lo tapen.

Las cajas son (izquierda, arriba, derecha, abajo) en fracciones de la pantalla, de 0 a 1.
Los motores 2D y 3D entregan, por cada toma, una lista de cajas con su clase:
  texto    = letras que se leen dentro de la escena (recibo, etiqueta, ticket, cifras...)
  letrero  = el letrero del escenario
  cosa     = un dibujo sin letras (se procura no taparlo, pero no se lee)
  ojos     = los ojos de Tepalcate
  boca     = la cara de un invitado visto de cerca
  personaje = Tepalcate o un invitado de cuerpo entero, en los planos donde tiene que caber completo
Con eso se elige la altura de cada subtítulo y el supervisor mide el resultado."""
from functools import lru_cache
from pathlib import Path
from PIL import ImageFont

FUENTE = str(Path(__file__).resolve().parent.parent / "fuentes" / "FredokaFabrica-Bold.ttf")
AN, AL = 1080, 1920
ANCHO_SUB = 960                  # un subtítulo más ancho que esto se hace más chico
PESO = {"texto": 10.0, "cosa": 5.0, "letrero": 8.0, "ojos": 4.0, "boca": 7.0, "personaje": 0.3}
ALTURAS = [0.55, 0.58, 0.61, 0.64, 0.67, 0.70, 0.73, 0.75]


@lru_cache(maxsize=2048)
def ancho_texto(texto, tamano):
    # libass mide la fuente por su altura completa, no por el cuadratín de PIL
    f = ImageFont.truetype(FUENTE, 200)
    asc, desc = f.getmetrics()
    return f.getlength(texto) * tamano / (asc + desc)


def ancho_letras(texto, tamano):
    """Ancho cuando el tamaño es el del cuadratín (navegador y PIL)."""
    return ImageFont.truetype(FUENTE, 200).getlength(texto) * tamano / 200


def escala_sub(texto, ajustes):
    s = ajustes["subtitulos"]
    w = ancho_texto(texto, float(s["tamano"])) + 2 * float(s.get("grosor_contorno", 10))
    return min(1.0, ANCHO_SUB / max(1.0, w))


def caja_sub(texto, y, ajustes):
    s = ajustes["subtitulos"]
    k = escala_sub(texto, ajustes)
    g = 2 * float(s.get("grosor_contorno", 10))
    w = (ancho_texto(texto, float(s["tamano"])) * k + g) / AN
    h = (float(s["tamano"]) * 0.78 * k + g) / AL
    return (0.5 - w / 2, y - h / 2, 0.5 + w / 2, y + h / 2)


def encima(a, b):
    """Qué parte de la caja b queda tapada por la caja a (0 a 1)."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    area = (b[2] - b[0]) * (b[3] - b[1])
    return max(0.0, w) * max(0.0, h) / area if area > 1e-9 else 0.0


def visible(c):
    """Qué parte de una caja cae dentro de la pantalla (0 a 1)."""
    return encima((0.0, 0.0, 1.0, 1.0), c)


def cortada(c, margen=0.004):
    """Se alcanza a ver, pero no completa."""
    v = visible(c)
    return 0.02 < v and (c[0] < -margen or c[1] < -margen or c[2] > 1 + margen or c[3] > 1 + margen)


def _de_tarjeta(card, cajas):
    return [b for t in cajas if t["ini"] < card["fin"] - 0.02 and t["fin"] > card["inicio"] + 0.02
            for b in t["cajas"]
            if t["ini"] + b.get("desde", 0) < card["fin"] and t["ini"] + b.get("hasta", 1e9) > card["inicio"]]


def _tapado(card, y, obstaculos, ajustes):
    s = caja_sub(card["texto"], y, ajustes)
    aire = (s[0] - 0.01, s[1] - 0.012, s[2] + 0.01, s[3] + 0.012)
    return sum(PESO[o["clase"]] * (encima(aire, o["caja"]) + 0.15) for o in obstaculos if encima(aire, o["caja"]) > 0)


def elegir_alturas(cards, cajas, ajustes):
    """Pone cada subtítulo donde no tape letras ni ojos. Si no estorba nada, se queda en la altura normal,
    y solo cambia de lugar cuando hace falta para que no ande brincando."""
    normal = float(ajustes["subtitulos"]["altura"])
    previa = normal
    for c in cards:
        obst = _de_tarjeta(c, cajas)
        c["altura"] = min(sorted({normal, *ALTURAS}),
                          key=lambda y: _tapado(c, y, obst, ajustes) + 0.8 * abs(y - normal) + 0.5 * abs(y - previa))
        previa = c["altura"]
    return cards


def medir(cards, cajas, ajustes):
    """Lo que revisa el supervisor: subtítulos encimados, letreros o textos cortados y ojos cortados."""
    encimados = []
    for c in cards:
        s = caja_sub(c["texto"], c.get("altura", float(ajustes["subtitulos"]["altura"])), ajustes)
        if any(encima(s, o["caja"]) > 0.04 for o in _de_tarjeta(c, cajas) if o["clase"] in ("texto", "letrero")):
            encimados.append(c["texto"])
    cortados = [t["n"] + 1 for t in cajas if any(b["clase"] in ("texto", "cosa", "letrero") and cortada(b["caja"]) for b in t["cajas"])]
    ojos = [t["n"] + 1 for t in cajas if t.get("cara") and (t.get("manos_en_ojos") or
            any(b["clase"] == "ojos" and cortada(b["caja"]) for b in t["cajas"]))]
    mitad = [t["n"] + 1 for t in cajas if any(b["clase"] == "personaje" and cortada(b["caja"], 0.012) for b in t["cajas"])]
    return {"encimados": encimados, "cortados": cortados, "ojos": ojos, "a_la_mitad": mitad}
