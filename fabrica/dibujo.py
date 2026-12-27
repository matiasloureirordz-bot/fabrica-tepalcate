"""Dibuja a Tepalcate y los escenarios. Todo se genera con código: no usa
imágenes de terceros, así el personaje sale idéntico en cada escena."""
import functools
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from . import cosas2d

RAIZ = Path(__file__).resolve().parent.parent
FUENTE = str(RAIZ / "fuentes" / "FredokaFabrica-Bold.ttf")

BARRO = (217, 119, 43)
BARRO_LUZ = (236, 150, 74)
BARRO_SOMBRA = (176, 88, 28)
TINTA = (60, 28, 10)
BLANCO = (255, 250, 240)

# Familia de barro: mismo molde que Tepalcate, con su propio color (barro, luz, sombra) y sus cosas
FAMILIA = {
    "tepalcate": (BARRO, BARRO_LUZ, BARRO_SOMBRA),
    "mama":      ((222, 122, 112), (244, 164, 150), (170, 78, 74)),
    "abuela":    ((188, 160, 138), (214, 190, 168), (138, 112, 94)),
    "terco":     ((112, 80, 62), (196, 142, 108), (70, 48, 38)),
}

EXPRESIONES = ["desconfiado", "sorpresa", "enojo", "risa", "satisfecho", "susto"]


def fuente(tam):
    return ImageFont.truetype(FUENTE, tam)


# ---------------------------------------------------------------- personaje
def _flor(d, x, y, r, color):
    for k in range(5):
        a = k * 2 * math.pi / 5 - math.pi / 2
        px, py = x + r * math.cos(a), y + r * math.sin(a)
        d.ellipse([px - r * .62, py - r * .62, px + r * .62, py + r * .62], fill=color)
    d.ellipse([x - r * .45, y - r * .45, x + r * .45, y + r * .45], fill=(255, 205, 40))


def _hoja(d, x, y, largo, ang, color=(46, 125, 70)):
    a = math.radians(ang)
    x2, y2 = x + largo * math.cos(a), y + largo * math.sin(a)
    d.line([x, y, x2, y2], fill=color, width=14)
    d.ellipse([x2 - 16, y2 - 16, x2 + 16, y2 + 16], fill=color)


