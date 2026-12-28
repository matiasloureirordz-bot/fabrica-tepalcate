"""Los lugares de todos los días donde el Lic. Pugberto da consulta: la tienda, el banco, el mercado, una sala, el camión y el parque.

Siguen las mismas reglas que lugares.py: lo que hay va de y = 3.4 para atrás. lugares.py los junta con los demás y les pone luz y versión."""
import math
import random
from . import pugberto as P
from .lugares import _fondo, _letrero, _muro


def _a():
    T = P.T
    return T, T.mat, T.cubo, T.cilindro, T.esfera


def _cuadros(claro, oscuro, lado=1.0, brillo=0.35):
    T, mat, *_ = _a()
    a, b = mat(claro, "liso", brillo), mat(oscuro, "liso", brillo)
    n = int(11 / lado)
    for x in range(-n, n + 1):
        for y in range(-int(11 / lado), int(7 / lado)):
            T.plano((x * lado, y * lado, 0.001), (lado, lado), a if (x + y) % 2 else b)


def _anuncio(nombre, renglones, x, z, ancho, fondo, tinta, marco, giro=0.0, y=5.80, w=900, h=560, orilla=None):
    from . import sketch3d
    sketch3d._cuadro(nombre, _letrero(nombre, renglones, w, h, fondo, tinta, orilla), x, z, ancho, marco, y=y, giro=giro)


def _planta(x, y, e=1.0, maceta=(206, 104, 70)):
    T, mat, cubo, cilindro, esfera = _a()
    cilindro((x, y, 0.28 * e), 0.30 * e, 0.56 * e, mat(maceta, "barro"), redondo=0.12)
    for k in range(9):
        a, r = k * 2.4, 0.10 + 0.05 * (k % 3)
        q = esfera((x + r * 1.6 * e * math.cos(a), y + r * 1.6 * e * math.sin(a), (0.95 + 0.13 * k) * e), (0.13 * e, 0.07 * e, 0.36 * e), mat((66, 146, 82) if k % 2 else (104, 184, 96), "liso", 0.5), 18)
        q.rotation_euler = (0.55 * math.sin(a), -0.55 * math.cos(a), a)


