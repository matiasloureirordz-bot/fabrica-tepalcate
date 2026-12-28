"""Los clientes del Lic. Pugberto en 3D: cada quien con su animal, su ropa y sus patas. Quién sale hoy lo dice variedad.py.

Todos usan el mismo esqueleto (pugberto.articula) y la misma familia de caras (caras.py), así que actúan igual de bien."""
import math
import bpy
import numpy as np
from mathutils import Vector
from . import caras, pugberto as P

# ropa: fondo y estampado de la camisa, cuello, adorno, qué lleva abajo y en los pies
ROPA = {
    "terco": dict(pelo=P.PELO, pata=P.CARA, pecho=P.PELO, camisa=((232, 48, 50), "_flores", ((255, 212, 60), (246, 160, 40), (214, 70, 30), (70, 168, 84))), costura=(120, 14, 22),
                  cuello="abierto", adorno="cadena", abajo=("bermudas", (206, 180, 136)), pies=None),
    "michi": dict(pelo=(242, 152, 72), pata=(255, 242, 224), pecho=(255, 242, 224), camisa=((40, 170, 176), "_flores", ((255, 186, 206), (240, 120, 160), (255, 224, 110), (24, 126, 120)), 0.78), costura=(18, 104, 110),
                  cuello="abierto", adorno="perlas", abajo=("falda", (124, 70, 160)), pies=None),
    "chuy": dict(pelo=(176, 182, 198), pata=(248, 248, 252), pecho=(248, 248, 252), camisa=((255, 206, 60), "_rayas", ((40, 60, 120), (255, 252, 240)), 0.72), costura=(40, 60, 120),
                 cuello="redondo", adorno=None, abajo=("pantalon", (66, 104, 164)), pies=(230, 60, 60)),
    "toro": dict(pelo=(134, 82, 54), pata=(92, 58, 44), pecho=(158, 104, 72), camisa=((236, 226, 206), "_cuadros", ((196, 44, 48), (40, 70, 130), (142, 24, 34))), costura=(120, 24, 30),
                 cuello="abierto", adorno=None, abajo=("pantalon", (48, 78, 132)), pies=(140, 84, 44), cinto=True),
    "panda": dict(pelo=(54, 50, 58), pata=(54, 50, 58), pecho=(250, 247, 240), camisa=((26, 150, 92), "_rayas", ((30, 164, 102), (26, 150, 92)), 1.0), costura=(255, 255, 255),
                  cuello="redondo", adorno="numero", abajo=("bermudas", (250, 250, 250)), pies=None),
}


def _patas(C, pelo, pata):
    """Piernas de pelo con pies descalzos."""
    b, pies = P.T.mat(pelo, "liso", 0.8), []
    for sx in (-1, 1):
        pies += [P._tubo_de([(sx * 0.29, 0, 0.40), (sx * 0.30, 0, 0.12)], [0.15, 0.125]), P.T.esfera((sx * 0.31, -0.13, 0.085), (0.155, 0.27, 0.085), b, 32)]
        for k in range(5):
            pies.append(P._tubo_de([(sx * 0.31 + (k - 2) * 0.055, -0.30, 0.08), (sx * 0.31 + (k - 2) * 0.068, -0.44 + 0.012 * abs(k - 2), 0.062)], [0.042, 0.034], 12))
            pies.append(P.T.esfera((sx * 0.31 + (k - 2) * 0.068, -0.44 + 0.012 * abs(k - 2), 0.062), 0.036, b, 12))
    m, _ = P._une(pies, 0.018, 3)
    v, n = P._puntos(m)
    v[:, 2] = np.maximum(v[:, 2], 0.012)
    c = P._pinta(np.tile(P._lineal(pelo), (len(v), 1)), P._lineal(pata), (-0.22 - v[:, 1]) / 0.14)
    o, _ = P._hecha("pies", m, v, c, P._pelaje(parejo=True), [P._mechones(v, n, m, c, 5000, lambda p: 0.075 + 0 * p[:, 0], lambda p: np.tile((0.0, -0.3, -1.0), (len(p), 1)), 0.0055, 6,
                                                                          (v[:, 1] > -0.24).astype(np.float32), 0.25)])
    C["mallas"].append(P._Piernas(o))


def _falda(tela):
    """Falda con tablones, de la cintura a media pierna."""
    from . import sketch3d
    n, pts = 97, []
    for u in (k / 9 for k in range(10)):
        for k in range(n):
            a = 2 * math.pi * k / (n - 1)
            r = 1 + 0.045 * u * math.cos(a * 16)
            pts.append(Vector(((0.60 + 0.17 * u) * r * math.sin(a), -(0.47 + 0.16 * u) * r * math.cos(a), 0.56 - 0.44 * u)))
    sketch3d._malla("falda", pts, n, tela, 0.02)


