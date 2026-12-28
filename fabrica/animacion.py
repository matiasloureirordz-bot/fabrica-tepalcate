"""Motor de animación: dibuja el video cuadro por cuadro.

Cada cuadro se calcula solo con el plan y el tiempo, así se puede repartir
entre varios núcleos. Aquí viven: el director (decide dónde se para Tepalcate,
cómo entra, qué hace con los brazos y cómo se mueve la cámara), los objetos
animados, los invitados, la vida de los escenarios, las transiciones y los
efectos de sonido."""
import functools
import math, multiprocessing, subprocess, wave
from . import ambiente, comedia, encuadre, sonidos, variedad
from . import tomas as tomas_mod
from pathlib import Path
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from . import dibujo

FPS = 30
AN, AL = 1080, 1920
BAJA = 130                    # cuánto baja el escenario en la pantalla: el piso queda a media altura y los pies debajo
PISO = 960 + BAJA
PIES = 1190                   # línea del piso donde se paran todos y todo
RAIZ = Path(__file__).resolve().parent.parent
RECORTE = (108, 192 - BAJA, 1188, 2112 - BAJA)
ZONA = (540, 1465)            # centro de las cifras, debajo de los subtítulos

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
    "mostrar":        ((95, 735), (905, 590), 0),
    "pagar":          ((95, 735), (840, 640), 0),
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
    sketch = comedia.es(guion)
    for i, e0 in enumerate(guion["escenas"] if sketch else _completar_accion(guion["escenas"])):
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
            if sketch:                               # plática: cada quien en su lugar, como en un sketch
                pos = "izquierda"
            elif pos == anterior:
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
    sketch = comedia.es(guion)
    esc = dirigir(guion)
    for e in esc:
        e["tema"] = tema                          # lo que Tepalcate carga o enseña es lo del video, no siempre una tele
        e["entrada"] = "saltito"                  # las tomas son cortas: nunca abren con la pantalla vacía esperando a que entre
        if e["brazos"] == "cargar" and not (tema and tomas_mod.habla_de(e["texto"], tema)):
            e["brazos"] = "cadera"                # solo carga la cosa cuando la frase habla de ella o de llevársela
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
        if e["invitado"] and not e["invitado_sigue"]:
            sfx.append((t0 + 0.2, "pop", 0.5))
        if e["expresion"] == "enojo":
            e["temblores"].append((0.45, 9))
        if e.get("gag"):
            e["fin_voz"] = e["palabras"][-1][1]
            e["t_gag"] = round(comedia.cuando(e, e["fin_voz"]), 3)
            sfx.append((t0 + e["t_gag"], comedia.GAGS[e["gag"]][1], 1.0))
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
            if e.get("gag") and e.get("gag_palabra"):      # el resultado sale cuando lo grita, no antes
                e["t_cuenta"] = (0.2, max(0.6, min(e["t_gag"], dur - 1.25)))
            elif e.get("cifra_palabra"):
                e["t_cuenta"] = (0.2, max(0.6, min(comedia.al_decir(e, e["cifra_palabra"], seg), dur - 1.25)))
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
            e["t_cartel"] = comedia.al_decir(e, e.get("cifra_palabra", ""), 0.3)      # la cifra sale cuando se dice, para no contar el chiste antes
            sfx.append((t0 + e["t_cartel"], "pop", 0.8))
            e["golpes"].append(e["t_cartel"] + 0.04)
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
        if t.get("teles") == 3:                   # la torre de teles: cae una tras otra, o se esfuman las que sobran
            sfx += [(t["ini"] + 0.24 + 0.3 * k, "pop" if t.get("faltan") else "golpe", 1.0) for k in range(2 if t.get("faltan") else 3)]
        if t.get("cae"):
            sfx.append((t["ini"] + 0.27, "golpe", 1.3))
        son = tomas_mod.BIBLIOTECA.get(t["cosa"], ("", "", ""))[2]
        if son and t["plano"] in ("detalle", "medio", "al_ras", "desde_arriba") and not t.get("partida"):
            sfx.append((t["ini"] + 0.05, son, 0.55))
    rev = next((e for e in esc if e.get("parte") == "revelacion"), None)
    if sketch:                                # el último chiste se remata con batería
        sfx = [s for s in sfx if s[1] not in ("whoosh",)]
        sfx.append((max(0.0, total - 0.75), "redoble", 0.9))
    else:
        if rev:
            sfx.append((rev["ini"], "boom", 1.0))
        sfx.append((max(0.0, total - 0.45), "boom", 0.9))
    return {"escenas": esc, "total": total, "protagonista": comedia.protagonista(guion, ajustes), "cliente": guion.get("cliente"), "sala": guion.get("sala"), "version": guion.get("version"), "puesta": guion.get("puesta"), "accion": guion.get("accion"), "corta": bool(guion.get("corta")), "sfx": [s for s in sfx if 0 <= s[0] < total], "tomas": tomas, "notas_tomas": notas,
            "formato": guion.get("formato"), "cartel": guion.get("cartel"), "tema": tema, "ticket": guion.get("ticket"), "ajustes": ajustes.get("animacion", {}), "cifras": cif}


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
def _cochi(expr, tam, boca, parp, mirada, lentes, quien="tepalcate"):
    return dibujo.cochi(expr, tam, boca, parp, mirada, lentes, quien)


@functools.lru_cache(maxsize=48)
def _brazos(tam, manos, codos, quien="tepalcate"):
    """Capa con los dos brazos. Se dibuja al doble y se reduce para que el trazo salga suave."""
    S = 2
    k = tam / 900 * S
    lado = int(1160 * k)
    barro, _, sombra = dibujo.FAMILIA[quien]
    im = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for n, (hombro, mano) in enumerate((((150, 615), manos[0]), ((750, 615), manos[1]))):
        sg = -1 if n == 0 else 1
        mx, my = (hombro[0] + mano[0]) / 2, (hombro[1] + mano[1]) / 2
        codo = (mx + sg * (150 if codos else 26), my + (40 if codos else 34))
        pts = [((x + 130) * k, (y + 130) * k) for x, y in (hombro, codo, mano)]
        for ancho, color in ((50, dibujo.TINTA), (30, barro)):
            w = int(ancho * k)
            d.line(pts, fill=color, width=w, joint="curve")
            for x, y in pts[:2]:
                d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=color)
            r = (40 if ancho == 50 else 30) * k
            x, y = pts[2]
            d.ellipse([x - r, y - r, x + r, y + r], fill=color if ancho == 50 else sombra)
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
def _ticket(concepto, contado, abonos, ancho):
    return dibujo.ticket(concepto, contado, abonos).resize((ancho, int(ancho * 980 / 900)), Image.LANCZOS)


def _pegar(im, sprite, cx, cy, escala=1.0):
    """Pega un dibujo centrado en (cx, cy)."""
    if escala <= 0.02:
        return
    if abs(escala - 1) > 0.01:
        sprite = sprite.resize((max(2, int(sprite.width * escala)), max(2, int(sprite.height * escala))), Image.BILINEAR)
    im.paste(sprite, (int(cx - sprite.width / 2), int(cy - sprite.height / 2)), sprite)


# ------------------------------------------------------------------ vida del escenario
@functools.lru_cache(maxsize=8)
def _silueta(tipo, alto):
    """Gente que pasa al fondo: solo la sombra, para que no parezca otro personaje de la historia."""
    a = dibujo.invitado(tipo, alto, False).getchannel("A").point(lambda v: v * 90 // 255)
    im = Image.new("RGBA", a.size, (70, 50, 60, 0))
    im.putalpha(a)
    return im


def _ambiente(im, d, e, t, caja, limpio):
    """Vida del escenario, en las medidas originales (antes de bajarlo). "limpio" = hay algo enfrente que se lee mejor sin adornos."""
    tipo = e["escenario"]
    if tipo == "calle":
        for j in range(3):                                       # nubes
            x = (j * 430 + t * (22 + j * 9)) % (AN + 400) - 200
            y = 66 + j * 46
            for dx, dy, r in ((0, 0, 44), (50, -18, 52), (104, 0, 44), (52, 16, 46)):
                d.ellipse([x + dx - r, y + dy - r * .7, x + dx + r, y + dy + r * .7], fill=(255, 255, 255))
        x = (t * 300) % (AN + 1500) - 520                         # camión
        y = 974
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
    elif tipo == "casa" and not limpio:
        cx, cy, r = 800, 560, 78                                 # reloj que corre
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 253, 245), outline=dibujo.TINTA, width=8)
        for a, largo, w in ((t * 3.1, 58, 6), (t * 0.26, 40, 9)):
            d.line([cx, cy, cx + largo * math.sin(a), cy - largo * math.cos(a)], fill=dibujo.TINTA, width=w)
        d.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], fill=(200, 40, 40))
    elif tipo == "mercado":
        x = (t * 120) % (AN + 700) - 250                          # gente que pasa
        sp = _silueta("tia", 300)
        im.paste(sp, (int(x), int(982 - 300 - abs(math.sin(t * 7)) * 8)), sp)
        x2 = AN + 200 - (t * 90 + 300) % (AN + 900)
        sp = _silueta("vecino", 280)
        im.paste(sp, (int(x2), int(972 - 280 - abs(math.sin(t * 6 + 1)) * 8)), sp)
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
    """Dónde está Tepalcate en este instante: centro x, pies y, tamaño y altura del salto."""
    cx, pies, tam = e["pos"]
    aire = 34 * math.sin(math.pi * tl / 0.26) if tl < 0.26 and not e.get("oye") else 0.0      # brinquito en su lugar al empezar la frase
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
    return cx + x_extra, pies, tam, aire


