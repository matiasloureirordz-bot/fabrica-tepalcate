"""La cara y las manos de Pugberto: pug de verdad, con antifaz negro y arrugas."""
import math
import numpy as np
import bpy
from mathutils import Matrix, Vector
from . import pugberto as P


class _Rostro:
    """La piel de la cabeza: las cejas suben, bajan y se inclinan, y la boca se abre en la misma piel."""

    def __init__(self, o, v, raiz, linea, ancho, cejas=1.60, sigue=(), filo=0.5):
        self.o, self.v, self.sigue = o, v, sigue
        x, y, z = raiz.T
        frente = P._suave((-0.42 - y) / 0.25)
        self.ceja = {}
        for sx in (-1, 1):
            w = P._campana(x - sx * 0.44, 0.25) * P._campana(z - cejas, 0.125) * frente
            self.ceja[sx] = (w, w * (x - sx * 0.46))
        zl = linea(np.abs(x))
        delante = P._suave((-0.50 - y) / 0.35)
        abajo = z < zl
        self.perfil = lambda a: np.clip(1 - (x / (ancho * a)) ** 2, 0, 1) ** filo      # `filo`: qué tan puntiagudas quedan las comisuras
        self.baja = abajo * delante * (1 - 0.45 * P._suave((zl - z) / 0.32)) * P._suave((0.62 - np.abs(x)) / 0.3)
        self.sube = ~abajo * delante * P._suave(1 - (z - zl) / 0.16)
        self.comisura = P._campana(np.abs(x) - ancho, 0.12) * P._campana(z - zl, 0.13) * delante
        self.lado = np.sign(x)

    def dobla(self, C):
        v, b = self.v.copy(), C["boca"].scale
        abre = max(0.0, b.z - 0.035) * 1.75
        risa, triste = (C["expr"] in ("risa", "satisfecho")) * 1.0, (C["expr"] in ("susto", "enojo", "dolor")) * 1.0
        for sx, (w, inclina) in self.ceja.items():
            q = C[f"ceja{sx}"]
            v[:, 2] += w * np.clip((q.location.z - 1.62) * 1.5, -0.08, 0.16) - inclina * math.tan(q.rotation_euler.y - math.pi / 2) * 1.35
            v[:, 1] -= w * 0.05 * (C["expr"] == "enojo")
        p = self.perfil(0.92 + 0.14 * risa)
        v[:, 2] += self.sube * p * abre * 0.22 - self.baja * p * abre
        v[:, 2] += self.comisura * (0.085 * risa - 0.05 * triste)
        v[:, 0] += self.comisura * self.lado * 0.045 * risa
        P._cambia(self.o, v)
        for o, z, cuanto in self.sigue:                # lengua y dientes de abajo
            o.location.z = z - abre * cuanto


class _Parpado:
    """Un párpado de verdad: una cortina de piel que resbala sobre el ojo."""
    A, B = 24, 12

    def __init__(self, sx, m, arriba):
        from . import sketch3d
        self.sx, self.arriba = sx, arriba
        self.o = sketch3d._malla("parpado", [Vector(p) for p in self._forma(0.5)], self.A, m, 0.05)
        self.o.modifiers.new("liso", "SUBSURF").render_levels = 1
        self.o["lado"] = sx

    def _forma(self, cerrado):
        """Sobre una esfera de radio 1, de la parte de atrás a la orilla."""
        ini, fin = (125, P.T.lerp(64, -42, cerrado)) if self.arriba else (-125, P.T.lerp(-62, -44, cerrado))
        puntos = []
        for k in range(self.B):
            for j in range(self.A):
                f = math.pi * (0.02 + 0.96 * j / (self.A - 1))
                borde = fin + (0 if self.arriba else 10 * math.sin(f))
                th = math.radians(P.T.lerp(ini, borde, k / (self.B - 1)))
                r = 1.045 + 0.02 * (k == self.B - 1)
                puntos.append((-r * math.cos(f), -r * math.sin(f) * math.cos(th), r * math.sin(f) * math.sin(th)))
        return puntos

    def dobla(self, C):
        ojo = C[f"ojo{self.sx}"]
        self.o.location, self.o.scale = ojo.location, (ojo.scale.x, ojo.scale.y * 1.34, ojo.scale.z)      # libra la pupila
        P._cambia(self.o, np.array(self._forma(1 - P.T.clamp((C[f"parpado{self.sx}"].location.z - 1.27) / 0.34))))