def _cuello_abierto(camisa, pecho, peludo):
    from . import sketch3d
    v_ = lambda z: 27 * P.T.clamp((z - 0.84) / 0.45) ** 0.8
    P._tela(lambda z: -v_(z), v_, P._alturas(0.84, 1.36, 16), P.T.mat(pecho, "tela"), 0.010, 14, 0.012)
    if peludo:
        P._pecho(v_)
    for sx in (-1, 1):
        cuello = [Vector((sx * x_, y_, z_)) for x_, y_, z_ in ((0.18, -0.38, 1.41), (0.30, -0.28, 1.47), (0.42, -0.06, 1.48), (0.44, 0.10, 1.46),
                                                               (0.25, -0.53, 1.10), (0.43, -0.47, 1.15), (0.55, -0.24, 1.28), (0.54, 0.08, 1.33))]
        o = sketch3d._malla("cuello", cuello, 4, camisa, 0.035)
        o.modifiers.new("liso", "SUBSURF").render_levels = 2


def hacer(quien):
    """El cliente de hoy. Por dentro siempre ocupa el papel "terco"."""
    T, r = P.T, ROPA[quien]
    mat = T.mat
    C, antes, antes_cab = P._nuevo("terco", "terco")
    fondo, dibujo, *resto = r["camisa"]
    camisa, costura, oro = P._estampada(quien, fondo, getattr(P, dibujo), *resto), mat(r["costura"], "tela"), mat((230, 180, 70), "metal")
    if quien == "terco":
        caras.chango(C)
    else:
        caras.animal(C, quien)
    cara = [o for o in bpy.context.scene.objects if o not in antes_cab]
    C["cuerpo"] = P._prenda(C, camisa, 0.50, 0.20, 0.205, borde=0.34)
    manos = []
    for sx in (-1, 1):
        manos += P._dedos(sx, 0.058, 0.03) + [P._tubo_de([P._en_brazo(sx, s) for s in (0.12, 0.4, 0.62, 0.8, 1.05)], [0.13, 0.13, 0.135, 0.118, 0.092])]
    P._mano(C, manos, r["pelo"], r["pata"], 13000, 0.045 if quien == "terco" else 0.034, 0.36)      # bajo la manga no hace falta pelo: se asomaría por la axila
    antes_piernas = set(bpy.context.scene.objects)
    que, color = r["abajo"]
    tela = mat(color, "tela")
    if r["pies"]:
        P._zapatos(r["pies"], (250, 248, 240) if quien == "chuy" else (60, 38, 26))
        C["mallas"].append(P._Piernas(P._piernas(tela, 0.10, 0.235, 0.215)))
    else:
        _patas(C, r["pelo"], r["pata"])
        if que != "falda":
            C["mallas"].append(P._Piernas(P._piernas(tela, 0.20, 0.25, 0.245)))
    C["piernas"] = set(bpy.context.scene.objects) - antes_piernas
    if que == "falda":
        _falda(tela)
    if r["cuello"] == "abierto":
        _cuello_abierto(camisa, r["pecho"], quien == "terco")
        P._trazo([P._torso(3.5, z, 0.012) for z in P._alturas(0.83, 0.385)], 0.006, costura)
        for z in (0.76, 0.62, 0.48):
            T.cilindro(P._torso(0.5, z, 0.018), 0.028, 0.02, mat((250, 240, 220), "liso", 0.3), (math.pi / 2, 0, 0), 0.4, 20)
    else:
        P._trazo([P._torso(360 * k / 48, 1.315, 0.012) for k in range(48)], 0.032, costura, True)
    if r["adorno"] == "cadena":
        for k in range(27):
            q = P._torso(-34 + 68 * k / 26, 1.27 - 0.25 * math.sin(math.pi * k / 26), 0.05)
            T.toro(q, 0.024, 0.008, oro, (math.pi / 2 if k % 2 else 0.4, 0.3, 0))
    elif r["adorno"] == "perlas":
        for k in range(23):
            T.esfera(P._torso(-34 + 68 * k / 22, 1.27 - 0.17 * math.sin(math.pi * k / 22), 0.05), 0.030, mat((255, 248, 238), "liso", 0.12), 20)
    elif r["adorno"] == "numero":
        q = P._torso(0, 0.86, 0.035)
        T.texto("10", (q.x, q.y, q.z), 0.42, mat((255, 255, 255), "liso", 0.5), 0.012)
    if r.get("cinto"):                                       # hebilla de vaquero
        q = P._torso(0, 0.40, 0.03)
        T.esfera(q, (0.12, 0.03, 0.085), oro, 32)
    return P._termina(C, antes, antes_cab, cara)
