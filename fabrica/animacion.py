"""Motor de animación: dibuja el video cuadro por cuadro.

Cada cuadro se calcula solo con el plan y el tiempo, así se puede repartir
entre varios núcleos. Aquí viven: el director (decide dónde se para Tepalcate,
cómo entra, qué hace con los brazos y cómo se mueve la cámara), los objetos
animados, los invitados, la vida de los escenarios, las transiciones y los
efectos de sonido."""
import functools
import math, multiprocessing, subprocess, wave
from . import encuadre
from . import tomas as tomas_mod
from pathlib import Path
import numpy as np
from PIL import Image, ImageChops, ImageDraw
from . import dibujo

FPS = 30
AN, AL = 1080, 1920
PISO = 960
RAIZ = Path(__file__).resolve().parent.parent
RECORTE = (108, 192, 1188, 2112)
ZONA = (500, 1410)            # centro de la zona de objetos, debajo de los subtítulos

# nombre: (centro x, pies y, tamaño, inclinación)
POSICIONES = {
    "centro":    (540, 1050, 640, 0),
    "izquierda": (300, 1050, 540, 0),
    "derecha":   (780, 1050, 540, 0),
    "cerca":     (540, 1062, 840, 0),
    "lejos_izq": (300, 1010, 390, 0),
    "lejos_der": (770, 1010, 390, 0),
    "asomado":   (130, 1056, 680, 9),
    "ticket":    (300, 1600, 440, 0),
}
CICLO = ["centro", "izquierda", "cerca", "derecha", "lejos_izq", "centro", "derecha", "cerca", "izquierda", "lejos_der"]
ENTRADAS = ["brincar", "caminar_izq", "caminar_der", "caer", "asomar", "ninguna"]
CAMARAS = ["acercar", "alejar", "paneo"]
OBJETOS = ["pantalla", "billetes_salen", "monedas_entran", "monedas_caen"]

