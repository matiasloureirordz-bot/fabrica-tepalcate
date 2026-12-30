"""Los lugares donde atiende el Lic. Pugberto, además de su despacho. Cuál toca hoy lo dice variedad.py.

Todos ocupan el sitio de la sala: por dentro el escenario se sigue llamando "casa", los personajes pisan el mismo piso
y lo que hay en cada lugar va de y = 3.4 para atrás, para no estorbarles. Cada lugar trae su luz y su banquito."""
import colorsys
import contextlib
import math
import random
from . import pugberto as P

LUZ = {        # (color del cielo, fuerza, luz principal, color de la luz)
    "juzgado": ((0.92, 0.88, 0.84), 0.30, 720, (1, 0.94, 0.84)), "taqueria": ((1, 0.86, 0.66), 0.32, 720, (1, 0.90, 0.74)),
    "playa": ((0.62, 0.84, 1), 0.42, 760, (1, 0.96, 0.86)), "azotea": ((0.20, 0.24, 0.52), 0.42, 560, (1, 0.86, 0.68)),
    "gimnasio": ((0.86, 0.90, 1), 0.34, 760, (1, 0.97, 0.92)),
    "tienda": ((0.90, 0.95, 1), 0.36, 760, (1, 0.97, 0.92)), "banco": ((0.92, 0.95, 0.90), 0.34, 760, (1, 0.95, 0.86)),
    "mercado": ((1, 0.90, 0.76), 0.36, 760, (1, 0.93, 0.80)), "hogar": ((1, 0.88, 0.80), 0.32, 720, (1, 0.90, 0.78)),
    "camion": ((0.76, 0.90, 1), 0.44, 760, (1, 0.96, 0.88)), "parque": ((0.70, 0.88, 1), 0.46, 780, (1, 0.96, 0.84)),
}
# Cada lugar sale en tres versiones. Adentro cambian la luz y el color de paredes, telas y alfombras; afuera, la hora del día.
VERSION = [1]
AFUERA = ("playa", "azotea", "camion", "parque")
HORAS = {      # cielo de arriba, cielo de abajo, y (color del cielo, fuerza, luz principal, color de la luz)
    "tarde": ((104, 92, 190), (255, 176, 112), ((1, 0.74, 0.62), 0.40, 720, (1, 0.80, 0.56))),
    "noche": ((24, 30, 92), (92, 92, 176), ((0.34, 0.40, 0.80), 0.42, 600, (1, 0.88, 0.72))),
    "manana": ((112, 178, 236), (255, 226, 204), ((0.92, 0.90, 1), 0.44, 740, (1, 0.93, 0.82))),
}
VERSIONES = {"azotea": (None, "tarde", "manana")}                  # la azotea ya es de noche; los demás de afuera ya son de día


def _hora(cual):
    return VERSIONES.get(cual, (None, "tarde", "noche"))[VERSION[0] - 1] if cual in AFUERA else None


@contextlib.contextmanager
def con_version(cual):
    """Mientras se arma un lugar de adentro, gira el color de paredes, telas y papeles según la versión."""
    T, giro = P.T, (0.0, 0.36, 0.62)[VERSION[0] - 1]
    if cual in AFUERA or not giro:
        yield
        return
    de_siempre = T.mat

    def mat(color, tipo="liso", *a, **k):
        if tipo in ("yeso", "tela") or (cual == "banco" and tipo == "liso" and a == (0.4,)):
            h, l, s = colorsys.rgb_to_hls(*(c / 255 for c in color))
            color = tuple(int(255 * c + 0.5) for c in colorsys.hls_to_rgb((h + giro) % 1, l, s * 0.85))
        return de_siempre(color, tipo, *a, **k)
    T.mat = mat
    try:
        yield
    finally:
        T.mat = de_siempre


def _letrero(nombre, renglones, w, h, fondo, tinta, orilla=None):
    im, d, f = P.T._lienzo(w, h, fondo)
    if orilla:
        d.rectangle((14, 14, w - 15, h - 15), outline=orilla, width=12)
    alto = (h - 50) / len(renglones)
    for k, x in enumerate(renglones):
        d.text((w / 2, 25 + alto * (k + 0.5)), x, font=P.T._cabe(d, f, x, int(alto * 0.80), w - 90), fill=tinta[k % len(tinta)], anchor="mm")
    return im


def _fondo(nombre, arriba, abajo, pinta=None, brillo=0.9, y=24.0):
    """El cielo pintado, muy atrás."""
    from . import sketch3d
    w, h = 1600, 900
    if _hora(nombre):
        arriba, abajo, _ = HORAS[_hora(nombre)]
    im, d, _ = P.T._lienzo(w, h, arriba)
    for k in range(h):
        u = k / (h - 1)
        d.line((0, k, w, k), fill=tuple(int(a + (b - a) * u) for a, b in zip(arriba, abajo)))
    if pinta:
        pinta(d, w, h)
    P.T.plano((0, y, 13.0), (64, 36), sketch3d._imagen("cielo_" + nombre, im, brillo=brillo, rough=1.0), (math.pi / 2, 0, 0))


def _muro(color, zoclo, zoclo_alto=0.0, tipo="yeso"):
    P.T.plano((0, 6, 8), (40, 20), P.T.mat(color, tipo), (math.pi / 2, 0, 0))
    if zoclo_alto:
        P.T.cubo((0, 5.95, zoclo_alto / 2), (15, 0.05, zoclo_alto / 2), zoclo, 0.01)