def _piel(c):
    """Piel sin pelo: poros y manchitas, para los párpados."""
    m = P.T.mat(c, "liso", 0.75).copy()
    nt = m.node_tree
    b, ruido, mez, bump = nt.nodes["Principled BSDF"], nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeMixRGB"), nt.nodes.new("ShaderNodeBump")
    co = nt.nodes.new("ShaderNodeTexCoord")
    ruido.inputs["Scale"].default_value, ruido.inputs["Detail"].default_value = 9.0, 6.0
    base = np.array(P.T.rgb(c))
    mez.inputs["Color1"].default_value, mez.inputs["Color2"].default_value = (*(base * 0.62), 1), (*np.minimum(base * 1.25, 1), 1)
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.22, 0.02
    for a, d in ((co.outputs["Object"], ruido.inputs["Vector"]), (ruido.outputs["Fac"], mez.inputs["Fac"]), (mez.outputs["Color"], b.inputs["Base Color"]),
                 (ruido.outputs["Fac"], bump.inputs["Height"]), (bump.outputs["Normal"], b.inputs["Normal"])):
        nt.links.new(a, d)
    return m


def _surcos_pug(v):
    """Las arrugas del pug: arcos sobre las cejas, el rombo del centro, el pliegue de la nariz y el del cachete."""
    x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2]
    h = np.zeros(len(v))
    arco = lambda c, k: np.cos(np.minimum(3.1, np.abs(x - c) * k))
    lineas = ((z - (1.71 + 0.12 * arco(0.42, 4.6)), 0.0, 0.80, 1.0), (z - (1.84 + 0.11 * arco(0.36, 4.2)), 0.04, 0.70, 0.8),
              (z - (1.98 + 0.07 * arco(0.26, 4.5)), 0.06, 0.5, 0.5))
    for d, x0, x1, fuerza in lineas:
        h = np.maximum(h, fuerza * P._campana(d, 0.030) * P._suave((x1 - x) / 0.16) * P._suave((x - x0) / 0.08 + 0.35) * (z > 1.5))
    h = np.maximum(h, 0.9 * P._campana(x - 0.07 - 0.13 * np.clip((z - 1.46) / 0.3, 0, 1), 0.028) * P._suave((z - 1.42) / 0.06) * P._suave((1.80 - z) / 0.1))
    h = np.maximum(h, 0.6 * P._campana(x, 0.024) * P._suave((z - 1.74) / 0.05) * P._suave((2.02 - z) / 0.1))
    h = np.maximum(h, 0.75 * P._campana(np.sqrt((x / 0.60) ** 2 + ((z - 0.90) / 0.44) ** 2) - 1.02, 0.045) * P._suave((z - 0.55) / 0.2) * P._suave((1.2 - z) / 0.12) * (x > 0.3))
    h *= P._suave((-0.22 - y) / 0.2)
    return np.maximum(h, 0.5 * P._campana(z - 0.50 - 0.05 * np.cos(x * 5), 0.03) * P._suave((-0.2 - y) / 0.2))      # papada