@functools.lru_cache(maxsize=400)
def cochi(expresion="desconfiado", tam=900, boca=None, parpadeo=False, mirada=(0, 0), lentes=0, quien="tepalcate"):
    """Devuelve a Tepalcate (o a alguien de su FAMILIA) como imagen con fondo transparente.
    boca: None = boca de la expresión, True/False = abierta/cerrada al hablar.
    parpadeo: ojos cerrados. mirada: hacia dónde ve. lentes: cuánto se le resbalan."""
    if expresion == "shock":
        expresion = "susto"
    if expresion not in EXPRESIONES:
        expresion = "desconfiado"
    BARRO, BARRO_LUZ, BARRO_SOMBRA = FAMILIA[quien]
    S = 2
    L = 900 * S
    im = Image.new("RGBA", (L, L), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def e(box, **kw):
        d.ellipse([v * S for v in box], **{k: (v * S if k == "width" else v) for k, v in kw.items()})

    def ln(pts, color=TINTA, w=10):
        d.line([v * S for v in pts], fill=color, width=w * S, joint="curve")

    if quien in ("mama", "abuela"):
        _pelo(e, d, S, quien)
    # patas
    for x in (215, 345, 495, 625):
        d.rounded_rectangle([x * S, 730 * S, (x + 70) * S, 840 * S], radius=26 * S, fill=BARRO_SOMBRA, outline=TINTA, width=9 * S)
    # orejas
    for pts in ([150, 380, 175, 205, 330, 300], [750, 380, 725, 205, 570, 300]):
        d.polygon([v * S for v in pts], fill=BARRO, outline=TINTA)
        ln(pts + pts[:2], w=9)
    for pts in ([185, 345, 198, 250, 285, 305], [715, 345, 702, 250, 615, 305]):
        d.polygon([v * S for v in pts], fill=BARRO_SOMBRA)
    # cuerpo
    e([85, 270, 815, 810], fill=BARRO, outline=TINTA, width=11)
    e([150, 310, 560, 560], fill=BARRO_LUZ)
    e([170, 345, 640, 700], fill=BARRO)
    if quien == "tepalcate":
        # flores pintadas a mano
        _flor(d, 185 * S, 610 * S, 30 * S, (255, 255, 255))
        _flor(d, 250 * S, 695 * S, 22 * S, (240, 90, 120))
        _flor(d, 715 * S, 615 * S, 30 * S, (70, 150, 230))
        _flor(d, 655 * S, 700 * S, 22 * S, (255, 255, 255))
        _hoja(d, 215 * S, 650 * S, 38 * S, 60)
        _hoja(d, 690 * S, 655 * S, 38 * S, 120)
        # ranura y grieta
        d.rounded_rectangle([385 * S, 292 * S, 515 * S, 312 * S], radius=9 * S, fill=TINTA)
        ln([515, 302, 548, 322, 536, 350, 572, 372, 560, 398], w=6)
        ln([548, 322, 580, 318], w=5)
    elif quien != "terco":
        _ropa(im, d, e, ln, S, quien)

    # ojos
    ojos = {"desconfiado": (0.52, 0), "sorpresa": (0.0, 0), "enojo": (0.36, 0),
            "risa": (1.0, 0), "satisfecho": (0.62, 0), "susto": (0.0, 0)}
    parpado, _ = ojos[expresion]
    for cx in (330, 570):
        box = [cx - 72, 400, cx + 72, 530]
        if expresion == "risa":
            d.arc([(cx - 58) * S, 440 * S, (cx + 58) * S, 540 * S], 200, 340, fill=TINTA, width=12 * S)
            continue
        if parpadeo:
            e(box, fill=BARRO_LUZ, outline=TINTA, width=8)
            ln([cx - 66, 478, cx + 66, 478], w=8)
            continue
        e(box, fill=BLANCO, outline=TINTA, width=8)
        pr = 20 if expresion in ("sorpresa", "susto") else 30
        dx = (14 if expresion == "desconfiado" else 0) + mirada[0]
        py = (478 if parpado > 0.3 else 465) + mirada[1]
        e([cx + dx - pr, py - pr, cx + dx + pr, py + pr], fill=TINTA)
        e([cx + dx - pr * .1, py - pr * .7, cx + dx + pr * .45, py - pr * .15], fill=BLANCO)
        if parpado > 0:
            alto = 130 * parpado
            capa = Image.new("RGBA", (L, L), (0, 0, 0, 0))
            dc = ImageDraw.Draw(capa)
            dc.ellipse([v * S for v in box], fill=BARRO_LUZ, outline=TINTA, width=8 * S)
            corte = int((400 + alto) * S)
            capa = capa.crop((0, 0, L, corte))
            im.alpha_composite(capa, (0, 0))
            medio = math.sqrt(max(0, 1 - ((alto - 65) / 65) ** 2)) * 72
            ln([cx - medio, 400 + alto, cx + medio, 400 + alto], w=8)
    # lentes de lectura
    aro = {"mama": (196, 30, 70), "abuela": (206, 160, 50)}.get(quien, (30, 30, 40))
    for cx in (330, 570):
        d.ellipse([(cx - 92) * S, (385 + lentes) * S, (cx + 92) * S, (548 + lentes) * S], outline=aro, width=(13 if quien == "mama" else 9) * S)
        if quien == "mama":                           # lentes de gato y pestañas
            sg = -1 if cx < 450 else 1
            d.polygon([v * S for v in (cx + sg * 58, 392 + lentes, cx + sg * 136, 366 + lentes, cx + sg * 90, 440 + lentes)], fill=aro)
            if not parpadeo:
                for dx in (34, 52, 66):
                    ln([cx + sg * dx, 412 + (dx - 34) * 0.7, cx + sg * (dx + 14), 390 + (dx - 34) * 0.7], w=6)
    ln([422, 455 + lentes, 478, 455 + lentes], color=aro, w=9)
    if quien == "abuela":                             # cadenita de los lentes y arrugas
        for sg in (-1, 1):
            for k in range(7):
                x, y = 450 + sg * (212 + 9 * k), 470 + lentes + 26 * k
                e([x - 7, y - 7, x + 7, y + 7], fill=aro)
            ln([450 + sg * 118, 562, 450 + sg * 152, 590], color=BARRO_SOMBRA, w=6)
            ln([450 + sg * 124, 590, 450 + sg * 150, 612], color=BARRO_SOMBRA, w=6)
    # cejas
    cejas = {"desconfiado": ([248, 372, 400, 384], [500, 362, 652, 350]),
             "sorpresa": ([252, 345, 400, 330], [500, 330, 648, 345]),
             "enojo": ([252, 345, 410, 392], [490, 392, 648, 345]),
             "risa": ([252, 368, 400, 352], [500, 352, 648, 368]),
             "satisfecho": ([252, 366, 400, 356], [500, 356, 648, 366]),
             "susto": ([256, 352, 396, 322], [504, 322, 644, 352])}
    for c in cejas[expresion]:
        ln(c, w=14)
    # trompa
    e([352, 545, 548, 672], fill=BARRO_LUZ, outline=TINTA, width=9)
    e([398, 585, 432, 632], fill=TINTA)
    e([468, 585, 502, 632], fill=TINTA)
    # boca
    if boca is True and expresion != "risa":
        e([408, 690, 492, 764], fill=TINTA)
        e([426, 730, 474, 762], fill=(230, 90, 90))
    elif boca is False and expresion == "risa":
        d.arc([380 * S, 660 * S, 520 * S, 760 * S], 20, 160, fill=TINTA, width=11 * S)
    elif expresion == "desconfiado":
        ln([392, 712, 470, 718, 520, 704], w=10)
    elif expresion == "sorpresa":
        e([415, 692, 485, 760], fill=TINTA)
    elif expresion == "enojo":
        d.arc([380 * S, 705 * S, 520 * S, 775 * S], 200, 340, fill=TINTA, width=11 * S)
    elif expresion == "risa":
        d.chord([368 * S, 660 * S, 532 * S, 780 * S], 0, 180, fill=TINTA)
        d.chord([398 * S, 728 * S, 502 * S, 782 * S], 0, 180, fill=(230, 90, 90))
    elif expresion == "satisfecho":
        d.arc([380 * S, 660 * S, 520 * S, 750 * S], 20, 160, fill=TINTA, width=11 * S)
    elif expresion == "susto":
        d.rounded_rectangle([400 * S, 695 * S, 500 * S, 765 * S], radius=22 * S, fill=TINTA)
        d.polygon([v * S for v in [705, 330, 680, 390, 730, 390]], fill=(120, 200, 255))
        e([680, 365, 730, 415], fill=(120, 200, 255))
    im = im.resize((900, 900), Image.LANCZOS)
    if tam != 900:
        im = im.resize((tam, tam), Image.LANCZOS)
    return im


def _pelo(e, d, S, quien):
    """Lo que va detrás de las orejas."""
    if quien == "abuela":                             # chongo blanco con su pasador
        e([350, 118, 550, 300], fill=(236, 236, 240), outline=TINTA, width=9)
        d.arc([385 * S, 150 * S, 515 * S, 270 * S], 200, 420, fill=(190, 190, 200), width=7 * S)
        d.line([330 * S, 176 * S, 572 * S, 232 * S], fill=TINTA, width=15 * S)
        d.line([330 * S, 176 * S, 572 * S, 232 * S], fill=(200, 60, 120), width=8 * S)
        e([558, 216, 592, 250], fill=(200, 60, 120), outline=TINTA, width=5)
        e([215, 262, 685, 470], fill=(236, 236, 240), outline=TINTA, width=9)
    else:                                             # pelo con tubos
        e([225, 200, 675, 470], fill=(74, 42, 34), outline=TINTA, width=9)


def _ropa(im, d, e, ln, S, quien):
    BARRO, LUZ, SOMBRA = FAMILIA[quien]
    if quien == "mama":
        d.chord([250 * S, 225 * S, 650 * S, 420 * S], 180, 360, fill=(74, 42, 34), outline=TINTA, width=8 * S)
        for x, y in ((262, 262), (392, 214), (522, 262)):                      # tubos
            d.rounded_rectangle([x * S, y * S, (x + 116) * S, (y + 58) * S], radius=26 * S, fill=(255, 150, 200), outline=TINTA, width=7 * S)
            for k in range(3):
                d.line([(x + 30 + 27 * k) * S, (y + 10) * S, (x + 30 + 27 * k) * S, (y + 48) * S], fill=(214, 80, 150), width=6 * S)
        # mandil: se recorta con la forma del cuerpo
        capa, molde = Image.new("RGBA", im.size, (0, 0, 0, 0)), Image.new("L", im.size, 0)
        ImageDraw.Draw(molde).ellipse([v * S for v in (92, 277, 808, 803)], fill=255)
        c = ImageDraw.Draw(capa)
        for sg in (-1, 1):                                                     # abierto en medio: la boca queda libre
            X = lambda x: (450 + sg * x) * S
            c.polygon([X(400), 610 * S, X(290), 628 * S, X(74), 784 * S, X(0), 790 * S, X(0), 900 * S, X(400), 900 * S], fill=(255, 226, 120))
            for x, y, col in ((318, 662, (240, 90, 120)), (250, 716, (70, 150, 230)), (172, 756, (240, 90, 120))):
                _flor(c, X(x), y * S, 15 * S, col)
            c.line([X(400), 610 * S, X(290), 628 * S, X(74), 784 * S, X(0), 790 * S], fill=TINTA, width=8 * S)
        vacia = Image.new("RGBA", im.size, (0, 0, 0, 0))
        im.alpha_composite(Image.composite(capa, vacia, molde))
        for sg in (-1, 1):                                                     # chapitas y aretes
            e([450 + sg * 232 - 42, 560, 450 + sg * 232 + 42, 616], fill=(250, 120, 120))
            e([450 + sg * 318 - 20, 392, 450 + sg * 318 + 20, 432], fill=(250, 205, 60), outline=TINTA, width=6)
    else:
        d.chord([262 * S, 262 * S, 638 * S, 420 * S], 180, 360, fill=(236, 236, 240), outline=TINTA, width=8 * S)
        # rebozo sobre los hombros, recortado con la forma del cuerpo
        capa, molde = Image.new("RGBA", im.size, (0, 0, 0, 0)), Image.new("L", im.size, 0)
        ImageDraw.Draw(molde).ellipse([v * S for v in (92, 277, 808, 803)], fill=255)
        c = ImageDraw.Draw(capa)
        for sg in (-1, 1):
            X = lambda x: (450 + sg * x) * S
            c.polygon([X(400), 560 * S, X(300), 590 * S, X(40), 780 * S, X(20), 900 * S, X(400), 900 * S], fill=(116, 60, 150))
            for k in range(4):
                c.line([X(400), (612 + 52 * k) * S, X(60), (800 + 52 * k) * S], fill=(226, 180, 70) if k % 2 else (230, 110, 160), width=10 * S)
            c.line([X(400), 560 * S, X(300), 590 * S, X(40), 780 * S], fill=TINTA, width=8 * S)
        im.alpha_composite(Image.composite(capa, Image.new("RGBA", im.size, (0, 0, 0, 0)), molde))
        for p in ([140, 470, 178, 500, 166, 536, 204, 560], [742, 420, 716, 462, 744, 500, 722, 540], [178, 500, 214, 494]):
            ln(p, w=6)                                                         # más grietas que todos
        for x, y in ((128, 498), (706, 470)):                                  # pegada con cinta
            d.rounded_rectangle([x * S, y * S, (x + 74) * S, (y + 30) * S], radius=5 * S, fill=(250, 236, 190), outline=(200, 180, 130), width=4 * S)


# ---------------------------------------------------------------- escenarios
W, H = 1296, 2304   # 20% más grande que el video para poder mover la cámara
HORIZONTE = int(H * 0.50)
BASE = 1382       # los muebles se dibujaron con el piso en 1382 y luego se suben

PALETAS = {
    "tienda":  dict(pared=(244, 226, 190), piso=(196, 150, 104), letrero=(200, 40, 40)),
    "banco":   dict(pared=(214, 224, 236), piso=(150, 160, 176), letrero=(24, 60, 120)),
    "casa":    dict(pared=(250, 214, 190), piso=(170, 110, 72),  letrero=(120, 70, 30)),
    "cobranza": dict(pared=(250, 214, 190), piso=(170, 110, 72), letrero=(196, 30, 70)),
    "calle":   dict(pared=(150, 205, 240), piso=(120, 122, 130), letrero=(30, 110, 70)),
    "oficina": dict(pared=(60, 66, 92),    piso=(108, 80, 60),   letrero=(240, 190, 40)),
    "mercado": dict(pared=(255, 222, 140), piso=(180, 140, 110), letrero=(220, 60, 120)),
    "noche":   dict(pared=(26, 30, 60),    piso=(52, 54, 74),    letrero=(240, 190, 40)),
    "empeno":  dict(pared=(226, 210, 232), piso=(140, 110, 140), letrero=(110, 40, 130)),
}


def _piso(d, color):
    d.rectangle([0, HORIZONTE, W, H], fill=color)
    osc = tuple(max(0, c - 26) for c in color)
    for k in range(-8, 9):
        d.line([W / 2 + k * 60, HORIZONTE, W / 2 + k * 330, H], fill=osc, width=5)
    y, paso = HORIZONTE, 46
    while y < H:
        d.line([0, y, W, y], fill=osc, width=5)
        y += paso
        paso = int(paso * 1.32)


def _estantes(d, x0, x1, y0, y1, n=4):
    d.rectangle([x0, y0, x1, y1], fill=(120, 80, 50), outline=TINTA, width=6)
    colores = [(230, 70, 70), (70, 150, 230), (250, 200, 60), (90, 180, 110), (240, 240, 240)]
    alto = (y1 - y0) / n
    for f in range(n):
        yb = y0 + (f + 1) * alto - 10
        d.rectangle([x0 + 8, yb, x1 - 8, yb + 10], fill=(80, 50, 30))
        x = x0 + 22
        k = f
        while x < x1 - 70:
            a = 70 + (k * 37) % 60
            d.rectangle([x, yb - a, x + 52, yb], fill=colores[k % 5], outline=TINTA, width=3)
            x += 66
            k += 1


def _ventana(d, x, y, w, h, cielo=(170, 215, 250)):
    d.rectangle([x, y, x + w, y + h], fill=cielo, outline=TINTA, width=10)
    d.line([x + w / 2, y, x + w / 2, y + h], fill=TINTA, width=8)
    d.line([x, y + h / 2, x + w, y + h / 2], fill=TINTA, width=8)


def _edificios(d, base, noche=False):
    x = -40
    k = 0
    while x < W:
        a = 420 + (k * 173) % 520
        w = 190 + (k * 67) % 130
        col = (40 + k * 6 % 30, 44, 80) if noche else (200 - (k * 23) % 60, 190 - (k * 31) % 50, 180)
        d.rectangle([x, base - a, x + w, base], fill=col, outline=TINTA, width=5)
        for vy in range(int(base - a + 40), int(base - 60), 90):
            for vx in range(int(x + 26), int(x + w - 50), 70):
                luz = (255, 220, 110) if (noche and (vx + vy + k) % 3) else ((250, 250, 235) if not noche else (30, 34, 60))
                d.rectangle([vx, vy, vx + 38, vy + 52], fill=luz)
        x += w + 8
        k += 1


def escenario(tipo="tienda", letrero=""):
    p = PALETAS.get(tipo, PALETAS["tienda"])
    im = Image.new("RGB", (W, H), p["pared"])
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    HZ = BASE
    if tipo == "tienda":
        _estantes(d, 60, 560, 820, HZ)
        _estantes(d, 740, 1240, 820, HZ)
    elif tipo == "banco":
        for x in (90, 330, 866, 1106):
            d.rectangle([x, 760, x + 100, HZ], fill=(240, 244, 250), outline=TINTA, width=6)
            d.rectangle([x - 24, 730, x + 124, 770], fill=(200, 208, 222), outline=TINTA, width=6)
        d.rectangle([480, 1010, 816, HZ], fill=(90, 100, 124), outline=TINTA, width=8)
        d.ellipse([560, 1080, 736, 1256], fill=(150, 160, 180), outline=TINTA, width=8)
    elif tipo == "casa":
        _ventana(d, 150, 820, 380, 380)
        d.rounded_rectangle([690, 1120, 1210, HZ + 30], radius=50, fill=(90, 130, 170), outline=TINTA, width=8)
        d.rounded_rectangle([660, 1010, 1240, 1190], radius=60, fill=(110, 150, 190), outline=TINTA, width=8)
    elif tipo == "cobranza":                          # la sala de la casa, convertida en oficina
        d.rounded_rectangle([60, 1130, 520, HZ + 30], radius=50, fill=(90, 130, 170), outline=TINTA, width=8)
        d.rounded_rectangle([36, 1020, 548, 1190], radius=60, fill=(110, 150, 190), outline=TINTA, width=8)
        d.rectangle([800, 852, 1128, 1022], fill=(206, 160, 50), outline=TINTA, width=8)      # empleada del mes
        d.rectangle([814, 866, 960, 1008], fill=(190, 226, 240), outline=TINTA, width=5)
        yo = cochi("satisfecho", 140, quien="mama")
        capa.paste(yo, (817, 860), yo)
        for k, x in enumerate(("EMPLEADA", "DEL MES")):
            d.text((1042, 918 + 38 * k), x, font=fuente(26), fill=TINTA, anchor="mm")
        d.rectangle([160, 856, 500, 1004], fill=(255, 226, 90), outline=TINTA, width=7)
        for k, (x, c) in enumerate((("HOY NO SE FÍA", (200, 40, 40)), ("MAÑANA TAMPOCO", TINTA))):
            d.text((330, 902 + 56 * k), x, font=fuente(35), fill=c, anchor="mm")
    elif tipo in ("calle", "noche"):
        if tipo == "noche":
            d.ellipse([930, 430, 1110, 610], fill=(250, 240, 200))
        else:
            d.ellipse([920, 420, 1100, 600], fill=(255, 225, 90))
        _edificios(d, HZ, noche=(tipo == "noche"))
    elif tipo == "oficina":
        d.rectangle([110, 1180, 1186, 1260], fill=(100, 70, 50), outline=TINTA, width=8)
        d.rectangle([160, 1260, 220, HZ + 60], fill=(80, 54, 38))
        d.rectangle([1076, 1260, 1136, HZ + 60], fill=(80, 54, 38))
        d.rectangle([770, 900, 1130, 1140], fill=(230, 236, 246), outline=TINTA, width=10)
        d.rectangle([920, 1140, 980, 1182], fill=TINTA)
        for i in range(4):
            d.rectangle([800, 935 + i * 48, 1040 - i * 40, 958 + i * 48], fill=(60, 110, 210))
    elif tipo == "mercado":
        for i, x in enumerate(range(-60, W, 226)):
            col = [(230, 70, 70), (255, 255, 255)][i % 2]
            d.polygon([x, 800, x + 226, 800, x + 190, 980, x + 36, 980], fill=col, outline=TINTA)
        d.rectangle([0, 1160, W, HZ + 20], fill=(150, 104, 70), outline=TINTA, width=8)
        for i, x in enumerate(range(50, W - 60, 120)):
            col = [(240, 120, 40), (230, 60, 60), (110, 180, 80), (250, 210, 70)][i % 4]
            d.ellipse([x, 1090, x + 96, 1186], fill=col, outline=TINTA, width=4)
    elif tipo == "empeno":
        d.rectangle([120, 900, 1176, HZ], fill=(250, 246, 252), outline=TINTA, width=8)
        for x in range(190, 1120, 150):
            d.line([x, 900, x, HZ], fill=(120, 120, 130), width=10)
        _estantes(d, 150, 1146, 930, 1140, n=1)
    im.paste(capa, (0, HORIZONTE - BASE), capa)
    d = ImageDraw.Draw(im)
    _piso(d, p["piso"])
    if letrero:
        f = fuente(96)
        t = letrero.upper()
        while d.textlength(t, font=f) > W * 0.62 and f.size > 44:
            f = fuente(f.size - 6)
        tw = d.textlength(t, font=f)
        x0, y0 = (W - tw) / 2 - 50, 440
        d.rounded_rectangle([x0, y0, x0 + tw + 100, y0 + f.size + 70], radius=26, fill=p["letrero"], outline=TINTA, width=9)
        d.text((x0 + 50, y0 + 26), t, font=f, fill=(255, 255, 255))
        im.info["letrero"] = (int(x0), int(y0), int(x0 + tw + 100), int(y0 + f.size + 70))
    return im


def etiqueta_cifra(texto):
    """Cartel grande con una cifra, para que el dato se vea sin sonido."""
    f = fuente(150)
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    while tmp.textlength(texto, font=f) > 820 and f.size > 70:
        f = fuente(f.size - 8)
    tw = int(tmp.textlength(texto, font=f))
    im = Image.new("RGBA", (tw + 120, f.size + 110), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([6, 6, tw + 114, f.size + 104], radius=36, fill=fondo, outline=TINTA, width=10)
    d.text((60, 34), texto, font=f, fill=(200, 40, 40))
    return im.rotate(-4, expand=True, resample=Image.BICUBIC)


def ticket(concepto, contado, abonos, moneda="$"):
    """La cuenta del Tepalcate: precio de contado contra lo que de verdad se paga."""
    w, h = 900, 980
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([20, 20, w - 20, h - 40], fill=(255, 253, 245), outline=TINTA, width=8)
    for x in range(20, w - 20, 44):
        d.polygon([x, h - 40, x + 22, h - 8, x + 44, h - 40], fill=(255, 253, 245), outline=TINTA)
    def centro(t, y, tam, color=TINTA):
        f = fuente(tam)
        while d.textlength(t, font=f) > w - 110 and f.size > 34:
            f = fuente(f.size - 4)
        d.text(((w - d.textlength(t, font=f)) / 2, y), t, font=f, fill=color)
    def fila(a, b, y, tam=66, color=TINTA):
        f = fuente(tam)
        d.text((70, y), a, font=f, fill=color)
        d.text((w - 70 - d.textlength(b, font=f), y), b, font=f, fill=color)
    dinero = lambda n: f"{moneda}{n:,.0f}"
    centro("LA CUENTA DEL TEPALCATE", 56, 74)
    d.line([60, 160, w - 60, 160], fill=TINTA, width=6)
    centro(concepto, 190, 58, (90, 60, 40))
    fila("De contado", dinero(contado), 320)
    fila("En abonos", dinero(abonos), 430)
    for x in range(60, w - 60, 36):
        d.line([x, 550, x + 20, 550], fill=TINTA, width=6)
    centro("PAGASTE DE MÁS", 590, 62, (200, 40, 40))
    centro(dinero(abonos - contado), 670, 170, (200, 40, 40))
    return im


# ---------------------------------------------------------------- invitados y objetos
INVITADOS = {
    "vendedor": dict(piel=(240, 200, 160), ropa=(200, 40, 40), pelo=(40, 30, 30)),
    "cobrador": dict(piel=(220, 180, 140), ropa=(90, 96, 110), pelo=(30, 30, 40)),
    "tia":      dict(piel=(235, 190, 150), ropa=(150, 70, 170), pelo=(90, 60, 40)),
    "mama":     dict(piel=(238, 196, 160), ropa=(60, 150, 130), pelo=(50, 30, 25)),
    "abuela":   dict(piel=(225, 190, 165), ropa=(116, 60, 150), pelo=(225, 225, 230)),
    "vecino":   dict(piel=(200, 150, 110), ropa=(230, 150, 40), pelo=(70, 70, 70)),
    "terco":   dict(piel=(200, 150, 110), ropa=(230, 150, 40), pelo=(70, 70, 70)),
}


@functools.lru_cache(maxsize=40)
def invitado(tipo="vendedor", alto=520, boca=False):
    """Personajes secundarios, mismo trazo que Tepalcate."""
    p = INVITADOS.get(tipo, INVITADOS["vendedor"])
    S = 2
    w, h = 360 * S, 560 * S
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    g = 8 * S
    for x in (135, 215):                                   # piernas
        d.line([x * S, 400 * S, x * S, 540 * S], fill=TINTA, width=16 * S)
        d.ellipse([(x - 26) * S, 520 * S, (x + 30) * S, 552 * S], fill=TINTA)
    d.rounded_rectangle([70 * S, 215 * S, 290 * S, 430 * S], radius=50 * S, fill=p["ropa"], outline=TINTA, width=g)
    if tipo == "vendedor":
        d.polygon([v * S for v in (165, 225, 195, 225, 188, 330, 180, 345, 172, 330)], fill=(250, 210, 60), outline=TINTA)
    elif tipo == "cobrador":
        d.rectangle([215 * S, 290 * S, 305 * S, 400 * S], fill=(255, 250, 235), outline=TINTA, width=5 * S)
        for y in (315, 340, 365):
            d.line([228 * S, y * S, 292 * S, y * S], fill=TINTA, width=4 * S)
    else:
        d.rectangle([110 * S, 300 * S, 250 * S, 430 * S], fill=(255, 240, 245), outline=TINTA, width=5 * S)
    d.ellipse([75 * S, 40 * S, 285 * S, 240 * S], fill=p["piel"], outline=TINTA, width=g)   # cabeza
    if tipo == "cobrador":
        d.rectangle([60 * S, 62 * S, 300 * S, 84 * S], fill=p["pelo"])
        d.rounded_rectangle([100 * S, 6 * S, 260 * S, 76 * S], radius=14 * S, fill=p["pelo"])
    elif tipo == "tia":
        d.ellipse([140 * S, 0, 220 * S, 70 * S], fill=p["pelo"], outline=TINTA, width=5 * S)
        d.chord([75 * S, 40 * S, 285 * S, 200 * S], 180, 360, fill=p["pelo"])
    else:
        d.chord([75 * S, 40 * S, 285 * S, 190 * S], 190, 350, fill=p["pelo"])
    for x in (140, 220):
        d.ellipse([(x - 13) * S, 118 * S, (x + 13) * S, 148 * S], fill=TINTA)
    if tipo == "cobrador":
        d.line([125 * S, 100 * S, 160 * S, 110 * S], fill=TINTA, width=7 * S)
        d.line([235 * S, 100 * S, 200 * S, 110 * S], fill=TINTA, width=7 * S)
        d.arc([145 * S, 180 * S, 215 * S, 215 * S], 200, 340, fill=TINTA, width=7 * S)
    elif boca:
        d.chord([135 * S, 150 * S, 225 * S, 220 * S], 0, 180, fill=TINTA)
    else:
        d.arc([135 * S, 150 * S, 225 * S, 210 * S], 15, 165, fill=TINTA, width=8 * S)
    return im.resize((int(alto * 360 / 560), alto), Image.LANCZOS)


@functools.lru_cache(maxsize=60)
def objeto(nombre, tam=100):
    """Dibujos pequeños: billete, moneda, pantalla, hoja."""
    S = 2
    if nombre == "billete":
        w, h = 120, 58
        im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle([2, 2, w * S - 3, h * S - 3], radius=10 * S, fill=(120, 190, 110), outline=(30, 80, 40), width=4 * S)
        d.ellipse([(w / 2 - 18) * S, (h / 2 - 18) * S, (w / 2 + 18) * S, (h / 2 + 18) * S], fill=(200, 235, 190), outline=(30, 80, 40), width=3 * S)
        d.text(((w / 2 - 8) * S, (h / 2 - 19) * S), "$", font=fuente(30 * S), fill=(30, 80, 40))
    elif nombre == "moneda":
        w = h = 64
        im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.ellipse([2, 2, w * S - 3, h * S - 3], fill=(250, 200, 50), outline=(130, 90, 10), width=5 * S)
        d.text((21 * S, 9 * S), "$", font=fuente(38 * S), fill=(130, 90, 10))
    elif nombre == "pantalla":
        w, h = 420, 300
        im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle([4, 4, w * S - 5, 240 * S], radius=14 * S, fill=(30, 34, 46), outline=TINTA, width=6 * S)
        d.rectangle([22 * S, 22 * S, (w - 22) * S, 218 * S], fill=(90, 170, 240))
        d.polygon([v * S for v in (40, 218, 150, 90, 230, 170, 290, 120, 380, 218)], fill=(70, 150, 90))
        d.ellipse([300 * S, 44 * S, 350 * S, 94 * S], fill=(255, 225, 90))
        d.rectangle([(w / 2 - 16) * S, 240 * S, (w / 2 + 16) * S, 272 * S], fill=TINTA)
        d.rounded_rectangle([(w / 2 - 90) * S, 270 * S, (w / 2 + 90) * S, 292 * S], radius=8 * S, fill=TINTA)
    else:  # hoja
        w, h = 70, 80
        im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rectangle([2, 2, w * S - 3, h * S - 3], fill=(255, 253, 245), outline=TINTA, width=3 * S)
        for y in (20, 38, 56):
            d.line([10 * S, y * S, 58 * S, y * S], fill=(170, 170, 180), width=3 * S)
    k = tam / 100
    return im.resize((max(2, int(w * k)), max(2, int(h * k))), Image.LANCZOS)


def cartel(texto, tam=150, ancho_max=820, color=(200, 40, 40), fondo=(255, 250, 235)):
    """Cartel con texto (cifras, contador, cuenta)."""
    f = fuente(tam)
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    while tmp.textlength(texto, font=f) > ancho_max and f.size > 60:
        f = fuente(f.size - 8)
    tw = int(tmp.textlength(texto, font=f))
    im = Image.new("RGBA", (tw + 120, f.size + 110), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([6, 6, tw + 114, f.size + 104], radius=36, fill=fondo, outline=TINTA, width=10)
    d.text((60, 34), texto, font=f, fill=color)
    return im


def icono(cosa, texto="", tam=320, sello=""):
    """Dibujo 2D de una cosa de la biblioteca (los dibujos viven en cosas2d.py)."""
    if cosa == "television":
        return objeto("pantalla", int(tam * 0.36))
    if cosa in cosas2d.DIBUJOS:
        return cosas2d.dibujar(cosa, str(texto)[:11], tam, TINTA, fuente, sello)
    return _reloj(texto, tam)


@functools.lru_cache(maxsize=12)
def _reloj(texto="", tam=320):
    S = 2
    w = h = tam * S
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([8, 8, w - 8, h - 8], fill=(250, 248, 240), outline=(200, 40, 40), width=18 * S)
    n = "".join(ch for ch in str(texto) if ch.isdigit()) or "7"
    a = math.radians(int(n) % 12 * 30)
    c = w / 2
    d.line([c, c, c + 0.28 * w * math.sin(a), c - 0.28 * w * math.cos(a)], fill=TINTA, width=14 * S)
    d.line([c, c, c, c - 0.38 * w], fill=TINTA, width=8 * S)
    for k in range(12):
        b = math.radians(k * 30)
        d.text((c + 0.4 * w * math.sin(b), c - 0.4 * w * math.cos(b)), str(k or 12), font=fuente(26 * S), fill=TINTA, anchor="mm")
    return im.resize((tam, tam), Image.LANCZOS)