def _dibujar_cochi(im, e, tl, t):
    cx, pies, T, aire = _estado_cochi(e, tl)
    quien = e.get("quien") or "tepalcate"
    hablando = e.get("habla") in (None, quien) and any(a <= t < b for a, b in e["palabras"])
    gag, gt = e.get("gag"), tl - e["t_gag"] if e.get("gag") else -1.0
    if gt < 0 or (gag in ("ojos_saltones", "vapor") and e.get("habla") not in (None, quien)):
        gag = None
    boca = (int(t * 11) % 2 == 0) if hablando else None
    parp = e["expresion"] != "risa" and (t % 2.9) < 0.12
    lentes = 0
    if e["expresion"] in ("susto", "sorpresa"):
        lentes = 9 * min(2, int(tl / 0.18))
    sp = _cochi(e["expresion"], T, boca, parp, e["mira"], lentes, quien)
    x0, y0 = cx - T / 2, pies - aire - 0.933 * T
    # sombra en el piso (se achica cuando salta)
    so = _sombra(int(T * 0.74 / 2) * 2)
    _pegar(im, so, cx, pies + 4, clamp(1 - aire / 700, 0.35, 1))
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
    if e["espejo"]:
        mi, md = [900 - md[0], md[1]], [900 - mi[0], mi[1]]
    manos = ((int(mi[0]), int(mi[1])), (int(md[0]), int(md[1])))
    k = T / 900
    if br == "cargar":
        tv = _a_la_medida(e.get("tema") or "television", "", "", int(330 * T / 640), int(290 * T / 640))
        _pegar(im, tv, cx, y0 + 190 * k - tv.height / 2)
    im.paste(sp, (int(x0), int(y0)), sp)
    mano = manos[0] if e["espejo"] else manos[1]
    hx, hy = x0 + mano[0] * k, y0 + mano[1] * k
    if br == "pagar":                             # el billete (o la moneda) sale de su propia mano
        va = 12 * math.sin(tl * 7)
        q = _giro("moneda", 250, 0) if e["paga"] == "moneda" else _giro("billete", int(200 * T / 640), 10)
        _pegar(im, q, hx + (24 + va) * (-1 if e["espejo"] else 1), hy - q.height * 0.34)
    if gag == "ojos_saltones":
        _ojos_saltones(im, x0, y0, k, gt)
    elif gag == "vapor":
        _vapor(im, x0, y0, k, gt)
    capa = _brazos(T, manos, codos, quien)
    im.paste(capa, (int(x0 - 130 * k), int(y0 - 130 * k)), capa)
    if br == "calculadora":
        q = _a_la_medida("calculadora", e["en_calculadora"], "", int(200 * T / 640), int(290 * T / 640))
        _pegar(im, q, hx, hy - 60 * k)
    if e["lagrima"]:                              # rueda por el cachete y vuelve a salir
        u = (tl % 0.9) / 0.9
        gx, gy, r = x0 + 292 * k, y0 + (560 + 190 * u * u) * k, 27 * k * clamp(u * 5)
        d = ImageDraw.Draw(im)
        gota = [(gx, gy - 2.3 * r)] + [(gx + r * math.cos(a), gy + r * math.sin(a)) for a in (j * math.pi / 14 - 0.5 for j in range(29))]
        if r > 2:
            d.polygon(gota, fill=(120, 195, 250))
            d.line(gota + gota[:2], fill=dibujo.TINTA, width=max(2, int(7 * k)), joint="curve")
    return dict(cx=cx, x0=x0, y0=y0, k=k, ranura=(x0 + 450 * k, y0 + 302 * k))


# ------------------------------------------------------------------ gags y elenco
def _ojos_saltones(im, x0, y0, k, gt):
    """Los ojos se le salen de los lentes, tiemblan y regresan."""
    s = rebote(gt / 0.28) * (1 - suave((gt - 1.5) / 0.35))
    if s <= 0.02:
        return
    d = ImageDraw.Draw(im)
    for sg, ex in ((-1, 330), (1, 570)):
        cx, cy = x0 + (ex + sg * 34 * s) * k + 4 * math.sin(gt * 63), y0 + (465 - 26 * s) * k + 4 * math.cos(gt * 71)
        r = (70 + 62 * s) * k
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=dibujo.BLANCO, outline=dibujo.TINTA, width=max(3, int(9 * k)))
        for j in range(4):                              # venitas
            a = (j * 1.57 + 0.5)
            d.line([cx + r * 0.94 * math.cos(a), cy + r * 0.94 * math.sin(a), cx + r * 0.55 * math.cos(a + 0.2), cy + r * 0.55 * math.sin(a + 0.2)], fill=(220, 60, 60), width=max(2, int(6 * k)))
        q = r * 0.2
        d.ellipse([cx - q, cy - q, cx + q, cy + q], fill=dibujo.TINTA)


def _vapor(im, x0, y0, k, gt):
    for j in range(16):
        u = (gt * 1.5 - j * 0.085) % 0.7 / 0.7
        if gt * 1.5 > j * 0.085:
            sg = -1 if j % 2 else 1
            r = (18 + 58 * u) * k
            x, y = x0 + (450 + sg * (275 + 190 * u)) * k, y0 + (235 - 250 * u + 16 * math.sin(j * 5)) * k
            capa = Image.new("RGBA", (int(2 * r) + 2,) * 2, (0, 0, 0, 0))
            ImageDraw.Draw(capa).ellipse([0, 0, 2 * r, 2 * r], fill=(255, 255, 255, int(235 * (1 - u))))
            im.paste(capa, (int(x - r), int(y - r)), capa)