# ------------------------------------------------------------------ tienda de aparatos a crédito
def _tienda(s):
    from . import sketch3d
    T, mat, cubo, cilindro, esfera = _a()
    negro, acero, blanco = mat((36, 38, 46), "liso", 0.3), mat((196, 200, 208), "metal"), mat((250, 250, 252), "liso", 0.25)
    amarillo, rojo = mat((255, 212, 60), "liso", 0.4), mat((226, 44, 52), "liso", 0.4)
    _cuadros((214, 222, 232), (172, 192, 212), 1.0, 0.5)
    _muro((36, 150, 176), None)
    cubo((0, 5.93, 5.25), (15, 0.06, 0.32), amarillo, 0.02)
    cubo((0, 5.93, 0.16), (15, 0.05, 0.16), mat((24, 96, 120), "liso", 0.5), 0.01)
    pantallas = ((255, 120, 90), (110, 210, 120), (110, 150, 255), (250, 200, 70), (220, 110, 220), (90, 210, 220))
    for k in range(6):                                                      # la pared de teles
        x, z = -4.3 + 1.75 * (k % 3), 2.55 + 1.22 * (k // 3)
        cubo((x, 5.84, z), (0.78, 0.06, 0.50), negro, 0.03)
        cubo((x, 5.77, z), (0.71, 0.01, 0.43), mat(pantallas[k], "luz", 0.3, 1.0), 0.01)
        esfera((x - 0.28 + 0.1 * k, 5.76, z + 0.05), (0.16, 0.01, 0.16), mat((255, 252, 236), "luz", 0.3, 1.4), 20)
        cubo((x + 0.1, 5.755, z - 0.28), (0.45, 0.01, 0.05), mat((255, 255, 255), "luz", 0.3, 1.2), 0.005)
    for k in range(3):                                                      # lavadoras
        x = -4.35 + 1.15 * k
        cubo((x, 5.0, 0.66), (0.50, 0.48, 0.66), blanco, 0.06)
        T.toro((x, 4.51, 0.60), 0.29, 0.055, acero, (math.pi / 2, 0, 0))
        cilindro((x, 4.52, 0.60), 0.27, 0.05, mat((70, 110, 150), "liso", 0.1), (math.pi / 2, 0, 0), 0.1)
        cubo((x, 4.51, 1.14), (0.42, 0.02, 0.09), mat((200, 208, 218), "liso", 0.4), 0.01)
        cilindro((x + 0.28, 4.48, 1.14), 0.06, 0.05, negro, (math.pi / 2, 0, 0), 0.2)
        cubo((x, 4.86, 1.52), (0.27, 0.02, 0.17), (amarillo, rojo)[k % 2], 0.02, (0.2, 0, 0))
    for x, c in ((3.0, (232, 236, 240)), (4.15, (206, 60, 60))):            # refrigeradores
        m = mat(c, "liso", 0.25)
        cubo((x, 5.05, 1.05), (0.52, 0.50, 1.03), m, 0.08)
        cubo((x, 5.05, 2.52), (0.52, 0.50, 0.42), m, 0.08)
        for z, h in ((1.45, 0.34), (2.45, 0.2)):
            cubo((x - 0.36, 4.50, z), (0.035, 0.04, h), acero, 0.02)
    cubo((1.35, 5.0, 0.62), (0.56, 0.48, 0.62), mat((60, 64, 76), "liso", 0.3), 0.04)          # estufa
    cubo((1.35, 4.51, 0.55), (0.42, 0.02, 0.28), mat((255, 170, 90), "luz", 0.3, 0.6), 0.02)
    cubo((1.35, 4.47, 0.92), (0.44, 0.03, 0.025), acero, 0.01)
    for k in range(4):
        cilindro((1.05 + 0.2 * k, 4.50, 1.09), 0.055, 0.05, acero, (math.pi / 2, 0, 0), 0.2)
        cilindro((1.12 + 0.46 * (k % 2), 4.82 + 0.36 * (k // 2), 1.27), 0.15, 0.04, negro, redondo=0.2)
    _anuncio("enganche", ("ENGANCHE: $0", "SUSTO: $15,000"), 1.75, 3.85, 2.3, (226, 44, 52), ((255, 255, 255), (255, 226, 80)), amarillo, 0.03, orilla=(255, 226, 80))
    _anuncio("facilito", ("PAGUE", "FACILITO", "(3 AÑOS)"), 4.45, 3.95, 1.5, (255, 214, 64), ((40, 50, 90), (214, 40, 48)), blanco, -0.04, w=700, h=560)
    for x, y in ((-5.0, 3.9), (4.9, 3.6)):                                  # globos
        for k, c in enumerate(((226, 44, 52), (255, 212, 60), (60, 130, 220))):
            bx, bz = x + 0.30 * (k - 1), 2.9 + 0.32 * (k % 2)
            esfera((bx, y, bz), (0.27, 0.27, 0.33), mat(c, "liso", 0.2), 28)
            T.tubo(cilindro((0, 0, 0), 0.008, 1, blanco, redondo=0, lados=6), (bx, y, bz - 0.32), (x, y, 0.3))
        cubo((x, y, 0.15), (0.16, 0.16, 0.15), rojo, 0.04)
    s["lampara"] = sketch3d._punto_de_luz((0, 3.4, 4.6), 60, (1.0, 0.96, 0.88), 0.5)


# ------------------------------------------------------------------ banco
def _banco(s):
    from . import sketch3d
    T, mat, cubo, cilindro, esfera = _a()
    verde, oro, marmol = mat((26, 112, 92), "liso", 0.4), mat((226, 176, 70), "metal"), mat((236, 232, 224), "liso", 0.25)
    nogal, vidrio = mat((150, 92, 56), "madera"), mat((186, 224, 230), "liso", 0.06)
    _cuadros((222, 214, 200), (164, 184, 174), 1.25, 0.5)
    _muro((222, 232, 222), None)
    cubo((0, 5.92, 5.2), (15, 0.08, 0.42), verde, 0.02)
    T.texto("BANCO DEL AHORCO", (0.2, 5.80, 5.06), 0.42, oro, 0.03)
    cubo((0, 4.9, 0.60), (5.6, 0.45, 0.60), verde, 0.03)
    cubo((0, 4.8, 1.24), (5.7, 0.60, 0.06), marmol, 0.02)
    for k in range(5):                                                      # ventanillas
        x = -4.4 + 2.2 * k
        cubo((x, 4.43, 0.60), (0.85, 0.02, 0.40), mat((36, 134, 110), "liso", 0.4), 0.02)
        for sx in (-1, 1):
            cubo((x + sx * 1.02, 4.9, 2.35), (0.09, 0.20, 1.08), nogal, 0.02)
        cubo((x, 4.9, 3.46), (1.10, 0.22, 0.12), nogal, 0.02)
        cubo((x, 5.1, 2.35), (0.95, 0.02, 1.05), vidrio, 0.01)
        cubo((x, 4.66, 3.22), (0.62, 0.03, 0.16), mat((40, 46, 52), "liso", 0.4), 0.02)
        T.texto(("CERRADA", "CERRADA", "CAJA 3", "CERRADA", "EN COMIDA")[k], (x, 4.61, 3.16), 0.17, mat((255, 110, 90) if k != 2 else (120, 240, 140), "luz", 0.3, 1.6), 0.005)
        cubo((x, 4.45, 1.36), (0.24, 0.16, 0.05), oro, 0.02)
    for x, y in ((-4.7, 3.7), (-3.1, 3.7), (3.1, 3.7), (4.7, 3.7)):          # la fila
        cilindro((x, y, 0.04), 0.24, 0.08, oro, redondo=0.3)
        cilindro((x, y, 0.55), 0.04, 1.0, oro, redondo=0)
        esfera((x, y, 1.08), 0.08, oro, 20)
    cinta = mat((176, 32, 44), "tela")
    for x0 in (-4.7, 3.1):
        for a in range(10):
            z = lambda u: 0.94 - 0.24 * math.sin(math.pi * u)
            T.tubo(cilindro((0, 0, 0), 0.035, 1, cinta, redondo=0, lados=10), (x0 + 0.16 * a, 3.7, z(a / 10)), (x0 + 0.16 * (a + 1), 3.7, z((a + 1) / 10)))
    _anuncio("tasa", ("TASA FIJA", "(FIJO SUBE)"), -2.6, 4.18, 1.75, (250, 246, 234), ((26, 112, 92), (200, 44, 44)), oro, 0.03, y=4.60, w=900, h=420)
    _anuncio("pluma", ("LA PLUMA", "NO SE PRESTA"), 2.5, 4.18, 1.75, (26, 90, 76), ((255, 226, 120), (255, 255, 255)), oro, -0.03, y=4.60, w=900, h=420)
    _planta(-5.5, 4.0, 1.25, (240, 236, 228))
    _planta(5.6, 4.0, 1.25, (240, 236, 228))
    s["lampara"] = sketch3d._punto_de_luz((0, 3.2, 4.6), 60, (1.0, 0.95, 0.86), 0.5)


# ------------------------------------------------------------------ mercado
def _huacal(x, y, z, w, d, h, madera):
    T, mat, cubo, *_ = _a()
    for k in range(3):
        for sy in (-1, 1):
            cubo((x, y + sy * d, z + h * (0.2 + 0.32 * k) * 2 - h * 0.15), (w, 0.02, h * 0.24), madera, 0.01)
        for sx in (-1, 1):
            cubo((x + sx * w, y, z + h * (0.2 + 0.32 * k) * 2 - h * 0.15), (0.02, d, h * 0.24), madera, 0.01)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cubo((x + sx * (w - 0.04), y + sy * (d - 0.04), z + h), (0.05, 0.05, h), madera, 0.01)


def _mercado(s):
    from . import sketch3d
    T, mat, cubo, cilindro, esfera = _a()
    azar, madera, palo = random.Random(5), mat((206, 156, 100), "madera"), mat((130, 84, 50), "madera")
    _cuadros((214, 196, 174), (198, 176, 152), 1.1, 0.6)
    _muro((240, 130, 96), None)
    cubo((0, 5.94, 0.6), (15, 0.04, 0.6), mat((60, 150, 140), "yeso"), 0)
    frutas = (((232, 60, 48), 0.13), ((250, 160, 40), 0.14), ((130, 196, 70), 0.13), ((250, 214, 70), 0.12), ((150, 70, 160), 0.11), ((70, 150, 80), 0.16))
    for lado, x0 in ((0, -3.5), (1, 3.4)):                                   # dos puestos
        for sx in (-1, 1):
            cilindro((x0 + sx * 1.75, 4.0, 1.75), 0.055, 3.5, palo, redondo=0, lados=16)
        cubo((x0, 4.75, 0.42), (1.75, 0.70, 0.42), madera, 0.02)
        for k in range(6):
            c, r = frutas[(k + 3 * lado) % 6]
            cx, cy, cz = x0 - 1.12 + 1.12 * (k % 3), 4.45 + 0.75 * (k // 3), 0.86 + 0.32 * (k // 3)
            _huacal(cx, cy, cz, 0.50, 0.33, 0.13, madera)
            m = mat(c, "liso", 0.3)
            for capa, (nx, ny) in enumerate(((3, 2), (2, 2), (2, 1))):
                for i in range(nx):
                    for j in range(ny):
                        esfera((cx + (i - (nx - 1) / 2) * r * 2.1, cy + (j - (ny - 1) / 2) * r * 2.0, cz + 0.20 + capa * r * 1.45), (r, r, r * azar.uniform(0.9, 1.05)), m, 18)
            cubo((cx, cy - 0.36, cz + 0.34), (0.20, 0.01, 0.12), mat((255, 250, 220), "papel"), 0.005, (-0.1, 0, 0))
        tono = ((226, 60, 60), (60, 140, 200))[lado]
        for k in range(9):                                                  # el toldo rayado, con su orilla de ondas
            x = x0 - 1.76 + 0.44 * k
            m = mat(tono if k % 2 else (255, 250, 238), "tela")
            cubo((x, 4.35, 3.42), (0.22, 1.0, 0.025), m, 0.01, (0.30, 0, 0))
            cilindro((x, 3.40, 3.08), 0.22, 0.03, m, (math.pi / 2, 0, 0), 0)
    _anuncio("marchante", ("PÁSELE", "MARCHANTE"), -2.0, 4.45, 1.9, (255, 214, 64), ((206, 40, 60), (30, 90, 140)), palo, 0.03, w=900, h=440)
    _anuncio("porkilo", ("ABOGADO", "POR KILO"), 2.0, 4.45, 1.9, (40, 130, 90), ((255, 255, 255), (255, 224, 90)), palo, -0.03, w=900, h=440)
    for x, y, z, e in ((-0.55, 4.9, 3.0, 1.0), (0.95, 5.2, 3.35, 0.85)):    # piñatas
        T.tubo(cilindro((0, 0, 0), 0.012, 1, palo, redondo=0, lados=8), (x, y, z), (x, y, 7))
        esfera((x, y, z), 0.34 * e, mat((236, 60, 130), "papel"), 28)
        for k in range(7):
            a = 2 * math.pi * k / 7
            c = ((250, 200, 50), (60, 180, 200), (120, 200, 80), (160, 90, 200))[k % 4]
            T.cono((x + 0.55 * e * math.cos(a), y, z + 0.55 * e * math.sin(a)), 0.15 * e, 0.52 * e, mat(c, "papel"), (0, math.pi / 2 - a, 0), 0.02)
    for k in range(4):                                                      # costales
        x = -0.95 + 0.63 * k
        cilindro((x, 5.2, 0.38), 0.29, 0.76, mat((214, 186, 136), "tela"), redondo=0.35)
        esfera((x, 5.2, 0.72), (0.25, 0.25, 0.14), mat(((150, 40, 34), (60, 44, 40), (240, 220, 170), (190, 110, 50))[k], "yeso"), 20)
    from .lugares import _picado
    for k in range(17):
        x = -5.6 + 0.7 * k
        s["papeles"].append(T.plano((x, 3.9, 5.30 - 0.3 * math.sin(math.pi * ((k * 0.7) % 3.5) / 3.5)), (0.60, 0.54), _picado(((236, 60, 120), (60, 180, 200), (250, 190, 40), (120, 200, 80), (160, 90, 200))[k % 5], k % 5), (math.pi / 2, 0, 0)))
    s["lampara"] = sketch3d._punto_de_luz((0, 3.4, 4.2), 60, (1.0, 0.84, 0.6), 0.5)


# ------------------------------------------------------------------ la sala de una casa
def _hogar(s):
    from . import sketch3d
    T, mat, cubo, cilindro, esfera = _a()
    madera, oscura, crema = mat((176, 116, 70), "madera"), mat((120, 74, 46), "madera"), mat((250, 244, 230), "liso", 0.4)
    for k in range(-12, 13):                                                # duela
        cubo((k * 0.6, 0, 0.001), (0.292, 9, 0.004), madera if k % 2 else mat((188, 128, 80), "madera"), 0)
    T.plano((0, 0, 0), (60, 60), oscura)
    cilindro((0, 0.2, 0.012), 3.5, 0.02, mat((216, 90, 80), "tela"), redondo=0, lados=64)
    cilindro((0, 0.2, 0.016), 3.1, 0.02, mat((250, 226, 184), "tela"), redondo=0, lados=64)
    cilindro((0, 0.2, 0.020), 2.7, 0.02, mat((60, 140, 150), "tela"), redondo=0, lados=64)
    _muro((246, 190, 170), None)
    cubo((0, 5.95, 0.22), (15, 0.05, 0.22), crema, 0.01)
    sofa, claro = mat((52, 128, 140), "tela"), mat((70, 150, 160), "tela")   # el sillón
    x, y = 2.35, 4.9
    cubo((x, y, 0.45), (1.75, 0.62, 0.30), sofa, 0.10)
    cubo((x, y + 0.45, 1.10), (1.75, 0.24, 0.62), sofa, 0.16)
    for sx in (-1, 1):
        cubo((x + sx * 1.72, y, 0.72), (0.24, 0.66, 0.50), sofa, 0.16)
        cubo((x + sx * 0.76, y - 0.06, 0.82), (0.72, 0.56, 0.15), claro, 0.10)
        cubo((x + sx * 1.15, y + 0.05, 1.20), (0.32, 0.12, 0.32), mat((250, 196, 70) if sx > 0 else (236, 100, 90), "tela"), 0.10, (-0.25, 0, 0.15 * sx))
    cubo((-2.7, 5.2, 0.42), (1.45, 0.42, 0.34), oscura, 0.03)                # mueble con la tele
    for sx in (-1, 1):
        cubo((-2.7 + sx * 0.70, 4.77, 0.42), (0.64, 0.02, 0.26), madera, 0.02)
        esfera((-2.7 + sx * 0.18, 4.73, 0.42), 0.04, mat((226, 176, 70), "metal"), 14)
    cubo((-2.7, 5.25, 1.55), (1.05, 0.07, 0.64), mat((34, 36, 44), "liso", 0.3), 0.04)
    cubo((-2.7, 5.17, 1.55), (0.97, 0.01, 0.56), mat((110, 170, 230), "luz", 0.3, 0.7), 0.01)
    cubo((-2.7, 5.2, 0.84), (0.35, 0.18, 0.05), mat((34, 36, 44), "liso", 0.3), 0.02)
    cubo((-2.7, 5.9, 3.55), (1.15, 0.05, 1.0), crema, 0.02)                  # ventana con cortinas
    cubo((-2.7, 5.85, 3.55), (1.03, 0.02, 0.88), mat((160, 216, 250), "luz", 0.3, 0.9), 0.01)
    cubo((-2.7, 5.80, 3.55), (0.04, 0.03, 0.88), crema, 0.01)
    cubo((-2.7, 5.80, 3.55), (1.03, 0.03, 0.04), crema, 0.01)
    cilindro((-2.7, 5.66, 4.72), 0.04, 3.4, oscura, (0, math.pi / 2, 0), 0)
    for sx in (-1, 1):
        for k in range(5):
            cilindro((-2.7 + sx * (0.92 + 0.13 * k), 5.68 - 0.03 * (k % 2), 3.55), 0.085, 2.3, mat((250, 206, 90), "tela"), redondo=0.05, lados=16)
    _anuncio("hipoteca", ("HOGAR DULCE", "HIPOTECA"), 1.35, 3.55, 2.1, (250, 244, 226), ((206, 70, 70), (50, 110, 120)), madera, -0.02, w=900, h=560, orilla=(206, 70, 70))
    _anuncio("cuadrito", ("DEBO,", "LUEGO", "EXISTO"), 3.75, 3.5, 1.15, (52, 90, 120), ((255, 236, 170), (255, 255, 255)), mat((226, 176, 70), "metal"), 0.04, w=560, h=640)
    cilindro((4.75, 5.0, 0.04), 0.30, 0.08, oscura, redondo=0.3)             # lámpara de pie
    cilindro((4.75, 5.0, 1.35), 0.035, 2.6, oscura, redondo=0)
    T.cono((4.75, 5.0, 2.75), 0.52, 0.62, mat((255, 226, 160), "luz", 0.3, 1.1), (0, 0, 0), 0.30)
    _planta(-4.85, 4.7, 1.2, (240, 236, 228))
    s["lampara"] = sketch3d._punto_de_luz((4.4, 4.3, 2.7), 70, (1.0, 0.80, 0.52), 0.4)


# ------------------------------------------------------------------ el camión
def _camion(s):
    from . import sketch3d
    T, mat, cubo, cilindro, esfera = _a()
    lamina, acero, negro = mat((238, 240, 236), "liso", 0.4), mat((206, 210, 216), "metal"), mat((44, 46, 54), "liso", 0.6)
    amarillo, tela = mat((255, 206, 50), "liso", 0.3), mat((44, 104, 190), "tela")
    T.plano((0, 0, 0), (60, 60), mat((92, 98, 108), "liso", 0.7))
    for k in range(-14, 15):
        cubo((k * 0.42, 0, 0.003), (0.03, 9, 0.006), mat((74, 80, 90), "liso", 0.7), 0)

    def ciudad(d, w, h):
        azar, x = random.Random(9), -10
        while x < w:
            a, b = azar.randint(60, 130), azar.randint(20, 90)
            d.rectangle((x, h * 0.80 - b, x + a, h), fill=azar.choice(((226, 150, 110), (120, 170, 190), (236, 196, 120), (130, 176, 140), (240, 226, 200))))
            for i in range(int(x) + 10, int(x) + a - 14, 22):
                for j in range(int(h * 0.80 - b) + 10, int(h * 0.90), 26):
                    d.rectangle((i, j, i + 9, j + 13), fill=(96, 120, 140))
            x += a + azar.randint(0, 26)
    _fondo("camion", (90, 180, 240), (222, 240, 250), ciudad, 0.95, y=16.0)
    cubo((0, 5.9, 0.80), (15, 0.10, 0.80), mat((40, 150, 130), "liso", 0.4), 0.01)      # el costado: lámina, ventanas y techo
    cubo((0, 5.78, 1.62), (15, 0.05, 0.06), amarillo, 0.02)
    cubo((0, 5.9, 6.75), (15, 0.10, 3.0), lamina, 0.01)
    for k in range(-3, 4):
        x = k * 2.35
        cubo((x, 5.9, 2.7), (0.16, 0.12, 1.12), lamina, 0.04)
        cubo((x + 1.17, 5.86, 3.05), (1.02, 0.03, 0.03), negro, 0.01)
        for z in (1.72, 3.72):
            cubo((x + 1.17, 5.84, z), (1.05, 0.04, 0.05), negro, 0.02)
    for k, c in enumerate(((255, 120, 90), (120, 200, 90), (90, 150, 240), (250, 200, 60), (200, 110, 210))):    # anuncios de arriba
        cubo((-4.6 + 2.3 * k, 5.74, 4.18), (1.0, 0.02, 0.28), mat(c, "papel"), 0.01)
    for fila, x in enumerate((-4.35, -2.75, 2.45, 4.05)):                    # asientos
        for sx in (-0.36, 0.36):
            cubo((x + sx, 4.75, 0.66), (0.33, 0.36, 0.10), tela, 0.07)
            cubo((x + sx, 5.12, 1.28), (0.33, 0.10, 0.58), tela, 0.09)
            cubo((x + sx, 5.03, 1.66), (0.24, 0.03, 0.10), amarillo, 0.03)
        cubo((x, 4.8, 0.28), (0.10, 0.25, 0.28), negro, 0.02)
        cilindro((x + 0.74, 5.1, 1.95), 0.03, 0.55, amarillo, (0, math.pi / 2, 0), 0.4)
    for x in (-3.55, -0.9, 1.45, 3.25):                                     # tubos y agarraderas
        cilindro((x, 4.2, 2.6), 0.045, 5.2, amarillo, redondo=0, lados=20)
    cilindro((0, 4.2, 4.65), 0.045, 14, acero, (0, math.pi / 2, 0), 0)
    for k in range(9):
        x = -4.7 + 1.18 * k
        cubo((x, 4.2, 4.38), (0.035, 0.012, 0.25), negro, 0.005)
        T.toro((x, 4.2, 4.0), 0.15, 0.03, mat((250, 246, 236), "liso", 0.3), (math.pi / 2, 0, 0))
    _anuncio("chofer", ("NO DISTRAIGA", "AL ABOGADO"), 0.28, 2.75, 1.75, (255, 214, 60), ((40, 44, 60), (200, 40, 44)), negro, 0.0, y=5.70, w=900, h=480)
    _anuncio("bajada", ("BAJADA", "POR ATRÁS"), 5.0, 2.75, 1.3, (214, 44, 48), ((255, 255, 255), (255, 230, 120)), negro, 0.0, y=5.70, w=800, h=480)
    s["lampara"] = sketch3d._punto_de_luz((0, 3.4, 4.6), 60, (1.0, 0.97, 0.90), 0.6)


# ------------------------------------------------------------------ el parque
def _arbol(x, y, e, semilla, copa=((92, 178, 84), (120, 204, 96), (74, 154, 78))):
    T, mat, cubo, cilindro, esfera = _a()
    azar, tronco = random.Random(semilla), mat((140, 92, 60), "madera")
    T.cono((x, y, 1.0 * e), 0.24 * e, 2.0 * e, tronco, (0, 0, 0), 0.15 * e)
    for k in range(11):
        a, r = 2.4 * k, (0.25 + 0.07 * k) * e
        esfera((x + r * math.cos(a), y + 0.7 * r * math.sin(a), (2.45 + azar.uniform(-0.25, 0.85)) * e), azar.uniform(0.48, 0.70) * e, mat(copa[k % 3], "yeso"), 26)


def _parque(s):
    from . import sketch3d
    T, mat, cubo, cilindro, esfera = _a()
    azar, piedra, blanco = random.Random(4), mat((222, 208, 190), "yeso"), mat((250, 248, 240), "liso", 0.4)
    T.plano((0, 0, 0), (70, 70), mat((128, 196, 92), "yeso"))
    T.plano((0, -4, 0.004), (7.4, 15.4), mat((222, 184, 138), "yeso"))
    for sx in (-1, 1):
        for k in range(11):
            cubo((sx * 3.75, -7 + 1.02 * k, 0.07), (0.10, 0.46, 0.08), piedra, 0.03)

    def cerros(d, w, h):
        for x, y, r in ((300, 220, 44), (1150, 170, 54), (820, 320, 32)):
            for k in range(5):
                q = r * (1.15 - 0.22 * abs(k - 2))
                d.ellipse((x + (k - 2) * r * 0.9 - q, y - q, x + (k - 2) * r * 0.9 + q, y + q * 0.7), fill=(255, 255, 255))
        for x, r, c in ((250, 420, (130, 190, 150)), (900, 520, (112, 178, 136)), (1450, 420, (138, 196, 150))):
            d.ellipse((x - r, h * 0.70, x + r, h * 0.70 + r), fill=c)
    _fondo("parque", (72, 170, 240), (214, 240, 250), cerros, 0.95)
    for x, y, e, q in ((-4.6, 5.4, 1.25, 1), (4.7, 5.8, 1.35, 2), (-2.2, 8.5, 1.1, 3), (2.6, 9.0, 1.2, 4), (-6.5, 9.0, 1.4, 5), (7.0, 9.5, 1.3, 6)):
        _arbol(x, y, e, q)
    x, y = 0.3, 7.0                                                          # el quiosco
    cilindro((x, y, 0.35), 1.75, 0.7, piedra, redondo=0.05, lados=8)
    for k in range(8):
        a = 2 * math.pi * (k + 0.5) / 8
        px, py = x + 1.5 * math.cos(a), y + 1.5 * math.sin(a)
        cilindro((px, py, 1.75), 0.055, 2.2, blanco, redondo=0, lados=16)
        b = a + 2 * math.pi / 8
        if abs(math.sin((a + b) / 2) + 1) > 0.2:
            T.tubo(cilindro((0, 0, 0), 0.04, 1, blanco, redondo=0, lados=10), (px, py, 1.25), (x + 1.5 * math.cos(b), y + 1.5 * math.sin(b), 1.25))
    T.cono((x, y, 3.25), 1.95, 0.9, mat((206, 70, 60), "barro"), (0, 0, 0), 0.25)
    esfera((x, y, 3.8), 0.16, mat((226, 176, 70), "metal"), 20)
    for bx, by, g in ((-2.75, 4.5, 0.12), (3.1, 4.5, -0.12)):                # bancas de fierro
        fierro = mat((40, 104, 84), "liso", 0.35)
        for k in range(4):
            cubo((bx, by - 0.24 + 0.16 * k, 0.55), (0.92, 0.06, 0.03), fierro, 0.02, (0, 0, g))
            cubo((bx, by + 0.36, 0.76 + 0.17 * k), (0.92, 0.025, 0.06), fierro, 0.02, (-0.12, 0, g))
        for sx in (-0.8, 0.8):
            cubo((bx + sx, by + 0.05, 0.27), (0.05, 0.32, 0.27), fierro, 0.02, (0, 0, g))
    for k in range(34):                                                      # flores
        fx, fy = azar.choice((-1, 1)) * azar.uniform(4.0, 6.5), azar.uniform(-1.5, 5)
        cilindro((fx, fy, 0.12), 0.012, 0.24, mat((70, 150, 70), "liso", 0.6), redondo=0, lados=8)
        esfera((fx, fy, 0.27), (0.085, 0.085, 0.06), mat(azar.choice(((250, 90, 120), (255, 214, 70), (250, 250, 250), (170, 110, 230))), "liso", 0.5), 12)
    gx, gy = -4.4, 3.7                                                       # el globero
    cilindro((gx, gy, 0.9), 0.03, 1.8, blanco, redondo=0)
    for k in range(9):
        a = 2.4 * k
        q = (gx + 0.12 * math.sqrt(k + 1) * 1.7 * math.cos(a), gy + 0.18 * math.sin(a), 2.5 + 0.20 * math.sqrt(k + 1) * math.sin(a) * 1.6)
        esfera(q, (0.23, 0.23, 0.28), mat(((236, 66, 70), (255, 206, 60), (60, 150, 230), (240, 110, 180), (120, 200, 90))[k % 5], "liso", 0.18), 24)
        T.tubo(cilindro((0, 0, 0), 0.007, 1, blanco, redondo=0, lados=6), (q[0], q[1], q[2] - 0.27), (gx, gy, 1.5))
    palo = mat((150, 98, 60), "madera")
    cilindro((-1.2, 5.2, 0.9), 0.05, 1.8, palo, redondo=0)
    _anuncio("sombra", ("CONSULTA $50", "CON SOMBRA $80"), -1.2, 1.9, 1.75, (250, 240, 210), ((40, 110, 80), (206, 60, 50)), palo, 0.03, y=5.1, w=900, h=430)
    s["lampara"] = sketch3d._punto_de_luz((0, 3.4, 3.6), 60, (1.0, 0.95, 0.8), 0.5)


HACER = {"tienda": _tienda, "banco": _banco, "mercado": _mercado, "hogar": _hogar, "camion": _camion, "parque": _parque}


def banquito(cual):
    T, mat, cubo, cilindro, esfera = _a()
    letra = mat((255, 250, 236), "liso", 0.4)
    if cual == "tienda":                                      # la caja de una lavadora
        carton = mat((206, 160, 106), "papel")
        cubo((0, 0, 0.5), (0.86, 0.54, 0.5), carton, 0.03)
        cubo((0, 0, 1.0), (0.12, 0.55, 0.005), mat((236, 214, 170), "liso", 0.3), 0)
        cubo((0, -0.545, 0.80), (0.12, 0.005, 0.2), mat((236, 214, 170), "liso", 0.3), 0)
        T.texto("FRÁGIL", (0, -0.555, 0.30), 0.32, mat((196, 40, 40), "liso", 0.5), 0.006)
    elif cual == "banco":                                     # caja fuerte
        acero, oro = mat((92, 104, 120), "metal"), mat((226, 176, 70), "metal")
        cubo((0, 0, 0.5), (0.86, 0.54, 0.5), acero, 0.06)
        cubo((0, -0.55, 0.5), (0.72, 0.03, 0.38), mat((120, 132, 150), "metal"), 0.03)
        cilindro((0.36, -0.61, 0.5), 0.15, 0.06, oro, (math.pi / 2, 0, 0), 0.2)
        for k in range(3):
            q = cilindro((0.36, -0.64, 0.5), 0.02, 0.46, oro, redondo=0.3)
            q.rotation_euler = (0, k * math.pi / 3, 0)
        T.texto("VACÍA", (-0.26, -0.59, 0.42), 0.22, letra, 0.006)
    elif cual == "mercado":                                   # huacales
        madera = mat((214, 164, 106), "madera")
        for z in (0.0, 0.5):
            _huacal(0, 0, z, 0.86, 0.54, 0.24, madera)
        cubo((0, 0, 0.985), (0.88, 0.56, 0.02), madera, 0.01)
        cubo((0, 0, 0.5), (0.80, 0.48, 0.46), mat((120, 80, 50), "madera"), 0.01)
    elif cual == "hogar":                                     # taburete acojinado
        cilindro((0, 0, 0.46), 0.88, 0.80, mat((236, 110, 96), "tela"), redondo=0.18, lados=48)
        cilindro((0, 0, 0.92), 0.90, 0.17, mat((250, 206, 90), "tela"), redondo=0.45, lados=48)
        for k in range(4):
            cilindro((0.6 * math.cos(k * math.pi / 2 + 0.78), 0.6 * math.sin(k * math.pi / 2 + 0.78), 0.05), 0.06, 0.1, mat((120, 74, 46), "madera"), redondo=0.2)
    elif cual == "camion":                                    # maleta de viaje
        piel, herraje = mat((170, 84, 50), "tela"), mat((226, 176, 70), "metal")
        cubo((0, 0, 0.5), (0.88, 0.52, 0.5), piel, 0.12)
        for sx in (-1, 1):
            cubo((sx * 0.5, 0, 0.5), (0.07, 0.535, 0.505), mat((112, 54, 34), "tela"), 0.02)
            cubo((sx * 0.5, -0.545, 0.62), (0.09, 0.02, 0.07), herraje, 0.02)
        cubo((0, -0.53, 0.35), (0.32, 0.01, 0.17), mat((255, 236, 170), "papel"), 0.01)
        T.texto("PRÓFUGO", (0, -0.545, 0.30), 0.14, mat((180, 40, 40), "liso", 0.5), 0.004)
    else:                                                     # jardinera de piedra
        cubo((0, 0, 0.46), (0.84, 0.52, 0.46), mat((214, 198, 178), "yeso"), 0.05)
        cubo((0, 0, 0.95), (0.92, 0.58, 0.05), mat((236, 224, 206), "yeso"), 0.03)
        for k in range(7):
            esfera((-0.72 + 0.24 * k, -0.60, 0.10 + 0.05 * (k % 2)), (0.13, 0.10, 0.14), mat((92, 178, 84), "yeso"), 16)
            esfera((-0.72 + 0.24 * k, -0.70, 0.18 + 0.05 * (k % 2)), 0.045, mat(((250, 90, 120), (255, 214, 70), (250, 250, 250))[k % 3], "liso", 0.5), 12)