# manos en el espacio de 900 del dibujo de Tepalcate: (izquierda, derecha, codos abiertos)
POSES = {
    "abajo":          ((95, 735), (805, 735), 0),
    "senalar_arriba": ((95, 735), (905, 330), 0),
    "senalar_abajo":  ((95, 735), (900, 850), 0),
    "arriba":         ((5, 345), (895, 345), 0),
    "cadera":         ((180, 705), (720, 705), 1),
    "tapar_ojos":     ((335, 470), (565, 470), 1),
    "calculadora":    ((95, 735), (850, 585), 0),
    "pensar":         ((95, 735), (585, 700), 1),
    "cargar":         ((150, 250), (750, 250), 0),
}


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def suave(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def rebote(x):
    x = clamp(x)
    c = 1.9
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def lerp(a, b, x):
    return a + (b - a) * x


def _azar(a, b):
    return ((a * 7919 + b * 104729 + 13) * 2654435761 % 4294967296) / 4294967296


def _dinero(n):
    return f"{n:,.0f}"


# ------------------------------------------------------------------ director
ACCION = ("objeto", "invitado", "contador", "cuenta", "calendario", "cifra", "hormigas")


def _completar_accion(escenas, meta=0.65):
    """Si el guion trae pocas escenas con algo animado, el director agrega
    invitados y objetos hasta que al menos 65% de las escenas tengan acción."""
    esc = [dict(e) for e in escenas]
    con = lambda e: any(e.get(x) for x in ACCION) or e.get("bloque") == "ticket"
    faltan = int(len(esc) * meta + 0.999) - sum(1 for e in esc if con(e))
    if faltan <= 0:
        return esc
    invitados, k = ["tia", "vendedor", "cobrador"], 0
    libres = [i for i, e in enumerate(esc) if not con(e)]
    # primero las que quedan entre dos escenas con acción no, sino las más aisladas: se reparte parejo
    paso = max(1.0, len(libres) / faltan)
    elegidas = sorted({libres[min(len(libres) - 1, int(j * paso))] for j in range(faltan)})
    for i in [x for x in libres if x not in elegidas]:
        if len(elegidas) >= faltan:
            break
        elegidas.append(i)
    for i in sorted(elegidas):
        e = esc[i]
        vecino = (i > 0 and esc[i - 1].get("invitado")) or (i + 1 < len(esc) and esc[i + 1].get("invitado"))
        if e.get("brazos") == "cargar":
            e["objeto"] = "pantalla"
        elif e.get("expresion") in ("risa", "satisfecho"):
            e["objeto"] = "monedas_caen"
        elif vecino or i == 0:
            e["objeto"] = "monedas_entran" if e.get("expresion") == "sorpresa" else "pantalla"
        else:
            e["invitado"] = invitados[k % 3]
            k += 1
    return esc


def dirigir(guion):
    """Completa cada escena con lo que el guion no diga: posición, entrada,
    brazos y cámara. Garantiza que Tepalcate nunca repita lugar en dos escenas seguidas."""
    out, prev = [], None
    k_ciclo = k_ent = 0
    for i, e0 in enumerate(_completar_accion(guion["escenas"])):
        e = dict(e0)
        b = e["bloque"]
        e["escenario"] = e.get("escenario") or "tienda"
        if e["escenario"] not in dibujo.PALETAS:
            e["escenario"] = "tienda"
        if e.get("invitado") not in dibujo.INVITADOS:
            e["invitado"] = None
        if e.get("objeto") not in OBJETOS:
            e["objeto"] = None
        if b == "firma" and not e["objeto"]:
            e["objeto"] = "monedas_caen"
        e["corte"] = prev is not None and prev["escenario"] != e["escenario"]
        e["fondo_letrero"] = "" if b in ("ticket",) else e.get("letrero", "")
        mismo_invitado = bool(prev and e["invitado"] and prev.get("invitado") == e["invitado"] and not e["corte"])
        e["invitado_sigue"] = mismo_invitado
        anterior = prev["posicion"] if prev else None
        # posición
        pos = e.get("posicion") if e.get("posicion") in POSICIONES else None
        if b == "ticket":
            pos = "ticket"
        elif e["invitado"]:
            lado = "der" if (mismo_invitado and prev["posicion"] in ("derecha", "lejos_der")) else "izq"
            if not mismo_invitado and anterior in ("izquierda", "lejos_izq"):
                lado = "der"
            pos = {"izq": "izquierda", "der": "derecha"}[lado]
            if pos == anterior:
                pos = "lejos_" + lado
        elif pos is None or pos == anterior:
            for _ in range(len(CICLO)):
                pos = CICLO[k_ciclo % len(CICLO)]
                k_ciclo += 1
                if pos != anterior:
                    break
        if b == "firma":
            pos = "cerca" if anterior != "cerca" else "centro"
        e["posicion"] = pos
        e["pos"] = POSICIONES[pos]
        e["pos_prev"] = prev["pos"] if (prev and not e["corte"]) else None
        # entrada
        ent = e.get("entrada") if e.get("entrada") in ENTRADAS else None
        if ent is None or (ent == "brincar" and e["pos_prev"] is None):
            if pos == "asomado":
                ent = "asomar"
            elif e["pos_prev"] is not None:
                ent = "brincar"
            elif i == 0:
                ent = "caer"
            else:
                cerca_de = "caminar_izq" if e["pos"][0] <= 540 else "caminar_der"
                otro = "caminar_der" if cerca_de == "caminar_izq" else "caminar_izq"
                ent = [cerca_de, "caer", otro if pos in ("centro", "cerca") else cerca_de, "caer"][k_ent % 4]
                k_ent += 1
        e["entrada"] = ent
        # brazos
        expr = e.get("expresion", "desconfiado")
        hay_dato = any(e.get(x) for x in ("cifra", "contador", "calendario"))
        br = e.get("brazos") if e.get("brazos") in POSES else None
        if br is None:
            if b == "ticket":
                br = "senalar_arriba"
            elif e.get("cuenta"):
                br = "calculadora"
            elif e["objeto"] == "monedas_entran":
                br = "arriba"
            elif expr == "susto":
                br = "tapar_ojos" if not hay_dato else "arriba"
            elif hay_dato or e["objeto"] == "pantalla":
                br = "senalar_abajo"
            elif expr == "enojo":
                br = "cadera"
            elif expr == "risa":
                br = "arriba"
            elif e["corte"] and e["fondo_letrero"]:
                br = "senalar_arriba"
            elif expr == "satisfecho":
                br = "cadera"
            else:
                br = ["pensar", "abajo", "senalar_arriba"][i % 3]
        e["brazos"] = br
        e["brazos_prev"] = prev["brazos"] if (prev and not e["corte"]) else "abajo"
        e["camara"] = e.get("camara") if e.get("camara") in CAMARAS else CAMARAS[i % 3]
        # hacia dónde mira
        if e["invitado"]:
            e["mira"] = (16 if e["pos"][0] < 540 else -30, 0)
        elif br == "senalar_arriba" and b != "ticket":
            e["mira"] = (0, -14)
        elif hay_dato or e.get("cuenta") or e["objeto"] == "pantalla":
            e["mira"] = (0, 16)
        else:
            e["mira"] = (0, 0)
        e["expresion"] = expr
        out.append(e)
        prev = e
    return out


def planear(guion, linea, ajustes):
    """Une al director con los tiempos de la voz y calcula los efectos de sonido."""
    notas = tomas_mod.dirigir_tomas(guion)        # cada frase con su lista de tomas
    tema = tomas_mod.objeto_del_tema(guion)
    esc = dirigir(guion)
    for e in esc:
        e["tema"] = tema                          # lo que Tepalcate carga o enseña es lo del video, no siempre una tele
        if not tema and e["brazos"] == "cargar":
            e["brazos"] = "cadera"
        if not tema and e["objeto"] == "pantalla":
            e["objeto"] = "monedas_caen"
    cif = ajustes.get("cifras", {})
    seg = float(cif.get("segundos_de_conteo", 1.1))      # el conteo acaba pronto para que el número final se lea
    cuadro = lambda t: round(t * FPS) / FPS
    sfx = []
    for i, e in enumerate(esc):
        e["ini"], e["fin"] = cuadro(linea[i]["inicio"]), cuadro(linea[i]["fin"])
        e["palabras"] = [(w["inicio"], w["fin"]) for w in linea[i]["palabras"]]
        dur = e["fin"] - e["ini"]
        e["dur"] = dur
        e["golpes"], e["temblores"] = [], []
        t0 = e["ini"]
        if e["corte"]:
            sfx.append((t0 - 0.12, "whoosh", 0.7))
        if e["entrada"] == "caer":
            e["temblores"].append((0.3, 16))
            sfx.append((t0 + 0.3, "golpe", 0.9))
        elif e["entrada"] == "brincar":
            sfx.append((t0 + 0.02, "salto", 0.35))
        if e["invitado"] and not e["invitado_sigue"]:
            sfx.append((t0 + 0.2, "pop", 0.5))
        if e["expresion"] == "enojo":
            e["temblores"].append((0.45, 9))
        if e["bloque"] == "ticket" and guion.get("ticket"):
            e["t_imprime"] = (0.15, min(1.6, max(0.6, dur - 0.7)))
            a, b = e["t_imprime"]
            sfx += [(t0 + a + k * 0.07, "tic", 0.35) for k in range(int((b - a) / 0.07))]
            sfx.append((t0 + b, "caja", 0.9))
            e["golpes"].append(b)
        elif e.get("contador"):
            c = e["contador"]
            e["t_cuenta"] = (0.25, min(seg, max(0.6, dur - 1.3)))
            a, b = e["t_cuenta"]
            sfx += [(t0 + a + k * 0.06, "tic", 0.3) for k in range(int((b - a) / 0.06))]
            sfx.append((t0 + b, "caja", 0.8))
            e["golpes"].append(b)
        elif e.get("cuenta"):
            e["t_cuenta"] = (0.2, min(seg, max(0.6, dur - 1.3)))
            a, b = e["t_cuenta"]
            n = len(e["cuenta"])
            sfx += [(t0 + a + k * (b - a) / n, "tic", 0.4) for k in range(n)]
            sfx.append((t0 + b, "ding", 0.6))
            e["golpes"].append(b)
        elif e.get("calendario"):
            e["t_cuenta"] = (0.2, min(seg + 0.1, max(0.6, dur - 1.3)))
            a, b = e["t_cuenta"]
            sfx += [(t0 + a + k * (b - a) / 8, "hoja", 0.5) for k in range(8)]
            sfx.append((t0 + b, "ding", 0.55))
            e["golpes"].append(b)
        elif e.get("cifra"):
            sfx.append((t0 + 0.3, "pop", 0.8))
            e["golpes"].append(0.34)
        ob = e["objeto"]
        if ob == "pantalla":
            sfx.append((t0 + 0.42, "golpe", 0.45))
        elif ob == "billetes_salen":
            sfx += [(t0 + 0.15 + j * 0.17, "hoja", 0.5) for j in range(int((dur - 0.3) / 0.17))]
        elif ob == "monedas_entran":
            sfx += [(t0 + 0.2 + j * 0.32 + 0.3, "moneda", 0.7) for j in range(int((dur - 0.5) / 0.32))]
        elif ob == "monedas_caen":
            sfx += [(t0 + 0.2 + j * 0.23, "moneda", 0.45) for j in range(int(dur / 0.23))]
    total = esc[-1]["fin"]
    tomas = tomas_mod.cronometrar(esc, linea, ajustes)
    escalada = [t for t in tomas if esc[t["escena"]].get("parte") == "escalada"]
    for j, t in enumerate(escalada):
        t["avance"] = j / max(1, len(escalada) - 1)           # el rojo gana pantalla conforme sube la tensión
    for j, t in enumerate(tomas):
        prev = tomas[j - 1] if j else None
        t["nivel"] = (prev["nivel"] + 1) if (prev and prev["cosa"] == t["cosa"] and t["cosa"].startswith("monton")) else 1
        t["invitado_sigue"] = bool(prev and prev["cosa"] == t["cosa"])
        son = tomas_mod.BIBLIOTECA.get(t["cosa"], ("", "", ""))[2]
        if son and t["plano"] in ("detalle", "medio", "al_ras", "desde_arriba") and not t.get("partida"):
            sfx.append((t["ini"] + 0.05, son, 0.55))
    rev = next((e for e in esc if e.get("parte") == "revelacion"), None)
    if rev:
        sfx.append((rev["ini"], "boom", 1.0))
    sfx.append((max(0.0, total - 0.45), "boom", 0.9))
    return {"escenas": esc, "total": total, "sfx": [s for s in sfx if 0 <= s[0] < total], "tomas": tomas, "notas_tomas": notas,
            "tema": tema, "ticket": guion.get("ticket"), "ajustes": ajustes.get("animacion", {}), "cifras": cif}


# ------------------------------------------------------------------ piezas en caché
@functools.lru_cache(maxsize=24)
def _fondo(tipo, letrero):
    im = dibujo.escenario(tipo, letrero)
    caja = im.info.get("letrero")
    im = im.crop(RECORTE)
    if caja:
        caja = (caja[0] - RECORTE[0], caja[1] - RECORTE[1], caja[2] - RECORTE[0], caja[3] - RECORTE[1])
    return im, caja


@functools.lru_cache(maxsize=40)
def _cochi(expr, tam, boca, parp, mirada, lentes, rot):
    im = dibujo.cochi(expr, tam, boca, parp, mirada, lentes)
    return im.rotate(-rot, resample=Image.BICUBIC, expand=False) if rot else im


@functools.lru_cache(maxsize=48)
def _brazos(tam, manos, codos):
    """Capa con los dos brazos. Se dibuja al doble y se reduce para que el trazo salga suave."""
    S = 2
    k = tam / 900 * S
    lado = int(1160 * k)
    im = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for n, (hombro, mano) in enumerate((((150, 615), manos[0]), ((750, 615), manos[1]))):
        sg = -1 if n == 0 else 1
        mx, my = (hombro[0] + mano[0]) / 2, (hombro[1] + mano[1]) / 2
        codo = (mx + sg * (150 if codos else 26), my + (40 if codos else 34))
        pts = [((x + 130) * k, (y + 130) * k) for x, y in (hombro, codo, mano)]
        for ancho, color in ((50, dibujo.TINTA), (30, dibujo.BARRO)):
            w = int(ancho * k)
            d.line(pts, fill=color, width=w, joint="curve")
            for x, y in pts[:2]:
                d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=color)
            r = (40 if ancho == 50 else 30) * k
            x, y = pts[2]
            d.ellipse([x - r, y - r, x + r, y + r], fill=color if ancho == 50 else dibujo.BARRO_SOMBRA)
    return im.resize((lado // S, lado // S), Image.LANCZOS)


@functools.lru_cache(maxsize=8)
def _sombra(ancho):
    S = 2
    im = Image.new("RGBA", (ancho * S, ancho // 5 * S), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse([0, 0, ancho * S - 1, ancho // 5 * S - 1], fill=(0, 0, 0, 70))
    return im.resize((ancho, ancho // 5), Image.LANCZOS)


@functools.lru_cache(maxsize=64)
def _giro(nombre, tam, ang):
    return dibujo.objeto(nombre, tam).rotate(ang, resample=Image.BICUBIC, expand=True)


@functools.lru_cache(maxsize=64)
def _cartel(texto, tam, ancho, color, giro):
    tinta, fondo = tomas_mod.COLOR_CIFRA.get(color, (dibujo.TINTA, (255, 250, 235)))
    im = dibujo.cartel(texto, tam, ancho, tinta, fondo)
    return im.rotate(giro, resample=Image.BICUBIC, expand=True) if giro else im


@functools.lru_cache(maxsize=64)
def _cuenta(texto, n):
    """Cartel con una operación que se escribe sola; el resultado sale en rojo."""
    f = dibujo.fuente(118)
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    while tmp.textlength(texto, font=f) > 800 and f.size > 56:
        f = dibujo.fuente(f.size - 6)
    tw = int(tmp.textlength(texto, font=f))
    im = Image.new("RGBA", (tw + 110, f.size + 100), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([5, 5, tw + 104, f.size + 94], radius=32, fill=(255, 250, 235), outline=dibujo.TINTA, width=10)
    corte = texto.find("=") + 1 if "=" in texto else len(texto)
    a, b = texto[:min(n, corte)], texto[corte:n]
    d.text((55, 30), a, font=f, fill=dibujo.TINTA)
    if b:
        d.text((55 + tmp.textlength(texto[:corte], font=f), 30), b, font=f, fill=(200, 40, 40))
    if n < len(texto) and n % 2 == 0:
        x = 55 + tmp.textlength(texto[:n], font=f) + 6
        d.rectangle([x, 36, x + 10, 30 + f.size], fill=dibujo.TINTA)
    return im


@functools.lru_cache(maxsize=4)
def _ticket(concepto, contado, abonos):
    return dibujo.ticket(concepto, contado, abonos).resize((640, 697), Image.LANCZOS)


def _pegar(im, sprite, cx, cy, escala=1.0):
    """Pega un dibujo centrado en (cx, cy)."""
    if escala <= 0.02:
        return
    if abs(escala - 1) > 0.01:
        sprite = sprite.resize((max(2, int(sprite.width * escala)), max(2, int(sprite.height * escala))), Image.BILINEAR)
    im.paste(sprite, (int(cx - sprite.width / 2), int(cy - sprite.height / 2)), sprite)


# ------------------------------------------------------------------ vida del escenario
def _ambiente(im, d, e, t, caja):
    tipo = e["escenario"]
    if tipo == "calle":
        for j in range(3):                                       # nubes
            x = (j * 430 + t * (22 + j * 9)) % (AN + 400) - 200
            y = 40 + j * 46
            for dx, dy, r in ((0, 0, 44), (50, -18, 52), (104, 0, 44), (52, 16, 46)):
                d.ellipse([x + dx - r, y + dy - r * .7, x + dx + r, y + dy + r * .7], fill=(255, 255, 255))
        x = (t * 300) % (AN + 1500) - 520                         # camión
        y = PISO + 14
        d.rounded_rectangle([x, y - 170, x + 440, y - 26], radius=26, fill=(240, 130, 40), outline=dibujo.TINTA, width=7)
        for vx in range(4):
            d.rounded_rectangle([x + 26 + vx * 100, y - 146, x + 106 + vx * 100, y - 88], radius=8, fill=(200, 232, 250), outline=dibujo.TINTA, width=4)
        d.rectangle([x, y - 70, x + 440, y - 58], fill=(255, 240, 200))
        for rx in (90, 350):
            d.ellipse([x + rx - 36, y - 62, x + rx + 36, y + 10], fill=dibujo.TINTA)
            d.ellipse([x + rx - 14, y - 40, x + rx + 14, y - 12], fill=(200, 200, 210))
    elif tipo == "noche":
        for j in range(26):                                      # estrellas y luciérnagas
            br = 0.5 + 0.5 * math.sin(t * (2 + _azar(j, 1) * 3) + j)
            x, y = _azar(j, 2) * AN, _azar(j, 3) * 70 + 6
            c = int(150 + 105 * br)
            r = 3 + 2 * br
            d.ellipse([x - r, y - r, x + r, y + r], fill=(c, c, int(c * .8)))
        for j in range(9):
            br = 0.5 + 0.5 * math.sin(t * 2.4 + j * 1.7)
            x = _azar(j, 5) * AN + 40 * math.sin(t * 0.6 + j)
            y = 1230 + _azar(j, 6) * 560 + 26 * math.cos(t * 0.8 + j * 2)
            r = 4 + 5 * br
            d.ellipse([x - r * 2, y - r * 2, x + r * 2, y + r * 2], fill=(80, 84, 70))
            d.ellipse([x - r, y - r, x + r, y + r], fill=(int(200 + 55 * br), int(210 + 40 * br), 90))
    elif tipo == "oficina":
        d.rectangle([676, 492, 1008, 704], fill=(230, 236, 246))  # gráfica viva del monitor
        for j in range(4):
            largo = (250 - j * 40) * (0.55 + 0.45 * math.sin(t * 2.6 + j * 1.3) ** 2)
            col = (200, 40, 40) if j == int(t * 1.5) % 4 else (60, 110, 210)
            d.rectangle([692, 513 + j * 48, 692 + largo, 536 + j * 48], fill=col)
    elif tipo == "banco":
        f = dibujo.fuente(64)
        pared = dibujo.PALETAS["banco"]["pared"]
        for j in range(6):                                       # porcentajes que suben
            u = (t * 0.22 + _azar(j, 7)) % 1
            x = 70 + _azar(j, 8) * 940
            y = 900 - u * 430
            m = math.sin(u * math.pi) * 0.55
            col = tuple(int(lerp(p, q, m)) for p, q in zip(pared, (24, 60, 120)))
            d.text((x, y), "%", font=f, fill=col)
    elif tipo == "casa":
        cx, cy, r = 800, 560, 78                                 # reloj que corre
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 253, 245), outline=dibujo.TINTA, width=8)
        for a, largo, w in ((t * 3.1, 58, 6), (t * 0.26, 40, 9)):
            d.line([cx, cy, cx + largo * math.sin(a), cy - largo * math.cos(a)], fill=dibujo.TINTA, width=w)
        d.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], fill=(200, 40, 40))
    elif tipo == "mercado":
        x = (t * 120) % (AN + 700) - 250                          # gente que pasa
        sp = dibujo.invitado("tia", 300, False)
        im.paste(sp, (int(x), int(PISO + 22 - 300 - abs(math.sin(t * 7)) * 8)), sp)
        x2 = AN + 200 - (t * 90 + 300) % (AN + 900)
        sp = dibujo.invitado("cobrador", 280, False)
        im.paste(sp, (int(x2), int(PISO + 12 - 280 - abs(math.sin(t * 6 + 1)) * 8)), sp)
    if tipo in ("tienda", "empeno") and not e["invitado"]:
        cx, cy = (905, 600) if tipo == "tienda" else (905, 520)   # estrella de oferta que late
        R = 92 + 8 * math.sin(t * 6)
        pts = []
        for k in range(24):
            a = t * 0.7 + k * math.pi / 12
            rr = R if k % 2 == 0 else R * 0.74
            pts += [cx + rr * math.cos(a), cy + rr * math.sin(a)]
        d.polygon(pts, fill=(255, 210, 30), outline=dibujo.TINTA)
        f = dibujo.fuente(40 if tipo == "tienda" else 80)
        txt = "OFERTA" if tipo == "tienda" else "%"
        d.text((cx - d.textlength(txt, font=f) / 2, cy - f.size * .62), txt, font=f, fill=(200, 40, 40))
    if caja:                                                     # focos del letrero
        x0, y0, x1, y1 = caja
        per = 2 * (x1 - x0 + y1 - y0)
        n = max(8, int(per / 62))
        fase = int(t * 7)
        for k in range(n):
            s = k * per / n
            if s < x1 - x0:
                x, y = x0 + s, y0
            elif s < x1 - x0 + y1 - y0:
                x, y = x1, y0 + s - (x1 - x0)
            elif s < 2 * (x1 - x0) + y1 - y0:
                x, y = x1 - (s - (x1 - x0) - (y1 - y0)), y1
            else:
                x, y = x0, y1 - (s - 2 * (x1 - x0) - (y1 - y0))
            on = (k + fase) % 3 == 0
            r = 11 if on else 8
            d.ellipse([x - r - 3, y - r - 3, x + r + 3, y + r + 3], fill=dibujo.TINTA)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 240, 150) if on else (190, 120, 40))


# ------------------------------------------------------------------ Tepalcate
def _estado_cochi(e, tl):
    """Dónde está Tepalcate en este instante: centro x, pies y, escala y altura del salto."""
    cx, pies, tam, rot = e["pos"]
    esc, aire = 1.0, 0.0
    ent = e["entrada"]
    k = clamp(tl / 0.42)
    if ent == "brincar" and e["pos_prev"]:
        px, pp, pt, _ = e["pos_prev"]
        s = suave(k)
        aire = math.sin(math.pi * k) * 170
        cx, pies, esc = lerp(px, cx, s), lerp(pp, pies, s), lerp(pt / tam, 1, s)
    elif ent == "caminar_izq":
        cx = lerp(-tam * 0.6, cx, suave(k))
        aire = abs(math.sin(k * math.pi * 3)) * 46 * (1 - k)
    elif ent == "caminar_der":
        cx = lerp(AN + tam * 0.6, cx, suave(k))
        aire = abs(math.sin(k * math.pi * 3)) * 46 * (1 - k)
    elif ent == "caer":
        if tl < 0.3:
            aire = 1500 * (1 - (tl / 0.3) ** 2)
        elif tl < 0.55:
            aire = math.sin((tl - 0.3) / 0.25 * math.pi) * 60
    elif ent == "asomar":
        cx = lerp(-tam * 0.6, cx, rebote(k))
    x_extra = 0.0
    if tl > 0.45:
        expr, u = e["expresion"], tl - 0.45
        if expr == "enojo":
            aire += abs(math.sin(u * math.pi * 3.2)) * 30
        elif expr == "susto":
            x_extra = 6 * math.sin(u * 80)
        elif expr == "risa":
            aire += abs(math.sin(u * math.pi * 4.5)) * 16
        else:
            aire += 5 + 5 * math.sin(u * 2 * math.pi * 1.2)
        if e["objeto"] == "monedas_entran":
            fase = ((u - 0.05) % 0.32) / 0.32                    # se hunde tantito con cada moneda
            if fase < 0.5:
                aire -= 14 * math.sin(fase * 2 * math.pi)
    return cx + x_extra, pies, tam, rot, esc, aire


def _dibujar_cochi(im, e, tl, t):
    cx, pies, tam, rot, esc, aire = _estado_cochi(e, tl)
    hablando = any(a <= t < b for a, b in e["palabras"])
    boca = (int(t * 11) % 2 == 0) if hablando else None
    parp = e["expresion"] != "risa" and (t % 2.9) < 0.12
    lentes = 0
    if e["expresion"] in ("susto", "sorpresa"):
        lentes = 9 * min(2, int(tl / 0.18))
    sp = _cochi(e["expresion"], tam, boca, parp, e["mira"], lentes, rot)
    T = tam * esc
    x0, y0 = cx - T / 2, pies - aire - 0.933 * T
    # sombra en el piso (se achica cuando salta)
    so = _sombra(int(tam * 0.74 / 2) * 2)
    _pegar(im, so, cx, pies + 4, esc * clamp(1 - aire / 700, 0.35, 1))
    # manos
    (li, ld, codos), (pi_, pd, _) = POSES[e["brazos"]], POSES[e["brazos_prev"]]
    s = suave(tl / 0.3) if tl < 0.3 else 1.0
    mi = [lerp(pi_[0], li[0], s), lerp(pi_[1], li[1], s)]
    md = [lerp(pd[0], ld[0], s), lerp(pd[1], ld[1], s)]
    br = e["brazos"]
    if br.startswith("senalar"):
        o = 14 * math.sin(tl * 9)
        md[0] += o * 0.5
        md[1] += -o if br == "senalar_arriba" else o
    elif br == "arriba":
        o = 16 * math.sin(tl * 10)
        mi[0] -= o; md[0] += o
    elif br == "calculadora":
        md[1] += 7 * math.sin(tl * 26)
    espejo = cx > 600 and br in ("senalar_arriba", "senalar_abajo", "calculadora", "pensar") and not e["invitado"]
    if e["invitado"] and br in ("senalar_arriba", "senalar_abajo", "pensar"):
        espejo = cx > 540
    if espejo:
        mi, md = [900 - md[0], md[1]], [900 - mi[0], mi[1]]
    manos = ((int(mi[0]), int(mi[1])), (int(md[0]), int(md[1])))
    k = T / 900
    if br == "cargar":
        tv = dibujo.icono(e.get("tema") or "television", "", int(300 * tam / 640))
        _pegar(im, tv, cx, y0 + 150 * k, esc)
    if esc != 1:
        sp = sp.resize((int(T), int(T)), Image.BILINEAR)
    im.paste(sp, (int(x0), int(y0)), sp)
    capa = _brazos(tam, manos, codos)
    if esc != 1:
        capa = capa.resize((max(2, int(capa.width * esc)), max(2, int(capa.height * esc))), Image.BILINEAR)
    im.paste(capa, (int(x0 - 130 * k), int(y0 - 130 * k)), capa)
    if br == "calculadora":
        mano = manos[0] if espejo else manos[1]
        _pegar(im, dibujo.objeto("calculadora", int(150 * tam / 640)), x0 + mano[0] * k, y0 + (mano[1] - 60) * k, esc)
    return dict(cx=cx, x0=x0, y0=y0, k=k, ranura=(x0 + 450 * k, y0 + 302 * k))


def _invitado(im, e, tl, t):
    lado_der = e["pos"][0] < 540
    gx = 815 if lado_der else 265
    if not e["invitado_sigue"]:
        gx = lerp(AN + 220 if lado_der else -220, gx, rebote(tl / 0.38))
    habla = e["invitado"] != "cobrador" and int(t * 6) % 2 == 0
    sp = dibujo.invitado(e["invitado"], 540, habla)
    y = 1052 - 540 - abs(math.sin(t * 5)) * 7
    _pegar(im, _sombra(260), gx, 1054)
    im.paste(sp, (int(gx - sp.width / 2), int(y)), sp)


# ------------------------------------------------------------------ objetos y cifras
def _antes_de_cochi(im, e, tl, c0):
    """Cosas que pasan detrás de Tepalcate (monedas que entran a la ranura)."""
    if e["objeto"] == "monedas_entran":
        cx, pies, tam, _, _, _ = _estado_cochi(e, 99)
        sx, sy = cx, pies - 0.933 * tam + 302 * tam / 900
        j = 0
        while 0.2 + j * 0.32 < e["dur"]:
            u = (tl - 0.2 - j * 0.32) / 0.3
            if 0 <= u < 1:
                x = sx + (_azar(j, 3) - 0.5) * 240 * (1 - u)
                _pegar(im, _giro("moneda", 130, int(u * 6) * 30), x, lerp(sy - 760, sy + 20, u * u))
            j += 1


def _objetos(im, d, e, tl, c, plan):
    dur = e["dur"]
    zx, zy = ZONA
    ob = e["objeto"]
    hay_cartel = bool(e.get("cifra") or e.get("contador") or e.get("cuenta") or e.get("calendario"))
    if e["bloque"] == "ticket" and plan["ticket"]:
        tk = plan["ticket"]
        img = _ticket(tk["concepto"], tk["contado"], tk["abonos"])
        a, b = e["t_imprime"]
        h = int(img.height * clamp((tl - a) / (b - a)))
        d.rounded_rectangle([180, 236, 900, 284], radius=20, fill=(50, 52, 64), outline=dibujo.TINTA, width=7)
        d.rectangle([214, 256, 866, 268], fill=(16, 16, 22))
        if h > 2:
            parte = img.crop((0, 0, img.width, h))
            im.paste(parte, (220, 266), parte)
        return
    if ob == "pantalla" and e["brazos"] != "cargar":
        sp = dibujo.icono(e.get("tema") or "television", "", 240 if hay_cartel else 330)
        x = lerp(-300, 250 if hay_cartel else zx, rebote((tl - 0.1) / 0.4))
        _pegar(im, sp, x, zy + 6 * math.sin(tl * 5) * clamp(1 - tl))
    if e.get("calendario"):
        a, b = e["t_cuenta"]
        N = int(e["calendario"])
        k = suave((tl - a) / (b - a))
        n = max(1, int(round(1 + (N - 1) * k)))
        dice = (str(e.get("cifra") or "") + " " + e.get("texto", "")).lower()
        base = dibujo.calendario_base("QUINCENA" if "quincena" in dice else "MES" if " mes" in dice and "semana" not in dice else "SEMANA")
        zy += 35                                  # más abajo que las cifras: es alto y chocaba con el subtítulo
        s = rebote(tl / 0.25) * (1 + 0.14 * clamp(1 - (tl - b) / 0.2) * (tl >= b))
        _pegar(im, base, zx, zy, 1.25 * s)
        if s > 0.9:
            f = dibujo.fuente(170)
            txt = str(n)
            d.text((zx - d.textlength(txt, font=f) / 2, zy - 52), txt, font=f, fill=(200, 40, 40) if tl >= b else dibujo.TINTA)
        for j in range(8):
            u = (tl - a - j * (b - a) / 8) / 0.5
            if 0 <= u < 1:
                sg = 1 if j % 2 else -1
                _pegar(im, _giro("hoja", 150, int(u * 8) * 30 * sg), zx + sg * (120 + u * 330), zy - 40 - math.sin(u * math.pi) * 170 + u * 260)
    elif e.get("cartel_aparte"):
        pass                                      # el cartel lo pone fabrica/graficos.py
    elif e.get("contador"):
        cfg = e["contador"]
        a, b = e["t_cuenta"]
        k = suave((tl - a) / (b - a))
        v = lerp(float(cfg.get("desde", 0)), float(cfg.get("hasta", 0)), k)
        txt = f"{cfg.get('prefijo', '$')}{_dinero(v)}{cfg.get('sufijo', '')}"
        s = rebote(tl / 0.22) * (1 + 0.16 * clamp(1 - (tl - b) / 0.22) * (tl >= b))
        _pegar(im, _cartel(txt, 150, 800, tomas_mod.color_cifra(e, tl >= b), 0), zx, zy, s)
    elif e.get("cuenta"):
        a, b = e["t_cuenta"]
        txt = e["cuenta"]
        n = int(len(txt) * clamp((tl - a) / (b - a)))
        s = rebote(tl / 0.22) * (1 + 0.12 * clamp(1 - (tl - b) / 0.22) * (tl >= b))
        _pegar(im, _cuenta(txt, n), zx, zy, s)
    elif e.get("cifra"):
        s = rebote((tl - 0.3) / 0.24)
        if tl >= 0.3:
            con_tv = ob == "pantalla" and e["brazos"] != "cargar"
            sp = _cartel(e["cifra"], 112 if con_tv else 150, 500 if con_tv else 800, tomas_mod.color_cifra(e), 4)
            _pegar(im, sp, 680 if con_tv else zx, zy + 5 * math.sin(tl * 4), s)
    if ob == "billetes_salen":
        sx, sy = c["ranura"]
        j = 0
        while 0.15 + j * 0.17 < dur:
            u = (tl - 0.15 - j * 0.17) / 1.1
            if 0 <= u < 1:
                sg = 1 if j % 2 else -1
                vx = sg * (260 + _azar(j, 1) * 420)
                x = sx + vx * u
                y = sy - 620 * u + 900 * u * u - 40
                _pegar(im, _giro("billete", 150, (int(u * 10) * 30 * sg) % 360), x, y, clamp(u * 6))
            j += 1
    elif ob == "monedas_caen":
        for j in range(int(dur / 0.09) + 6):
            u = (tl + 0.5 - j * 0.09) / 1.5
            if 0 <= u < 1:
                x = 40 + _azar(j, 2) * 1000
                _pegar(im, _giro("moneda", 110 + int(_azar(j, 4) * 4) * 20, int(u * 8 + j) % 12 * 30), x, -80 + u * u * 2200)


# ------------------------------------------------------------------ cámara y cuadro
def _camara(im, e, tl, cochi_cx, fuerza):
    k = clamp(tl / e["dur"])
    modo = e["camara"]
    z = 1.045 + 0.085 * fuerza * (k if modo == "acercar" else (1 - k) if modo == "alejar" else 0.6)
    fx, fy = 540 + (cochi_cx - 540) * 0.22, 950.0
    if modo == "paneo":
        fx += lerp(-38, 38, k) * fuerza
    for tg in e["golpes"]:
        u = (tl - tg) / 0.32
        if 0 <= u < 1:
            z += 0.075 * fuerza * (1 - u) ** 2
    for tt, amp in e["temblores"]:
        u = (tl - tt) / 0.38
        if 0 <= u < 1:
            fx += amp * fuerza * (1 - u) * math.sin(tl * 95)
            fy += amp * fuerza * (1 - u) * math.cos(tl * 71)
    a = 1 / z
    c = clamp(fx - 540 / z, 0, AN - AN / z)
    f = clamp(fy - 960 / z, 0, AL - AL / z)
    return im.transform((AN, AL), Image.AFFINE, (a, 0, c, 0, a, f), Image.BILINEAR)


_PLAN = None


def _toma(p, t):
    tomas = p.get("tomas") or []
    if not tomas:
        return None, 0.0
    k = next((j for j, x in enumerate(tomas) if t < x["fin"] - 1e-6), len(tomas) - 1)
    return tomas[k], t - tomas[k]["ini"]


def _con_toma(e, tk):
    e = dict(e)
    e["expresion"] = tk.get("emocion") or e["expresion"]
    e["invitado"] = tk["cosa"] if tk["cosa"] in dibujo.INVITADOS else None
    e["invitado_sigue"] = bool(tk.get("invitado_sigue"))
    if tk["plano"] == "primer_plano" or (tk["plano"] == "detalle" and tk["cosa"] in ("cochi", "ojos", "lagrima", "ranura", "ticket")):
        e["entrada"] = None                       # en un acercamiento la cara ya está ahí: no entra desde fuera
    if tk["cosa"] != "cochi":
        e["objeto"] = None
        if tk["cosa"] == e.get("tema") and e["brazos"] == "cargar":
            e["brazos"] = "cadera"                # ya se ve a un lado: no lo carga al mismo tiempo
    cx, pies, tam, rot = e["pos"]
    borde = 0.26 * tam + MARGEN                   # que la cara nunca quede fuera del dibujo
    e["pos"] = (clamp(cx, borde, AN - borde), pies, tam, rot)
    e["brazos"], e["brazos_prev"] = (tomas_mod.brazos_en_toma(tk, b) for b in (e["brazos"], e["brazos_prev"]))
    return e


def _sprite_cosa(tk, cx):
    """El dibujo de la cosa de la toma y dónde va (o None si la toma no lleva cosa)."""
    cosa = tk["cosa"]
    if cosa in ("cochi", "ojos", "lagrima", "ranura", "ticket", "hormigas") or cosa in dibujo.INVITADOS:
        return None
    if cosa == "television":
        sp = dibujo.icono(cosa, "", 305)
    elif cosa == "calculadora":
        sp = dibujo.objeto("calculadora", 210)
    else:
        sp = dibujo.icono(cosa, str(tk.get("texto", "")), 330 if cosa.startswith("monton") else 300)
    if cosa == "pezuna":
        return sp, clamp(cx + 140, 260, AN - 260), 1000        # completa aunque el personaje venga entrando
    return sp, 830 if cx < 540 else 250, 880


def _caja_invitado(tk, e):
    """El invitado también es lo que se enseña: su cara de cerca, o completo en planos abiertos."""
    if tk["cosa"] not in dibujo.INVITADOS:
        return None
    gx = 815 if e["pos"][0] < 540 else 265
    return (gx - 150, 505, gx + 150, 760 if tk["plano"] in ("detalle", "hombro") else 1055)


def _cosa_2d(im, tk, tlt, c):
    q = _sprite_cosa(tk, c["cx"])
    if not q:
        return None
    sp, x, y = q
    _pegar(im, sp, x, y + 8 * math.sin(tlt * 4), rebote(tlt / 0.3))
    b = sp.getbbox()
    x0, y0 = x - sp.width / 2, y - sp.height / 2
    return (x0 + b[0], y0 + b[1] - 8, x0 + b[2], y0 + b[3] + 8)


ZOOM_PLANO = {"general": 1.0, "medio": 1.2, "primer_plano": 2.1, "detalle": 2.2, "desde_arriba": 1.15, "al_ras": 1.45,
              "hombro": 1.6, "desde_atras": 1.3}
MARGEN = 45                     # lo importante queda por lo menos a esta distancia de la orilla


def _caja_ojos(c):
    """Los lentes de Tepalcate completos (espacio de 900 del dibujo)."""
    k = c["k"]
    return (c["x0"] + 232 * k, c["y0"] + 345 * k, c["x0"] + 668 * k, c["y0"] + 565 * k)


def _a_pantalla(caja, enc):
    """Dónde queda en la pantalla una caja del dibujo después de mover la cámara."""
    z, ox, oy, giro = enc
    pts = [((x - ox) * z, (y - oy) * z) for x in (caja[0], caja[2]) for y in (caja[1], caja[3])]
    if giro:
        a = math.radians(giro)
        pts = [(540 + 1.25 * (math.cos(a) * (x - 540) + math.sin(a) * (y - 960)),
                960 + 1.25 * (math.cos(a) * (y - 960) - math.sin(a) * (x - 540))) for x, y in pts]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def _encuadre_2d(tk, tlt, c, caja):
    """En 2D los planos se imitan con encuadres: acercar a la cara, al objeto, desde abajo, etc.
    Devuelve zoom, esquina e inclinación. Lo que la toma enseña siempre cabe completo."""
    plano, mov = tk["plano"], tk["camara"]
    k = clamp(tlt / max(0.5, tk["fin"] - tk["ini"]))
    z = ZOOM_PLANO[plano]
    cx, cy = 540.0, 960.0
    ojos = _caja_ojos(c)
    cara = ((ojos[0] + ojos[2]) / 2, (ojos[1] + ojos[3]) / 2)
    centro = ((caja[0] + caja[2]) / 2, (caja[1] + caja[3]) / 2) if caja else None
    de_cara = plano == "primer_plano" or (plano == "detalle" and not caja)
    arriba = 0.0                                  # cuánto sube en la pantalla para dejar libre el lugar del subtítulo
    if de_cara:
        (cx, cy), arriba = cara, 0.12
    elif plano in ("detalle", "hombro") and caja:
        (cx, cy), arriba = centro, 0.14
    elif plano == "medio":
        cx = (c["cx"] + (centro[0] if centro else c["cx"])) / 2; cy = 900
    elif plano == "al_ras":
        cy = 1100
    elif plano == "desde_arriba":
        cy = 1000
    if mov == "acercar":
        z *= lerp(0.92, 1.08, suave(k))
    elif mov == "alejar":
        z *= lerp(1.08, 0.92, suave(k))
    elif mov in ("paneo_izq", "paneo_der"):
        cx += (1 if mov == "paneo_der" else -1) * lerp(-50, 50, k)
    giro = (6 if tk["n"] % 2 else -6) if (mov == "ladeada" or plano == "hombro") and not tk.get("sin_giro") else 0
    extra = 1.25 if giro else 1.0                 # inclinada lleva zoom para que no se vean bordes vacíos
    completas = [ojos] if de_cara or not caja else [caja]
    if completas and plano not in ("detalle", "hombro", "primer_plano"):
        completas.append(ojos)                    # en planos abiertos también cabe la cara de Tepalcate
    ancho = max(b[2] for b in completas) - min(b[0] for b in completas)
    z = min(z, (AN - 2 * MARGEN) / extra / ancho)  # si no cabe todo, se aleja
    z = max(1.0, z)                               # menos de 1 dejaría orillas negras
    cy += arriba * AL / z / extra
    lim = lambda v, tam: clamp(v - tam / 2 / z, 0, tam - tam / z)
    piso = 0.565 * AL if tk.get("con_cartel") else AL - MARGEN      # entre la cosa y la cifra cabe el subtítulo
    for _ in range(4):
        enc = (z, lim(cx, AN), lim(cy, AL), giro)
        cx, cy = enc[1] + 540 / z, enc[2] + 960 / z
        for caj in completas:
            x0, y0, x1, y1 = _a_pantalla(caj, enc)
            cx += (max(0, x1 - (AN - MARGEN)) - max(0, MARGEN - x0)) / z / extra
            cy += (max(0, y1 - piso) - max(0, MARGEN - y0)) / z / extra
    z, ox, oy, _ = enc
    if mov == "temblor":
        ox = clamp(ox + 9 * math.sin(tlt * 61), 0, AN - AN / z)
        oy = clamp(oy + 9 * math.cos(tlt * 47), 0, AL - AL / z)
    return z, ox, oy, giro


def _camara_toma_2d(im, enc):
    z, ox, oy, giro = enc
    out = im.transform((AN, AL), Image.AFFINE, (1 / z, 0, ox, 0, 1 / z, oy), Image.BILINEAR)
    if giro:
        out = out.rotate(giro, resample=Image.BILINEAR).transform((AN, AL), Image.AFFINE, (0.8, 0, 108, 0, 0.8, 192))
    return out


def _momento(p, t):
    """Escena, tiempo dentro de ella, toma y tiempo dentro de la toma."""
    esc = p["escenas"]
    i = next((k for k, e in enumerate(esc) if t < e["fin"] - 1e-6), len(esc) - 1)
    tk, tlt = _toma(p, t)
    e = _con_toma(esc[i], tk) if tk else esc[i]
    return i, e, max(0.0, t - esc[i]["ini"]), tk, tlt


def _lugar_cochi(e, tl):
    cx, pies, tam, _, esc, aire = _estado_cochi(e, tl)
    T = tam * esc
    return dict(cx=cx, x0=cx - T / 2, y0=pies - aire - 0.933 * T, k=T / 900)


@functools.lru_cache(maxsize=2)
def _carteles_2d(llave):
    """Cajas de las cifras y del ticket, que van encima de la cámara."""
    p = _PLAN_CAJAS[0]
    out = []
    for e in p["escenas"]:
        capa = Image.new("RGBA", (AN, AL), (0, 0, 0, 0))
        q = dict(e, objeto=None, cartel_aparte=False)
        _objetos(capa, ImageDraw.Draw(capa), q, max(0.0, e["dur"] - 0.02), None, p)
        out.append(capa.getchannel("A").getbbox())
    return out


_PLAN_CAJAS = [None]


def carteles_2d(plan):
    """Lugar (en pixeles) del cartel de cada escena, o None."""
    _PLAN_CAJAS[0] = plan
    _carteles_2d.cache_clear()
    return _carteles_2d(id(plan))


def cajas_2d(plan):
    """Revisa cada toma: dónde quedan textos, letrero y ojos. Si algo sale cortado por la cámara ladeada, la endereza."""
    out = _medir_cajas(plan)
    chuecas = [t for t, m in zip(plan.get("tomas") or [], out) if not t.get("sin_giro") and (t["camara"] == "ladeada" or t["plano"] == "hombro")
               and any(b["clase"] != "letrero" and encuadre.cortada(b["caja"]) for b in m["cajas"])]
    for t in chuecas:
        t["sin_giro"] = True
    return _medir_cajas(plan) if chuecas else out


def _medir_cajas(plan):
    """Revisa cada toma en 3 momentos. Apaga el letrero donde saldría cortado."""
    carteles = carteles_2d(plan)
    norma = lambda b: (b[0] / AN, b[1] / AL, b[2] / AN, b[3] / AL)
    out = []
    for tk in plan.get("tomas") or []:
        cajas, letreros = [], []
        tk["con_cartel"] = bool(carteles[tk["escena"]]) and plan["escenas"][tk["escena"]]["bloque"] != "ticket"
        dur = tk["fin"] - tk["ini"]
        cara = False
        for f in (min(0.4, 0.25 / dur), 0.5, 0.98):         # antes de un cuarto de segundo la cosa apenas viene saliendo
            i, e, tl, _, tlt = _momento(plan, tk["ini"] + f * dur + 1e-4)
            c = _lugar_cochi(e, tl)
            q = _sprite_cosa(tk, c["cx"])
            caja = None
            if q:
                sp, x, y = q
                b = sp.getbbox()
                caja = (x - sp.width / 2 + b[0], y - sp.height / 2 + b[1] - 8, x - sp.width / 2 + b[2], y - sp.height / 2 + b[3] + 8)
            inv = _caja_invitado(tk, e)
            enc = _encuadre_2d(tk, tlt, c, caja or inv)
            cara = tk["plano"] == "primer_plano" or (tk["plano"] == "detalle" and not caja and not inv)
            if caja and not (cara and encuadre.cortada(norma(_a_pantalla(caja, enc)))):
                clase = "texto" if tk["cosa"] in tomas_mod.CON_LETRAS else "cosa"
                cajas.append({"clase": clase, "caja": norma(_a_pantalla(caja, enc))})
            cajas.append({"clase": "ojos", "caja": norma(_a_pantalla(_caja_ojos(c), enc))})
            lc = _fondo(e["escenario"], e["fondo_letrero"])[1]
            if lc:
                letreros.append({"clase": "letrero", "caja": norma(_a_pantalla((lc[0] - 12, lc[1] - 12, lc[2] + 12, lc[3] + 12), enc))})
        i = tk["escena"]
        tapa = carteles[i] if plan["escenas"][i]["bloque"] == "ticket" else None     # el ticket se imprime encima del letrero
        tk["sin_letrero"] = bool(tk.get("tapa_letrero")) or any(encuadre.visible(x["caja"]) < 0.995 for x in letreros) or \
            bool(tapa and any(encuadre.encima(norma(tapa), x["caja"]) > 0 for x in letreros))
        if not tk["sin_letrero"]:
            cajas += letreros
        if carteles[i]:
            cajas.append({"clase": "texto", "caja": norma(carteles[i])})
        e = _con_toma(plan["escenas"][i], tk)
        out.append({"n": tk["n"], "ini": tk["ini"], "fin": tk["fin"], "cajas": cajas, "cara": cara,
                    "manos_en_ojos": e["brazos"] == "tapar_ojos"})
    return out


TINTE = {"calida_recuerdo": ((255, 170, 90), 0.22), "noche": ((20, 30, 90), 0.42), "tension": ((210, 20, 20), 0.3),
         "revelacion": ((255, 255, 255), 0.25)}


def _luz_2d(im, tk):
    if tk.get("luz") not in TINTE:
        return im
    color, fuerza = TINTE[tk["luz"]]
    if tk["luz"] == "tension":
        fuerza *= 0.6 + 0.6 * tk.get("avance", 0.5)
    return Image.blend(im, Image.new("RGB", im.size, color), fuerza)


def _cuadro(n):
    p = _PLAN
    t = n / FPS
    esc = p["escenas"]
    i = next((k for k, e in enumerate(esc) if t < e["fin"] - 1e-6), len(esc) - 1)
    e = esc[i]
    tl = max(0.0, t - e["ini"])
    conf = p["ajustes"]
    tk, tlt = _toma(p, t)
    if tk:
        e = _con_toma(e, tk)
    fondo, caja = _fondo(e["escenario"], "" if tk and tk.get("sin_letrero") else e["fondo_letrero"])
    im = fondo.copy()
    d = ImageDraw.Draw(im)
    if conf.get("ambiente", True):
        _ambiente(im, d, e, t, caja)
    if e["invitado"]:
        _invitado(im, e, tl, t)
    _antes_de_cochi(im, e, tl, None)
    c = _dibujar_cochi(im, e, tl, t)
    if tk:          # cifras, cuentas y ticket van encima de la cámara: siempre completos y fáciles de leer
        capa = Image.new("RGBA", (AN, AL), (0, 0, 0, 0))
        _objetos(capa, ImageDraw.Draw(capa), e, tl, c, p)
        q = _cosa_2d(im.copy() if tk["plano"] == "primer_plano" else im, tk, tlt, c)
        enc = _encuadre_2d(tk, tlt, c, q or _caja_invitado(tk, e))
        if q and tk["plano"] == "primer_plano" and not encuadre.cortada([v / m for v, m in zip(_a_pantalla(q, enc), (AN, AL) * 2)]):
            _cosa_2d(im, tk, tlt, c)              # en un acercamiento a la cara, la cosa solo sale si cabe completa
        im = _camara_toma_2d(im, enc)
        im = _luz_2d(im, tk)
        im.paste(capa, (0, 0), capa)
        return im.convert("RGB").tobytes()
    _objetos(im, d, e, tl, c, p)
    im = _camara(im, e, tl, c["cx"], float(conf.get("intensidad_camara", 1.0)))
    if conf.get("transiciones", True):                           # barrido rápido al cambiar de lugar
        N = 4
        dx = 0
        if e["corte"] and tl < N / FPS - 1e-6:
            dx = int(AN * 0.7 * (1 - suave((tl * FPS + 1) / (N + 1))))
        elif i + 1 < len(esc) and esc[i + 1]["corte"] and e["fin"] - t <= N / FPS + 1e-6:
            dx = -int(AN * 0.7 * suave(1 - ((e["fin"] - t) * FPS - 1) / (N + 1)))
        if dx:
            im = ImageChops.offset(im, dx, 0).resize((AN // 14, AL), Image.BILINEAR).resize((AN, AL), Image.BILINEAR)
    return im.tobytes()


def cuadro_suelto(plan, n):
    """Para revisar un cuadro sin armar todo el video."""
    global _PLAN
    _PLAN = plan
    return Image.frombytes("RGB", (AN, AL), _cuadro(n))


# ------------------------------------------------------------------ efectos de sonido
SR = 44100


def _sonido(nombre):
    def env(n, caida):
        return np.exp(-np.arange(n) / (SR * caida))
    def seno(f, dur, caida):
        n = int(SR * dur)
        return np.sin(2 * np.pi * f * np.arange(n) / SR) * env(n, caida)
    rng = np.random.default_rng(7)
    if nombre == "pop":
        n = int(SR * 0.09)
        f = np.linspace(380, 900, n)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.03)
    if nombre == "salto":
        n = int(SR * 0.16)
        f = np.linspace(260, 620, n)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.hanning(n) * 0.8
    if nombre == "ding":
        return 0.6 * seno(1568, 0.7, 0.16) + 0.4 * seno(2349, 0.7, 0.11)
    if nombre == "moneda":
        return 0.55 * seno(2093, 0.25, 0.05) + 0.45 * seno(3136, 0.25, 0.04)
    if nombre == "tic":
        return seno(1900, 0.02, 0.004) * 0.8
    if nombre == "golpe":
        n = int(SR * 0.3)
        f = np.linspace(120, 45, n)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.07) + 0.25 * rng.standard_normal(n) * env(n, 0.012)
    if nombre in ("whoosh", "hoja"):
        dur = 0.3 if nombre == "whoosh" else 0.11
        n = int(SR * dur)
        r = rng.standard_normal(n)
        r = np.convolve(r, np.ones(24 if nombre == "whoosh" else 8) / (24 if nombre == "whoosh" else 8), mode="same")
        return r * np.hanning(n) * (3.2 if nombre == "whoosh" else 1.8)
    if nombre == "caja":                                         # caja registradora
        a = np.concatenate([seno(1976, 0.09, 0.03), np.zeros(int(SR * 0.03)), seno(2637, 0.8, 0.2)])
        m = rng.standard_normal(int(SR * 0.12)) * env(int(SR * 0.12), 0.03) * 0.3
        a[:len(m)] += m
        return a
    if nombre == "tictac":
        a = np.zeros(int(SR * 1.0))
        for k in range(4):
            c = seno(2600 if k % 2 else 2100, 0.03, 0.006)
            a[int(k * 0.25 * SR):int(k * 0.25 * SR) + len(c)] += c
        return a * 0.9
    if nombre == "papel":
        n = int(SR * 0.25)
        r = rng.standard_normal(n)
        r = r - np.convolve(r, np.ones(6) / 6, mode="same")
        return r * np.hanning(n) * 0.9 * (0.6 + 0.4 * np.abs(np.sin(np.arange(n) / SR * 60)))
    if nombre == "notificacion":
        return np.concatenate([seno(1318, 0.12, 0.06), seno(1760, 0.35, 0.12)]) * 0.8
    if nombre == "llaves":
        a = np.zeros(int(SR * 0.5))
        for k in range(6):
            c = seno(3000 + 600 * azar_np(k), 0.15, 0.03) * 0.5
            i0 = int(k * 0.06 * SR)
            a[i0:i0 + len(c)] += c
        return a
    if nombre == "candado":
        n = int(SR * 0.12)
        return (seno(900, 0.12, 0.02) + 0.6 * rng.standard_normal(n) * env(n, 0.008)) * 0.9
    if nombre == "puerta":
        n = int(SR * 0.9)
        f = 220 + 80 * np.sin(np.arange(n) / SR * 7)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.hanning(n) * 0.25 + 0.1 * rng.standard_normal(n) * np.hanning(n)
    if nombre == "pasos":
        a = np.zeros(int(SR * 1.0))
        for k in range(4):
            m = int(SR * 0.08)
            c = np.convolve(rng.standard_normal(m), np.ones(30) / 30, mode="same") * env(m, 0.02) * 3
            i0 = int(k * 0.26 * SR)
            a[i0:i0 + m] += c
        return a
    if nombre == "gota":
        n = int(SR * 0.18)
        f = np.linspace(700, 1500, n)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.04) * 0.7
    if nombre == "boom":                                         # golpe grave de la revelación y del final
        n = int(SR * 1.6)
        f = np.linspace(70, 32, n)
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.45) * 1.4
                + 0.3 * np.convolve(rng.standard_normal(n), np.ones(60) / 60, mode="same") * env(n, 0.08))
    return np.zeros(10)