def _polilla(im, c, gt):
    """Sale de la ranura, revolotea y se va. Es lo único que había adentro."""
    if gt < 0.3:
        return
    u = gt - 0.3
    sx, sy = c["ranura"]
    x, y = sx + 150 * math.sin(u * 2.3) + 24 * math.sin(u * 9), sy - 24 - 175 * u + 18 * math.cos(u * 11)
    S = 3
    capa = Image.new("RGBA", (190 * S, 150 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    ala = 0.35 + 0.65 * abs(math.sin(u * 26))
    for sg in (-1, 1):
        for w, h, dy, col in ((78, 70, 22, (196, 176, 150)), (54, 48, 72, (170, 148, 122))):
            xs = sorted((95, 95 + sg * w * ala))
            d.ellipse([xs[0] * S, dy * S, xs[1] * S, (dy + h) * S], fill=col, outline=dibujo.TINTA, width=5 * S)
        d.line([95 * S, 34 * S, (95 + sg * 18) * S, 10 * S], fill=dibujo.TINTA, width=4 * S)
    d.ellipse([84 * S, 30 * S, 106 * S, 118 * S], fill=(120, 98, 78), outline=dibujo.TINTA, width=5 * S)
    capa = capa.resize((190, 150), Image.LANCZOS)
    im.paste(capa, (int(x - 95), int(y - 75)), capa)
    for j in range(7):                                  # polvito
        r, v = 5 + 4 * _azar(j, 3), min(1.0, u * 1.4)
        px, py = sx + (_azar(j, 1) - 0.5) * 230 * v, sy - 90 * v * _azar(j, 2) + 60 * v * v
        if v < 1:
            ImageDraw.Draw(im).ellipse([px - r, py - r, px + r, py + r], fill=(214, 200, 176))


def _paja(im, gt):
    """La bola de paja del silencio incómodo."""
    u = gt / 1.5
    if not 0 <= u <= 1:
        return
    S, L = 2, 190
    capa = Image.new("RGBA", (L * S, L * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    for j in range(16):
        a, b = 46 + 44 * _azar(j, 1), 46 + 44 * _azar(j, 2)
        cx, cy = 95 + 8 * math.sin(j * 3), 95 + 8 * math.cos(j * 5)
        d.ellipse([(cx - a) * S, (cy - b) * S, (cx + a) * S, (cy + b) * S], outline=((150, 108, 52), (196, 152, 84), (120, 84, 40))[j % 3], width=5 * S)
    capa = capa.resize((L, L), Image.LANCZOS).rotate(-u * 720, resample=Image.BICUBIC)
    salto = 80 * abs(math.sin(u * math.pi * 3))
    _pegar(im, _sombra(150), lerp(-120, AN + 120, u), PIES + 92)
    im.paste(capa, (int(lerp(-120, AN + 120, u) - L / 2), int(PIES + 88 - L - salto)), capa)


def _toc_toc(im, gt):
    for j, (x, y) in enumerate(((600, 300), (800, 400), (650, 500))):
        u = gt - 0.2 * j
        if u >= 0:
            q = _cartel("¡TOC!", 92 + 14 * j, 400, "amarillo", 9 - 9 * j)
            _pegar(im, q, x + 5 * math.sin(gt * 40) * (u < 0.3), y, rebote(u / 0.16))


@functools.lru_cache(maxsize=2)
def _escritorio(ancho):
    S, alto = 2, 190
    im = Image.new("RGBA", (ancho * S, (alto + 70) * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for x in (26, ancho - 66):
        d.rectangle([x * S, 90 * S, (x + 40) * S, (alto + 66) * S], fill=(98, 62, 40), outline=dibujo.TINTA, width=6 * S)
    d.rectangle([40 * S, 96 * S, (ancho - 40) * S, (alto + 30) * S], fill=(150, 98, 60), outline=dibujo.TINTA, width=6 * S)
    d.rounded_rectangle([3, 70 * S, ancho * S - 3, 108 * S], radius=9 * S, fill=(182, 122, 76), outline=dibujo.TINTA, width=7 * S)
    m = ancho / 2
    d.rounded_rectangle([(m - 116) * S, 126 * S, (m + 116) * S, 196 * S], radius=9 * S, fill=(196, 30, 70), outline=dibujo.TINTA, width=5 * S)
    d.text((m * S, 161 * S), "LIC. MAMÁ", font=dibujo.fuente(42 * S), fill=(255, 255, 255), anchor="mm")
    x = ancho - 128                                     # calculadora y sello
    d.rounded_rectangle([x * S, 30 * S, (x + 84) * S, 72 * S], radius=8 * S, fill=(60, 66, 84), outline=dibujo.TINTA, width=5 * S)
    d.rectangle([(x + 12) * S, 40 * S, (x + 72) * S, 56 * S], fill=(170, 230, 170))
    d.rectangle([44 * S, 52 * S, 104 * S, 72 * S], fill=(200, 40, 40), outline=dibujo.TINTA, width=5 * S)
    d.ellipse([60 * S, 18 * S, 88 * S, 52 * S], fill=(120, 78, 50), outline=dibujo.TINTA, width=5 * S)
    return im.resize((ancho, alto + 70), Image.LANCZOS)


def _persona(e, tk, quien, cx, tam):
    """La escena vista desde un personaje del elenco: su cara, su pose y hacia dónde voltea."""
    habla = e.get("habla") == quien
    cara = (tk.get("caras") or {}).get(quien) or (tk.get("emocion") if habla or quien == "tepalcate" else "satisfecho")
    pose = (tk.get("poses") or {}).get(quien) or ("mostrar" if habla else "abajo")
    der = cx > 545
    return dict(e, quien=quien, pos=(cx, PIES, tam), expresion=cara, brazos=pose, brazos_prev=pose, espejo=der, oye=not habla,
                mira=(-18, 2) if der else (18, 2) if cx < 535 else (0, 0), objeto=None, lagrima=False, paga="billete", en_calculadora="")


def _dibujar_elenco(im, e, tk, pu, tl, tlt, t):
    out = {}
    for quien, cx, tam in pu["elenco"]:
        entra = (1 - suave(tlt / 0.45)) * 620 if tk.get("entra") == quien else 0
        jefa = quien == "mama" and e["escenario"] == "cobranza"
        yo = _persona(e, tk, quien, cx + int(entra), tam)
        if jefa:
            yo["pos"] = (yo["pos"][0], PIES - int(0.2 * tam), tam)      # atrás del escritorio se le ve toda la cara
        out[quien] = _dibujar_cochi(im, yo, tl, t)
        if jefa:
            m = _escritorio(int(tam * 0.94 / 2) * 2)
            y = PIES + 62 - m.height
            if tk.get("cae") == "escritorio":            # cae del cielo y rebota
                y -= 1100 * (1 - (tlt / 0.3) ** 2) if tlt < 0.3 else 46 * abs(math.sin((tlt - 0.3) * 13)) * max(0.0, 1 - (tlt - 0.3) / 0.45)
            im.paste(m, (int(cx - m.width / 2), int(y)), m)
    return out


CUENTAS = {      # lo que dice cada cuenta larguísima: (letrero, renglones)
    "mama": ("COBRANZA MAMÁ", (("Panza (9 meses)", "$27,000"), ("Chanclazos (1,000)", "$10,000"), ("Desvelos", "ver anexo"), ("Contestar feo", "ver anexo 2"),
                               ("Respirar en la casa", "cortesía"), ("SUBTOTAL", "$37,000"), ("Domingos sin venir", "$333,000"), ("TOTAL", "$370,000"))),
    "abuela": ("COBRANZA ABUELA", (("Lo mismo que él", "$370,000"), ("Atraso", "30 años"), ("Canas", "todas"), ("Novios que corrí", "de nada"), ("TOTAL", "ni vendiéndote"))),
}


@functools.lru_cache(maxsize=24)
def _papel_largo(de, ver, marca):
    S, w, h = 2, 800, 1500
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([4, 4, w * S - 5, h * S], fill=(255, 253, 245), outline=dibujo.TINTA, width=8 * S)
    titulo, filas = CUENTAS[de]
    d.text((w / 2 * S, 62 * S), titulo, font=dibujo.fuente(66 * S), fill=(196, 30, 70), anchor="mm")
    d.line([40 * S, 112 * S, (w - 40) * S, 112 * S], fill=dibujo.TINTA, width=6 * S)
    for k, (a, b) in enumerate(filas[:ver]):
        y, fuerte = 164 + 82 * k, a.isupper()
        c = (200, 40, 40) if a == "TOTAL" else dibujo.TINTA
        f = dibujo.fuente((58 if fuerte else 46) * S)
        if k == marca:
            d.rectangle([20 * S, (y - 38) * S, (w - 20) * S, (y + 38) * S], fill=(255, 232, 120))
        d.text((42 * S, y * S), a, font=f, fill=c, anchor="lm")
        d.text(((w - 42) * S, y * S), b, font=f, fill=c, anchor="rm")
    return im.resize((w, h), Image.LANCZOS)


@functools.lru_cache(maxsize=2)
def _cuarto(_=0):
    """El cuarto en renta: la panza de la mamá por dentro, redonda y sin ventana."""
    S, L = 2, 720
    im = Image.new("RGBA", (L * S, L * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([8 * S, 8 * S, (L - 8) * S, (L - 8) * S], fill=(196, 74, 92), outline=dibujo.TINTA, width=12 * S)
    d.ellipse([52 * S, 52 * S, (L - 52) * S, (L - 52) * S], fill=(238, 130, 140))
    d.ellipse([96 * S, 96 * S, (L - 96) * S, (L - 96) * S], fill=(250, 164, 164))
    d.line([360 * S, 60 * S, 360 * S, 150 * S], fill=dibujo.TINTA, width=6 * S)       # un foco pelón
    d.ellipse([336 * S, 146 * S, 384 * S, 200 * S], fill=(255, 236, 130), outline=dibujo.TINTA, width=6 * S)
    return im.resize((L, L), Image.LANCZOS)


ESPECIALES = ("cuentota", "panza", "chancla")


def _dibujar_especial(im, tk, tl, tlt):
    cosa = tk["cosa"]
    if cosa == "cuentota":
        p = _papel_largo(tk.get("de") or "mama", int(tk.get("ver") or 8), int(tk.get("marca", int(tk.get("ver") or 8) - 1)))
        baja = int(p.height * (0.3 + 0.7 * suave(tlt / 0.55)))
        p = p.crop((0, 0, p.width, baja))
        im.paste(p, (int(140 + 4 * math.sin(tlt * 3)), 440), p)
        ImageDraw.Draw(im).rounded_rectangle([112, 412, 968, 456], radius=20, fill=(196, 30, 70), outline=dibujo.TINTA, width=7)
    elif cosa == "panza":
        patea = tk.get("patea")
        g = 14 * abs(math.sin(tlt * 11)) if patea else 5 * math.sin(tlt * 3)
        c = _cuarto()
        _pegar(im, c, 540, 800, 1 + g / 500)
        yo = _cochi("enojo" if patea else tk.get("emocion") or "susto", 530, None, False, (0, 0), 0)
        _pegar(im, yo.rotate(9 * math.sin(tlt * 11) if patea else 4 * math.sin(tlt * 2.4), resample=Image.BICUBIC), 540 + (g * 1.5 if patea else 0), 845)
        if patea:
            for j in range(3):
                u = (tlt * 1.75 - j * 0.33) % 1
                a = -0.6 + j * 1.0
                x, y = 540 + 395 * math.cos(a), 800 + 395 * math.sin(a)
                ImageDraw.Draw(im).arc([x - 60 * u - 20, y - 60 * u - 20, x + 60 * u + 20, y + 60 * u + 20], math.degrees(a) - 60, math.degrees(a) + 60, fill=(255, 226, 90), width=12)
        else:
            _pegar(im, _cartel("SE RENTA CUARTO", 76, 700, "amarillo", 4), 540, 505, rebote(tlt / 0.25))
    elif tk.get("gastada"):                              # la chancla que ya dio todo, con su aureola
        y = 780 + 16 * math.sin(tlt * 3)
        d = ImageDraw.Draw(im)
        d.ellipse([410, y - 372, 670, y - 304], outline=dibujo.TINTA, width=30)
        d.ellipse([417, y - 365, 663, y - 311], outline=(255, 214, 40), width=16)
        _pegar(im, _a_la_medida("chancla", "x", "", 420, 560).rotate(4 * math.sin(tlt * 2), resample=Image.BICUBIC, expand=True), 540, y)
        _pegar(im, _cartel("Q.E.P.D.", 80, 500, "azul", -4), 540, 1085, rebote(tlt / 0.25))
    else:                                                # chanclazo: va y pega, una y otra vez
        u = (tlt * 2.1) % 1
        pega = u > 0.55
        ch = _a_la_medida("chancla", "", "", 420, 560).rotate(-62 + 80 * suave(u / 0.55) if not pega else 18 - 80 * suave((u - 0.55) / 0.45), resample=Image.BICUBIC, expand=True)
        if 0.45 < u < 0.85:                              # estrella del golpe
            d, cx, cy = ImageDraw.Draw(im), 560, 830
            for r, col in ((385, dibujo.TINTA), (360, (255, 214, 40)), (240, (255, 250, 235))):
                d.polygon([(cx + (r if j % 2 else r * 0.62) * math.cos(j * math.pi / 11), cy + (r if j % 2 else r * 0.62) * math.sin(j * math.pi / 11)) for j in range(22)], fill=col)
        aplasta = 1 - 0.2 * clamp(1 - abs(u - 0.62) / 0.12)
        yo = _cochi("susto" if pega else "sorpresa", 560, None, False, (0, 0), 0)
        yo = yo.resize((int(560 / aplasta), int(560 * aplasta)), Image.BILINEAR)
        im.paste(yo, (int(540 - yo.width / 2), int(1180 - yo.height * 0.93)), yo)
        _pegar(im, ch, 560, 690 if pega else 640)


def _invitado(im, tipo, x, alto, arriba, t):
    """Un invitado parado con los pies en el piso, o de cerca si "arriba" dice dónde empieza su cabeza."""
    habla = tipo != "cobrador" and int(t * 6) % 2 == 0
    sp = dibujo.invitado(tipo, alto, habla)
    if arriba is None:
        _pegar(im, _sombra(260), x, PIES + 2)
        arriba = PIES + 2 - alto
    im.paste(sp, (int(x - sp.width / 2), int(arriba - abs(math.sin(t * 5)) * 7)), sp)


# ------------------------------------------------------------------ puesta en escena de cada toma
# plano abierto con algo al lado: (tamaño de Tepalcate, su centro, tamaño de la cosa, su centro)
JUNTOS = {"general": (500, 300, 360, 800), "medio": (550, 325, 370, 805), "desde_arriba": (540, 320, 340, 805),
          "desde_atras": (520, 310, 380, 800), "al_ras": (450, 275, 450, 765), "hombro": (430, 265, 470, 755)}
# Tepalcate solo: su tamaño
SOLO = {"general": 560, "medio": 690, "desde_arriba": 620, "desde_atras": 590, "al_ras": 800, "hombro": 740}
CERCA = {"primer_plano": 1.5, "detalle": 1.72, "ojos": 2.05}
EN_PARED = ("calendario", "reloj")
EN_PISO = tuple(c for c in tomas_mod.GRANDES if c != "television")
OJOS = 385 / 900                # altura de los ojos sobre los pies, en tamaños de Tepalcate
OJOS_BOCA, BOCA = 455 / 900, 780 / 900      # ojos y orilla de abajo de la boca, medidos desde arriba del dibujo
MARGEN = 45                     # lo importante queda por lo menos a esta distancia de la orilla


def _puesta(e, tk):
    """Decide cómo se compone la toma, para que todo se vea completo y en su lugar:
      cara    = acercamiento a Tepalcate            inserto = solo la cosa (o el invitado), grande y al centro
      juntos  = Tepalcate de un lado y la cosa del otro, los dos completos sobre el mismo piso
      solo    = Tepalcate completo                  ticket  = la cuenta final, con él a un lado o sola"""
    cosa, plano = tk["cosa"], tk["plano"]
    if cosa == "cochi" and e["objeto"] == "pantalla" and e.get("tema") and plano not in ("primer_plano", "detalle"):
        cosa = e["tema"]
    es_inv = cosa in dibujo.INVITADOS
    if cosa in ESPECIALES and plano != "primer_plano":
        return dict(modo="inserto", cochi=None, cosa=cosa, derecha=False)
    if cosa in comedia.FAMILIA and plano in ("primer_plano", "detalle"):      # de cerca actúa igual que Tepalcate
        return dict(modo="cara", cochi=(540, 840), quien=cosa, cosa=None, derecha=False, zoom=CERCA[plano])
    gente = tk.get("reparto") or (["tepalcate", cosa] if cosa in comedia.FAMILIA else None)
    if gente and plano not in ("primer_plano", "detalle"):
        k = {"general": 0.92, "desde_arriba": 0.95}.get(plano, 1.0)
        sitios = {1: [(540, 700)], 2: [(282, 500), (798, 500)], 3: [(204, 400), (548, 440), (872, 404)]}[len(gente)]
        return dict(modo="elenco", cochi=None, cosa=None, derecha=False, elenco=[(q, x, int(T * k / 2) * 2) for q, (x, T) in zip(gente, sitios)])
    derecha = e["pos"][0] > 540 or (e["pos"][0] == 540 and tk["escena"] % 2 == 1)      # de qué lado se para él
    lado = lambda x: AN - x if derecha else x
    if e["bloque"] == "ticket":
        grande = plano == "detalle" and not tk.get("auto_emocion")
        return dict(modo="ticket", cochi=None if grande else (212, 390), cosa=None, derecha=False, grande=grande)
    if cosa in ("cochi", "ojos", "lagrima", "ranura", "hormigas", "ticket", "pezuna") or (plano == "primer_plano" and not es_inv):
        if cosa not in ("ranura", "pezuna") and plano in ("primer_plano", "detalle") or plano == "primer_plano" or cosa in ("ojos", "lagrima"):
            return dict(modo="cara", cochi=(540, 840), cosa=None, derecha=False, zoom=CERCA["ojos" if cosa == "ojos" else plano if plano in CERCA else "detalle"])
        tam = SOLO.get(plano, 700)
        if cosa == "pezuna" or e["brazos"] == "calculadora":
            tam = min(tam, 700)                  # deja lugar para lo que trae en la mano
            return dict(modo="solo", cochi=(lado(440), tam), cosa=None, derecha=derecha)
        return dict(modo="solo", cochi=(lado(int(540 - (AN / 2 - MARGEN - tam / 2) * 0.35)), tam), cosa=None, derecha=derecha)
    if plano in ("detalle", "primer_plano"):
        return dict(modo="inserto", cochi=None, cosa=cosa, derecha=False)
    if cosa == "calculadora":
        return dict(modo="solo", cochi=(lado(430), min(700, SOLO[plano])), cosa=None, derecha=derecha)
    tam, cx, ancho, x = JUNTOS[plano]
    return dict(modo="juntos", cochi=(lado(cx), tam), cosa=cosa, ancho=ancho, x=lado(x), derecha=derecha)


@functools.lru_cache(maxsize=96)
def _a_la_medida(cosa, texto, sello, ancho, alto, tema=None):
    """El dibujo de una cosa, recortado a su orilla y del tamaño más grande que cabe en ancho x alto.
    Una etiqueta de precio va colgada del producto del que habla el video."""
    if cosa == "etiqueta" and tema:
        prod = _a_la_medida(tema, "", "", 620, 620)
        et = _a_la_medida("etiqueta", texto, "", 440, 400).rotate(7, resample=Image.BICUBIC, expand=True)
        x, y = max(0, prod.width - int(et.width * 0.72)), int(prod.height * 0.62 - et.height / 2)
        im = Image.new("RGBA", (max(prod.width, x + et.width), max(prod.height, y + et.height)), (0, 0, 0, 0))
        im.paste(prod, (0, 0), prod)
        im.alpha_composite(et, (x, max(0, y)))
    else:
        b = dibujo.icono(cosa, texto, 320, sello).getbbox()
        k = min(ancho / (b[2] - b[0]), alto / (b[3] - b[1]))
        im = dibujo.icono(cosa, texto, max(8, int(320 * k)), sello)
    im = im.crop(im.getbbox())
    k = min(ancho / im.width, alto / im.height)
    return im if abs(k - 1) < 0.03 else im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)


def _sprite(e, tk, cosa, ancho, alto, tl):
    texto = str(tk.get("texto") or "") if cosa == tk["cosa"] else ""
    if cosa == "calendario" and e.get("calendario"):          # los números corren hasta el que dice la frase
        texto = f"{tomas_mod.va_en(e, tl)} {tomas_mod.de_que(e)}"
    elif cosa == "calculadora":
        texto = tomas_mod.en_calculadora(e, tk, tl)
    return _a_la_medida(cosa, texto, tk.get("sello", ""), ancho, alto, e.get("tema"))


@functools.lru_cache(maxsize=2)
def _mesa(ancho):
    S, alto = 2, 215
    im = Image.new("RGBA", (ancho * S, alto * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for x in (34, ancho - 62):
        d.rectangle([x * S, 24 * S, (x + 28) * S, (alto - 3) * S], fill=(120, 78, 50), outline=dibujo.TINTA, width=6 * S)
    d.rounded_rectangle([2, 2, ancho * S - 3, 38 * S], radius=10 * S, fill=(168, 112, 70), outline=dibujo.TINTA, width=7 * S)
    return im.resize((ancho, alto), Image.LANCZOS)


def _lugar_cosa(e, tk, pu, tl):
    """(dibujo, izquierda, arriba, con mesa) de la cosa de la toma, en las medidas del escenario."""
    if pu["modo"] == "inserto":
        arriba = 510 if tk.get("tapa_letrero") else 460           # deja libre el lugar del gráfico de arriba
        sp = _sprite(e, tk, pu["cosa"], 760, 1140 - arriba, tl)
        return sp, 540 - sp.width / 2, (arriba + 1140 - sp.height) / 2, False
    if pu["cosa"] in EN_PARED:
        sp = _sprite(e, tk, pu["cosa"], pu["ancho"] - 30, 400, tl)
        return sp, pu["x"] - sp.width / 2, 770 - sp.height / 2, False
    piso = pu["cosa"] in EN_PISO or (pu["cosa"] == "etiqueta" and e.get("tema") in EN_PISO)
    k = 1.0 if piso else 0.86
    sp = _sprite(e, tk, pu["cosa"], int(pu["ancho"] * k), int(pu["ancho"] * (1.25 if piso else 0.9)), tl)
    return sp, pu["x"] - sp.width / 2, (PIES + 4 if piso else PIES - 208) - sp.height, not piso


def _dibujar_cosa(im, e, tk, pu, tl, tlt, t):
    """Pone la cosa o el invitado. Aparece con un rebote chico: nunca hay un cuadro sin ella."""
    cosa = pu["cosa"]
    if cosa in ESPECIALES:
        return _dibujar_especial(im, tk, tl, tlt)
    if cosa in dibujo.INVITADOS:
        if pu["modo"] == "inserto":
            _invitado(im, cosa, 540, 1650, 330, t)
        else:
            _invitado(im, cosa, pu["x"], int(pu["ancho"] * 1.5), None, t)
        return
    sp, x, y, mesa = _lugar_cosa(e, tk, pu, tl)
    cx, cy = x + sp.width / 2, y + sp.height / 2
    k = lerp(0.86, 1.0, rebote(tlt / 0.24))
    if pu["modo"] == "inserto":
        _pegar(im, _sombra(int(sp.width * 0.8 / 2) * 2), cx, y + sp.height + 26)
        cy += 7 * math.sin(tlt * 3.4)
    elif mesa:
        _pegar(im, _sombra(int(pu["ancho"] * 0.9 / 2) * 2), cx, PIES + 4)
        m = _mesa(int(pu["ancho"] * 0.9))
        im.paste(m, (int(cx - m.width / 2), PIES + 6 - m.height), m)
        cy += sp.height * (1 - k) / 2                    # crece desde la mesa, no desde el centro
    elif cosa not in EN_PARED:
        _pegar(im, _sombra(int(sp.width * 1.05 / 2) * 2), cx, PIES + 2)
        cy += sp.height * (1 - k) / 2
    _pegar(im, sp, cx, cy, k)
    if cosa == "calendario" and e.get("calendario"):              # hojas que se arrancan
        a, b = e["t_cuenta"]
        for j in range(8):
            u = (tl - a - j * (b - a) / 8) / 0.5
            if 0 <= u < 1:
                sg = 1 if j % 2 else -1
                _pegar(im, _giro("hoja", 150, int(u * 8) * 30 * sg), cx + sg * (sp.width * 0.4 + u * 170), cy - math.sin(u * math.pi) * 150 + u * 230)


# ------------------------------------------------------------------ dinero que vuela, cifras y ticket
def _monedas_entran(im, e, tl):
    """Pasan detrás de Tepalcate y caen en la ranura."""
    cx, pies, tam = e["pos"]
    sx, sy = cx, pies - 0.933 * tam + 302 * tam / 900
    j = 0
    while 0.0 + j * 0.32 < e["dur"]:
        u = (tl - j * 0.32) / 0.3
        if 0 <= u < 1:
            x = sx + (_azar(j, 3) - 0.5) * 240 * (1 - u)
            _pegar(im, _giro("moneda", 150, int(u * 6) * 30), x, lerp(sy - 700, sy + 20, u * u))
        j += 1


def _dinero_vuela(im, e, tl, c):
    ob, dur = e["objeto"], e["dur"]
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


def cifra_2d(e):
    """El texto fijo del cartel de la escena. En 2D el calendario se ve en su toma y abajo queda escrito cuánto es."""
    if e.get("cifra") or not e.get("calendario"):
        return e.get("cifra")
    n = int(e["calendario"])
    return f"{n} {tomas_mod.de_que(e).lower()}{'' if n == 1 else 'es' if tomas_mod.de_que(e) == 'MES' else 's'}"


def _caja_ticket(grande):
    """Dónde va el ticket: a un lado de Tepalcate, o solo y más grande."""
    w = 740 if grande else 600
    x = (AN - w) // 2 if grande else 425
    return x, 270, w, int(w * 980 / 900)


def _rotulos(im, d, e, tl, plan, grande=False):
    """Cifras, cuentas y ticket: van encima de la cámara, siempre completos y en el mismo lugar."""
    zx, zy = ZONA
    if e["bloque"] == "ticket" and plan["ticket"]:
        tk = plan["ticket"]
        x, y, w, alto = _caja_ticket(grande)
        img = _ticket(tk["concepto"], tk["contado"], tk["abonos"], w)
        a, b = e["t_imprime"]
        h = int(img.height * clamp((tl - a) / (b - a)))
        d.rounded_rectangle([x - 24, y - 30, x + w + 24, y + 18], radius=20, fill=(50, 52, 64), outline=dibujo.TINTA, width=7)
        d.rectangle([x + 4, y - 10, x + w - 4, y + 2], fill=(16, 16, 22))
        if h > 2:
            parte = img.crop((0, 0, img.width, h))
            im.paste(parte, (x, y), parte)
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
    elif cifra_2d(e) and tl >= e.get("t_cartel", 0.3):
        _pegar(im, _cartel(cifra_2d(e), 150, 800, tomas_mod.color_cifra(e), 0), zx, zy + 5 * math.sin(tl * 4), rebote((tl - e.get("t_cartel", 0.3)) / 0.24))


# ------------------------------------------------------------------ cámara y cuadro
_PLAN = None


def _toma(p, t):
    tomas = p["tomas"]
    k = next((j for j, x in enumerate(tomas) if t < x["fin"] - 1e-6), len(tomas) - 1)
    return tomas[k], t - tomas[k]["ini"]


def _con_toma(e, tk, tl=0.0):
    """La escena como se ve en esta toma, y su puesta."""
    e = dict(e)
    e["expresion"] = tk.get("emocion") or e["expresion"]
    pu = _puesta(e, tk)
    cosa = tk["cosa"]
    e["quien"] = pu.get("quien")
    if pu.get("quien"):
        e["expresion"] = (tk.get("caras") or {}).get(cosa) or e["expresion"]
    if cosa != "cochi" or pu["modo"] in ("cara", "juntos"):
        e["objeto"] = "monedas_entran" if cosa == "ranura" else None
    br = tomas_mod.brazos_en_toma(tk, e["brazos"])
    if pu["modo"] == "cara":
        br = "abajo"
    elif cosa == "pezuna":
        br = "pagar"
    elif cosa == "calculadora":
        br = "calculadora"
    elif pu["modo"] == "ticket" or (pu["modo"] == "juntos" and br not in ("cadera", "arriba", "abajo", "tapar_ojos")):
        br = "mostrar"                            # señala lo que tiene al lado
    elif cosa == "ranura":
        br = "cadera"
    e["brazos"] = br
    if e["brazos_prev"] not in ("abajo", "cadera"):
        e["brazos_prev"] = br
    e["espejo"] = pu["derecha"] and br not in ("cargar",)
    e["paga"] = "moneda" if "moneda" in str(tk.get("muestra", "")).lower() else "billete"
    e["en_calculadora"] = tomas_mod.en_calculadora(e, tk, tl)
    e["lagrima"] = cosa == "lagrima"
    if pu["modo"] in ("juntos", "ticket"):
        e["mira"] = (-30, 4) if pu["derecha"] else (16, 4)
    elif pu["modo"] == "cara":
        e["mira"] = (0, 0)
    if pu["cochi"]:
        cx, tam = pu["cochi"]
        e["pos"] = (cx, PIES, tam)
    return e, pu


def _a_pantalla(caja, enc):
    """Dónde queda en la pantalla una caja del dibujo después de mover la cámara."""
    z, ox, oy, giro = enc
    pts = [((x - ox) * z, (y - oy) * z) for x in (caja[0], caja[2]) for y in (caja[1], caja[3])]
    if giro:
        a = math.radians(giro)
        pts = [(540 + LADEO * (math.cos(a) * (x - 540) + math.sin(a) * (y - 960)),
                960 + LADEO * (math.cos(a) * (y - 960) - math.sin(a) * (x - 540))) for x, y in pts]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


LADEO = 1.1                     # la cámara inclinada 3 grados se acerca esto para que no se vean bordes vacíos


def _encuadre_2d(tk, tlt, pu):
    """Cámara de la toma: zoom, esquina e inclinación. La composición ya la hizo _puesta; aquí solo se mueve un poco."""
    mov = tk["camara"]
    k = suave(clamp(tlt / max(0.5, tk["fin"] - tk["ini"])))
    base, cx, cy, px, py = 1.0, 540.0, float(PIES), 540.0, float(PIES)       # (cx, cy) del dibujo queda en (px, py) de la pantalla
    if pu["modo"] == "cara":
        base, cy, py = pu["zoom"], PIES - OJOS * 840, 0.405 * AL
    elif pu["modo"] == "inserto":
        cy = py = 800.0
    elif pu["modo"] == "ticket":
        return 1.0, 0.0, 0.0, 0
    cerca = 0.09 if pu["modo"] == "cara" else 0.05
    z = base * (1 + cerca * (k if mov == "acercar" else 1 - k if mov == "alejar" else 0.5))
    if mov == "telenovela":                       # tan, tan, TAAAN
        tlt -= tk.get("gag_desde", 0.0)
        z = max(1.0, base * (0.7 if tlt < 0.38 else 0.95 if tlt < 0.76 else 1.25 + 0.06 * clamp((tlt - 0.76) / 0.5)))
    if mov in ("paneo_izq", "paneo_der"):
        cx += (1 if mov == "paneo_der" else -1) * lerp(-12, 12, k)
    if pu["modo"] == "cara":                     # la boca siempre arriba del subtítulo
        py = min(py, 0.612 * AL - z * (BOCA - OJOS_BOCA) * 840)
    ox, oy = cx - px / z, cy - py / z
    if mov == "temblor":
        ox += 7 * math.sin(tlt * 61)
        oy += 7 * math.cos(tlt * 47)
    giro = (3 if tk["n"] % 2 else -3) if mov == "ladeada" and pu["modo"] != "juntos" and not tk.get("sin_giro") else 0
    return z, clamp(ox, 0, AN - AN / z), clamp(oy, 0, AL - AL / z), giro


def _camara_toma_2d(im, enc):
    z, ox, oy, giro = enc
    if z == 1.0:
        return im
    out = im.transform((AN, AL), Image.AFFINE, (1 / z, 0, ox, 0, 1 / z, oy), Image.BILINEAR)
    if giro:
        q = 1 / LADEO
        out = out.rotate(giro, resample=Image.BILINEAR).transform((AN, AL), Image.AFFINE, (q, 0, 540 * (1 - q), 0, q, 960 * (1 - q)))
    return out


def _momento(p, t):
    """Escena, tiempo dentro de ella, su puesta, toma y tiempo dentro de la toma."""
    tk, tlt = _toma(p, t)
    e = p["escenas"][tk["escena"]]
    ee, pu = _con_toma(e, tk, t - e["ini"])
    return ee, max(0.0, t - e["ini"]), pu, tk, tlt


@functools.lru_cache(maxsize=2)
def _carteles_2d(llave):
    """Cajas de las cifras y del ticket, que van encima de la cámara."""
    p = _PLAN_CAJAS[0]
    out = []
    for e in p["escenas"]:
        capa = Image.new("RGBA", (AN, AL), (0, 0, 0, 0))
        _rotulos(capa, ImageDraw.Draw(capa), dict(e, cartel_aparte=False), max(0.0, e["dur"] - 0.02), p)
        out.append(capa.getchannel("A").getbbox())
    return out


_PLAN_CAJAS = [None]


def carteles_2d(plan):
    """Lugar (en pixeles) del cartel de cada escena, o None."""
    _PLAN_CAJAS[0] = plan
    _carteles_2d.cache_clear()
    return _carteles_2d(id(plan))


def cajas_2d(plan):
    """Revisa cada toma: dónde quedan textos, letrero, personajes y ojos. Si algo sale cortado por la cámara ladeada, la endereza."""
    out = _medir_cajas(plan)
    chuecas = [t for t, m in zip(plan["tomas"], out) if t["camara"] == "ladeada" and not t.get("sin_giro")
               and any(b["clase"] != "letrero" and encuadre.cortada(b["caja"]) for b in m["cajas"])]
    for t in chuecas:
        t["sin_giro"] = True
    return _medir_cajas(plan) if chuecas else out


def _medir_cajas(plan):
    """Revisa cada toma en 3 momentos. Apaga el letrero donde saldría cortado o tapado."""
    carteles = carteles_2d(plan)
    norma = lambda b: (b[0] / AN, b[1] / AL, b[2] / AN, b[3] / AL)
    out = []
    for tk in plan["tomas"]:
        cajas, letreros, enfrente = [], [], []
        dur = tk["fin"] - tk["ini"]
        for f in (0.0, 0.5, 0.98):
            e, tl, pu, _, tlt = _momento(plan, tk["ini"] + f * dur + 1e-4)
            enc = _encuadre_2d(tk, tlt, pu)
            pon = lambda clase, b: cajas.append({"clase": clase, "caja": norma(_a_pantalla(b, enc))})
            if pu["cochi"]:
                cx, pies, tam, aire = _estado_cochi(e, tl)
                x0, y0, k = cx - tam / 2, pies - aire - 0.933 * tam, tam / 900
                pon("ojos", (x0 + 232 * k, y0 + 345 * k, x0 + 668 * k, y0 + 565 * k))
                if pu["modo"] == "cara":
                    pon("boca", (x0 + 368 * k, y0 + 690 * k, x0 + 532 * k, y0 + 780 * k))
                else:
                    lejos = 0.62 if e["brazos"] in ("pagar", "calculadora") else 0.0      # lo que sale por el lado de la mano
                    izq, der = (max(0.5, lejos), 0.5) if e["espejo"] else (0.5, max(0.5, lejos))
                    pon("personaje", (cx - izq * tam, y0 + 190 * k, cx + der * tam, pies))
                enfrente.append((cx - 0.42 * tam, y0 + 190 * k, cx + 0.42 * tam, pies))
            for _, x, T in pu.get("elenco") or ():
                b = (x - 0.44 * T, PIES - 0.74 * T, x + 0.44 * T, PIES)
                pon("personaje", b)
                enfrente.append((b[0], PIES - 0.6 * T, b[2], b[3]))
            if pu["cosa"] in ESPECIALES:
                pon("texto" if pu["cosa"] == "cuentota" else "cosa", (140, 440, 940, 440 + 124 + 82 * int(tk.get("ver") or 8)) if pu["cosa"] == "cuentota" else (180, 450, 900, 1160))
            elif pu["cosa"] in dibujo.INVITADOS:
                if pu["modo"] == "juntos":
                    a = int(pu["ancho"] * 1.5)
                    pon("personaje", (pu["x"] - 0.31 * a, PIES - a, pu["x"] + 0.31 * a, PIES))
                    enfrente.append((pu["x"] - 0.31 * a, PIES - a, pu["x"] + 0.31 * a, PIES))
            elif pu["cosa"]:
                sp, x, y, _ = _lugar_cosa(e, tk, pu, tl)
                b = (x, y - 8, x + sp.width, y + sp.height + 8)
                pon("texto" if pu["cosa"] in tomas_mod.CON_LETRAS else "cosa", b)
                enfrente.append(b)
            lc = _fondo(e["escenario"], e["fondo_letrero"])[1] if pu["modo"] != "inserto" else None
            if lc:
                q = (lc[0] - 12, lc[1] - 12, lc[2] + 12, lc[3] + 12)
                letreros.append({"clase": "letrero", "caja": norma(_a_pantalla(q, enc)), "tapado": any(encuadre.encima(x, q) > 0.01 for x in enfrente)})
        i = tk["escena"]
        tk["sin_letrero"] = bool(tk.get("tapa_letrero")) or tk["cosa"] == "ranura" or any(x.pop("tapado") or encuadre.visible(x["caja"]) < 0.995 for x in letreros)
        if not tk["sin_letrero"]:
            cajas += letreros
        if pu["modo"] == "ticket":
            x, y, w, h = _caja_ticket(pu["grande"])
            cajas.append({"clase": "texto", "caja": norma((x - 24, y - 30, x + w + 24, y + h))})
        elif carteles[i]:
            cajas.append({"clase": "texto", "caja": norma(carteles[i]), "desde": plan["escenas"][i].get("t_cartel", 0.0) + plan["escenas"][i]["ini"] - tk["ini"]})
        out.append({"n": tk["n"], "ini": tk["ini"], "fin": tk["fin"], "cajas": cajas, "cara": pu["modo"] == "cara", "manos_en_ojos": False})
    return out


TINTE = {"calida_recuerdo": ((255, 170, 90), 0.22), "noche": ((20, 30, 90), 0.42), "tension": ((210, 20, 20), 0.3),
         "revelacion": ((255, 214, 110), 0.16)}


def _luz_2d(im, tk, parte):
    """Tiñe la imagen. El fondo se tiñe más que lo de enfrente, para que siempre se distinga."""
    if tk.get("luz") not in TINTE:
        return im
    color, fuerza = TINTE[tk["luz"]]
    fuerza *= parte
    if tk["luz"] == "tension":
        fuerza *= 0.6 + 0.6 * tk.get("avance", 0.5)
    return Image.blend(im, Image.new("RGB", im.size, color), fuerza)


@functools.lru_cache(maxsize=8)
def _fondo_suave(tipo):
    """El mismo escenario, desenfocado, para que detrás de un acercamiento no compita nada."""
    im = _fondo(tipo, "")[0].crop((140, 420, 940, 1842)).resize((AN // 4, AL // 4), Image.BILINEAR)
    im = im.filter(ImageFilter.GaussianBlur(7)).resize((AN, AL), Image.BICUBIC)
    return Image.blend(im, Image.new("RGB", im.size, (255, 248, 235)), 0.0 if tipo == "noche" else 0.22)


def _cuadro(n):
    p = _PLAN
    t = n / FPS
    e, tl, pu, tk, tlt = _momento(p, t)
    if pu["modo"] == "inserto" or pu.get("grande"):
        im = _fondo_suave(e["escenario"]).copy()
    else:
        fondo, caja = _fondo(e["escenario"], "" if tk.get("sin_letrero") else e["fondo_letrero"])
        im = fondo.copy()
        if p["ajustes"].get("ambiente", True):
            vista = im.crop((0, BAJA, AN, AL))
            if caja:
                caja = (caja[0], caja[1] - BAJA, caja[2], caja[3] - BAJA)
            _ambiente(vista, ImageDraw.Draw(vista), e, t, caja, bool(pu["cosa"]) or pu["modo"] == "ticket")
            im.paste(vista, (0, BAJA))
    im = _luz_2d(im, tk, 0.75)
    if pu["cosa"]:
        _dibujar_cosa(im, e, tk, pu, tl, tlt, t)
    if pu["cochi"]:
        if e["objeto"] == "monedas_entran":
            _monedas_entran(im, e, tlt if tk["cosa"] == "ranura" else tl)
        c = _dibujar_cochi(im, e, tl, t)
        _dinero_vuela(im, e, tl, c)
        if tk.get("gag") == "polilla":
            _polilla(im, c, tl - e["t_gag"])
    elif pu["modo"] == "elenco":
        _dibujar_elenco(im, e, tk, pu, tl, tlt, t)
    if tk.get("gag") == "grillos":
        _paja(im, tl - e["t_gag"])
    im = _luz_2d(_camara_toma_2d(im, _encuadre_2d(tk, tlt, pu)), tk, 0.4)
    if tk.get("gag") == "toquido":
        _toc_toc(im, tl - e["t_gag"])
    _rotulos(im, ImageDraw.Draw(im), e, tl, p, pu.get("grande", False))
    return im.tobytes()


def cuadro_suelto(plan, n):
    """Para revisar un cuadro sin armar todo el video."""
    global _PLAN
    _PLAN = plan
    return Image.frombytes("RGB", (AN, AL), _cuadro(n))


# ------------------------------------------------------------------ efectos de sonido
SR = 44100


def _sonido(nombre, vez=0):
    real = sonidos.efecto(nombre, vez)
    if real is not None:
        return real
    comico = ambiente.sonido(nombre)
    if comico is None:
        comico = comedia.sonido(nombre)                          # sin la grabación, se hace por código
    if comico is not None:
        return comico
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


def olas(n, rng):
    """El mar de fondo: olas que llegan, rompen y se van, cada una a su tiempo."""
    ruido = np.fft.rfft(rng.standard_normal(n))
    f = np.maximum(np.fft.rfftfreq(n, 1 / SR), 1)
    t = np.arange(n) / SR
    mar = np.zeros(n)
    for corte, periodo, fase, peso in ((420, 5.2, 0.0, 1.0), (1500, 5.2, 0.55, 0.7), (900, 7.9, 2.1, 0.6)):
        capa = np.fft.irfft(ruido * (f / 90) / (1 + (f / 90) ** 2) ** 0.5 / (1 + (f / corte) ** 2), n)
        sube = (0.5 + 0.5 * np.sin(2 * np.pi * t / periodo + fase)) ** 2.2
        mar += peso * capa / capa.std() * (0.22 + 0.78 * sube)
    return mar / np.abs(mar).max()


def _correccion(plan, que):
    """Lo que los revisores pidieron cambiar en el sonido: tramos (desde, hasta, factor). "baja" = música y efectos; "voz" = la voz."""
    return (plan.get("correccion") or {}).get(que, [])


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
    pausas = [p for p in plan.get("pausas") or [] if p]
    if plan.get("formato") == "comedia":                 # otra música: alegre, y se calla para que caiga el chiste
        musica = comedia.musica(total, pausas)[:n]
        musica = np.pad(musica, (0, n - len(musica)))
    else:
        for p in pausas:
            musica[int(p[0] * SR):int(p[1] * SR)] *= 0.5
    amb = np.zeros(n)
    for e in plan["escenas"]:
        a, b = int(e["ini"] * SR), min(n, int((e["fin"] + 0.3) * SR))
        if b > a:
            amb[a:b] += _ambiente_audio(e["escenario"], b - a, rng)[: b - a] * np.hanning(b - a) ** 0.05
    mezcla = musica * float(son.get("volumen_musica", 0.5)) + amb * float(son.get("volumen_ambiente", 0.05))
    clima = ambiente.cama(plan, n, rng)
    if clima is not None:
        mezcla += clima * float(son.get("volumen_clima", 0.16))
    if variedad.sala(plan) == "playa":
        mezcla += olas(n, rng) * float(son.get("volumen_mar", 0.22))
    mezcla = np.clip(sonidos.bajar(mezcla, [(a - 0.12, b + 0.12, f) for a, b, f in _correccion(plan, "baja")], 1 / 4) * 0.6, -1, 1)
    with wave.open(str(destino), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mezcla * 32767).astype(np.int16).tobytes())
    return destino


def escribir_sfx(plan, destino, volumen=0.6):
    pista = np.zeros(int(SR * (plan["total"] + 1.5)))
    veces = {}
    for t, nombre, vol in sorted(plan["sfx"], key=lambda s: s[0]):
        s = _sonido(nombre, veces.get(nombre, 0))
        veces[nombre] = veces.get(nombre, 0) + 1
        a = int(t * SR)
        b = min(len(pista), a + len(s))
        if b > a >= 0:
            pista[a:b] += s[:b - a] * vol
    pista = sonidos.ceder(pista, [(p[0], p[1]) for e in plan["escenas"] for p in e.get("palabras", [])])
    pista = np.clip(sonidos.bajar(pista, _correccion(plan, "baja")) * volumen * 0.5, -1, 1)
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


def ritmo_3d(fps3d):
    """Cuadros por segundo del video terminado. Con 24 en 3D sale a 24: a 30 habría que repetir uno de cada cuatro y se vería a tirones."""
    return fps3d if fps3d >= 24 else FPS


def _grado(plan, t):
    """(gama, filo) que los ojos pidieron para ese segundo (ver revisores.py). Entre una toma y otra cambia poco a poco: la cámara viaja y un salto de luz se notaría."""
    pide, tk = plan.get("grado") or {}, plan.get("tomas") or []
    i = next((k for k, x in enumerate(tk) if t < x["fin"]), len(tk) - 1)
    if not pide or i < 0:
        return 1.0, 0.0
    de = lambda k: (pide.get(str(k), {}).get("gama", 1.0), pide.get(str(k), {}).get("filo", 0.0))
    a, vecino, cuanto = de(i), None, 0.0
    if i and t - tk[i]["ini"] < 0.2:
        vecino, cuanto = de(i - 1), 0.5 - (t - tk[i]["ini"]) / 0.4
    elif i + 1 < len(tk) and tk[i]["fin"] - t < 0.2:
        vecino, cuanto = de(i + 1), 0.5 - (tk[i]["fin"] - t) / 0.4
    return tuple(x + (y - x) * cuanto for x, y in zip(a, vecino)) if vecino else a


def _gradua(im, gama, filo):
    if gama > 1.005:
        im = im.point([round(255 * (v / 255) ** (1 / gama)) for v in range(256)] * 3)
    if filo > 0.02:
        im = im.filter(ImageFilter.UnsharpMask(radius=1.6, percent=int(130 * filo), threshold=2))
    return im


def cuadros_3d(plan, carpeta_cuadros, fps3d):
    """Lee los cuadros que dibujó Blender, los sube a 1080x1920 y les pone el barrido entre escenarios."""
    fps = ritmo_3d(fps3d)
    total = round(plan["total"] * fps)
    n3 = round(plan["total"] * fps3d)
    ultimo, im = -1, None
    for n in range(total):
        k = min(n3 - 1, int(n / fps * fps3d + 1e-6))
        if k != ultimo:
            im = Image.open(Path(carpeta_cuadros) / f"{k:05d}.png").convert("RGB").resize((AN, AL), Image.LANCZOS)
            im = _gradua(im, *_grado(plan, n / fps))
            ultimo = k
        dx = _barrido(plan, n * FPS / fps) if plan["ajustes"].get("transiciones", True) else 0
        if dx:
            yield ImageChops.offset(im, dx, 0).resize((AN // 14, AL), Image.BILINEAR).resize((AN, AL), Image.BILINEAR).tobytes()
        else:
            yield im.tobytes()


def volumenes(tramos):
    """Filtro de ffmpeg que sube o baja el volumen en cada tramo (desde, hasta, factor)."""
    return ",".join(f"volume={f}:enable='between(t,{a:.3f},{b:.3f})'" for a, b, f in tramos)


def _banda(plan, voz, ajustes, carpeta):
    """Las pistas de sonido (voz, efectos, música), escritas en `carpeta`. Regresa (entradas para ffmpeg, filtros); el resultado queda en [a]."""
    carpeta = Path(carpeta)
    fx = ajustes.get("efectos_de_sonido", {})
    entradas, filtro = ["-i", str(voz)], []
    n = 2
    filtro.append("[1:a]" + ",".join([VOZ_CLARA] + [volumenes(t) for t in [_correccion(plan, "voz")] if t]) + "[voz]")
    pistas = ["[voz]"]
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
    filtro.append(f"{''.join(pistas)}amix=inputs={len(pistas)}:duration=first:normalize=0,volume=3dB,alimiter=limit=0.77:level=false[a]")
    return entradas, filtro


VOZ_CLARA = "highpass=f=75,equalizer=f=300:t=o:w=1.2:g=-1.5,equalizer=f=3300:t=o:w=1.4:g=2"      # fuera lo retumbado y un poco más de claridad, sin aplanarla
AUDIO = ["-c:a", "aac", "-b:a", "160k"]


def remezclar(plan, voz, ajustes, video, destino, carpeta):
    """Vuelve a hacer solo el sonido de un video terminado; la imagen se copia tal cual."""
    entradas, filtro = _banda(plan, voz, ajustes, carpeta)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), *entradas, "-filter_complex", ";".join(filtro), "-map", "0:v", "-map", "[a]",
                    "-c:v", "copy", *AUDIO, "-t", f"{plan['total']:.3f}", "-movflags", "+faststart", str(destino)], check=True)
    return destino


def filmar(plan, voz, ass, ajustes, destino, carpeta, cuadros=None, graficos=None, fps=FPS):
    """Entrega los cuadros a ffmpeg junto con voz, efectos, música y subtítulos.
    Sin "cuadros" dibuja el video 2D; con "cuadros" usa los que ya dibujó el motor 3D, a `fps` cuadros por segundo."""
    carpeta = Path(carpeta)
    total = round(plan["total"] * FPS)
    sonido, filtro = _banda(plan, voz, ajustes, carpeta)
    entradas = ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{AN}x{AL}", "-r", str(fps), "-i", "-", *sonido]
    imagen = f"[0:v]ass={ass}:fontsdir={RAIZ / 'fuentes'}[v]"
    if graficos:                                             # video transparente encima de la imagen y debajo del subtítulo
        n = 1 + sonido.count("-i")
        entradas += ["-i", str(graficos)]
        imagen = f"[0:v][{n}:v]overlay=eof_action=pass:format=auto[g];[g]ass={ass}:fontsdir={RAIZ / 'fuentes'}[v]"
    filtro.insert(0, imagen)
    cmd = ["ffmpeg", "-y", "-v", "error", *entradas, "-filter_complex", ";".join(filtro), "-map", "[v]", "-map", "[a]",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", *AUDIO,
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