# ------------------------------------------------------------------ juzgado
def _juzgado(s):
    from . import sketch3d
    T = P.T
    mat, cubo, cilindro, esfera = T.mat, T.cubo, T.cilindro, T.esfera
    nogal, oscura, oro, marmol = mat((150, 88, 50), "madera"), mat((98, 54, 32), "madera"), mat((226, 176, 70), "metal"), mat((236, 230, 220), "liso", 0.35)
    for x in range(-9, 10):                                                 # piso de mármol a cuadros
        for y in range(-10, 7):
            T.plano((x * 1.2, y * 1.2, 0.001), (1.2, 1.2), marmol if (x + y) % 2 else mat((178, 150, 128), "liso", 0.35))
    _muro((206, 178, 142), nogal)
    for k in range(-6, 7):                                                  # tableros de madera
        cubo((k * 1.7, 5.94, 2.5), (0.82, 0.05, 2.5), nogal, 0.02)
        cubo((k * 1.7, 5.88, 3.3), (0.62, 0.03, 1.35), oscura, 0.02)
        cubo((k * 1.7, 5.85, 3.3), (0.54, 0.03, 1.27), nogal, 0.02)
        cubo((k * 1.7, 5.88, 0.95), (0.62, 0.03, 0.62), oscura, 0.02)
    cubo((0, 5.86, 5.1), (15, 0.16, 0.12), oscura, 0.03)
    for x in (-4.6, 4.9):                                                    # columnas
        cilindro((x, 5.2, 0.2), 0.5, 0.4, marmol, redondo=0.2)
        cilindro((x, 5.2, 3.0), 0.36, 5.4, marmol, redondo=0)
        for k in range(12):
            a = 2 * math.pi * k / 12
            cilindro((x + 0.36 * math.cos(a), 5.2 + 0.36 * math.sin(a), 3.0), 0.035, 5.3, mat((214, 206, 194), "liso", 0.4), redondo=0, lados=10)
        cilindro((x, 5.2, 5.75), 0.52, 0.3, marmol, redondo=0.2)
    # el estrado del juez
    cubo((0.6, 4.7, 0.28), (2.5, 1.0, 0.28), oscura, 0.03)
    cubo((0.6, 4.25, 1.25), (1.9, 0.38, 0.75), nogal, 0.04)
    cubo((0.6, 4.2, 2.04), (2.05, 0.52, 0.07), oscura, 0.03)
    for k in (-1, 0, 1):
        cubo((0.6 + k * 1.2, 3.84, 1.2), (0.48, 0.03, 0.52), oscura, 0.02)
        cubo((0.6 + k * 1.2, 3.81, 1.2), (0.40, 0.03, 0.44), nogal, 0.02)
    cubo((0.6, 5.35, 2.7), (0.62, 0.14, 1.15), mat((120, 26, 40), "tela"), 0.12)
    cubo((0.6, 5.40, 2.75), (0.72, 0.12, 1.25), oscura, 0.10)
    esfera((0.6, 5.35, 4.05), 0.13, oro, 20)
    cilindro((-0.35, 4.05, 2.16), 0.17, 0.08, oscura, redondo=0.2)
    T.tubo(cilindro((0, 0, 0), 0.03, 1, nogal, redondo=0, lados=12), (-0.35, 4.05, 2.30), (0.15, 3.95, 2.36))
    cilindro((-0.35, 4.05, 2.30), 0.10, 0.30, nogal, (0, math.pi / 2, 0.2), 0.2)
    for k in range(6):
        cubo((1.75, 4.15, 2.14 + 0.06 * k), (0.32, 0.24, 0.028), mat(((222, 178, 110), (250, 240, 214))[k % 2], "papel"), 0, (0, 0, 0.2 * math.sin(k * 3)))
    sketch3d._cuadro("silencio", _letrero("silencio", ("SILENCIO", "HAY GENTE", "DEBIENDO"), 760, 560, (250, 240, 214), ((150, 30, 40), (52, 40, 40)), (150, 30, 40)), 3.15, 3.35, 1.5, oro, y=5.80, giro=-0.03)
    sketch3d._cuadro("justicia", _letrero("justicia", ("LA JUSTICIA", "ES CIEGA", "PERO COBRA"), 760, 560, (38, 60, 110), ((250, 220, 130), (255, 255, 255)), (250, 220, 130)), -2.55, 3.45, 1.5, oro, y=5.80, giro=0.03)
    for sx, y in ((-1, 3.6), (1, 3.3)):                                       # la barandilla de los lados
        for k in range(7):
            cilindro((sx * (2.9 + 0.42 * k), y, 0.48), 0.05, 0.9, nogal, redondo=0.2, lados=16)
        cubo((sx * 4.2, y, 0.98), (1.55, 0.10, 0.06), oscura, 0.02)
    s["lampara"] = sketch3d._punto_de_luz((0.6, 3.2, 4.8), 60, (1.0, 0.85, 0.6), 0.4)