def azar_np(k):
    return (math.sin(k * 12.9898) * 43758.5453) % 1


def _nota(f, dur, ataque=0.4, caida=None):
    n = int(SR * dur)
    t = np.arange(n) / SR
    v = sum(np.sin(2 * np.pi * f * m * t) * a for m, a in ((1, 1), (2, 0.25), (3, 0.08)))
    envol = np.minimum(1, t / ataque) * np.minimum(1, (dur - t) / 0.6)
    if caida:
        envol *= np.exp(-t / caida)
    return v * np.clip(envol, 0, 1)


def _ambiente_audio(tipo, n, rng):
    """Ambiente de fondo por escenario, hecho con ruido filtrado (gratis, sin archivos)."""
    t = np.arange(n) / SR
    ruido = rng.standard_normal(n)
    grave = np.convolve(ruido, np.ones(200) / 200, mode="same") * 6
    if tipo == "noche":                                  # grillos
        chirp = np.sin(2 * np.pi * 4300 * t) * (np.sin(2 * np.pi * 28 * t) > 0.3) * (np.sin(2 * np.pi * 0.9 * t) > 0)
        return 0.25 * chirp + 0.5 * grave
    if tipo in ("calle",):                               # tráfico lejano
        return grave * (1 + 0.5 * np.sin(2 * np.pi * 0.07 * t)) * 1.2
    if tipo in ("tienda", "mercado", "banco", "empeno"):  # murmullo de gente
        medio = np.convolve(ruido, np.ones(12) / 12, mode="same") - np.convolve(ruido, np.ones(60) / 60, mode="same")
        return medio * 2.2 * (0.7 + 0.3 * np.sin(2 * np.pi * 0.3 * t)) + grave * 0.4
    return grave * 0.6 + 0.08 * np.sin(2 * np.pi * 60 * t)  # cuarto en silencio (casa, oficina)