def _ojos(C, ojo_color, parpado, tinta, iris_=1.0, blanco=(250, 244, 234)):
    """Ojos y párpados en los lugares que usa mover_cochi."""
    mat, esfera = P.T.mat, P.T.esfera
    for sx in (-1, 1):
        C[f"ojo{sx}"] = esfera((sx * 0.48, -0.86, 1.27), (0.25, 0.13, 0.25), mat(blanco, "liso", 0.08))
        pu = C[f"pupila{sx}"] = esfera((0, 0, 0), (0.1, 0.05, 0.1), mat((10, 7, 6), "liso", 0.05), 24)
        for r, y, c in ((2.0, 0.42, [x * 0.45 for x in ojo_color]), (1.82, 0.34, ojo_color), (1.35, 0.2, [min(255, x * 1.35) for x in ojo_color])):
            iris = esfera((0, y, 0), (r * iris_, 0.8, r * iris_), mat(c, "liso", 0.08), 32)
            iris.parent = pu
        C[f"brillo{sx}"] = esfera((0, 0, 0), 0.036, mat((255, 255, 255), "luz", 0.3, 1.6), 12)
        C[f"parpado{sx}"] = P.T.vacio("parpado")
        for k in ("pupila", "brillo", "parpado"):
            C[f"{k}{sx}"]["lado"] = sx
        C["mallas"] += [_Parpado(sx, parpado, True), _Parpado(sx, parpado, False)]
        pa = []
        for k in range(11):
            a = math.radians(20 + 140 * k / 10)
            dx, dz = 0.19 * math.cos(a), 0.13 * math.sin(a) - 0.06
            pa.append((sx * 0.48 + dx, -0.905 - 0.15 * math.sqrt(max(0, 1 - (dx / 0.275) ** 2 - (dz / 0.28) ** 2)), 1.27 + dz))
        C[f"arco{sx}"] = [P._trazo(pa, 0.02, tinta)]
        C[f"ceja{sx}"] = P.T.vacio("ceja")