# ------------------------------------------------------------------ taquería
def _taqueria(s):
    from . import sketch3d
    T = P.T
    mat, cubo, cilindro, esfera = T.mat, T.cubo, T.cilindro, T.esfera
    acero, rojo, blanco = mat((196, 200, 206), "metal"), mat((214, 52, 44), "liso", 0.4), mat((250, 246, 236), "liso", 0.3)
    for x in range(-13, 14):
        for y in range(-15, 9):
            T.plano((x * 0.8, y * 0.8, 0.001), (0.8, 0.8), mat((240, 228, 206), "liso", 0.4) if (x + y) % 2 else mat((206, 92, 60), "liso", 0.4))
    _muro((255, 196, 70), None)
    azul, crema = mat((38, 104, 172), "liso", 0.25), mat((250, 244, 230), "liso", 0.25)
    for k in range(-15, 16):                                                 # azulejos
        for j in range(4):
            cubo((k * 0.4, 5.96, 0.2 + j * 0.4), (0.19, 0.03, 0.19), azul if (k + j) % 2 else crema, 0.02)
    cubo((0, 5.93, 1.66), (15, 0.06, 0.05), rojo, 0.01)
    # la barra
    cubo((1.3, 4.6, 0.62), (2.7, 0.45, 0.62), rojo, 0.04)
    cubo((1.3, 4.55, 1.28), (2.85, 0.58, 0.06), acero, 0.02)
    for k in range(-3, 4):
        cubo((1.3 + k * 0.78, 4.13, 0.62), (0.34, 0.02, 0.44), mat((250, 206, 80), "liso", 0.4), 0.02)
    # el trompo de pastor
    x, y = 2.9, 4.6
    cilindro((x, y, 1.38), 0.40, 0.08, acero, redondo=0.2)
    cilindro((x, y, 2.35), 0.03, 2.0, acero, redondo=0)
    azar = random.Random(3)
    for k in range(15):
        u = k / 14
        r = 0.20 + 0.27 * math.sin(math.pi * (0.18 + 0.74 * u)) * (0.75 + 0.35 * u)
        q = cilindro((x + azar.uniform(-0.02, 0.02), y, 1.52 + 0.098 * k), r, 0.115, mat((196, 74, 34) if k % 3 else (222, 104, 44), "liso", 0.45), redondo=0.45, lados=28)
        q.rotation_euler = (azar.uniform(-0.09, 0.09), azar.uniform(-0.09, 0.09), 0)
    pina = mat((250, 200, 60), "liso", 0.5)
    esfera((x, y, 3.14), (0.19, 0.19, 0.23), pina, 24)
    for k in range(7):
        T.cono((x + 0.06 * math.cos(k), y + 0.06 * math.sin(k), 3.45), 0.05, 0.34, mat((70, 150, 70), "liso", 0.5), (0.35 * math.sin(k), 0.35 * math.cos(k), 0), 0.05)
    cubo((x + 0.62, y + 0.12, 2.25), (0.06, 0.22, 0.75), mat((255, 120, 40), "luz", 0.3, 1.8), 0.02)
    # platos, salsas y limones
    for k, c in enumerate(((196, 34, 30), (92, 150, 60), (240, 150, 50))):
        cilindro((0.15 + 0.42 * k, 4.3, 1.42), 0.13, 0.16, mat((70, 58, 54), "liso", 0.5), redondo=0.3)
        cilindro((0.15 + 0.42 * k, 4.3, 1.49), 0.115, 0.05, mat(c, "liso", 0.25), redondo=0.1)
    for k in range(6):
        esfera((-0.75 + 0.13 * (k % 3), 4.3 + 0.14 * (k // 3), 1.41), (0.075, 0.075, 0.07), mat((120, 186, 60), "liso", 0.35), 16)
    sketch3d._cuadro("menu", _letrero("menu", ("TACO  $20", "CON TODO  $22", "ABOGADO  $500"), 900, 700, (44, 62, 54), ((255, 255, 255), (255, 214, 90), (255, 120, 100)), (180, 120, 70)), 0.35, 3.45, 1.75, mat((150, 98, 60), "madera"), giro=0.02)
    sketch3d._cuadro("taquitos", _letrero("taquitos", ("TAQUERÍA", "EL FIADOR"), 1000, 460, (214, 40, 44), ((255, 230, 120), (255, 255, 255)), (255, 230, 120)), -2.65, 3.6, 2.2, mat((240, 190, 50), "liso", 0.4), giro=-0.02)
    # refrigerador de refrescos
    cubo((-4.55, 5.1, 1.5), (0.75, 0.6, 1.5), rojo, 0.06)
    cubo((-4.55, 4.49, 1.62), (0.62, 0.02, 1.2), mat((210, 236, 250), "luz", 0.2, 0.7), 0.02)
    for j in range(4):
        cubo((-4.55, 4.46, 0.62 + 0.58 * j), (0.62, 0.03, 0.02), acero, 0)
        for k in range(5):
            cilindro((-5.0 + 0.225 * k, 4.44, 0.83 + 0.58 * j), 0.075, 0.34, mat(((130, 40, 30), (240, 140, 40), (60, 160, 90), (220, 60, 110))[(k + j) % 4], "liso", 0.2), redondo=0.4, lados=16)
    # mesa de lámina con servilletero
    for x, y in ((-2.55, 3.9), (4.75, 3.5)):
        cilindro((x, y, 0.82), 0.62, 0.06, mat((60, 150, 190), "liso", 0.3), redondo=0.2)
        cilindro((x, y, 0.4), 0.05, 0.8, acero, redondo=0)
        cilindro((x, y, 0.03), 0.34, 0.06, acero, redondo=0.2)
        cubo((x - 0.1, y - 0.05, 0.97), (0.13, 0.09, 0.12), acero, 0.02)
        cilindro((x + 0.24, y - 0.1, 0.98), 0.06, 0.26, mat((214, 40, 44), "liso", 0.3), redondo=0.3, lados=16)
    # papel picado
    tonos = ((236, 60, 120), (60, 180, 200), (250, 190, 40), (120, 200, 80), (160, 90, 200))
    for fila, (y0, z0) in enumerate(((5.2, 5.35), (3.6, 5.75))):
        for k in range(17):
            x = -5.6 + 0.7 * k
            z = z0 - 0.35 * math.sin(math.pi * ((k * 0.7) % 3.5) / 3.5)
            q = T.plano((x, y0, z - 0.27), (0.60, 0.54), _picado(tonos[(k + fila) % 5], (k + fila) % 5), (math.pi / 2, 0, 0))
            s["papeles"].append(q)
    s["lampara"] = sketch3d._punto_de_luz((2.4, 3.6, 3.2), 60, (1.0, 0.62, 0.3), 0.3)


def _picado(color, n):
    """Una hoja de papel picado, con sus hoyos de verdad."""
    import bpy
    nombre = f"picado{n}"
    if nombre in bpy.data.materials:
        return bpy.data.materials[nombre]
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (256, 232), (*color, 255))
    d = ImageDraw.Draw(im)
    for k in range(8):
        d.pieslice((k * 32, 204, k * 32 + 32, 256), 180, 360, fill=(*color, 255))
        d.polygon(((k * 32, 232), (k * 32 + 32, 232), (k * 32 + 16, 212)), fill=(0, 0, 0, 0))
    for k in range(8):
        a = k * math.pi / 4
        x, y = 128 + 52 * math.cos(a), 100 + 52 * math.sin(a)
        d.ellipse((x - 14, y - 14, x + 14, y + 14), fill=(0, 0, 0, 0))
    d.ellipse((108, 80, 148, 120), fill=(0, 0, 0, 0))
    for x in (24, 208):
        for y in (22, 100, 170):
            d.polygon(((x + 12, y - 12), (x + 26, y + 6), (x + 12, y + 24), (x - 2, y + 6)), fill=(0, 0, 0, 0))
    ruta = P.T.Path(P.T._CARPETA[0]) / f"tx_{nombre}.png"
    im.save(ruta)
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True  # noqa
    t, b = m.node_tree.nodes.new("ShaderNodeTexImage"), m.node_tree.nodes["Principled BSDF"]
    t.image = bpy.data.images.load(str(ruta), check_existing=False)
    m.node_tree.links.new(t.outputs["Color"], b.inputs["Base Color"])
    m.node_tree.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value = 0.8
    return m


# ------------------------------------------------------------------ playa
def _palmera(x, y, alto, ladea, semilla):
    from . import sketch3d
    T, azar = P.T, random.Random(semilla)
    tronco, hoja = T.mat((168, 120, 76), "madera"), (T.mat((70, 156, 70), "liso", 0.5), T.mat((104, 184, 76), "liso", 0.5))
    n = 12
    for k in range(n):
        u = k / (n - 1)
        q = T.cilindro((x + ladea * u * u, y, 0.1 + alto * u), 0.20 - 0.07 * u, alto / n * 1.25, tronco, redondo=0.35, lados=18)
        q.rotation_euler = (0, math.atan2(2 * ladea * u, alto), 0)
    cx, cz = x + ladea, 0.1 + alto
    for k in range(9):
        a, largo = 2 * math.pi * k / 9 + azar.uniform(-0.15, 0.15), azar.uniform(1.5, 1.9)
        pts = []
        for j in range(9):
            u = j / 8
            r, z, w = largo * u, 0.35 * math.sin(math.pi * u * 0.7) - 0.95 * u * u, 0.26 * math.sin(math.pi * (0.10 + 0.88 * u))
            for lado in (-1, 0, 1):
                pts.append((cx + r * math.cos(a) - lado * w * math.sin(a), y + r * math.sin(a) + lado * w * math.cos(a), cz + z - 0.10 * abs(lado)))
        sketch3d._malla("palma", pts, 3, hoja[k % 2], 0.02)
    for k in range(3):
        T.esfera((cx + 0.17 * math.cos(k * 2.1), y - 0.12 + 0.1 * math.sin(k * 2.1), cz - 0.14), 0.15, T.mat((116, 74, 44), "liso", 0.6), 20)


def _playa(s):
    from . import sketch3d
    T = P.T
    mat, cubo, cilindro, esfera = T.mat, T.cubo, T.cilindro, T.esfera
    T.plano((0, -14, 0), (70, 44), mat((232, 192, 130), "yeso"))
    azar = random.Random(7)
    arena = mat((226, 184, 122), "yeso")
    for _ in range(46):                                                    # montoncitos de arena
        x, y = azar.uniform(-7, 7), azar.uniform(-3.5, 6)
        if abs(x) > 2.6 or y > 3:
            esfera((x, y, -0.02), (azar.uniform(0.25, 0.7), azar.uniform(0.2, 0.5), azar.uniform(0.05, 0.12)), arena, 20)

    def nubes(d, w, h):
        for x, y, r in ((260, 300, 46), (1180, 230, 58), (760, 380, 34), (1420, 420, 40)):
            for k in range(5):
                a = (k - 2) * r * 0.9
                q = r * (1.15 - 0.22 * abs(k - 2))
                d.ellipse((x + a - q, y - q, x + a + q, y + q * 0.7), fill=(255, 255, 255))
        d.ellipse((1010, 90, 1110, 190), fill=(255, 246, 190))
    _fondo("playa", (54, 156, 232), (206, 238, 250), nubes, 0.95)
    T.plano((0, 16, 0.02), (70, 17), mat((28, 148, 184), "liso", 0.12))
    for k, (y, c) in enumerate(((7.7, (120, 214, 214)), (8.6, (64, 184, 200)))):
        T.plano((0, y, 0.03 + 0.005 * (1 - k)), (70, 1.8), mat(c, "liso", 0.15))
    espuma = mat((252, 254, 255), "liso", 0.6)
    for y0, g in ((6.75, 0.13), (9.3, 0.07), (11.2, 0.05)):
        for k in range(60):
            x = -12 + 0.4 * k
            esfera((x, y0 + 0.22 * math.sin(k * 0.55 + y0), 0.03), (0.30, g, 0.05), espuma, 12)
    _palmera(-3.9, 5.0, 4.6, 0.9, 1)
    _palmera(4.7, 5.6, 5.2, -1.0, 2)
    # sombrilla, camastro y hielera
    x, y = 2.75, 4.5
    cilindro((x, y, 1.5), 0.045, 3.0, mat((250, 246, 236), "madera"), redondo=0)
    for k in range(12):
        a, b, pts = 2 * math.pi * k / 12, 2 * math.pi * (k + 1) / 12, []
        for j in range(6):
            u = j / 5
            for q in (a, (a + b) / 2, b):
                r = 1.45 * u * (1 if q != (a + b) / 2 else 0.97)
                pts.append((x + r * math.cos(q), y + r * math.sin(q), 3.1 - 0.62 * u ** 1.8))
        sketch3d._malla("gajo", pts, 3, mat(((236, 66, 70), (255, 250, 240))[k % 2], "tela"), 0.02)
    esfera((x, y, 3.16), 0.07, mat((236, 66, 70), "liso", 0.4), 16)
    lona, palo = mat((60, 170, 196), "tela"), mat((214, 160, 100), "madera")
    cubo((-2.2, 4.6, 0.42), (0.46, 0.95, 0.05), lona, 0.03)
    cubo((-2.2, 5.62, 0.82), (0.46, 0.05, 0.50), lona, 0.03, (-0.5, 0, 0))
    for sx in (-1, 1):
        cubo((-2.2 + sx * 0.46, 4.6, 0.36), (0.04, 1.0, 0.05), palo, 0.01)
        for dy in (-0.85, 0.85):
            cubo((-2.2 + sx * 0.46, 4.6 + dy, 0.18), (0.04, 0.05, 0.19), palo, 0.01)
    cubo((1.55, 4.3, 0.30), (0.48, 0.32, 0.30), mat((230, 60, 60), "liso", 0.35), 0.05)
    cubo((1.55, 4.3, 0.65), (0.50, 0.34, 0.07), mat((255, 252, 244), "liso", 0.35), 0.04)
    for k in range(3):
        cilindro((1.25 + 0.28 * k, 4.22, 0.86), 0.075, 0.36, mat(((130, 60, 30), (70, 160, 90), (240, 150, 50))[k], "liso", 0.15), redondo=0.4, lados=16)
    # pelota y castillo de arena
    esfera((-3.3, 3.5, 0.34), 0.34, mat((255, 250, 240), "liso", 0.3), 32)
    for k in range(3):
        T.toro((-3.3, 3.5, 0.34), 0.30, 0.055, mat(((236, 66, 70), (60, 130, 220), (250, 200, 50))[k], "liso", 0.3), (0.5 + k * 1.05, 0.4, k * 1.0))
    castillo = mat((226, 186, 124), "yeso")
    for dx, h in ((-0.36, 0.52), (0.36, 0.52), (0, 0.82)):
        cilindro((4.1 + dx, 3.5, h / 2), 0.21, h, castillo, redondo=0.05)
        T.cono((4.1 + dx, 3.5, h + 0.16), 0.25, 0.32, castillo, (0, 0, 0), 0.05)
    cubo((4.1, 3.4, 0.2), (0.48, 0.16, 0.2), castillo, 0.02)
    T.tubo(cilindro((0, 0, 0), 0.012, 1, palo, redondo=0, lados=8), (4.1, 3.5, 1.1), (4.1, 3.5, 1.5))
    T.plano((4.24, 3.5, 1.42), (0.28, 0.16), mat((236, 66, 70), "tela"), (math.pi / 2, 0, 0))
    tabla = _letrero("consulta", ("CONSULTAS LEGALES", "Y COCOS FRÍOS"), 900, 420, (250, 236, 200), ((30, 90, 140), (214, 70, 40)))
    cilindro((-0.35, 5.3, 0.9), 0.05, 1.8, palo, redondo=0)
    sketch3d._cuadro("cocos", tabla, -0.35, 1.95, 1.9, palo, y=5.2, giro=0.04)
    s["lampara"] = sketch3d._punto_de_luz((2.75, 3.4, 2.2), 60, (1.0, 0.9, 0.7), 0.5)


# ------------------------------------------------------------------ azotea de noche
def _azotea(s):
    from . import sketch3d
    T, azar = P.T, random.Random(11)
    mat, cubo, cilindro, esfera = T.mat, T.cubo, T.cilindro, T.esfera
    T.plano((0, -5, 0), (60, 24), mat((176, 96, 74), "losa"))
    for k in range(-9, 10):
        cubo((k * 1.3, -5, 0.002), (0.012, 12, 0.004), mat((130, 66, 52), "liso", 0.8), 0)

    def ciudad(d, w, h):
        for _ in range(150):
            x, y, r = azar.uniform(0, w), azar.uniform(0, h * 0.55), azar.choice((1, 1, 2))
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 250, 225))
        d.ellipse((1080, 110, 1200, 230), fill=(255, 244, 206))
        d.ellipse((1050, 96, 1160, 206), fill=(40, 38, 98))
        for capa, (tono, alto) in enumerate((((58, 50, 112), 230), ((36, 32, 80), 150))):
            x = -20
            while x < w:
                a, b = azar.randint(60, 140), azar.randint(alto // 2, alto)
                y0 = h * 0.86 - b
                d.rectangle((x, y0, x + a, h), fill=tono)
                for i in range(int(x) + 10, int(x) + a - 12, 20):
                    for j in range(int(y0) + 12, int(h * 0.86), 26):
                        if azar.random() < 0.42:
                            d.rectangle((i, j, i + 9, j + 13), fill=azar.choice(((255, 214, 120), (255, 236, 170), (255, 170, 90))))
                x += a + azar.randint(0, 10)
    _fondo("azotea", (26, 26, 78), (214, 110, 132), ciudad, 0.85, y=20.0)
    # pretil de tabique
    muro = mat((206, 116, 84), "yeso")
    cubo((0, 6.2, 0.55), (16, 0.16, 0.55), muro, 0.02)
    cubo((0, 6.2, 1.13), (16, 0.22, 0.05), mat((236, 214, 190), "yeso"), 0.02)
    # tinacos y tanque de gas
    negro = mat((38, 38, 46), "liso", 0.45)
    for x, y, e in ((-3.95, 4.9, 1.0), (3.9, 5.1, 0.92)):
        for dx in (-0.55, 0.55):
            cubo((x + dx, y, 0.42), (0.12, 0.5, 0.42), muro, 0.02)
        cubo((x, y, 0.88), (0.9, 0.72, 0.06), mat((190, 184, 176), "yeso"), 0.02)
        cilindro((x, y, 0.94 + 0.78 * e), 0.76 * e, 1.5 * e, negro, redondo=0.22)
        for k in range(4):
            T.toro((x, y, 1.2 + 0.34 * k * e), 0.77 * e, 0.030, negro)
        T.cono((x, y, 0.94 + 1.72 * e), 0.70 * e, 0.36 * e, negro, (0, 0, 0), 0.4)
        cilindro((x, y, 0.94 + 1.96 * e), 0.26 * e, 0.12, negro, redondo=0.2)
    cilindro((2.55, 5.3, 0.72), 0.32, 1.15, mat((226, 226, 230), "metal"), redondo=0.6)
    cilindro((2.55, 5.3, 1.38), 0.10, 0.2, mat((210, 60, 50), "liso", 0.4), redondo=0.2)
    # tendedero
    cuerda, palo = mat((240, 236, 226), "tela"), mat((130, 130, 140), "metal")
    for x in (-2.9, 2.9):
        cilindro((x, 4.35, 1.55), 0.045, 3.1, palo, redondo=0)
        cubo((x, 4.35, 3.0), (0.05, 0.35, 0.04), palo, 0.01)
    z = lambda x: 2.95 - 0.22 * (1 - (x / 2.9) ** 2)
    for a in range(14):
        x0, x1 = -2.9 + 5.8 * a / 14, -2.9 + 5.8 * (a + 1) / 14
        T.tubo(cilindro((0, 0, 0), 0.012, 1, cuerda, redondo=0, lados=8), (x0, 4.35, z(x0)), (x1, 4.35, z(x1)))
    for x, w, h, c in ((-2.15, 0.62, 0.85, (90, 190, 210)), (-1.15, 0.50, 0.62, (250, 246, 236)), (-0.2, 0.7, 0.95, (240, 110, 130)), (0.85, 0.44, 0.55, (255, 206, 80)), (1.85, 0.66, 0.82, (130, 200, 120))):
        q = [(x + w * (j / 8 - 0.5), 4.35 + 0.035 * math.sin(j * 1.9 + i * 0.4) * i / 6, z(x) - h * i / 6) for i in range(7) for j in range(9)]
        sketch3d._malla("ropa_tendida", q, 9, mat(c, "tela"), 0.015)
        for dx in (-0.4, 0.4):
            cubo((x + dx * w, 4.34, z(x) + 0.01), (0.022, 0.03, 0.06), mat((230, 170, 90), "madera"), 0.005)
    # foquitos y antena
    for fila, (y, z0) in enumerate(((3.7, 4.6), (5.6, 4.2))):
        for k in range(15):
            x = -5.2 + 0.75 * k
            zz = z0 - 0.4 * math.sin(math.pi * ((k * 0.75) % 5.25) / 5.25)
            esfera((x, y, zz), 0.075, mat(((255, 206, 110), (255, 130, 110), (130, 220, 200))[k % 3], "luz", 0.3, 3.2), 14)
            if k:
                T.tubo(cilindro((0, 0, 0), 0.010, 1, negro, redondo=0, lados=6), antes, (x, y, zz + 0.08))
            antes = (x, y, zz + 0.08)
    cilindro((1.2, 5.75, 1.9), 0.03, 2.4, palo, redondo=0)
    for k in range(5):
        T.tubo(cilindro((0, 0, 0), 0.014, 1, palo, redondo=0, lados=8), (1.2 - 0.6 + 0.07 * k, 5.75, 2.4 + 0.15 * k), (1.2 + 0.6 - 0.07 * k, 5.75, 2.4 + 0.15 * k))
    for x, c in ((-1.6, (206, 104, 70)), (-0.9, (70, 130, 190)), (0.3, (206, 104, 70))):     # macetas en cubetas
        cilindro((x, 5.55, 0.24), 0.26, 0.48, mat(c, "barro"), redondo=0.1)
        for k in range(8):
            a = k * 0.8
            esfera((x + 0.17 * math.cos(a), 5.55 + 0.17 * math.sin(a), 0.62 + 0.12 * (k % 3)), (0.15, 0.15, 0.20), mat((70, 150, 80) if k % 2 else (100, 180, 90), "liso", 0.6), 14)
    s["lampara"] = sketch3d._punto_de_luz((0, 3.2, 3.9), 60, (1.0, 0.76, 0.46), 0.5)


# ------------------------------------------------------------------ gimnasio de barrio
def _gimnasio(s):
    from . import sketch3d
    T = P.T
    mat, cubo, cilindro, esfera = T.mat, T.cubo, T.cilindro, T.esfera
    hule, acero, negro = mat((58, 62, 72), "liso", 0.75), mat((190, 194, 202), "metal"), mat((34, 34, 40), "liso", 0.5)
    T.plano((0, 0, 0), (60, 60), hule)
    for k in range(-8, 9):
        cubo((k * 1.25, 0, 0.001), (0.01, 9, 0.003), mat((40, 42, 50), "liso", 0.8), 0)
        cubo((0, k * 1.25, 0.001), (12, 0.01, 0.003), mat((40, 42, 50), "liso", 0.8), 0)
    cubo((0, -0.55, 0.018), (3.2, 2.0, 0.018), mat((38, 110, 190), "liso", 0.6), 0.02)      # colchoneta
    cubo((0, -0.55, 0.022), (3.0, 1.8, 0.018), mat((52, 130, 212), "liso", 0.6), 0.02)
    _muro((250, 206, 70), None)
    cubo((0, 5.96, 0.7), (15, 0.03, 0.7), mat((40, 44, 56), "yeso"), 0)
    cubo((0, 5.94, 1.44), (15, 0.03, 0.05), mat((226, 60, 50), "liso", 0.4), 0)
    # espejo
    cubo((-2.3, 5.92, 3.0), (1.75, 0.03, 1.3), mat((214, 226, 236), "metal", 0.08), 0.01)
    for z in (1.68, 4.32):
        cubo((-2.3, 5.88, z), (1.83, 0.05, 0.05), negro, 0.01)
    for x in (-4.1, -0.5):
        cubo((x, 5.88, 3.0), (0.05, 0.05, 1.37), negro, 0.01)
    sketch3d._cuadro("sudor", _letrero("sudor", ("SIN DOLOR", "NO HAY", "MENSUALIDAD"), 860, 640, (226, 48, 48), ((255, 255, 255), (255, 226, 90)), (255, 255, 255)), 1.15, 3.45, 1.75, negro, giro=0.03)
    sketch3d._cuadro("prohibido", _letrero("prohibido", ("PROHIBIDO", "LLORAR EN", "LAS PESAS"), 760, 600, (250, 246, 236), ((200, 40, 40), (40, 40, 48)), (200, 40, 40)), 4.35, 3.6, 1.35, acero, giro=-0.04)
    # rack de mancuernas
    for z in (0.55, 1.15):
        cubo((-2.4, 4.9, z), (1.6, 0.30, 0.04), acero, 0.01, (0.25, 0, 0))
        for k in range(5):
            x, r = -3.65 + 0.62 * k, 0.13 + 0.018 * k
            cilindro((x, 4.85, z + 0.18), 0.035, 0.42, acero, (0, math.pi / 2, 0), 0)
            for sx in (-1, 1):
                cilindro((x + sx * 0.17, 4.85, z + 0.18), r, 0.13, mat(((226, 60, 50), (60, 130, 220), (80, 180, 90), (240, 160, 40), (150, 80, 190))[k], "liso", 0.45), (0, math.pi / 2, 0), 0.25, 24)
    for x in (-3.95, -0.85):
        cubo((x, 4.95, 0.65), (0.05, 0.32, 0.65), negro, 0.01)
    # banca con barra
    cubo((1.25, 4.6, 0.52), (0.30, 0.95, 0.09), mat((200, 40, 44), "liso", 0.4), 0.05)
    for y in (3.9, 5.2):
        cubo((1.25, y, 0.22), (0.05, 0.05, 0.22), acero, 0.01)
    for sx in (-1, 1):
        cubo((1.25 + sx * 0.52, 5.25, 0.72), (0.05, 0.05, 0.72), acero, 0.01)
    cilindro((1.25, 5.2, 1.42), 0.035, 2.7, acero, (0, math.pi / 2, 0), 0)
    for sx in (-1, 1):
        for k, (r, c) in enumerate(((0.46, (40, 40, 48)), (0.38, (226, 60, 50)), (0.28, (240, 190, 50)))):
            cilindro((1.25 + sx * (0.86 + 0.12 * k), 5.2, 1.42), r, 0.10, mat(c, "liso", 0.45), (0, math.pi / 2, 0), 0.2)
    # costal
    x, y = 3.55, 4.6
    cubo((x, y, 4.9), (0.08, 1.4, 0.08), acero, 0.01)
    for k in range(4):
        a = k * math.pi / 2 + 0.4
        T.tubo(cilindro((0, 0, 0), 0.016, 1, acero, redondo=0, lados=8), (x, y, 4.8), (x + 0.28 * math.cos(a), y + 0.28 * math.sin(a), 3.55))
    cilindro((x, y, 2.45), 0.40, 2.2, mat((190, 34, 38), "liso", 0.35), redondo=0.35)
    for z in (1.75, 3.15):
        cilindro((x, y, z), 0.408, 0.14, mat((250, 246, 236), "liso", 0.4), redondo=0.1)
    esfera((4.75, 3.9, 0.55), 0.55, mat((130, 90, 200), "liso", 0.3), 40)      # pelota
    s["lampara"] = sketch3d._punto_de_luz((0.5, 3.4, 4.6), 60, (0.9, 0.95, 1.0), 0.4)


HACER = {"juzgado": _juzgado, "taqueria": _taqueria, "playa": _playa, "azotea": _azotea, "gimnasio": _gimnasio}


def existe(cual):
    from . import lugares_comunes
    return cual in HACER or cual in lugares_comunes.HACER


def armar(S, carpeta, cual):
    """Arma el lugar y su luz. El despacho lo hace pugberto.despacho."""
    from . import lugares_comunes
    T = P.T
    T._CARPETA[0] = str(carpeta)
    s = {"col": T.coleccion("esc_cobranza"), "papeles": []}
    with con_version(cual):
        (HACER.get(cual) or lugares_comunes.HACER[cual])(s)
    for nombre in ("cobranza", "hogar"):
        s[nombre] = T.vacio(nombre)
    T._COL[0] = None
    luz = HORAS[_hora(cual)][2] if _hora(cual) else LUZ[cual]
    if cual not in AFUERA and VERSION[0] > 1:            # adentro: tarde dorada o mañana fresca
        c = ((1.0, 0.90, 0.74), (0.88, 0.95, 1.06))[VERSION[0] - 2]
        luz = (tuple(min(1, a * b) for a, b in zip(luz[0], c)), luz[1], luz[2], tuple(min(1, a * (0.5 + 0.5 * b)) for a, b in zip(luz[3], c)))
    T.AMBIENTE["casa"] = luz
    S["cobranza"] = s


def banquito(cual):
    """Donde se sube el cliente: en cada lugar, otra cosa."""
    T = P.T
    from . import lugares_comunes
    if cual in lugares_comunes.HACER:
        return T._grupo("banco", lambda: lugares_comunes.banquito(cual))["raiz"]
    if cual not in ("taqueria", "playa", "azotea", "gimnasio"):
        return P.tomos()

    def hacer():
        mat, cubo, cilindro = T.mat, T.cubo, T.cilindro
        if cual in ("taqueria", "azotea"):                    # rejas de refresco
            for z, c, texto in ((0.25, (214, 44, 44), "REFRESCOS"), (0.75, (40, 110, 190), "EL FIADOR")):
                m = mat(c, "liso", 0.4)
                cubo((0, 0, z), (0.86, 0.54, 0.235), m, 0.05)
                for sx in (-1, 1):
                    cubo((sx * 0.80, -0.55, z), (0.07, 0.03, 0.235), m, 0.02)
                for dz in (-0.2, 0.2):
                    cubo((0, -0.555, z + dz), (0.86, 0.03, 0.04), m, 0.015)
                T.texto(texto, (0, -0.585, z), 0.24, mat((255, 250, 236), "liso", 0.4), 0.008)
        elif cual == "playa":                                 # hielera grande
            cubo((0, 0, 0.42), (0.88, 0.56, 0.42), mat((40, 150, 200), "liso", 0.35), 0.08)
            cubo((0, 0, 0.92), (0.92, 0.60, 0.09), mat((255, 252, 244), "liso", 0.35), 0.06)
            T.texto("COCOS FRÍOS", (0, -0.585, 0.44), 0.25, mat((255, 250, 236), "liso", 0.4), 0.008)
        else:                                                 # discos de pesas apilados
            for k, (r, c) in enumerate((((0.96, (40, 40, 48)), (0.92, (226, 60, 50)), (0.88, (60, 130, 220)), (0.84, (240, 190, 50))))):
                cilindro((0, 0, 0.125 + 0.25 * k), r, 0.245, mat(c, "liso", 0.45), redondo=0.25)
            T.texto("20 KG", (0, -0.955, 0.375), 0.22, mat((255, 250, 236), "liso", 0.4), 0.008)
    return T._grupo("banco", hacer)["raiz"]
