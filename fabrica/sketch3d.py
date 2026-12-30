"""El sketch de la familia de barro en 3D: Tepalcate, su mamá y su abuela en la sala que hace de oficina de cobranza.

Aquí vive lo que tresd.py no trae: la ropa de la mamá y la abuela, la oficina, las cosas del sketch (la panza en renta,
la chancla, la cuenta larguísima, la polilla y los toquidos) y su puesta en escena. Los personajes, materiales y figuras
son los del motor 3D, que se deja a la mano en `T` al arrancar."""
import math
from pathlib import Path
import bpy
from mathutils import Matrix, Vector
from . import acciones, ambiente, puestas
try:
    from . import tomas as tomas_mod
except ImportError:
    import tomas as tomas_mod

T = None                                  # el motor 3D (tresd.py) se pone aquí solo

BARROS = {"mama": ((222, 122, 112), (170, 78, 74), (244, 164, 150)), "abuela": ((188, 160, 138), (138, 112, 94), (214, 190, 168)),
          "terco": ((62, 42, 32), (40, 28, 22), (196, 142, 108))}      # don Terco no es de barro, pero actúa igual que la familia
AROS = {"mama": ((196, 30, 70), "liso", 0.25), "abuela": ((226, 176, 60), "metal")}
COSAS = ("cuentota", "panza", "chancla")
PAPEL = (2.4, 4.5)                        # ancho y largo de la cuenta larguísima
VACIO = (0.0, 40.0, 0.0)                  # el cuarto en renta y el altar se arman lejos de la sala


# ------------------------------------------------------------------ vestuario
def _en_cuerpo(a, f, s=1.0):
    """Punto sobre la panza de barro: `a` = ángulo desde el frente hacia la derecha, `f` = altura (-90 a 90 grados)."""
    a, f = math.radians(a), math.radians(f)
    return Vector((1.25 * s * math.sin(a) * math.cos(f), -1.0 * s * math.cos(a) * math.cos(f), 1 + 0.95 * s * math.sin(f)))


def _malla(nombre, puntos, columnas, m, grueso=0.03, cerrada=False):
    """Una tela hecha de renglones de puntos."""
    filas = len(puntos) // columnas
    caras = [(r * columnas + c, r * columnas + c + 1, (r + 1) * columnas + c + 1, (r + 1) * columnas + c)
             for r in range(filas - 1) for c in range(columnas - 1)]
    malla = bpy.data.meshes.new(nombre)
    malla.from_pydata([tuple(p) for p in puntos], [], caras)
    malla.update()
    o = bpy.data.objects.new(nombre, malla)
    bpy.context.scene.collection.objects.link(o)
    if grueso:
        s = o.modifiers.new("grueso", "SOLIDIFY")
        s.thickness, s.offset = grueso, 0
    return T._alta(o, m)


def _faldon(arriba, abajo, m, s=1.03, giro=(-100, 100), pliegues=0.0, grueso=0.03):
    """Tela pegada al cuerpo entre dos alturas, que cambian según el ángulo."""
    n, filas, pts = 72, 14, []
    for r in range(filas):
        for c in range(n):
            a = T.lerp(giro[0], giro[1], c / (n - 1))
            f = T.lerp(arriba(abs(a)), abajo(abs(a)), r / (filas - 1))
            pts.append(_en_cuerpo(a, f, s + pliegues * math.sin(math.radians(a) * 13) * r / filas))
    return _malla("tela", pts, n, m, grueso)


def _flor(p, normal, r, color, centro=(255, 205, 40)):
    giro = normal.to_track_quat("-Y", "Z")
    for k in range(5):
        a = k * 2 * math.pi / 5 + 0.3
        q = T.esfera(p + giro @ Vector((r * math.cos(a), -0.01, r * math.sin(a))), (r * 0.72, 0.022, r * 0.72), T.mat(color, "liso", 0.5), 12)
        q.rotation_euler = giro.to_euler()
    q = T.esfera(p + giro @ Vector((0, -0.025, 0)), (r * 0.5, 0.025, r * 0.5), T.mat(centro, "liso", 0.5), 12)
    q.rotation_euler = giro.to_euler()


def vestir(C, quien, barro_osc, tinta):
    """Pelo, lentes y ropa. Se llama mientras se arma el personaje, para que todo cuelgue de él."""
    mat, esfera, cilindro, cubo, toro, lerp = T.mat, T.esfera, T.cilindro, T.cubo, T.toro, T.lerp
    normal = lambda p: Vector((p.x / 1.56, p.y, (p.z - 1) / 0.9)).normalized()
    if quien == "mama":
        esfera((0, 0.13, 1.6), (0.93, 0.8, 0.5), mat((74, 42, 34), "tela"), 48)
        rosa, rosa2 = mat((255, 140, 195), "liso", 0.35), mat((214, 70, 145), "liso", 0.35)
        for x, y, z, inc in ((-0.47, -0.36, 1.98, 16), (0, -0.42, 2.07, 0), (0.47, -0.36, 1.98, -16), (-0.5, 0.12, 2.08, 16), (0, 0.1, 2.18, 0), (0.5, 0.12, 2.08, -16),
                             (-0.28, 0.55, 2.0, 8), (0.28, 0.55, 2.0, -8)):      # tubos
            giro = (0, math.pi / 2 + math.radians(inc), 0)
            cilindro((x, y, z), 0.165, 0.42, rosa, giro, 0.25, 32)
            eje = Vector((math.cos(math.radians(inc)), 0, -math.sin(math.radians(inc))))
            for k in (-0.15, -0.05, 0.05, 0.15):
                toro(Vector((x, y, z)) + eje * k, 0.166, 0.014, rosa2, giro)
        for sx in (-1, 1):
            ala = T.cono((sx * 0.86, -0.9, 1.45), 0.13, 0.34, mat(*AROS["mama"]), (0, math.radians(sx * 58), 0), 0.05)      # lentes de gato
            ala.scale = (1, 0.35, 1)
            for k in range(3):
                T.tubo(cilindro((0, 0, 0), 0.014, 1, tinta, redondo=0, lados=8), (sx * (0.62 + 0.06 * k), -0.98, 1.47 - 0.045 * k), (sx * (0.69 + 0.09 * k), -1.06, 1.58 - 0.06 * k))
            esfera((sx * 1.16, -0.32, 1.27), 0.075, mat((250, 200, 60), "metal"), 20)
            toro((sx * 1.18, -0.36, 1.1), 0.1, 0.02, mat((250, 200, 60), "metal"), (math.pi / 2, 0, sx * 0.5))
            p = _en_cuerpo(sx * 46, -6, 0.985)
            q = esfera(p, (0.17, 0.035, 0.1), mat((250, 105, 110), "liso", 0.6), 24)
            q.rotation_euler = normal(p).to_track_quat("-Y", "Z").to_euler()
        C["labios"] = esfera((0, -0.915, 0.47), (0.2, 0.05, 0.06), mat((205, 30, 60), "liso", 0.2), 24)
        orilla = lambda a: lerp(-66, -14, T.suave((a - 11) / 46))
        _faldon(orilla, lambda a: -86, mat((255, 214, 92), "tela"))
        _faldon(lambda a: orilla(a) + 2.5, lambda a: orilla(a) - 4, mat((255, 250, 240), "tela"), 1.055, pliegues=0.02)      # olán
        for a, f, c in ((38, -47, (240, 80, 115)), (-38, -47, (240, 80, 115)), (62, -34, (60, 140, 225)), (-62, -34, (60, 140, 225)), (52, -58, (255, 255, 255)), (-52, -58, (255, 255, 255)),
                        (84, -30, (240, 80, 115)), (-84, -30, (240, 80, 115))):
            p = _en_cuerpo(a, f, 1.06)
            _flor(p, normal(p), 0.062, c)
        return
    blanco, plata = mat((238, 238, 242), "tela"), mat((196, 198, 208), "tela")
    esfera((0, 0.1, 1.58), (0.93, 0.83, 0.5), blanco, 48)
    esfera((0, 0.12, 2.27), (0.36, 0.34, 0.31), blanco, 40)                    # chongo
    for k in range(4):
        toro((0, 0.12, 2.12 + 0.1 * k), 0.36 - 0.05 * k * k * 0.5, 0.022, plata, (0.12 * (-1) ** k, 0.1, 0))
    aguja = mat((205, 50, 120), "liso", 0.25)
    T.tubo(cilindro((0, 0, 0), 0.026, 1, aguja, redondo=0, lados=12), (-0.55, -0.1, 2.45), (0.58, -0.06, 2.17))
    esfera((0.6, -0.06, 2.165), 0.065, aguja, 16)
    oro = mat(*AROS["abuela"])
    for sx in (-1, 1):
        for k in range(15):                                                    # cadenita de los lentes
            u = k / 14
            p = _en_cuerpo(lerp(40, 78, u), lerp(14, 12, u) - 30 * math.sin(u * math.pi), 1.03)
            esfera((sx * p.x, p.y, p.z), 0.026, oro, 10)
        for f in (-7, -13, -19):                                               # arrugas
            puntos = [_en_cuerpo(sx * a, f + 5 * math.sin((a - 27) / 14 * math.pi), 1.0) for a in (27, 32, 37, 41)]
            for a, b in zip(puntos, puntos[1:]):
                T.tubo(cilindro((0, 0, 0), 0.012, 1, barro_osc, redondo=0, lados=8), a, b)
        puntos = [_en_cuerpo(sx * a, f, 1.0) for a, f in ((56, 32), (62, 22), (57, 14), (67, 5), (63, -4))]
        for a, b in zip(puntos, puntos[1:]):                                   # más grietas que todos
            T.tubo(cilindro((0, 0, 0), 0.015, 1, tinta, redondo=0, lados=8), a, b)
        p = _en_cuerpo(sx * 62, 13, 1.01)                                      # pegadas con cinta
        cinta = cubo(p, (0.17, 0.012, 0.06), mat((250, 236, 190), "papel"), 0.005)
        cinta.rotation_euler = (normal(p).to_track_quat("-Y", "Z") @ Matrix.Rotation(0.35 * sx, 3, "Y").to_quaternion()).to_euler()
    orilla = lambda a: lerp(-68, 2, T.suave((a - 15) / 38))
    _faldon(orilla, lambda a: -84, mat((112, 52, 150), "tela"), 1.04, (-179, 179), 0.012, 0.045)      # rebozo
    for k, c in enumerate(((236, 186, 70), (232, 100, 155), (236, 186, 70))):
        _faldon(lambda a, k=k: orilla(a) - 5 - 9 * k, lambda a, k=k: orilla(a) - 8 - 9 * k, mat(c, "tela"), 1.066, (-179, 179), 0.012, 0.012)
    for k in range(26):                                                        # flecos
        a = -128 + 256 * k / 25
        p = _en_cuerpo(a, orilla(abs(a)) - 1, 1.07)
        q = cilindro(p + Vector((0, -0.01, -0.06)), 0.014, 0.16, mat((236, 186, 70), "tela"), redondo=0, lados=8)
        q.rotation_euler = (0.15 * math.sin(k), 0.15 * math.cos(k * 2), 0)


# ------------------------------------------------------------------ la oficina
def _imagen(nombre, im, **k):
    return T._material_imagen("sk_" + nombre, im, **k)


def _cuadro(nombre, im, x, z, ancho, marco, y=5.86, giro=0.0):
    """Un cuadro colgado en la pared, con su marco."""
    alto = ancho * im.height / im.width
    T.cubo((x, y, z), (ancho / 2 + 0.09, 0.05, alto / 2 + 0.09), marco, 0.03, (0, giro, 0))
    q = T.plano((x, y - 0.06, z), (ancho, alto), _imagen(nombre, im, rough=0.35), (math.pi / 2, 0, 0))
    q.rotation_euler = (math.pi / 2, giro, 0)