def escribir_cama(plan, destino, ajustes):
    """Cama de sonido continua: música suave hecha por código + ambiente del escenario.
    Nunca hay silencio total; en la pausa dramática la música baja a la mitad."""
    son = ajustes.get("sonido", {})
    total = plan["total"] + 1.5
    n = int(SR * total)
    rng = np.random.default_rng(11)
    musica = np.zeros(n)
    # progresión menor tranquila (La m, Fa, Do, Sol) con arpegio lento, 76 pulsos por minuto
    acordes = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (261.63, 329.63, 392.0), (196.0, 246.94, 293.66)]
    compas = 60 / 76 * 4
    k = 0
    while k * compas < total:
        a = acordes[k % 4]
        i0 = int(k * compas * SR)
        pad = sum(_nota(f / 2, compas + 0.6, 0.8) for f in a) * 0.18
        musica[i0:i0 + len(pad)] += pad[:max(0, n - i0)]
        for j in range(8):
            f = a[j % 3] * (2 if j % 4 == 3 else 1)
            nota = _nota(f, 0.9, 0.01, 0.35) * 0.1
            i1 = i0 + int(j * compas / 8 * SR)
            musica[i1:i1 + len(nota)] += nota[:max(0, n - i1)]
        k += 1
    pausa = plan.get("pausa")
    if pausa:
        a, b = int(pausa[0] * SR), int(pausa[1] * SR)
        musica[a:b] *= 0.5
    amb = np.zeros(n)
    for e in plan["escenas"]:
        a, b = int(e["ini"] * SR), min(n, int((e["fin"] + 0.3) * SR))
        if b > a:
            amb[a:b] += _ambiente_audio(e["escenario"], b - a, rng)[: b - a] * np.hanning(b - a) ** 0.05
    mezcla = musica * float(son.get("volumen_musica", 0.5)) + amb * float(son.get("volumen_ambiente", 0.05))
    mezcla = np.clip(mezcla * 0.6, -1, 1)
    with wave.open(str(destino), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mezcla * 32767).astype(np.int16).tobytes())
    return destino