def cabeza(C, tinta, oro):
    from . import sketch3d
    mat, esfera = P.T.mat, P.T.esfera
    b = mat(P.LEON, "liso", 0.8)
    partes = [esfera((0, 0.05, 1.44), (0.90, 0.84, 0.72), b, 48), esfera((0, -0.72, 0.95), (0.47, 0.42, 0.32), b), esfera((0, -0.76, 0.66), (0.28, 0.27, 0.18), b),
              esfera((0, 0.02, 0.80), (0.72, 0.62, 0.34), b), esfera((0, 0.0, 0.52), (0.50, 0.47, 0.36), b), esfera((0, -0.82, 1.40), (0.23, 0.18, 0.09), b)]
    for sx in (-1, 1):
        partes += [esfera((sx * 0.48, -0.47, 1.30), (0.38, 0.37, 0.36), b), esfera((sx * 0.25, -0.85, 0.87), (0.29, 0.29, 0.29), b),
                   esfera((sx * 0.52, -0.22, 1.02), (0.43, 0.50, 0.42), b), esfera((sx * 0.42, -0.62, 1.61), (0.30, 0.25, 0.10), b)]
    orejas = []
    for sx in (-1, 1):                                                          # orejas dobladas; nacen de la misma piel
        filas = (((0.30, -0.22, 1.98), (0.54, -0.04, 2.02), (0.76, 0.22, 1.84)),
                 ((0.46, -0.44, 2.03), (0.74, -0.24, 2.13), (0.96, 0.08, 1.92)),
                 ((0.62, -0.60, 1.88), (0.90, -0.40, 1.97), (1.08, -0.10, 1.78)),
                 ((0.75, -0.68, 1.68), (0.98, -0.52, 1.72), (1.09, -0.28, 1.60)),
                 ((0.95, -0.71, 1.42), (0.98, -0.69, 1.40), (1.00, -0.66, 1.42)))
        o = sketch3d._malla("oreja", [Vector((sx * x, y, z)) for f in filas for x, y, z in f], 3, b, 0.085)
        o.modifiers.new("lisa", "SUBSURF").levels = 3
        orejas.append(len(partes))
        partes.append(o)
    linea = lambda x: 0.766 - 0.255 * x
    cortes = [esfera((sx * 0.13, -0.98, 0.733), (0.165, 0.34, 0.013), b, 48) for sx in (-1, 1)]
    for q, sx in zip(cortes, (-1, 1)):
        q.rotation_euler.y = sx * 0.25
    cuantas = len(partes)
    m, arboles = P._une(partes, 0.021, 5, cortes)
    v, n = P._puntos(m)
    x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2]
    dentro = np.minimum(*(P._lejos_de(a, v) for a in arboles[cuantas:])) < 0.003
    oreja = np.minimum(*(P._lejos_de(arboles[k], v) for k in orejas))
    es_oreja = P._suave((0.035 - oreja) / 0.03) * P._suave((x - 0.42) / 0.14)
    h = _surcos_pug(v) * (1 - es_oreja) * ~dentro
    # color: león, crema abajo, antifaz negro y orejas negras
    c = P._pinta(np.tile(P._lineal(P.LEON), (len(v), 1)), P._lineal(P.CREMA), (0.86 - z) / 0.4)
    c = P._pinta(c, P._lineal((168, 128, 90)), 0.55 * P._suave((z - 1.75) / 0.4))
    frente = P._suave((-0.30 - y) / 0.25)
    d = np.minimum(np.sqrt((x / 0.60) ** 2 + ((z - 0.90) / 0.42) ** 2), np.sqrt(((x - 0.46) / 0.36) ** 2 + ((z - 1.25) / 0.32) ** 2))
    d = d + 0.05 * np.sin(x * 31 + z * 17) * np.sin(z * 43)
    c = P._pinta(c, P._lineal(P.NEGRO), frente * np.clip((1.14 - d) / 0.24, 0, 1))
    c = P._pinta(c, P._lineal((84, 60, 46)), 0.85 * P._campana(x - 0.44, 0.24) * P._campana(z - 1.625, 0.055) * frente)      # cejas pintadas en el pelo
    c = P._pinta(c, P._lineal((36, 29, 30)), es_oreja)
    c *= (1 - 0.62 * np.clip(h, 0, 1))[:, None]
    c[dentro] = P._lineal((96, 18, 28))
    v = v - n * (0.05 * h)[:, None]
    libre = (~dentro) * (np.sqrt((x - 0.48) ** 2 + ((y + 0.86) / 0.9) ** 2 + (z - 1.27) ** 2) > 0.27) * (np.sqrt(x ** 2 + (y + 1.12) ** 2 + (z - 1.17) ** 2) > 0.16)
    peina = lambda p: np.stack((np.sign(p[:, 0]) * (0.25 + 0.7 * np.clip(-p[:, 1], 0, 1)), 0.75 + 0 * p[:, 1], -0.55 + 0.75 * np.clip((p[:, 2] - 1.35) / 0.4, 0, 1)), 1)
    largo = lambda p: 0.040 + 0.045 * np.clip((0.95 - p[:, 2]) / 0.4, 0, 1) * (p[:, 1] > -0.7)
    piel, raiz = P._hecha("cabeza", m, v, c, P._pelaje(), [P._mechones(v, n, m, c, 30000, largo, peina, 0.0052, 3, libre.astype(np.float32))])
    # nariz mojada, con sus hoyitos y la línea que baja a la boca
    nariz = mat((16, 13, 14), "liso", 0.16)
    np_ = [esfera((0, -1.12, 1.17), (0.155, 0.10, 0.10), nariz, 32)] + [esfera((sx * 0.085, -1.15, 1.15), (0.078, 0.082, 0.078), nariz, 24) for sx in (-1, 1)]
    cor = [esfera((sx * 0.088, -1.235, 1.135), (0.030, 0.05, 0.020), nariz, 20) for sx in (-1, 1)]
    mn, _ = P._une(np_, 0.013, 3, cor)
    vn, nn = P._puntos(mn)
    P._hecha("nariz", mn, vn, None, nariz)
    P._trazo([(0, -1.15, 1.08), (0, -1.168, 0.98), (0, -1.165, 0.86), (0, -1.14, 0.78)], 0.010, tinta)
    for sx in (-1, 1):
        for k in range(7):                                                      # bigotes
            q = Vector((sx * (0.22 + 0.05 * (k % 3)), -1.12 + 0.02 * (k % 3), 0.98 - 0.055 * (k // 3) - 0.01 * k))
            esfera(q, 0.011, tinta, 8)
            f = Vector((sx * (0.30 + 0.04 * (k % 2)), -0.16, 0.05 - 0.05 * (k // 2)))
            P._trazo([q, q + f * 0.5 + Vector((0, 0, 0.02)), q + f + Vector((0, 0, -0.03))], 0.0032, tinta)
        aro = [(0.30 * math.copysign(abs(math.cos(a)) ** 0.62, math.cos(a)), -0.09, 0.205 * math.copysign(abs(math.sin(a)) ** 0.62, math.sin(a)) - 0.03) for a in (2 * math.pi * k / 48 for k in range(48))]
        C[f"aro{sx}"] = P._trazo(aro, 0.015, oro, True)
        mica = esfera((0, -0.09, -0.03), (0.29, 0.006, 0.195), P._mica(), 32)
        pata = P._trazo([(sx * 0.30, -0.09, 0.03), (sx * 0.40, -0.04, 0.04), (sx * 0.47, 0.45, 0.06), (sx * 0.46, 0.8, 0.02)], 0.013, oro)
        mica.parent = pata.parent = C[f"aro{sx}"]
    _ojos(C, (92, 52, 26), _piel((74, 54, 44)), tinta)
    C["puente"] = P._trazo([(-0.18, -0.09, 0.0), (-0.09, -0.12, 0.05), (0, -0.135, 0.065), (0.09, -0.12, 0.05), (0.18, -0.09, 0.0)], 0.015, oro)
    lengua = esfera((0, -0.99, 0.725), (0.15, 0.15, 0.030), mat((226, 104, 112), "liso", 0.25), 24)
    dientes = [esfera((sx * 0.085, -1.095, 0.735), (0.020, 0.018, 0.034), mat((250, 244, 226), "liso", 0.2), 14) for sx in (-1, 1)]      # los de abajo se le asoman
    C["mallas"].append(_Rostro(piel, P._todos(piel), raiz, linea, 0.27, sigue=[(lengua, 0.700, 0.75)] + [(q, 0.722, 0.93) for q in dientes]))


def dedos(sx, chico):
    """Palma y dedos de una mano en reposo, al final del brazo."""
    chico, largo = chico * 0.98, 0.08
    p = [P.T.esfera(P._en_brazo(sx, 1.10), 1.0, P.T.mat(P.LEON, "liso"), 24)]
    p[0].data.transform(Vector(P.RUMBO * (sx, 1, 1)).to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Diagonal((0.145, 0.095, 0.145, 1)))
    puntas = []
    for k in range(4):
        x = (k - 1.5) * 0.080
        fin = 1.24 + largo - 0.03 * abs(k - 1.4)
        ejes = [P._en_brazo(sx, 1.08, x * 0.8), P._en_brazo(sx, 1.20, x * 1.1, 0.012), P._en_brazo(sx, fin, x * 1.25)]
        p.append(P._tubo_de(ejes, [chico, chico * 1.05, chico * 0.72], 14))
        p.append(P.T.esfera(ejes[-1], chico * 0.80, P.T.mat(P.LEON, "liso"), 14))
        p.append(P.T.esfera(ejes[-1] + Vector(P.RUMBO * (sx, 1, 1)) * chico * 0.75, chico * 0.42, P.T.mat(P.LEON, "liso"), 12))      # uña
        puntas.append(ejes[-1])
    if True:
        ejes = [P._en_brazo(sx, 1.02, -0.06 * sx, -0.02), P._en_brazo(sx, 1.13, -0.16 * sx, -0.05), P._en_brazo(sx, 1.23, -0.19 * sx, -0.065)]
        p += [P._tubo_de(ejes, [chico, chico, chico * 0.8], 14), P.T.esfera(ejes[-1], chico * 0.85, P.T.mat(P.LEON, "liso"), 14)]
        puntas.append(ejes[-1])
    return p, puntas