def _foto(quien, cara, fondo, edad=1.0, pie=""):
    from . import dibujo
    im, d, f = T._lienzo(500, 600, fondo)
    yo = dibujo.cochi(cara, int(470 * edad), quien=quien)
    im.paste(yo, (250 - yo.width // 2, 500 - int(yo.height * 0.93)), yo)
    d.rectangle((0, 505, 500, 600), fill=(255, 250, 238))
    d.text((250, 552), pie, font=T._cabe(d, f, pie, 56, 460), fill=T.TINTA, anchor="mm")
    return im


def _tapiz():
    im, d, _ = T._lienzo(1024, 1024, (244, 196, 172))
    for k in range(8):
        d.rectangle((k * 128, 0, k * 128 + 62, 1024), fill=(250, 212, 188))
        for j in range(4):
            x, y = k * 128 + 31, j * 256 + (128 if k % 2 else 0) + 60
            for a in range(5):
                cx, cy = x + 17 * math.cos(a * 1.257), y + 17 * math.sin(a * 1.257)
                d.ellipse((cx - 11, cy - 11, cx + 11, cy + 11), fill=(226, 128, 122))
            d.ellipse((x - 8, y - 8, x + 8, y + 8), fill=(250, 214, 110))
            d.ellipse((x - 26, y + 34, x - 4, y + 46), fill=(140, 166, 118))
            d.ellipse((x + 4, y + 42, x + 26, y + 54), fill=(140, 166, 118))
    return im


def _sarape():
    im, d, _ = T._lienzo(1200, 600, (190, 40, 70))
    colores = [(190, 40, 70), (245, 190, 60), (30, 120, 130), (240, 235, 220), (225, 95, 45), (95, 45, 120), (245, 190, 60), (40, 130, 80)]
    x, k = 0, 0
    while x < 1200:
        w = (34, 14, 58, 10, 26, 18)[k % 6]
        d.rectangle((x, 0, x + w, 600), fill=colores[k % 8])
        x, k = x + w, k + 1
    for cx in (300, 600, 900):                                                 # rombos
        for r, c in ((150, (240, 235, 220)), (120, (190, 40, 70)), (85, (245, 190, 60)), (48, (30, 120, 130))):
            d.polygon([(cx - r * 0.7, 300), (cx, 300 - r * 1.6), (cx + r * 0.7, 300), (cx, 300 + r * 1.6)], fill=c)
    return im


def _papel_picado(k):
    from PIL import Image, ImageDraw
    c = ((235, 60, 120), (250, 190, 40), (40, 160, 150), (120, 70, 180), (240, 110, 40), (70, 150, 230))[k % 6]
    im = Image.new("RGBA", (400, 460), c + (255,))
    d = ImageDraw.Draw(im)
    nada = (0, 0, 0, 0)
    for x in range(0, 400, 50):
        d.pieslice((x, 400, x + 50, 500), 0, 180, fill=nada)
        d.polygon([(x, 460), (x + 25, 415), (x + 50, 460)], fill=nada)
    for r in range(8):
        a = r * math.pi / 4
        x, y = 200 + 92 * math.cos(a), 215 + 92 * math.sin(a)
        d.ellipse((x - 26, y - 26, x + 26, y + 26), fill=nada)
    d.ellipse((165, 180, 235, 250), fill=nada)
    for x in range(40, 380, 64):
        for y in (50, 370):
            d.polygon([(x, y - 18), (x + 16, y), (x, y + 18), (x - 16, y)], fill=nada)
    return im


def _material_calado(nombre, im):
    m = _imagen(nombre, im, rough=0.8)
    nt = m.node_tree
    img = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
    nt.links.new(img.outputs["Alpha"], nt.nodes["Principled BSDF"].inputs["Alpha"])
    return m


def _punto_de_luz(loc, energia, color, radio=0.25):
    d = bpy.data.lights.new("foco", "POINT")
    d.energy, d.color, d.shadow_soft_size = energia, color, radio
    o = bpy.data.objects.new("foco", d)
    o.location = loc
    (T._COL[0] or bpy.context.scene.collection).objects.link(o)
    return d


def _recibo_largo():
    """El rollo de la calculadora: conceptos de mamá, uno tras otro."""
    im, d, f = T._lienzo(300, 2400, (255, 253, 244))
    cosas = ("LECHE", "PAÑALES", "FIEBRE 3 AM", "UNIFORME", "MAQUETA", "ZAPATOS", "DENTISTA", "RAYÓN PARED", "FESTIVAL", "BERRINCHE", "GASOLINA", "TAPERS")
    for k in range(34):
        n = cosas[k % len(cosas)]
        d.text((16, 40 + k * 69), n, font=T._cabe(d, f, n, 34, 170), fill=T.TINTA, anchor="lm")
        d.text((286, 40 + k * 69), f"${(k * 37 % 90 + 9) * 10}", font=f(34), fill=(190, 40, 50), anchor="rm")
    return im


def _solo_hogar():
    """Lo que hay en la sala antes de que la mamá saque la cuenta: la tele de siempre y su carpetita."""
    mat, cubo, cilindro, esfera = T.mat, T.cubo, T.cilindro, T.esfera
    madera, oro = mat((126, 74, 44), "madera"), mat((226, 176, 60), "metal")
    cubo((3.7, 5.2, 0.55), (1.15, 0.5, 0.5), madera, 0.04)
    for sx in (-1, 1):
        cubo((3.7 + sx * 0.55, 4.69, 0.55), (0.5, 0.02, 0.4), mat((160, 100, 60), "madera"), 0.02)
        esfera((3.7 + sx * 0.12, 4.64, 0.55), 0.045, oro, 12)
    cubo((3.7, 5.15, 1.68), (0.85, 0.5, 0.62), mat((92, 54, 36), "madera"), 0.08)
    cubo((3.52, 4.64, 1.7), (0.58, 0.03, 0.47), mat((40, 44, 50), "liso", 0.2), 0.12)
    esfera((3.52, 4.66, 1.7), (0.53, 0.09, 0.42), mat((120, 190, 200), "luz", 0.15, 0.9), 40)
    for z in (1.98, 1.72):
        cilindro((4.33, 4.63, z), 0.08, 0.06, oro, (math.pi / 2, 0, 0), 0.2)
    for k in range(5):
        cubo((4.33, 4.64, 1.5 - 0.06 * k), (0.12, 0.02, 0.012), oro, 0.005)
    for sx in (-1, 1):
        T.tubo(cilindro((0, 0, 0), 0.018, 1, mat((180, 182, 190), "metal"), redondo=0, lados=8), (3.7, 5.2, 2.3), (3.7 + sx * 0.6, 5.2, 3.0))
    cilindro((3.7, 5.0, 2.32), 0.42, 0.02, mat((255, 252, 244), "tela"), redondo=0, lados=24)
    im, d, f = T._lienzo(900, 520, (250, 238, 214))
    d.rectangle((14, 14, 885, 505), outline=(190, 60, 80), width=12)
    d.text((450, 170), "MI CASA", font=f(150), fill=(190, 60, 80), anchor="mm")
    d.text((450, 340), "ES TU CASA*", font=f(120), fill=T.TINTA, anchor="mm")
    d.text((450, 450), "*aplican restricciones", font=f(46), fill=(120, 90, 80), anchor="mm")
    _cuadro("micasa", im, -0.35, 3.05, 1.8, oro, giro=0.02)


def _solo_cobranza(s):
    """Lo que cae junto con el escritorio: archiveros, avisos, papel picado y el rollo de recibos."""
    mat, cubo, cilindro, esfera, plano = T.mat, T.cubo, T.cilindro, T.esfera, T.plano
    madera, oscura = mat((150, 98, 60), "madera"), mat((104, 62, 38), "madera")
    oro, tinta = mat((226, 176, 60), "metal"), mat(T.TINTA, "liso", 0.4)
    # archiveros: cada hijo, su cajón
    gris = mat((112, 140, 132), "liso", 0.35)
    for x, tarjetas in ((3.1, ("HIJOS", "INGRATOS", "PRETEXTOS")), (4.35, ("DESVELOS", "PARTOS", "VER ANEXO"))):
        cubo((x, 5.2, 1.15), (0.57, 0.55, 1.15), gris, 0.03)
        for k, nombre in enumerate(tarjetas):
            z = 1.95 - 0.74 * k
            abre = 0.35 if nombre == "INGRATOS" else 0.0
            cubo((x, 4.64 - abre / 2, z), (0.5, 0.03 + abre / 2, 0.33), mat((134, 164, 155), "liso", 0.35), 0.02)
            cubo((x, 4.6 - abre, z - 0.14), (0.16, 0.03, 0.025), oro, 0.01)
            im, d, f = T._lienzo(400, 130, (255, 252, 240))
            d.rectangle((6, 6, 393, 123), outline=T.TINTA, width=7)
            d.text((200, 65), nombre, font=T._cabe(d, f, nombre, 80, 360), fill=T.TINTA, anchor="mm")
            plano((x, 4.605 - abre, z + 0.09), (0.56, 0.18), _imagen("cajon_" + nombre.replace(" ", ""), im), (math.pi / 2, 0, 0))
            if abre:
                for j in range(7):
                    cubo((x - 0.36 + 0.12 * j, 4.55 - 0.03 * (j % 2), z + 0.3), (0.05, 0.12, 0.2 + 0.03 * (j % 3)), mat(((255, 250, 235), (250, 210, 120), (240, 170, 170))[j % 3], "papel"), 0.0, (0, 0.06 * math.sin(j * 4), 0))
    for k in range(9):                                                         # torre de recibos arriba del archivero
        cubo((3.05 + 0.03 * math.sin(k * 5), 5.1, 2.35 + k * 0.06), (0.36, 0.3, 0.028), mat(((255, 252, 240), (250, 226, 150), (246, 196, 196))[k % 3], "papel"), 0.0, (0, 0, 0.25 * math.sin(k * 3)))
    cilindro((4.4, 5.15, 2.5), 0.24, 0.4, mat((200, 96, 50), "barro"), redondo=0.2)
    for k in range(11):                                                        # maceta
        a = k * 2.4
        q = esfera((4.4 + 0.28 * math.cos(a), 5.15 + 0.2 * math.sin(a), 2.95 + 0.07 * (k % 5)), (0.09, 0.05, 0.36), mat((60, 145, 82), "liso", 0.5), 12)
        q.rotation_euler = (0.5 * math.sin(a), 0.75 * math.cos(a), 0)
    # paredes: cartel, empleada del mes y fotos de la familia
    im, d, f = T._lienzo(900, 420, (255, 222, 80))
    d.rectangle((14, 14, 885, 405), outline=T.TINTA, width=12)
    d.text((450, 140), "HOY NO SE FÍA", font=f(118), fill=(200, 40, 40), anchor="mm")
    d.text((450, 290), "MAÑANA TAMPOCO", font=T._cabe(d, f, "MAÑANA TAMPOCO", 118, 800), fill=T.TINTA, anchor="mm")
    _cuadro("nosefia", im, -1.15, 3.0, 1.75, oscura, giro=0.03)
    _cuadro("empleada", _foto("mama", "satisfecho", (176, 220, 236), pie="EMPLEADA DEL MES"), 0.75, 3.05, 1.05, oro, giro=-0.02)
    # papel picado de lado a lado
    for fila, (y, z, n) in enumerate(((4.9, 6.1, 13), (2.6, 6.4, 11))):
        ancho = 12.4 if fila == 0 else 10
        cuelga = lambda u: z - 0.5 * math.sin((u * 3 % 1) * math.pi)
        for k in range(n):
            u = (k + 0.5) / n
            q = plano((-ancho / 2 + ancho * u, y, cuelga(u) - 0.42), (0.74, 0.85), _material_calado(f"picado{fila}{k}", _papel_picado(k + fila * 2)), (math.pi / 2, 0, 0))
            s["papeles"].append(q)
        for k in range(48):
            a, b = k / 48, (k + 1) / 48
            T.tubo(cilindro((0, 0, 0), 0.01, 1, tinta, redondo=0, lados=6), (-ancho / 2 + ancho * a, y, cuelga(a)), (-ancho / 2 + ancho * b, y, cuelga(b)))
    # el rollo de la calculadora llega hasta la cámara
    n, pts = 70, []
    camino = lambda u: Vector((1.15 - 1.9 * u + 0.75 * math.sin(u * 7.5), -0.9 - 5.4 * u, 0.045 + 0.05 * abs(math.sin(u * 21)) * (1 - u)))
    for r in range(n):
        u = r / (n - 1)
        p, q = camino(u), camino(u + 0.01) - camino(u)
        lado = Vector((-q.y, q.x, 0)).normalized() * 0.24
        pts += [p + lado, p - lado]
    o = _malla("rollo", pts, 2, _imagen("rollo", _recibo_largo(), rough=0.8), 0)
    uv = o.data.uv_layers.new(name="uv")
    for l in o.data.loops:
        r, c = divmod(l.vertex_index, 2)
        uv.data[l.index].uv = (1 - c, 1 - r / (n - 1))
    # cajas de archivo muerto
    carton = mat((198, 148, 94), "papel")
    for x, y, giro, nombre in ((2.55, -2.9, -0.35, "BERRINCHES"), (2.75, -2.75, 0.2, "MAQUETAS")):
        z = 0.36 if nombre == "BERRINCHES" else 1.0
        cubo((x, y, z), (0.55, 0.42, 0.33), carton, 0.02, (0, 0, giro))
        im, d, f = T._lienzo(500, 200, (255, 252, 240))
        d.rectangle((8, 8, 491, 191), outline=(190, 40, 50), width=10)
        d.text((250, 100), nombre, font=T._cabe(d, f, nombre, 90, 440), fill=T.TINTA, anchor="mm")
        plano((x + 0.427 * math.sin(giro), y - 0.427 * math.cos(giro), z), (0.7, 0.28), _imagen("caja_" + nombre, im), (math.pi / 2, 0, giro))


def oficina(S, carpeta):
    if T.PROTAGONISTA[0] == "pugberto":                # el licenciado recibe en su despacho
        from . import lugares
        if lugares.existe(T.SALA[0]):                 # o en el lugar que toque hoy
            return lugares.armar(S, carpeta, T.SALA[0])
        with lugares.con_version("despacho"):
            return T.pugberto.despacho(S, carpeta)
    _sala(S, carpeta)


def _sala(S, carpeta):
    """La sala de la casa convertida en oficina: tapiz, sillón, ventana y, encima de todo, la cobranza."""
    T._CARPETA[0] = str(carpeta)
    mat, cubo, cilindro, esfera, toro, plano = T.mat, T.cubo, T.cilindro, T.esfera, T.toro, T.plano
    c = T.coleccion("esc_cobranza")
    s = {"col": c, "papeles": []}
    madera, oscura, blanco = mat((150, 98, 60), "madera"), mat((104, 62, 38), "madera"), mat((250, 246, 236), "madera")
    oro, tinta = mat((226, 176, 60), "metal"), mat(T.TINTA, "liso", 0.4)
    piso = plano((0, 0, 0), (60, 60), mat((156, 92, 54), "madera"))
    piso.rotation_euler = (0, 0, math.pi / 2)
    for k in range(-14, 15):                                                   # duela
        cubo((k * 0.85, 0, 0.001), (0.012, 14, 0.004), mat((70, 38, 22), "liso", 0.8), 0)
    tapiz = _imagen("tapiz", _tapiz(), rough=0.85)
    for k in range(-5, 6):
        for j in range(6):
            plano((k * 3.2, 6, 1.6 + 3.2 * j), (3.2, 3.2), tapiz, (math.pi / 2, 0, 0))
    cubo((0, 5.93, 0.6), (15, 0.05, 0.6), blanco, 0.02)                        # lambrín
    cubo((0, 5.9, 1.24), (15, 0.09, 0.05), blanco, 0.02)
    cubo((0, 5.9, 0.12), (15, 0.08, 0.12), blanco, 0.02)
    for k in range(-9, 10):
        cubo((k * 1.1, 5.87, 0.68), (0.42, 0.02, 0.38), blanco, 0.015)
    # tapete de sarape
    cubo((0, -0.55, 0.012), (3.3, 2.0, 0.012), mat((150, 40, 60), "tela"), 0)
    plano((0, -0.55, 0.026), (6.6, 4.0), _imagen("sarape", _sarape(), rough=0.95))
    for sy in (-1, 1):
        for k in range(44):
            q = cilindro((-3.25 + k * 0.151, -0.55 + sy * 2.1, 0.02), 0.016, 0.22, mat((240, 232, 214), "tela"), (math.pi / 2, 0, 0.2 * math.sin(k * 3)), 0, 8)
    # ventana con cortinas
    luz = mat((255, 238, 205), "luz", 0.3, 1.7)
    cubo((-3.9, 5.95, 3.35), (1.1, 0.03, 1.35), luz, 0)
    for x in (-5.0, -3.9, -2.8):
        cubo((x, 5.88, 3.35), (0.06, 0.07, 1.4), blanco, 0.02)
    for z in (1.98, 3.35, 4.72):
        cubo((-3.9, 5.88, z), (1.16, 0.07, 0.06), blanco, 0.02)
    cilindro((-3.9, 5.6, 4.95), 0.045, 3.3, oro, (0, math.pi / 2, 0), 0)
    for sx in (-1, 1):
        esfera((-3.9 + sx * 1.68, 5.6, 4.95), 0.1, oro, 16)
        pts, n = [], 60
        for r in range(10):
            for k in range(n):
                u, h = k / (n - 1), r / 9
                pts.append((-3.9 + sx * (1.55 - (0.85 - 0.35 * math.sin(h * math.pi)) * u), 5.58 - 0.09 * math.sin(u * 34), 4.92 - 3.3 * h))
        _malla("cortina", pts, n, mat((196, 60, 76), "tela"), 0.02)
    # sillón
    sofa, cojin = mat((62, 112, 150), "tela"), mat((250, 190, 60), "tela")
    cubo((-3.4, 4.3, 0.55), (1.75, 0.8, 0.4), sofa, 0.2)
    cubo((-3.4, 4.95, 1.2), (1.75, 0.3, 0.85), sofa, 0.26)
    for sx in (-1, 1):
        cubo((-3.4 + sx * 1.75, 4.35, 0.85), (0.28, 0.82, 0.62), sofa, 0.22)
    q = cubo((-2.6, 4.15, 1.2), (0.36, 0.13, 0.36), cojin, 0.12, (0.3, 0.2, 0.3))
    q = cubo((-4.3, 4.15, 1.2), (0.36, 0.13, 0.36), mat((225, 80, 110), "tela"), 0.12, (0.3, -0.25, -0.2))
    # lámpara de pie
    cilindro((1.95, 5.0, 0.04), 0.3, 0.08, oro, redondo=0.3)
    cilindro((1.95, 5.0, 1.3), 0.03, 2.6, oro, redondo=0)
    T.cono((1.95, 5.0, 2.75), 0.5, 0.6, mat((255, 226, 160), "luz", 0.6, 1.5), (0, 0, 0), 0.6)
    s["lampara"] = _punto_de_luz((1.95, 4.5, 2.5), 60, (1.0, 0.78, 0.5), 0.3)
    # fotos de la familia
    _cuadro("bebe", _foto("tepalcate", "sorpresa", (250, 224, 170), 0.7, "DEUDOR DESDE 1994"), 3.1, 3.7, 0.72, madera, giro=0.04)
    _cuadro("abue", _foto("abuela", "desconfiado", (212, 200, 226), pie="LA DUEÑA"), 4.3, 3.85, 0.72, oro, giro=-0.05)
    # juguetes y tejido regados por el tapete
    estambre = mat((235, 90, 140), "tela")
    esfera((-2.45, -3.2, 0.3), 0.3, estambre, 32)
    for k in range(7):
        toro((-2.45, -3.2, 0.3), 0.3, 0.014, mat((250, 130, 170), "tela"), (k * 0.9, k * 1.7, k * 0.5))
    for a, b in (((-2.8, -3.35, 0.72), (-2.2, -3.1, 0.12)), ((-2.15, -3.3, 0.76), (-2.7, -3.15, 0.1))):
        T.tubo(cilindro((0, 0, 0), 0.02, 1, oro, redondo=0, lados=10), a, b)
    hebra = [(-2.2 + 0.09 * k, -3.45 - 0.22 * math.sin(k * 0.62), 0.025) for k in range(22)]
    for a, b in zip(hebra, hebra[1:]):
        T.tubo(cilindro((0, 0, 0), 0.016, 1, estambre, redondo=0, lados=8), a, b)
    s["cobranza"] = T._grupo("cobranza", lambda: _solo_cobranza(s))["raiz"]
    s["hogar"] = T._grupo("hogar", _solo_hogar)["raiz"]
    s["cobranza"].location = (0, 0, 0)
    # puerta: por aquí entra la abuela
    cubo((6.3, 5.9, 1.7), (0.85, 0.06, 1.7), oscura, 0.03)
    cubo((6.3, 5.84, 1.65), (0.7, 0.05, 1.55), madera, 0.03)
    T._COL[0] = None
    S["cobranza"] = s


def decorar(S, escenario, cae=0.0):
    """La casa y la cobranza son la misma sala, antes y después de que caiga la cobranza; así ninguna toma cambia de casa."""
    sala = S.get("cobranza")
    if not sala or escenario not in ("casa", "cobranza"):
        return
    sala["col"].hide_render = False
    if "casa" in S:
        S["casa"]["col"].hide_render = True
    cobra = escenario == "cobranza"
    sala["cobranza"].location = (0, 0, 8 * cae) if cobra else T.LEJOS
    sala["hogar"].location = T.LEJOS if cobra else (0, 0, 0)


def animar_oficina(s, t):
    for k, q in enumerate(s["papeles"]):
        q.rotation_euler = (math.pi / 2 + 0.12 * math.sin(t * 1.5 + k * 0.9), 0, 0.05 * math.sin(t * 1.1 + k))
    s["lampara"].energy = 60 + 3 * math.sin(t * 7) * math.sin(t * 2.3)


# ------------------------------------------------------------------ cosas del sketch
def _escritorio():
    def hacer():
        mat, cubo, cilindro, esfera = T.mat, T.cubo, T.cilindro, T.esfera
        madera, clara, oro = mat((126, 74, 44), "madera"), mat((176, 112, 66), "madera"), mat((226, 176, 60), "metal")
        cubo((0, 0, 0.86), (1.32, 0.52, 0.05), clara, 0.03)
        cubo((0, -0.4, 0.45), (1.2, 0.04, 0.37), madera, 0.02)
        for sx in (-1, 1):
            cubo((sx * 0.95, 0, 0.42), (0.27, 0.42, 0.41), madera, 0.03)
            cubo((sx * 0.9, -0.45, 0.45), (0.24, 0.02, 0.29), clara, 0.015)
            esfera((sx * 0.9, -0.49, 0.45), 0.035, oro, 12)
        cubo((0, -0.46, 0.5), (0.62, 0.035, 0.19), oro, 0.03)
        cubo((0, -0.49, 0.5), (0.58, 0.03, 0.15), mat((196, 30, 70), "liso", 0.3), 0.02)
        T.texto("LIC. MAMÁ", (0, -0.54, 0.5), 0.23, mat((255, 255, 255), "liso", 0.4), 0.012)
        # calculadora con rollo, sello, campanita, plumas y recibos ensartados
        cubo((0.86, -0.1, 0.98), (0.23, 0.2, 0.05), mat((56, 62, 82), "liso", 0.4), 0.03, (0.25, 0, -0.15))
        cubo((0.85, 0.01, 1.05), (0.18, 0.05, 0.03), mat((170, 235, 170), "luz", 0.3, 0.9), 0.01, (0.5, 0, -0.15))
        for k in range(9):
            cubo((0.74 + 0.11 * (k % 3), -0.23 + 0.075 * (k // 3), 1.02 + 0.018 * (k // 3)), (0.035, 0.025, 0.015), mat((240, 236, 226) if k % 4 else (240, 100, 60), "liso", 0.4), 0.008, (0.25, 0, -0.15))
        cilindro((0.86, 0.18, 1.1), 0.09, 0.3, mat((255, 252, 240), "papel"), (0, math.pi / 2, 0), 0, 24)
        cilindro((-0.98, -0.22, 0.95), 0.11, 0.07, mat((190, 30, 40), "liso", 0.4), redondo=0.2)
        cilindro((-0.98, -0.22, 1.06), 0.03, 0.18, mat((96, 58, 36), "madera"), redondo=0)
        esfera((-0.98, -0.22, 1.18), 0.07, mat((96, 58, 36), "madera"), 16)
        cilindro((-0.68, -0.3, 0.925), 0.12, 0.03, mat((40, 34, 34), "liso", 0.4), redondo=0.2)
        esfera((-0.68, -0.3, 0.94), (0.1, 0.1, 0.08), oro, 24)
        esfera((-0.68, -0.3, 1.03), 0.02, oro, 10)
        cilindro((-1.12, 0.18, 1.04), 0.08, 0.26, mat((70, 150, 200), "barro"), redondo=0.1)
        for k, c in enumerate(((240, 190, 50), (220, 60, 90), (60, 150, 90))):
            T.tubo(cilindro((0, 0, 0), 0.014, 1, mat(c, "liso", 0.4), redondo=0, lados=8), (-1.12, 0.18, 1.1), (-1.12 + 0.08 * (k - 1), 0.16, 1.36))
        for k in range(8):
            cubo((0.48 + 0.02 * math.sin(k * 4), 0.05, 0.92 + 0.012 * k), (0.16, 0.12, 0.004), mat((255, 250, 236) if k % 2 else (250, 220, 150), "papel"), 0, (0, 0, 0.3 * math.sin(k * 3)))
    return T._grupo("escritorio", hacer)["raiz"]


def _nube_de_polvo(n=26):
    return [T.esfera(T.LEJOS, 0.1, T.mat((236, 220, 196), "liso", 0.95), 14) for _ in range(n)]


def _baston():
    def hacer():
        m = T.mat((92, 52, 32), "madera")
        T.cilindro((0, 0, 0.42), 0.035, 0.9, m, redondo=0, lados=16)
        pts = [(0.14 - 0.14 * math.cos(a), 0, 0.87 + 0.14 * math.sin(a)) for a in (k * math.pi / 8 for k in range(9))]
        for a, b in zip(pts, pts[1:]):
            T.tubo(T.cilindro((0, 0, 0), 0.037, 1, m, redondo=0, lados=16), a, b)
            T.esfera(b, 0.037, m, 12)
        T.cilindro((0, 0, 0.0), 0.05, 0.07, T.mat((40, 36, 36), "liso", 0.7), redondo=0.2)
    return T._grupo("baston", hacer)["raiz"]


def _polilla():
    alas = {}

    def hacer():
        cuerpo = T.mat((116, 92, 72), "tela")
        T.esfera((0, 0, 0), (0.045, 0.05, 0.13), cuerpo, 16)
        T.esfera((0, -0.01, 0.14), 0.045, cuerpo, 16)
        for sx in (-1, 1):
            T.tubo(T.cilindro((0, 0, 0), 0.006, 1, cuerpo, redondo=0, lados=6), (sx * 0.01, 0, 0.17), (sx * 0.07, -0.02, 0.26))
            eje = T.vacio("ala")
            for x, z, w, h, c in ((0.19, 0.06, 0.2, 0.14, (206, 184, 154)), (0.14, -0.1, 0.14, 0.11, (178, 152, 122))):
                q = T.esfera((sx * x, 0, z), (w, 0.012, h), T.mat(c, "tela"), 20)
                q.parent = eje
                p = T.esfera((sx * x * 1.15, -0.012, z), (w * 0.25, 0.008, w * 0.25), T.mat((110, 78, 58), "tela"), 12)
                p.parent = eje
            alas[sx] = eje
    return {**T._grupo("polilla", hacer), "alas": alas}


def _cuentas(plan):
    """La cuenta larguísima: una tira de papel que se desenrolla, con una imagen por cada cosa que hay que leer."""
    from . import animacion
    n, filas = 9, 46
    pts = [(-PAPEL[0] / 2 + PAPEL[0] * c / (n - 1), 0, -PAPEL[1] * r / (filas - 1)) for r in range(filas) for c in range(n)]
    o = _malla("cuentota", pts, n, None, 0)
    uv = o.data.uv_layers.new(name="uv")
    for l in o.data.loops:
        r, c = divmod(l.vertex_index, n)
        uv.data[l.index].uv = (c / (n - 1), 1 - r / (filas - 1))
    mats = {}
    for tk in plan["tomas"]:
        if tk["cosa"] == "cuentota":
            de, ver = tk.get("de") or "mama", int(tk.get("ver") or 8)
            llave = (de, ver, int(tk.get("marca", ver - 1)))
            if llave not in mats:
                im = animacion._papel_largo(*llave)
                fondo = T._lienzo(*im.size, (255, 253, 245))[0]
                fondo.paste(im, (0, 0), im)
                mats[llave] = _imagen("cuenta_%s_%d_%d" % llave, fondo, brillo=0.12, rough=0.8)
    o.data.materials.append(next(iter(mats.values())))

    def hacer():
        rojo, oro = T.mat((196, 30, 70), "liso", 0.3), T.mat((226, 176, 60), "metal")
        T.cilindro((0, 0, 0), 0.085, PAPEL[0] + 0.24, rojo, (0, math.pi / 2, 0), 0.2)
        for sx in (-1, 1):
            T.esfera((sx * (PAPEL[0] / 2 + 0.16), 0, 0), 0.13, oro, 24)
    g = T._grupo("varilla", hacer)
    o.location = T.LEJOS
    return {"papel": o, "varilla": g["raiz"], "mats": mats, "n": n, "filas": filas}


def _desenrollar(g, largo):
    """Acomoda el papel: lo que ya bajó cuelga recto con una onda, y lo que falta va hecho rollo abajo."""
    R = 0.16
    for r in range(g["filas"]):
        s = PAPEL[1] * r / (g["filas"] - 1)
        if s <= largo:
            y, z = 0.02 * math.sin(s * 2.2), -s
        else:
            a = min((s - largo) / R, 12.0)
            q = R * (1 - 0.035 * a)
            y, z = -R + q * math.cos(a), -largo - q * math.sin(a)
        for c in range(g["n"]):
            v = g["papel"].data.vertices[r * g["n"] + c]
            v.co.y, v.co.z = y, z
    g["papel"].data.update()


def _cuarto():
    """El cuarto en renta: la panza de la mamá por dentro. Redondo, con un foco pelón y sin ventana."""
    partes = {}

    def hacer():
        mat = T.mat
        n, pts = 64, []
        for r in range(20):                                                    # tazón que ve hacia la cámara
            f = math.radians(90 * r / 19)
            for c in range(n):
                a = 2 * math.pi * c / (n - 1)
                k = 1.9 + 0.05 * math.sin(a * 5 + r) * math.sin(f)
                pts.append((k * math.sin(f) * math.cos(a), 1.7 * math.cos(f), k * math.sin(f) * math.sin(a)))
        partes["tazon"] = _malla("panza", pts, n, mat((246, 140, 146), "yeso"), 0.04)
        partes["aro"] = T.toro((0, 0, 0), 1.95, 0.16, mat((190, 62, 84), "liso", 0.3), (math.pi / 2, 0, 0))
        piel, anillo = mat((222, 122, 112), "barro"), []
        for R in (1.95, 9.0):
            anillo += [(R * math.cos(2 * math.pi * c / 95), 0.0, R * math.sin(2 * math.pi * c / 95)) for c in range(96)]
        _malla("afuera", anillo, 96, piel, 0)
        for k in range(22):                                                    # el mandil visto de cerquita
            a, R = k * 2.4, 2.55 + 0.42 * (k % 4)
            _flor(Vector((R * math.cos(a), -0.04, R * math.sin(a))), Vector((0, -1, 0)), 0.17, ((255, 214, 92), (255, 255, 255), (240, 80, 115))[k % 3], (196, 30, 70))
        T.cilindro((0, 0.55, -1.42), 1.05, 0.1, mat((236, 176, 90), "tela"), redondo=0.4)      # tapetito
        T.cilindro((0.62, 0.9, 1.45), 0.012, 0.75, mat((40, 34, 34)), redondo=0, lados=8)
        T.cilindro((0.62, 0.9, 1.07), 0.05, 0.1, mat((60, 60, 66), "metal"), redondo=0.1)
        T.esfera((0.62, 0.9, 0.95), (0.1, 0.1, 0.13), mat((255, 226, 130), "luz", 0.3, 9.0), 20)
        cama = mat((90, 140, 190), "tela")
        T.cubo((-0.95, 1.0, -1.05), (0.42, 0.3, 0.1), mat((130, 80, 50), "madera"), 0.03)
        T.cubo((-0.95, 1.0, -0.92), (0.4, 0.28, 0.07), cama, 0.06)
        T.cubo((-1.18, 1.0, -0.82), (0.13, 0.2, 0.05), mat((255, 252, 244), "tela"), 0.04)
        for k in range(5):                                                     # rayitas de los meses que lleva ahí
            T.cubo((-0.62 + 0.09 * k, 1.42, 0.52), (0.012, 0.01, 0.11), mat((150, 50, 66)), 0, (0.4, 0.1, 0))
        partes["ondas"] = [T.toro(T.LEJOS, 0.35, 0.035, mat((255, 226, 90), "luz", 0.4, 1.2), (math.pi / 2, 0, 0)) for _ in range(3)]
    g = {**T._grupo("cuarto", hacer), **partes}
    T._COL[0] = bpy.data.collections["sketch"]
    g["luz"] = _punto_de_luz(T.LEJOS, 0, (1.0, 0.72, 0.45), 0.12)
    def tabla():
        im, d, f = T._lienzo(1000, 300, (255, 214, 50))
        d.rectangle((12, 12, 987, 287), outline=T.TINTA, width=12)
        d.text((500, 112), "SE RENTA CUARTO", font=f(112), fill=T.TINTA, anchor="mm")
        d.text((500, 222), "sin ventana, sin depósito", font=f(60), fill=(190, 40, 50), anchor="mm")
        T.cubo((0, 0.04, 0), (1.05, 0.04, 0.33), T.mat((120, 74, 44), "madera"), 0.03)
        q = T.plano((0, -0.01, 0), (2.0, 0.6), _imagen("renta", im, brillo=0.15), (math.pi / 2, 0, 0))
        q["textos"] = [0.0, 0.0, 1.0, 1.0]
        for sx in (-1, 1):
            T.cilindro((sx * 0.8, 0.02, 1.0), 0.016, 1.4, T.mat((220, 200, 160), "tela"), redondo=0, lados=8)
    g["tabla"] = T._grupo("se_renta", tabla)["raiz"]
    return g


def _chancla(gastada=False):
    """Pata de gallo rosa. La gastada ya dio todo: agujeros, parche y media suela."""
    def hacer():
        mat = T.mat
        def suela(z, k, h, m):
            n = 48
            borde = []
            for j in range(n):
                a = 2 * math.pi * j / n
                y = math.sin(a)
                ancho = 0.36 + 0.09 * y - 0.09 * math.exp(-((y + 0.15) / 0.3) ** 2)
                borde.append((ancho * math.cos(a) * k, 0.92 * y * k))
            v = [(x, y, z + s * h / 2) for s in (-1, 1) for x, y in borde]
            caras = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(j, (j + 1) % n, n + (j + 1) % n, n + j) for j in range(n)]
            malla = bpy.data.meshes.new("suela")
            malla.from_pydata(v, [], caras)
            malla.update()
            o = bpy.data.objects.new("suela", malla)
            bpy.context.scene.collection.objects.link(o)
            b = o.modifiers.new("b", "BEVEL")
            b.width, b.segments = 0.03, 3
            return T._alta(o, m)
        suela(-0.09, 1.0, 0.08, mat((150, 30, 90), "liso", 0.6))
        suela(-0.02, 1.0, 0.09, mat((255, 180, 215), "liso", 0.6))
        suela(0.05, 0.97, 0.07, mat((236, 70, 150) if not gastada else (214, 104, 152), "liso", 0.55))
        azul = mat((50, 120, 215), "liso", 0.3)
        for sx in (-1, 1):                                                     # las tiras
            p = [Vector((0, 0.5, 0.08)).lerp(Vector((sx * 0.33, -0.22, 0.06)), u) + Vector((sx * 0.07 * math.sin(u * math.pi), 0, 0.2 * math.sin(u * math.pi))) for u in (k / 12 for k in range(13))]
            for a, b in zip(p, p[1:]):
                T.tubo(T.cilindro((0, 0, 0), 0.05, 1, azul, redondo=0, lados=16), a, b)
                T.esfera(b, 0.05, azul, 12)
        T.esfera((0, 0.5, 0.12), 0.075, azul, 16)
        _flor(Vector((0, 0.42, 0.2)), Vector((0, -0.4, 1)), 0.1, (255, 214, 70), (240, 100, 50))
        if gastada:
            for x, y, r in ((0.08, -0.52, 0.12), (-0.14, 0.05, 0.075), (0.13, -0.1, 0.05)):
                T.cilindro((x, y, 0.075), r, 0.04, mat((70, 22, 44), "liso", 0.9), redondo=0, lados=20)
            T.cubo((-0.08, -0.72, 0.1), (0.17, 0.06, 0.012), mat((250, 236, 190), "papel"), 0.004, (0, 0, 0.4))
            T.cubo((0.05, -0.28, 0.1), (0.16, 0.05, 0.012), mat((250, 236, 190), "papel"), 0.004, (0, 0, -0.3))
    return T._grupo("chancla_gastada" if gastada else "chancla", hacer)["raiz"]


def _mano_de_mama():
    def hacer():
        barro, osc = T.mat(BARROS["mama"][0], "barro"), T.mat(BARROS["mama"][1], "barro")
        T.esfera((0, 0, 0), 0.24, osc, 32)
        T.tubo(T.cilindro((0, 0, 0), 0.14, 1, barro, redondo=0), (0, 0, 0), (1.6, 0.5, 2.6))
        for k in range(3):
            T.toro((0.12 + 0.03 * k, 0.04, 0.2 + 0.06 * k), 0.17, 0.018, T.mat((250, 200, 60), "metal"), (0.35, 0.5, 0))
    return T._grupo("mano_mama", hacer)["raiz"]


def _estrella():
    """El golpe, como en las caricaturas."""
    def hacer():
        for k, (r, c, e) in enumerate(((1.9, (230, 60, 40), 0.6), (1.65, (255, 206, 40), 1.0), (1.15, (255, 250, 230), 1.3))):
            borde = [((r if j % 2 else r * 0.62) * math.cos(j * math.pi / 13), -0.03 * k, (r if j % 2 else r * 0.62) * math.sin(j * math.pi / 13)) for j in range(26)]
            malla = bpy.data.meshes.new("estrella")
            malla.from_pydata([(0, -0.03 * k, 0)] + borde, [], [(0, j + 1, (j + 1) % 26 + 1) for j in range(26)])
            malla.update()
            o = bpy.data.objects.new("estrella", malla)
            bpy.context.scene.collection.objects.link(o)
            T._alta(o, T.mat(c, "luz", 0.5, e), False)
    return T._grupo("estrella", hacer)["raiz"]


def _altar():
    """Ofrenda para la chancla: cojín, veladoras, cempasúchil y su lápida."""
    partes = {}

    def hacer():
        mat = T.mat
        for k, (w, c) in enumerate(((2.1, (150, 40, 100)), (1.45, (236, 120, 40)))):
            T.cubo((0, 0.35 + 0.35 * k, 0.3 + 0.55 * k), (w, 0.95 - 0.35 * k, 0.3), mat(c, "tela"), 0.04)
            for j in range(int(w * 6)):                                        # carpeta tejida
                T.cilindro((-w + 0.17 + j * 0.333, -0.61 + 0.7 * k, 0.5 + 0.55 * k), 0.15, 0.02, mat((255, 250, 240), "tela"), (math.pi / 2, 0, 0), 0, 20)
        T.cubo((0, 0.45, 1.27), (0.75, 0.45, 0.12), mat((120, 40, 130), "tela"), 0.11)
        for sx in (-1, 1):
            for sy in (-1, 1):
                T.esfera((sx * 0.75, 0.45 + sy * 0.42, 1.27), 0.07, mat((236, 186, 70), "metal"), 14)
        partes["flamas"] = []
        for x, y, z, h in ((-1.55, -0.1, 0.6, 0.55), (1.55, -0.1, 0.6, 0.55), (-1.15, 0.3, 1.15, 0.4), (1.15, 0.3, 1.15, 0.4)):
            T.cilindro((x, y, z + h / 2), 0.13, h, mat((255, 236, 200), "luz", 0.5, 0.35), redondo=0.1)
            q = T.esfera((x, y - 0.02, z + h + 0.12), (0.045, 0.045, 0.11), mat((255, 180, 60), "luz", 0.3, 14.0), 12)
            partes["flamas"].append(q)
        for k in range(46):                                                    # cempasúchil
            a = k / 45
            x = -1.95 + 3.9 * a
            z = 0.68 + 0.06 * (k % 2)
            for r in (0.13, 0.09):
                q = T.esfera((x, -0.48 + 0.1 * (k % 3), z + (0.13 - r) * 1.4), (r, r, r * 0.6), mat((250, 140 + 14 * (k % 4), 20), "tela"), 12)
        T.cubo((0, -0.75, 0.42), (0.78, 0.1, 0.36), mat((150, 152, 160), "yeso"), 0.1)
        T.texto("Q.E.P.D.", (0, -0.88, 0.45), 0.42, mat((255, 214, 90), "luz", 0.4, 0.5), 0.02)
        T.plano((0, 3.2, 2.4), (14, 9), mat((66, 34, 84), "yeso"), (math.pi / 2, 0, 0))
        T.plano((0, 0, 0), (14, 9), mat((70, 40, 50), "madera"))
        for k in range(9):
            T.plano((-3.2 + 0.8 * k, 1.9, 4.0 - 0.18 * math.sin(k * 1.4)), (0.72, 0.83), _material_calado(f"altar{k}", _papel_picado(k)), (math.pi / 2, 0, 0))
        partes["aureola"] = T.toro((0, 0.45, 3.1), 0.42, 0.045, mat((255, 214, 60), "luz", 0.3, 3.0))
    return {**T._grupo("altar", hacer), **partes}


def _toques():
    out = []
    for k in range(3):
        def hacer():
            T.texto("¡TOC!", (0, 0, 0), 0.72, T.mat((255, 214, 40), "luz", 0.4, 0.8), 0.07)
            q = T.texto("¡TOC!", (0, 0.1, 0), 0.72, T.mat(T.TINTA, "liso", 0.5), 0.05)
            q.data.offset = 0.035
        out.append(T._grupo(f"toc{k}", hacer)["raiz"])
    return out


ALTO_BANCO = puestas.ALTO_BANCO


def _banco():
    """El banquito de la cocina: quien va atrás se sube para que se le vea la cara completa."""
    def hacer():
        rojo, metal = T.mat((214, 52, 66), "liso", 0.3), T.mat((196, 200, 208), "metal")
        T.cubo((0, 0, ALTO_BANCO - 0.07), (0.86, 0.6, 0.07), rojo, 0.06)
        for sx in (-1, 1):
            for sy in (-1, 1):
                T.tubo(T.cilindro((0, 0, 0), 0.045, 1, metal, redondo=0, lados=12), (sx * 0.72, sy * 0.46, ALTO_BANCO - 0.1), (sx * 0.86, sy * 0.58, 0.02))
        T.cubo((0, -0.52, 0.42), (0.8, 0.03, 0.03), metal, 0.01)
    return T._grupo("banco", hacer)["raiz"]


def _teles():
    """La tele nueva, y la torre de las tres que en realidad se pagaron."""
    out = []
    for k in range(4):                                                         # la 0 es la nueva; 1 a 3, la torre
        im, d, f = T._lienzo(1200, 700, ((40, 160, 90), (40, 120, 220), (230, 60, 90), (250, 170, 30))[k])
        for j in range(24):                                                    # rayos de anuncio
            a = j * math.pi / 12
            d.polygon([(600, 350), (600 + 900 * math.cos(a), 350 + 900 * math.sin(a)), (600 + 900 * math.cos(a + 0.13), 350 + 900 * math.sin(a + 0.13))],
                      fill=((80, 195, 125), (70, 150, 240), (245, 95, 120), (255, 195, 70))[k])
        d.text((600, 215), f"TELE {k}" if k else "50 PULGADAS", font=f(150), fill=(255, 255, 255), stroke_width=12, stroke_fill=T.TINTA, anchor="mm")
        precio = "PAGADA" if k else "¡NUEVA!"
        d.text((600, 450), precio, font=T._cabe(d, f, precio, 270, 1080), fill=(255, 236, 90), stroke_width=16, stroke_fill=T.TINTA, anchor="mm")

        def hacer(im=im, k=k):
            negro = T.mat((28, 30, 40), "liso", 0.25)
            T.cubo((0, 0, 0.86), (1.2, 0.09, 0.72), negro, 0.05)
            T.plano((0, -0.1, 0.87), (2.26, 1.3), _imagen(f"tele{k}", im, brillo=0.75, rough=0.25), (math.pi / 2, 0, 0))
            T.cubo((0, 0, 0.09), (0.14, 0.06, 0.1), negro, 0.02)
            T.cubo((0, 0, 0.03), (0.62, 0.24, 0.03), negro, 0.02)
        out.append(T._grupo(f"tele{k}", hacer)["raiz"])
    return out


# ------------------------------------------------------------------ armar y guardar
def toca(plan):
    """¿Este guion lleva a la familia de barro?"""
    return any(e.get("invitado") in BARROS or e["escenario"] == "cobranza" for e in plan["escenas"]) or any(
        t["cosa"] in BARROS or t["cosa"] in COSAS or t.get("teles") for t in plan.get("tomas") or [])


def es_suya(tk, e):
    """Las tomas de una cosa de la biblioteca (un recibo, un celular) siguen siendo del motor de siempre."""
    return tk["cosa"] in BARROS or tk["cosa"] in COSAS or bool(tk.get("teles")) or bool(tk.get("reparto")) or bool(tk.get("producto")) or tk["cosa"] in ("cochi", "ojos")


def construir(plan, carpeta, M):
    T._CARPETA[0] = str(carpeta)
    pedidas = {t["cosa"] for t in plan.get("tomas") or []}
    gags = {e.get("gag") for e in plan["escenas"]}
    gente = {e.get("invitado") for e in plan["escenas"]} | pedidas | {q for t in plan.get("tomas") or [] for q in t.get("reparto") or ()}
    T._COL[0] = T.coleccion("sketch")
    K = {"gente": {"tepalcate": M["C"]}, "vista": None, "polvo": _nube_de_polvo(), "sueltos": []}
    for q in BARROS:
        if q in gente or "cuentota" in pedidas and q == "mama":
            K["gente"][q] = T.hacer_cochi(q)
    if any(e["escenario"] == "cobranza" for e in plan["escenas"]):
        K["escritorio"] = _escritorio()
    if any(e["escenario"] != "cobranza" for e in plan["escenas"]):
        from . import lugares
        if puestas.de(plan).get("mueble"):
            K["mueble"] = _mueble()
        K["banco"] = lugares.banquito(T.SALA[0]) if T.PROTAGONISTA[0] == "pugberto" else _banco()
    if any(t.get("teles") for t in plan.get("tomas") or []):
        K["teles"] = _teles()
    if "abuela" in K["gente"]:
        K["baston"] = _baston()
    if "cuentota" in pedidas:
        K["cuenta"] = _cuentas(plan)
    if "panza" in pedidas:
        K["cuarto"] = _cuarto()
    if "chancla" in pedidas:
        K["chancla"], K["gastada"], K["mano"], K["estrella"], K["altar"] = _chancla(), _chancla(True), _mano_de_mama(), _estrella(), _altar()
    if "polilla" in gags:
        K["polilla"] = _polilla()
    if "toquido" in gags:
        K["toques"] = _toques()
    T._COL[0] = bpy.data.collections["sketch"]
    K["contra"] = _punto_de_luz(T.LEJOS, 0, (1.0, 0.82, 0.62), 0.6)            # luz de atrás: recorta a los personajes del fondo
    K["cara"] = _punto_de_luz(T.LEJOS, 0, (1.0, 0.94, 0.86), 0.9)
    T._COL[0] = None
    K["raices"] = [C["raiz"] for q, C in K["gente"].items() if q != "tepalcate"] + [
        K[k] for k in ("escritorio", "banco", "mueble", "baston", "chancla", "gastada", "mano", "estrella") if k in K] + [
        K[k]["raiz"] for k in ("cuarto", "altar", "polilla") if k in K] + K.get("toques", []) + K["polvo"] + K.get("teles", [])
    if "cuenta" in K:
        K["raices"] += [K["cuenta"]["papel"], K["cuenta"]["varilla"]]
    if "cuarto" in K:
        K["raices"].append(K["cuarto"]["tabla"])
    guardar({"K": K})
    return K


def guardar(M):
    K = M["K"]
    K["vista"] = None
    for o in K["raices"]:
        o.location = T.LEJOS
    for o in (K["contra"], K["cara"]) + ((K["cuarto"]["luz"],) if "cuarto" in K else ()):
        o.energy = 0


def _luz(K, cual, loc, energia, color=None):
    for o in bpy.data.objects:
        if o.data is K[cual]:
            o.location = loc
            break
    K[cual].energy = energia
    if color:
        K[cual].color = color


# ------------------------------------------------------------------ actuación
def _volumen(M, t):
    v = M["plan"].get("boca")
    return v[min(len(v) - 1, int(t * 30))] if v else None


def _venia(M, tk, quien, yo):
    """Cómo estaba alguien al acabar la toma anterior, si las dos se ven seguidas en la misma sala."""
    tomas = M["plan"]["tomas"]
    k = next((k for k, x in enumerate(tomas) if x["ini"] == tk["ini"]), 0)
    if not k or not tk.get("fluida"):
        return dict(brazos=yo["brazos"], expresion=yo["expresion"], palabras=yo["palabras"] if yo.get("habla") == quien else ())
    tk = tomas[k - 1]
    e = M["plan"]["escenas"][tk["escena"]]
    habla, caras, poses = e.get("habla") == quien, tk.get("caras") or {}, tk.get("poses") or {}
    cerca = not tk.get("teles") and not tk.get("producto") and (tk["plano"] == "primer_plano" or tk["cosa"] not in COSAS and (tk["plano"] == "detalle" or tk["cosa"] == "ojos"))
    if cerca:                                          # de cerca (ver _cara) el que sale tiene las manos libres y el otro desconfía
        suya = quien == (tk["cosa"] if tk["cosa"] in BARROS else "tepalcate")
        cara, pose = caras.get(quien) or (tk.get("emocion") if suya else "desconfiado"), "abajo" if suya or not habla else "mostrar"
    else:
        cara = caras.get(quien) or (tk.get("emocion") if habla or quien == "tepalcate" else "satisfecho")
        pose = poses.get(quien) or ("mostrar" if habla else "abajo")
    return dict(brazos=pose, expresion="susto" if cara == "shock" else cara, palabras=e["palabras"] if habla else ())


def _actuar(M, e, tk, quien, t, tl, sitio, **k):
    """Pone a alguien en su lugar con su cara y su pose, igual que en el motor 2D."""
    habla = e.get("habla") == quien
    cara = (tk.get("caras") or {}).get(quien) or (tk.get("emocion") if habla or quien == "tepalcate" else "satisfecho")
    pose = (tk.get("poses") or {}).get(quien) or ("mostrar" if habla else "abajo")
    if quien == "abuela":
        pose = "mostrar_baston" if pose == "mostrar" else "baston"
    yo = dict(e, expresion=cara, brazos=pose, brazos_prev=pose, entrada=None, objeto=None, sitio=sitio, abre=_volumen(M, t),
              gag=e.get("gag") if quien == "tepalcate" and e.get("gag") in ("ojos_saltones", "vapor", "desmayo") else None)
    yo.update(k)
    if cara == "shock":
        yo["expresion"] = "susto"
    if "tronco" in M["K"]["gente"][quien]:                                     # la pose sigue de la toma anterior a esta, sin brincar
        yo.update(desde=t - tk["ini"], antes=_venia(M, tk, quien, yo))
    _sentir(M, yo, quien, t, sitio, habla)
    c = T.mover_cochi(M["K"]["gente"][quien], yo, tl, t, None)
    if habla and "tronco" not in M["K"]["gente"][quien] and any(a <= t < b for a, b in e["palabras"]):      # al hablar se mece con la frase
        M["K"]["gente"][quien]["raiz"].rotation_euler.x = 0.035 * math.sin(t * 8.5)
    else:
        M["K"]["gente"][quien]["raiz"].rotation_euler.x = 0.0
    if quien == "abuela" and "baston" in M["K"]:
        r = M["K"]["gente"][quien]["raiz"].matrix_basis
        mano = r @ (c["manos"][1] if c["espejo"] else c["manos"][0])
        b = M["K"]["baston"]
        b.location = (mano.x - 0.05, mano.y - 0.03, 0.04 + max(0.0, r.translation.z))
        b.scale = (1.0, 1.0, max(0.3, (mano.z - r.translation.z) / 0.97))
        b.rotation_euler = (0, 0, 0)
    return c


def _sentir(M, yo, quien, t, sitio, habla):
    """Le suma a la actuación lo que le hace el ambiente: a dónde voltea, el brinco, la cara y las manos (ver ambiente.py)."""
    C = M["K"]["gente"][quien]
    if not M.get("ambiente") or "tronco" not in C:
        return
    x, y, giro = sitio
    r = ambiente.reaccion(M["plan"], quien, t, (x, y - 0.5, yo.get("sube", 0.0) + 1.72), giro, yo.get("mira", (0, 0)), habla, yo["brazos"])
    if _de_dos(M, M["K"]["gente"]):                      # los pasos y lo que pida la acción
        acciones.cuerpo(M["plan"], quien, t, r, yo["brazos"])
    yo.update(ambiente=r, mira=r["mira"], sube=yo.get("sube", 0.0) + r["brinco"])
    ahora, antes, hace = r["cara"]
    if (ahora or antes) and not yo.get("gag"):           # cambia de cara por lo que pasó, y luego regresa a la suya
        if hace < yo["desde"]:
            yo["antes"] = dict(brazos=yo["brazos"], expresion=antes or yo["expresion"], palabras=yo["antes"]["palabras"])
            yo["desde"] = hace
        yo["expresion"] = ahora or yo["expresion"]


def _de_dos(M, gente):
    """La puesta de este video, si los que salen son los dos de siempre."""
    return puestas.de(M["plan"]) if set(gente) == {"tepalcate", "terco"} and T.PROTAGONISTA[0] == "pugberto" else None


def _subido(M, gente, sitios):
    """Quién está arriba del banquito, o None si todos están en el piso."""
    p = _de_dos(M, gente)
    return p.get("banco") if p else max(gente, key=lambda q: sitios[q][1])


def _amueblar(M, gente, sitios):
    """Pone en su lugar el banquito o el escritorio que lleve la puesta."""
    K, p, arriba = M["K"], _de_dos(M, gente), _subido(M, gente, sitios)
    if arriba:
        x, y, giro = sitios[arriba]
        K["banco"].location, K["banco"].rotation_euler = (x, y, 0), (0, 0, giro)
    if p and p.get("mueble") and "mueble" in K:
        K["mueble"].location = (*p["mueble"], 0)


def _mueble():
    """El escritorio de Pugberto: lo tapa de la cintura para abajo, como si estuviera sentado."""
    def hacer():
        nogal, oscura, oro = T.mat((150, 88, 50), "madera"), T.mat((98, 54, 32), "madera"), T.mat((226, 176, 70), "metal")
        z = puestas.ALTO_MUEBLE
        T.cubo((0, 0, z - 0.045), (1.12, 0.40, 0.045), oscura, 0.03)
        T.cubo((0, 0.02, (z - 0.09) / 2), (1.02, 0.34, (z - 0.09) / 2), nogal, 0.03)
        for k in (-1, 0, 1):
            T.cubo((k * 0.66, -0.335, (z - 0.09) / 2), (0.28, 0.02, 0.20), oscura, 0.02)
            T.cubo((k * 0.66, -0.350, (z - 0.09) / 2), (0.235, 0.02, 0.155), nogal, 0.02)
        T.cubo((-0.50, -0.24, z + 0.075), (0.42, 0.045, 0.075), T.mat((30, 38, 70), "liso", 0.3), 0.02, (0.2, 0, 0))
        T.texto("LIC. PUGBERTO", (-0.50, -0.302, z + 0.075), 0.105, oro, 0.006, rot=(math.pi / 2 - 0.2, 0, 0))
    return T._grupo("mueble", hacer)["raiz"]


def _lugares(M, gente, escritorio):
    """La puesta aprovecha que la pantalla es alta: la mamá atrás y arriba, en su escritorio, y los demás enfrente."""
    if not escritorio and _de_dos(M, gente):
        return {q: acciones.sitio(M["plan"], q, M.get("t", 0.0)) for q in gente}
    if not escritorio:
        # la pantalla es angosta: uno adelante y otro atrás se ven más grandes que uno junto al otro
        sitios = {1: ((0, 0, 0),), 2: ((-0.78, -1.15, 0.34), (0.8, 0.85, -0.2)), 3: ((-1.05, -1.35, 0.32), (0.0, 1.35, 0.0), (1.05, -1.35, -0.32))}[len(gente)]
        return dict(zip(gente, sitios))
    if len(gente) == 3:
        return {"tepalcate": (-1.2, -1.35, 0.3), "mama": (0.0, 1.35, 0.0), "abuela": (1.2, -1.35, -0.3)}
    if "tepalcate" in gente:
        return {"tepalcate": (-0.95, -1.3, 0.38), gente[1] if gente[0] == "tepalcate" else gente[0]: (0.72, 1.2, -0.14)}
    return {"mama": (-0.55, 1.2, 0.12), "abuela": (0.85, -1.3, -0.38)}


def platos(plan):
    """Apunta qué tomas comparten la misma puesta en escena: ahí todos se quedan en su lugar y, en vez de cortar,
    la cámara viaja de uno a otro. "plato" = quiénes están en la sala; "fluida" = se llega viajando desde la toma anterior;
    "enseña" = la cosa que ya está en la sala con ellos, y "producto" = la toma que se acerca a verla."""
    antes, gente, cosa = None, [], None
    for tk in plan.get("tomas") or []:
        e = plan["escenas"][tk["escena"]]
        for k in ("plato", "fluida", "producto", "enseña"):
            tk.pop(k, None)
        if tk["cosa"] in EN_LA_SALA and len(set(gente) | {"tepalcate", e.get("invitado")}) == 2:      # con tres ya no cabe
            tk["producto"], cosa = True, (tk["cosa"], tk.get("texto") or "")
        if e["escenario"] != "casa" or e.get("invitado") not in BARROS or not es_suya(tk, e):
            antes = None
            continue
        for q in ["tepalcate", e["invitado"]] + list(tk.get("reparto") or ()) + [tk["cosa"]] * (tk["cosa"] in BARROS):
            if q not in gente:
                gente.append(q)
        if tk.get("teles"):                            # la misma torre vista dos veces: tampoco se corta
            tk["fluida"], antes = antes == ("teles", tk["teles"]), ("teles", tk["teles"])
            continue
        if tk["cosa"] in COSAS:
            antes = None
            continue
        tk["plato"] = list(gente)
        if cosa and len(gente) == 2:
            tk["enseña"] = cosa
        tk["fluida"] = antes == gente and not tk.get("entra")
        antes = list(gente)


# lo que cabe en la sala sin tapar a nadie: (dónde va, altura de su centro, qué tan lejos se ve de cerca)
EN_LA_SALA = {k: ((0.62, -2.05), None, 7.0) for k in ("laptop", "recibo", "tarjeta", "celular", "sobre", "llave", "candado", "etiqueta", "billetes")}
EN_LA_SALA["colchon"] = ((0.95, -2.2), 0.4, 6.2)


def _poner_enseñado(M, tk):
    """La cosa de la que hablan se queda en la sala, junto a Tepalcate. Regresa (su pieza, el punto que se ve)."""
    cosa, texto = tk["enseña"]
    B, ((x, y), alto, _) = M["B"], EN_LA_SALA[cosa]
    p = _de_dos(M, tk.get("plato") or ["tepalcate", "terco"])
    if p and alto is None:
        x, y = p["cosa"]
    g = B.get(f"{cosa}#{texto}") or B[cosa]
    r, z = g["raiz"], 0.0
    if alto is None:                                   # las chicas van en la mesita
        tabla = puestas.ALTO_MUEBLE if p and p.get("mueble") else T.MESA
        if tabla == T.MESA:                            # con escritorio van encima de él
            B["mesa"]["raiz"].location, B["mesa"]["raiz"].rotation_euler = (x, y, 0), (0, 0, 0)      # derecha, aunque el pleito la haya volteado
        z, alto = tabla - g["base"], tabla + max(0.2, g["alto"] / 2)
    r.location, r.rotation_euler, r.scale = (x, y, z), (0, 0, -0.16), (1.0,) * 3
    return r, Vector((x, y, alto))


def _producto(M, e, tk, tl, tlt, t):
    """La cámara se acerca a la cosa sin salir de la sala: los demás siguen ahí, en su lugar."""
    K = M["K"]
    _elenco(M, e, tk, tl, tlt, t)
    r, O = _poner_enseñado(M, tk)
    lejos, tep = EN_LA_SALA[tk["cosa"]][2], K["gente"]["tepalcate"]["raiz"]
    p = _de_dos(M, tk.get("plato") or ())
    juntos = p is not None and not p.get("banco") and tk["cosa"] != "colchon"
    mitad = (tep.location + K["gente"]["terco"]["raiz"].location) / 2 if juntos else None
    if tk["plano"] == "detalle":
        lado = -1 if tep.location.x < O.x else 1           # Tepalcate puede estar de cualquiera de los dos lados
        tgt, lens, fst = O + Vector((lado * 0.42, 0, 0.16)), 50, 4.0
        if "cabeza" in K["gente"]["tepalcate"]:        # son más altos: se abre para que no salgan caras a la mitad
            tgt, lejos = O + Vector((lado * 0.58, 0, 0.8)), lejos * 1.42
        pos = tgt + Vector((0.25, -lejos, 0.55))
        if juntos:                                     # con la cosa entre los dos, se ven completos los dos
            tgt = Vector(((O.x + mitad.x) / 2, O.y, O.z + 0.55))
            pos = tgt + Vector((0.25, -lejos * 0.95, 0.75))
    else:                                              # la cosa y Tepalcate juntos
        tgt, lens, fst = Vector((O.x + (-0.72 if tep.location.x < O.x else 0.72) * min(1, abs(tep.location.x - O.x)), min(-1.0, O.y + 0.45), 0.95)), 40, 5.6
        pos = tgt + Vector((0.5, -6.0 if tk["cosa"] != "colchon" else -7.0, 1.0))
        if juntos:
            tgt = Vector((mitad.x, mitad.y, 0.95))
            pos = tgt + Vector((0.5, -6.6, 1.3))
    K["vista"] = {"modo": "elenco", "cuerpos": [K["gente"][q]["raiz"] for q in ("tepalcate", "terco")] if juntos else [] if tk["plano"] == "detalle" else [tep], "textos": [r], "tocs": [], "teles": [r], "enteras": [r]}
    _camara(M, tk, tlt, tl, tgt, pos, lens, fst, O, 0.0)


def _polvo(K, x, y, u):
    """Polvito que levanta algo pesado al caer. `u` va de 0 a 1."""
    for k, o in enumerate(K["polvo"]):
        if 0 < u < 1:
            a = 2 * math.pi * k / len(K["polvo"])
            d = 1.2 + 1.1 * u * (0.7 + 0.5 * T.azar(k, 3))
            o.location = (x + d * math.cos(a), y + 0.6 * d * math.sin(a), 0.12 + 0.3 * u)
            o.scale = (0.19 * math.sin(math.pi * min(1, u * 0.9 + 0.1)) * (0.6 + 0.6 * T.azar(k, 5)),) * 3


def _elenco(M, e, tk, tl, tlt, t):
    K, plano = M["K"], tk["plano"]
    solo = tk["cosa"] in ("cochi", "ojos") and not tk.get("reparto")
    gente = list(tk.get("plato") or tk.get("reparto") or (["tepalcate"] if solo else ["tepalcate", tk["cosa"]]))
    solo = solo and len(gente) == 1
    salen = ["tepalcate"] if tk.get("plato") and tk["cosa"] in ("cochi", "ojos") and not tk.get("reparto") else gente      # a quién encuadra la cámara
    mesa = e["escenario"] == "cobranza" and "mama" in gente
    sitios = _lugares(M, gente, mesa) if not solo else {"tepalcate": (0, -0.4, 0)}
    foco = e.get("habla") if e.get("habla") in salen else salen[0]
    arriba = _subido(M, gente, sitios) if not mesa and len(gente) > 1 else None      # quien va subido en el banquito, si la puesta lo lleva
    if not mesa and len(gente) > 1:
        _amueblar(M, gente, sitios)
    golpe, n = 0.0, len(gente)
    for q in gente:
        x, y, giro = sitios[q]
        sube, mira = 0.0, (0, 0)
        if tk.get("entra") == q:                       # llega a pasitos
            k = T.clamp(tlt / 0.75)
            x += 3.4 * (1 - T.suave(k))
            sube = 0.12 * abs(math.sin(k * math.pi * 3)) * (1 - k)
        if q != foco and len(gente) > 1:               # los demás voltean con quien habla
            dx = sitios[foco][0] - x
            mira = (26 * (1 if dx > 0 else -1), -14 if foco == "mama" and mesa or foco == arriba else 14 if q == arriba else 0)
        c = dict(talla=1.0)
        if q == arriba:
            sube += ALTO_BANCO
        if mesa and q == "mama":
            sube += 0.62 if n < 3 else 0.8
            if tk.get("cae"):                          # se sube a su lugar de un brinco cuando el escritorio ya cayó
                k = T.clamp((tlt - 0.36) / 0.3)
                sube = sube * T.suave(k) + 0.5 * math.sin(k * math.pi)
        if tk.get("cae") and q != "mama":              # el golpe levanta a los demás
            sube += 0.4 * math.sin(T.clamp((tlt - 0.3) / 0.3) * math.pi)
            c["talla"] = 1.08
        _actuar(M, e, tk, q, t, tl, (x, y, giro), sube=sube, mira=mira, **c)
    if mesa:
        x, y, giro = sitios["mama"]
        z = 0.0
        if tk.get("cae") == "escritorio":              # cae del cielo, rebota y levanta polvo
            z = 7 * (1 - (tlt / 0.3) ** 2) if tlt < 0.3 else 0.35 * abs(math.sin((tlt - 0.3) * 13)) * max(0.0, 1 - (tlt - 0.3) / 0.45)
            golpe = max(0.0, 1 - (tlt - 0.3) / 0.45) if tlt >= 0.3 else 0.0
            _polvo(K, x, y - 1.05, (tlt - 0.3) / 0.9)
        K["escritorio"].location = (x, y - 1.05, z)
        K["escritorio"].rotation_euler = (0, 0, giro * 0.5)
        K["escritorio"].scale = (0.92,) * 3
    puntos = [Vector((sitios[q][0], sitios[q][1], 0.85 + (0.62 if mesa and q == "mama" else ALTO_BANCO * 0.8 if q == arriba else 0))) for q in salen]
    centro = sum(puntos, Vector()) / len(puntos)
    llegando = tk.get("entra") if tlt < 0.8 else None    # quien va entrando todavía no cuenta para el encuadre
    K["vista"] = {"modo": "elenco", "cuerpos": [K["gente"][q]["raiz"] for q in salen if q != llegando], "textos": [], "tocs": []}
    if tk.get("gag") == "polilla":
        _vuela(K, tl - e["t_gag"])
    # cámara
    lado = 1 if tk["n"] % 2 else -1
    if plano == "general":
        pos, lens, fst = centro + Vector((lado * 1.3, -9.5, 2.3 if mesa else 3.0)), 34, 8
    elif plano == "al_ras":
        pos, lens, fst = Vector((centro.x - 0.7, centro.y - 6.6, 1.0 if arriba else 0.32)), 28, 5.6
    elif plano == "desde_arriba":
        pos, lens, fst = centro + Vector((lado * 0.6, -5.6, 5.2)), 34, 8
    else:
        pos, lens, fst = centro + Vector((lado * 0.55, -8.2, 1.25 if mesa else 2.1)), 36, 4.0
    d = K["gente"][foco]["raiz"].location
    _camara(M, tk, tlt, tl, centro, pos, lens, fst, Vector((d.x, d.y - 0.8, d.z + 0.9)), golpe)
    _luz(K, "contra", (centro.x + lado * 2.4, 3.4, 4.2), 210)
    if tk.get("gag") == "toquido":
        _tocar(M, tl - e["t_gag"])


def _vuela(K, gt):
    """La polilla sale de la ranura y se va. Es lo único que había adentro."""
    g, r = K["polilla"], K["gente"]["tepalcate"]["raiz"]
    u = gt - 0.3
    if u < 0:
        return
    p = r.matrix_basis @ Vector(K["gente"]["tepalcate"].get("salida", (0, -0.05, 1.95)))
    g["raiz"].location = p + Vector((0.55 * math.sin(u * 2.3) + 0.08 * math.sin(u * 9), -0.25 * math.sin(u * 1.4), 0.1 + 0.62 * u + 0.07 * math.cos(u * 11)))
    g["raiz"].rotation_euler = (0.25 * math.sin(u * 5), 0.35 * math.sin(u * 4), 0.5 * math.sin(u * 2))
    g["raiz"].scale = (1.35 * T.rebote(u / 0.25),) * 3
    for sx, eje in g["alas"].items():
        eje.rotation_euler = (0, 0, sx * 1.15 * math.sin(u * 27))
    for k, o in enumerate(K["polvo"]):
        v = u * 1.1
        if v < 1:
            o.location = p + Vector(((T.azar(k, 1) - 0.5) * 1.3 * v, -0.2, 0.55 * v * T.azar(k, 2) + 0.1 - 0.5 * v * v))
            o.scale = (0.05 * (1 - v) + 0.008,) * 3


def _tocar(M, gt):
    """¡TOC! ¡TOC! ¡TOC! pegados a la cámara, uno por golpe."""
    cam, lejos = M["cam"], 4.5
    m = Matrix.Translation(cam.location) @ cam.rotation_euler.to_matrix().to_4x4()
    marco = cam.data.view_frame(scene=bpy.context.scene)
    ancho, alto = max(p.x / -p.z for p in marco) * lejos, max(p.y / -p.z for p in marco) * lejos      # media pantalla a esa distancia
    for j, (x, y, a) in enumerate(((-0.42, 0.78, 0.14), (0.4, 0.58, -0.12), (-0.3, 0.38, 0.08))):
        u, o = gt - 0.2 * j, M["K"]["toques"][j]
        if u < 0:
            continue
        s = T.rebote(u / 0.16) * (0.85 + 0.15 * j) * ancho * 0.62
        tiembla = 0.04 * math.sin(gt * 60) * (u < 0.3)
        o.matrix_world = m @ Matrix.Translation(((x + tiembla) * ancho, y * alto, -lejos)) \
            @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(-math.pi / 2, 4, "X") @ Matrix.Scale(max(s, 0.001), 4)
        M["K"]["vista"]["tocs"].append(o)


def _cara(M, e, tk, tl, tlt, t):
    """Acercamiento a la cara de alguien, con la oficina desenfocada atrás."""
    K, plano = M["K"], tk["plano"]
    quien = tk["cosa"] if tk["cosa"] in BARROS else "tepalcate"
    lado = 1 if tk["n"] % 2 else -1
    sitio, plato, sube = (0.0, -0.4, 0.1 * lado), tk.get("plato") or [quien], 0.0
    if len(plato) > 1:                                 # los demás siguen en su lugar: la cámara solo se acerca
        sitios = _lugares(M, plato, False)
        sitio, arriba = sitios[quien], _subido(M, plato, sitios)
        _amueblar(M, plato, sitios)
        sube = ALTO_BANCO if quien == arriba else 0.0
        for q in plato:
            if q != quien:
                x, y, giro = sitios[q]
                _actuar(M, dict(e, gag=None), dict(tk, poses=None, caras=tk.get("caras") if q in (tk.get("caras") or {}) else {q: "desconfiado"}), q, t, tl, (x, y, giro),
                        sube=ALTO_BANCO if q == arriba else 0.0, mira=(26 * (1 if sitio[0] > x else -1), -14 if quien == arriba else 14 if q == arriba else 0))
    _actuar(M, e, dict(tk, poses=None, caras=tk.get("caras") if quien in (tk.get("caras") or {}) else {quien: tk.get("emocion")}), quien, t, tl, sitio, sube=sube,
            brazos="mostrar_baston" if quien == "abuela" else "abajo", brazos_prev="mostrar_baston" if quien == "abuela" else "abajo", mira=(0, 0))
    r = K["gente"][quien]["raiz"]
    brinco = r.location.z - sube
    F = r.location + Vector((0, -0.8, K["gente"][quien].get("centro", 0.86) - brinco * 0.5))
    cerca = {"primer_plano": 4.5, "detalle": 3.9}.get(plano, 4.2) * (0.92 if tk["cosa"] == "ojos" else 1) * (0.74 if "cabeza" in K["gente"][quien] else 1)
    pos = F + Vector((lado * 0.55, -cerca, 0.22 if plano == "primer_plano" else -0.12))
    if len(plato) > 1:
        a = 0.0 if quien == arriba else 0.06 if sitio[0] < 0 else -0.06      # del lado en que los demás no salen a la mitad
        pos = F + Vector((math.sin(a) * cerca, -math.cos(a) * cerca, 0.22 if plano == "primer_plano" else 0.0))
        if len(plato) > 2 and quien == arriba:          # por encima de los dos de enfrente
            pos = F + Vector((0, -4.1, 1.45))
        elif tk.get("enseña") and quien == arriba:      # y por encima de la mesita
            pos = F + Vector((0, -3.95 if "cabeza" not in K["gente"][quien] else -3.2, 0.75))
    K["vista"] = {"modo": "cara", "cuerpos": [r], "textos": [], "tocs": []}
    _camara(M, tk, tlt, tl, F, pos, 50, 2.8, F, 0.0)
    _luz(K, "contra", (lado * 2.2, 1.6, 3.2), 170)
    _luz(K, "cara", (-lado * 1.4, -4.6, 2.6), 55)


def _cosa(M, e, tk, tl, tlt, t):
    K, cosa = M["K"], tk["cosa"]
    K["vista"] = {"modo": "cosa", "cuerpos": [], "textos": [], "tocs": []}
    lado = 1 if tk["n"] % 2 else -1
    if cosa == "cuentota":
        g = K["cuenta"]
        de, ver = tk.get("de") or "mama", int(tk.get("ver") or 8)
        g["papel"].material_slots[0].material = g["mats"][(de, ver, int(tk.get("marca", ver - 1)))]
        K["vista"]["ver"] = ver
        alto = 3.55
        _desenrollar(g, PAPEL[1] * (0.3 + 0.62 * T.suave(tlt / 0.55)))
        inclina = 0.02 * math.sin(tlt * 3)
        for o in (g["papel"], g["varilla"]):
            o.location, o.rotation_euler = (0, -2.2, alto), (0, inclina, 0)
        # quien cobra se asoma por arriba, agarrado de la varilla
        q = de if de in K["gente"] else "mama"
        _actuar(M, e, dict(tk, caras={q: "satisfecho" if q == "mama" else "desconfiado"}, poses=None), q, t, tl, (0, -0.8, 0), sube=alto - 0.7, mira=(0, 34), habla=None if e.get("habla") == q else "nadie")
        C, r = K["gente"][q], K["gente"][q]["raiz"].matrix_basis.inverted()
        for n, sx in (("i", -1), ("d", 1)):
            mano = r @ Vector((sx * 0.98, -2.24, alto + 0.03))
            hombro = Vector((sx * 1.02, -0.3, 0.86))
            codo = (hombro + mano) / 2 + Vector((sx * 0.25, 0, -0.12))
            T.tubo(C[f"brazo1{n}"], hombro, codo)
            T.tubo(C[f"brazo2{n}"], codo, mano)
            C[f"codo{n}"].location, C[f"mano{n}"].location = codo, mano
        if q == "abuela" and "baston" in K:
            K["baston"].location = T.LEJOS
        tgt = Vector((0, -2.2, alto - 1.62))
        _camara(M, tk, tlt, tl, tgt, tgt + Vector((lado * 0.2, -6.5, 0.1)), 42, 11, tgt, 0.0, suave_=0.45)
        _luz(K, "cara", (lado * 1.6, -6.5, alto + 0.6), 60)
        return
    if cosa == "panza":
        g, patea = K["cuarto"], bool(tk.get("patea"))
        B = Vector(VACIO) + Vector((0, 0, 3))
        g["raiz"].location = B
        late = 0.05 * abs(math.sin(tlt * 11)) if patea else 0.012 * math.sin(tlt * 3)
        g["raiz"].scale = (1 + late, 1, 1 + late * 0.6)
        baila = 0.32 * math.sin(tlt * 11) if patea else 0.07 * math.sin(tlt * 2.4)
        _actuar(M, e, dict(tk, emocion="enojo" if patea else tk.get("emocion"), poses={"tepalcate": "arriba" if patea else "abajo"}), "tepalcate", t, 0.4 if patea else tl, (B.x + baila * 0.6, B.y + 0.35, 0.05 * baila),
                sube=B.z - 1.36 + (0.2 * abs(math.sin(tlt * 11)) if patea else 0), habla="nadie", mira=(0, 0), talla=0.98)
        K["gente"]["tepalcate"]["raiz"].rotation_euler.y = baila * 0.9
        g["luz"].energy = 70
        for o in bpy.data.objects:
            if o.data is g["luz"]:
                o.location = B + Vector((0.62, 0.55, 0.85))
        for j, o in enumerate(g["ondas"]):
            u = (tlt * 1.75 - j * 0.33) % 1
            a = -0.6 + j * 1.0
            o.location = Vector((2.0 * math.cos(a), -0.2, 2.0 * math.sin(a))) if patea else Vector((0, 0, -200))
            o.scale = (0.35 + 0.9 * u,) * 3
        if not patea:
            k = T.rebote(tlt / 0.35)
            g["tabla"].location = B + Vector((0, -0.55, T.lerp(3.6, 1.72, k)))
            g["tabla"].rotation_euler = (0, 0.05 * math.sin(tlt * 4) + 0.03, 0)
            K["vista"]["textos"].append(g["tabla"])
        K["vista"]["caras"] = [K["gente"]["tepalcate"]["raiz"]]
        tgt = B + Vector((0, 0, -0.85))
        _camara(M, tk, tlt, tl, tgt, tgt + Vector((lado * 0.5, -8.4, 0.1)), 43, 5.6, B + Vector((0, -0.4, 0)), 0.45 * abs(math.sin(tlt * 11)) if patea else 0.0, suave_=0.6)
        _luz(K, "cara", B + Vector((-1.6, -4.2, 2.2)), 150)
        return
    if tk.get("gastada"):
        g = K["altar"]
        B = Vector(VACIO) + Vector((0, 0, 20))
        g["raiz"].location = B
        K["vista"]["ofrenda"] = g["raiz"]
        flota = 0.05 * math.sin(tlt * 2.6)
        K["gastada"].location = B + Vector((0, 0.32, 2.15 + flota))
        K["gastada"].rotation_euler = (math.radians(74), 0, 0.12 * math.sin(tlt * 1.7))
        K["gastada"].scale = (1.05,) * 3
        g["aureola"].location.z = 3.38 + flota
        g["aureola"].rotation_euler = (0.32, 0, 0)
        for k, o in enumerate(g["flamas"]):
            o.scale = (0.045, 0.045, 0.11 * (1 + 0.18 * math.sin(t * 13 + k * 2)))
        tgt = B + Vector((0, 0.1, 1.36))
        _camara(M, tk, tlt, tl, tgt, tgt + Vector((lado * 0.7, -7.6, 1.1)), 40, 5.6, tgt, 0.0, suave_=0.8)
        _luz(K, "cara", B + Vector((-1.2, -3.6, 3.6)), 190, (1.0, 0.84, 0.66))
        _luz(K, "contra", B + Vector((0.4, 1.6, 3.9)), 90, (1.0, 0.8, 0.45))
        return
    # chanclazo: la mano de la mamá baja, pega y vuelve a subir
    u = (tlt * 2.1) % 1
    pega = u > 0.5
    fuerza = T.clamp(1 - abs(u - 0.58) / 0.16)
    _actuar(M, e, dict(tk, emocion="susto" if pega else "sorpresa", poses={"tepalcate": "abajo"}), "tepalcate", t, 0.4, (0, -0.4, 0), habla="nadie", mira=(0, -22 if not pega else 0),
            aplasta=1 - 0.24 * fuerza)
    k = T.suave(u / 0.5) if not pega else 1 - T.suave((u - 0.62) / 0.38)
    agarre = Vector((0.95, -0.55, 2.05)).lerp(Vector((0.62, -0.55, 1.5)), k)
    K["mano"].location = agarre + Vector((0.2, 0, 0.1))
    K["mano"].rotation_euler = (0, 0.15 * k, 0)
    ang = T.lerp(math.radians(62), math.radians(-14), k)
    K["chancla"].rotation_euler = (0, 0, 0)
    eje = Matrix.Rotation(ang, 4, "Y") @ Matrix.Rotation(math.radians(90), 4, "Z")
    K["chancla"].matrix_world = Matrix.Translation(agarre) @ eje @ Matrix.Translation((0, 0.78, 0)) @ Matrix.Scale(0.95, 4)
    if fuerza > 0:
        K["estrella"].location = (0, 0.95, 1.55)
        K["estrella"].scale = (0.55 + 0.5 * fuerza,) * 3
        K["estrella"].rotation_euler = (0, tlt * 1.3, 0)
    K["vista"]["caras"] = [K["gente"]["tepalcate"]["raiz"]]
    tgt = Vector((0.1, -0.4, 0.42))
    _camara(M, tk, tlt, tl, tgt, tgt + Vector((-0.5, -6.6, -0.1)), 40, 5.6, Vector((0, -1.2, 1)), 0.9 * fuerza, suave_=0.5)
    _luz(K, "contra", (-2.0, 2.4, 3.6), 200)


def _torre(M, e, tk, tl, tlt, t):
    """Tepalcate con su tele nueva (1), o la torre de las que pagó (3). Con "faltan" se esfuman las que nunca le dieron."""
    K, n, faltan = M["K"], int(tk["teles"]), bool(tk.get("faltan"))
    lado = 1 if tk["n"] % 2 else -1
    tx, ty, golpe = 0.55, 0.35, 0.0
    for k, o in enumerate(K["teles"][1:n + 1] if n > 1 else K["teles"][:1]):
        z = 1.62 * k + (ALTO_BANCO if n == 1 else 0)            # la nueva se luce arriba del banquito
        if n == 3 and not faltan:
            u = tlt - 0.3 * k
            z += 6 * (1 - T.clamp(u / 0.24) ** 2) + (0.16 * abs(math.sin((u - 0.24) * 14)) * max(0.0, 1 - (u - 0.24) / 0.3) if u > 0.24 else 0)
            golpe = max(golpe, 1 - (u - 0.24) / 0.25 if u >= 0.24 else 0.0)
        s = 1.0
        if faltan and k:                               # ¡puf!: primero la de arriba
            u = (tlt - 0.24 - 0.3 * (2 - k)) / 0.2
            s = 1 - T.suave(u)
            if s <= 0.02:
                o.location = T.LEJOS
                continue
        vaiven = 0.02 * k * math.sin(tlt * 5) if n == 3 else 0.0
        o.location = (tx + vaiven, ty, z)
        o.rotation_euler = (0, vaiven, -0.12)
        o.scale = (s,) * 3
    if faltan:                                         # el polvito de la que se acaba de ir
        k = 2 if tlt < 0.54 else 1
        u = (tlt - 0.24 - 0.3 * (2 - k)) / 0.45
        for j, o in enumerate(K["polvo"]):
            if 0 < u < 1:
                a = 2 * math.pi * T.azar(j, 1)
                r = 0.5 + 0.9 * u * T.azar(j, 4)
                o.location = (tx + 1.3 * r * math.cos(a), ty - 0.3, 1.62 * k + 0.85 + 0.8 * r * math.sin(a))
                o.scale = (0.24 * (1 - u) * (0.5 + T.azar(j, 5)),) * 3
    solo = n == 1
    if solo and "banco" in K:
        K["banco"].location, K["banco"].rotation_euler = (tx, ty, 0), (0, 0, -0.12)
    yo = dict(tk, poses=tk.get("poses") or {"tepalcate": "mostrar" if solo else "arriba"})
    quien = tk["de"] if tk.get("de") in K["gente"] else "tepalcate"      # de quién es la tele
    _actuar(M, e, yo, quien, t, tl, (-1.15 if solo else -1.45, -1.0, 0.25), mira=(0, 0) if solo else (22, -26), talla=0.95 if solo else 0.86)
    r = K["gente"][quien]["raiz"]
    K["vista"] = {"modo": "elenco" if solo else "cosa", "cuerpos": [r], "textos": [], "tocs": [], "caras": [], "teles": [o for o in K["teles"] if o.location.z > -30]}
    tgt = Vector((-0.2, -0.3, 1.25)) if solo else Vector((0.05, -0.2, 1.75))
    pos = tgt + Vector((lado * 0.4, -7.2 if solo else -9.6, 0.5 if solo else 0.1))
    _camara(M, tk, tlt, tl, tgt, pos, 36, 5.6, Vector((tx, ty, 1)), max(0.0, golpe) * 0.7, suave_=0.6)
    _luz(K, "contra", (-2.2, 2.6, 4.0), 200)
    _luz(K, "cara", (-1.8, -4.4, 2.6), 55)


def _camara(M, tk, tlt, tl, tgt, pos, lens, fst, foco, golpe, suave_=1.0):
    """Coloca la cámara, con el movimiento que pide la toma y el encuadre que eligió el ensayo."""
    cam, aj, mov = M["cam"], M["aj"].get(tk["n"], {}), tk["camara"]
    k = T.clamp(tlt / max(0.5, tk["fin"] - tk["ini"]))
    d = pos - tgt
    f = aj.get("f", 1.0)
    if mov == "acercar":
        f *= T.lerp(1.07, 0.95, T.suave(k)) if suave_ >= 1 else T.lerp(1 + 0.05 * suave_, 1 - 0.05 * suave_, T.suave(k))
    elif mov == "alejar":
        f *= T.lerp(0.95, 1.07, T.suave(k)) if suave_ >= 1 else T.lerp(1 - 0.05 * suave_, 1 + 0.05 * suave_, T.suave(k))
    elif mov == "telenovela":                          # tan, tan, TAAAN
        u = tlt - tk.get("gag_desde", 0.0)
        f *= T.lerp(T.lerp(1.55, 1.25, T.suave((u - 0.3) / 0.12)), 1.0 - 0.04 * T.clamp((u - 0.76) / 0.5), T.suave((u - 0.68) / 0.12))
    # la cámara nunca está muerta: se desliza un poco alrededor de lo que ve
    giro = Matrix.Rotation(math.radians(3.2 * suave_) * (k - 0.5) * (1 if tk["n"] % 2 else -1), 3, "Z")
    pos = tgt + giro @ d * f
    if mov == "temblor":
        a = 0.006 * d.length * suave_
        pos += Vector((math.sin(tlt * 61) * a, 0, math.cos(tlt * 47) * a))
    if golpe:
        pos += Vector((math.sin(tl * 95), 0, math.cos(tl * 71))) * 0.09 * golpe
    pos.z = max(pos.z, 0.16)
    cam.location = pos
    cam.rotation_euler = (tgt - pos).to_track_quat("-Z", "Y").to_euler()
    cd = cam.data
    cd.shift_y = -aj.get("sube", 0.0)
    cd.lens = lens
    cd.dof.focus_distance = max(0.3, (foco - pos).length)
    cd.dof.aperture_fstop = fst


def poner(M, e, tk, tl, tlt, t):
    """Una toma del sketch, completa: actores, cosas, luz, cámara, letrero y cifra."""
    K, plano = M["K"], tk["plano"]
    M["t"] = t
    T.guardar_todo(M)
    decorar(M["S"], e["escenario"], max(0.0, 1 - tlt / 0.36) ** 0.8 if tk.get("cae") else 0.0)
    if tk.get("teles"):
        _torre(M, e, tk, tl, tlt, t)
    elif tk.get("producto"):
        _producto(M, e, tk, tl, tlt, t)
    elif tk["cosa"] in COSAS and plano != "primer_plano":
        _cosa(M, e, tk, tl, tlt, t)
        if tk["cosa"] == "panza" or tk.get("gastada"):
            for s in M["S"].values():
                s["col"].hide_render = True
    elif plano in ("primer_plano", "detalle") or tk["cosa"] == "ojos":
        _cara(M, e, tk, tl, tlt, t)
    else:
        _elenco(M, e, tk, tl, tlt, t)
    if tk.get("enseña") and not tk.get("producto"):
        r, _ = _poner_enseñado(M, tk)
        if acciones.estorba(M["plan"], tk):
            r.location = M["B"]["mesa"]["raiz"].location = T.LEJOS
        if tk.get("gag") in acciones.FUERTES:            # en el pleito la mesita sale volando
            u = T.clamp((tl - e["t_gag"]) / 0.45)
            for o in (r, M["B"]["mesa"]["raiz"]):
                if o.location.z > -30:
                    o.location += Vector((5.0 * u * u, -0.6 * u, 1.3 * u * (1 - u))) if u < 1 else Vector(T.LEJOS)
                    o.rotation_euler = (0, 2.2 * u, 0.5 * u)
    corre = M["aj"].get(tk["n"], {}).get("letrero", (0.0, 0.0)) if not tk.get("plato") and K["vista"]["modo"] == "elenco" and not K["vista"]["tocs"] and not (tk.get("cae") and tlt < 0.36) else None
    T.poner_letrero(M["U"], e, t, corre)
    quieto = dict(e, objeto=None, brazos="abajo", calendario=None)
    if K["vista"].get("ver"):                          # la cuenta ya trae el total: la cifra sale hasta la siguiente toma
        quieto.update(cifra=None, cuenta=None, contador=None)
    M["quieto"] = (quieto, tl, t)
    T.poner_objetos(M["U"], M["C"], quieto, tl, t, dict(x=0, y=0, z=0, E=0.82, giro=0, mano=Vector()), M["plan"], M["cam"])
    if M.get("H"):
        T.poner_hormigas(M["H"], dict(e, hormigas=None), tl, t, dict(x=0, y=0, z=0, E=0.82))
    if M.get("paja"):
        u = (tl - e["t_gag"]) / 1.5 if tk.get("gag") == "grillos" else -1
        if 0 <= u <= 1:
            M["paja"].location = (T.lerp(3.2, -3.4, u), -3.3, 0.42 + 0.2 * abs(math.sin(u * math.pi * 3)))
            M["paja"].rotation_euler = (0.3, -u * 14, 0.4)
        else:
            M["paja"].location = T.LEJOS


def cajas(M):
    """Lo mismo que mide el motor para sus tomas: letras, letrero, ojos, bocas y cuerpos en la pantalla."""
    cam, U, v = M["cam"], M["U"], M["K"]["vista"]
    ve = lambda r, pts: T._proyectar(cam, [T._mundo(r) @ Vector(p) for p in pts])
    aparte = {C["raiz"].name: C["cabeza"] for C in M["K"]["gente"].values() if "cabeza" in C}      # Pugberto y don Terco traen la cara más arriba
    rostro = lambda r: aparte.get(r.name, r)
    labio = lambda r, z: z + 0.25 * (r.name in aparte)
    textos = []
    if not T._guardado(U["cartel"]):
        textos.append((T._proyectar(cam, T._esquinas(U["borde"])), True))
    for g in v["textos"]:
        textos += [(c, False) for o in T._familia(M, g) for c in T._letras(cam, o)]
    for g in v["tocs"]:
        textos.append((T._proyectar(cam, [p for o in T._familia(M, g) for p in T._esquinas(o)]), True))
    if v.get("ver"):                                   # los renglones de la cuenta larguísima
        p, largo = M["K"]["cuenta"]["papel"], (124 + 82 * v["ver"]) / 1500 * PAPEL[1]
        textos.append((ve(p, [(x, 0, z) for x in (-PAPEL[0] / 2, PAPEL[0] / 2) for z in (0, -largo)]), False))
    cuerpos = [ve(r, [(x, y, z) for x in (-1.2, 1.2) for y in (-0.8, 0.6) for z in (0.0, 2.65 if r.name in aparte else 2.2)]) for r in v["cuerpos"]]
    r = v["cuerpos"][0] if v["cuerpos"] else None
    cara = v["modo"] == "cara"
    ojos = ve(rostro(r), [(x, -1.02, z) for x in (-0.81, 0.81) for z in (0.92, 1.6)]) if cara else None
    bocas = [ve(rostro(r), [(x, -0.98, z) for x in (-0.24, 0.24) for z in (labio(r, 0.3), labio(r, 0.6))])] if cara else [
        ve(rostro(q), [(x, -1.0, z) for x in (-0.7, 0.7) for z in (labio(q, 0.3), 1.5)]) for q in v["cuerpos"] + v.get("caras", [])]      # de los ojos a la boca
    bocas += [T._proyectar(cam, [p for o in T._familia(M, g) for p in T._esquinas(o)]) for g in v.get("teles", [])]      # el subtítulo no va encima de las teles
    if v.get("ofrenda"):
        bocas.append(ve(v["ofrenda"], [(x, -0.8, z) for x in (-1.2, 1.2) for z in (0.1, 3.0)]))
    enteras = [T._proyectar(cam, [p for o in T._familia(M, g) for p in T._esquinas(o)]) for g in v.get("enteras", [])]      # lo que la toma enseña cabe completo
    letrero, puntos = None, []
    if not T._guardado(U["letrero"]):
        puntos = T._esquinas(U["let_marco"])
        letrero = T._proyectar(cam, puntos)
    return {"textos": [x for x in textos if x[0]], "completas": [c for c in cuerpos[1:] + enteras if c] if not cara else [], "ojos": ojos, "cuerpo": cuerpos[0] if cuerpos and not cara else None,
            "letrero": letrero, "bocas": [b for b in bocas if b],
            "movido": {k: T._proyectar(cam, [p + Vector((k[0], 0, k[1])) for p in puntos]) for k in T.CORRE_LETRERO} if puntos else {}}