def escribir_sfx(plan, destino, volumen=0.6):
    pista = np.zeros(int(SR * (plan["total"] + 1.5)))
    banco = {}
    for t, nombre, vol in plan["sfx"]:
        s = banco.setdefault(nombre, _sonido(nombre))
        a = int(t * SR)
        b = min(len(pista), a + len(s))
        if b > a >= 0:
            pista[a:b] += s[:b - a] * vol
    pista = np.clip(pista * volumen * 0.5, -1, 1)
    with wave.open(str(destino), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((pista * 32767).astype(np.int16).tobytes())
    return destino


# ------------------------------------------------------------------ video
def _iniciar(plan):
    global _PLAN
    _PLAN = plan


def _barrido(plan, n):
    """Desplazamiento del barrido rápido entre escenarios para el cuadro n (0 = sin barrido)."""
    t = n / FPS
    esc = plan["escenas"]
    i = next((k for k, e in enumerate(esc) if t < e["fin"] - 1e-6), len(esc) - 1)
    e = esc[i]
    tl = t - e["ini"]
    N = 4
    if e["corte"] and tl < N / FPS - 1e-6:
        return int(AN * 0.7 * (1 - suave((tl * FPS + 1) / (N + 1))))
    if i + 1 < len(esc) and esc[i + 1]["corte"] and e["fin"] - t <= N / FPS + 1e-6:
        return -int(AN * 0.7 * suave(1 - ((e["fin"] - t) * FPS - 1) / (N + 1)))
    return 0


def cuadros_3d(plan, carpeta_cuadros, fps3d):
    """Lee los cuadros que dibujó Blender, los sube a 1080x1920 y les pone el barrido entre escenarios."""
    total = round(plan["total"] * FPS)
    n3 = round(plan["total"] * fps3d)
    ultimo, im = -1, None
    for n in range(total):
        k = min(n3 - 1, int(n / FPS * fps3d + 1e-6))
        if k != ultimo:
            im = Image.open(Path(carpeta_cuadros) / f"{k:05d}.png").convert("RGB").resize((AN, AL), Image.LANCZOS)
            ultimo = k
        dx = _barrido(plan, n) if plan["ajustes"].get("transiciones", True) else 0
        if dx:
            yield ImageChops.offset(im, dx, 0).resize((AN // 14, AL), Image.BILINEAR).resize((AN, AL), Image.BILINEAR).tobytes()
        else:
            yield im.tobytes()


def filmar(plan, voz, ass, ajustes, destino, carpeta, cuadros=None, graficos=None):
    """Entrega los cuadros a ffmpeg junto con voz, efectos, música y subtítulos.
    Sin "cuadros" dibuja el video 2D; con "cuadros" usa los que ya dibujó el motor 3D."""
    carpeta = Path(carpeta)
    total = round(plan["total"] * FPS)
    fx = ajustes.get("efectos_de_sonido", {})
    entradas = ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{AN}x{AL}", "-r", str(FPS), "-i", "-", "-i", str(voz)]
    pistas = ["[1:a]"]
    filtro = [f"[0:v]ass={ass}:fontsdir={RAIZ / 'fuentes'}[v]"]
    n = 2
    if fx.get("activos", True) and plan["sfx"]:
        entradas += ["-i", str(escribir_sfx(plan, carpeta / "efectos.wav", float(fx.get("volumen", 0.6))))]
        pistas.append(f"[{n}:a]"); n += 1
    if ajustes.get("sonido", {}).get("cama", True):          # música y ambiente continuos (sin huecos)
        entradas += ["-i", str(escribir_cama(plan, carpeta / "cama.wav", ajustes))]
        pistas.append(f"[{n}:a]"); n += 1
    m = ajustes.get("musica", {})
    musica = RAIZ / "musica" / m["archivo"] if m.get("archivo") else None
    if musica and musica.exists() and float(m.get("volumen", 0)) > 0:
        entradas += ["-stream_loop", "-1", "-i", str(musica)]
        filtro.append(f"[{n}:a]volume={float(m['volumen'])}[mus]")
        pistas.append("[mus]"); n += 1
    if graficos:                                             # video transparente encima de la imagen y debajo del subtítulo
        entradas += ["-i", str(graficos)]
        filtro[0] = f"[0:v][{n}:v]overlay=eof_action=pass:format=auto[g];[g]ass={ass}:fontsdir={RAIZ / 'fuentes'}[v]"
        n += 1
    filtro.append(f"{''.join(pistas)}amix=inputs={len(pistas)}:duration=first:normalize=0,alimiter=limit=0.95[a]")
    cmd = ["ffmpeg", "-y", "-v", "error", *entradas, "-filter_complex", ";".join(filtro), "-map", "[v]", "-map", "[a]",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
           "-t", f"{plan['total']:.3f}", "-movflags", "+faststart", str(destino)]
    err = open(carpeta / "ffmpeg.log", "w+")
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=err)
    try:
        if cuadros is not None:
            for datos in cuadros:
                ff.stdin.write(datos)
        else:
            ctx = multiprocessing.get_context("fork")
            with ctx.Pool(min(4, multiprocessing.cpu_count()), initializer=_iniciar, initargs=(plan,)) as pool:
                for datos in pool.imap(_cuadro, range(total), chunksize=6):
                    ff.stdin.write(datos)
        ff.stdin.close()
    except BrokenPipeError:
        pass
    if ff.wait() != 0:
        err.seek(0)
        raise RuntimeError("ffmpeg falló:\n" + err.read()[-1500:])
    return destino
