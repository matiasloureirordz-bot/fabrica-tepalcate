"""Las caras de Pugberto y don Terco: caricatura tierna, no animal de verdad.

Ojos grandes que giran, párpados que aprietan de risa, cejas gorditas, cachetes con color y una sonrisa dibujada en la misma
piel. La regla: que caigan bien a simple vista. Nada de arrugas hondas, colmillos, uñas ni ojos hundidos.

`gesto` traduce cada emoción a números y pasa de una a otra sin brincar; las piezas de aquí se doblan con esos números."""
import math
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from . import pugberto as P

# orilla del párpado de arriba y del de abajo (grados sobre el ojo), qué tan de lado se pone (enojo +, tristeza -),
# altura de la ceja izquierda y la derecha, su inclinación, sonrisa (-1 a 1), tamaño del iris y qué tan abierta queda la boca callada
GESTOS = {"satisfecho": (62, -48, 0.0, 0.04, 0.04, -0.06, 0.9, 1.0, 0.0),
          "desconfiado": (36, -46, 0.06, -0.03, 0.13, 0.12, -0.35, 0.94, 0.0),
          "sorpresa": (88, -88, 0.0, 0.17, 0.17, -0.12, 0.35, 0.86, 0.13),
          "enojo": (40, -50, 0.32, -0.06, -0.06, 0.44, -1.35, 0.94, 0.0),
          "risa": (30, 28, 0.0, 0.10, 0.10, -0.10, 1.0, 1.0, 0.15),
          "susto": (88, -88, 0.0, 0.14, 0.14, -0.42, -1.15, 0.74, 0.09)}


def gesto(C, e, tl, t, expr):
    antes, desde = (e.get("antes") or {}).get("expresion", expr), e.get("desde", tl)
    k = P.T.suave(desde / 0.22)
    a, b = (np.array(GESTOS.get("susto" if q == "shock" else q, GESTOS["satisfecho"])) for q in (antes, expr))
    g = C["gesto"] = a + (b - a) * k
    fase = t % 3.1 + (0.0 if C["quien"] == "tepalcate" else 0.9)
    C["parpadea"] = 0.0 if expr == "risa" or e.get("gag") else P.T.clamp(1.25 - abs(fase - 1.0) / 0.085)
    mx, my = e["mira"]
    cierra = max(C["parpadea"], 1 - P.T.clamp((g[0] - g[1]) / 50))      # cerrado abulta menos
    baila = 0.05 * math.sin(t * 0.8 )                       # los ojos nunca se quedan clavados
    for sx in (-1, 1):
        ojo, sale = C[f"ojo{sx}"], max(0.0, (C[f"ojo{sx}"].scale.y - 0.13) / 0.42)      # `sale`: el chiste de los ojos saltones
        (x, y, z), (rx, ry, rz) = C["ojera"]
        ojo.location = (sx * x, y - 0.22 * sale, z)
        ojo.scale = (rx * (1 + 0.28 * sale), ry * (1 - 0.28 * cierra) + 0.36 * sale, rz * (1 + 0.28 * sale))
        globo = C[f"globo{sx}"]
        globo.rotation_euler = (P.T.clamp((my + 2) * 0.011, -0.42, 0.42), 0, P.T.clamp(mx * 0.011, -0.42, 0.42) - sx * 0.05 + baila)
        globo["iris"] = float(g[7])
        globo.update_tag()
        for q in C[f"luz{sx}"]:
            q.hide_render = bool(C["parpadea"] > 0.6 or g[0] - g[1] < 30)
        if "lentes" in C:
            baja = 0.3 * (1.25 - C[f"aro{sx}"].location.z)
            lx, ly, lz = C["lentes"]
            C[f"aro{sx}"].location = (sx * lx, ly - 0.55 * sale, lz - baja)
            C["puente"].location = (0, ly, lz - baja)
    C["gota"].location.x, C["gota"].location.z = 0.98, C["gota"].location.z + 0.10


def _ojo(color):
    """El ojo pintado: pupila, iris con luz abajo, orilla oscura y blanco. El tamaño del iris lo lee de la pieza."""
    m = bpy.data.materials.new("ojo")
    m.use_nodes = True  # noqa
    nt = m.node_tree
    b, nuevo, liga = nt.nodes["Principled BSDF"], lambda x: nt.nodes.new("ShaderNode" + x), nt.links.new
    co, sep, aro, largo, tam, div, rampa, alto, mez = (nuevo(x) for x in ("TexCoord", "SeparateXYZ", "CombineXYZ", "VectorMath", "Attribute", "Math", "ValToRGB", "MapRange", "MixRGB"))
    largo.operation, div.operation, tam.attribute_type, tam.attribute_name = "LENGTH", "DIVIDE", "OBJECT", "iris"
    liga(co.outputs["Object"], sep.inputs[0])
    liga(sep.outputs["X"], aro.inputs["X"])
    liga(sep.outputs["Z"], aro.inputs["Z"])
    liga(aro.outputs[0], largo.inputs[0])
    liga(largo.outputs["Value"], div.inputs[0])
    liga(tam.outputs["Fac"], div.inputs[1])
    liga(div.outputs[0], rampa.inputs["Fac"])
    c = np.array(P._lineal(color))
    tonos = ((0.0, (0.004, 0.003, 0.003)), (0.40, (0.004, 0.003, 0.003)), (0.435, c * 0.55), (0.58, c), (0.655, c * 0.35), (0.685, c * 0.10), (0.715, (0.93, 0.91, 0.88)), (1.0, (0.93, 0.91, 0.88)))
    r = rampa.color_ramp
    while len(r.elements) < len(tonos):
        r.elements.new(0.5)
    for q, (donde, tono) in zip(r.elements, tonos):
        q.position, q.color = donde, (*[float(x) for x in tono], 1)
    liga(sep.outputs["Z"], alto.inputs["Value"])                     # más claro abajo: se ve vivo y mojado
    for k, x in (("From Min", 0.25), ("From Max", -0.55), ("To Min", 1.0), ("To Max", 2.3)):
        alto.inputs[k].default_value = x
    mez.blend_type, mez.inputs["Fac"].default_value = "MULTIPLY", 1.0
    liga(rampa.outputs["Color"], mez.inputs["Color1"])
    liga(alto.outputs[0], mez.inputs["Color2"])
    liga(mez.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.12
    return m


class _Parpado:
    """Una cortina de piel que resbala sobre el ojo, con su raya de pestañas en la orilla."""
    A, B = 26, 13

    def __init__(self, C, sx, color, tinta, arriba):
        from . import sketch3d
        self.sx, self.arriba = sx, arriba
        self.o = sketch3d._malla("parpado", [Vector(p) for p in self._forma(0)], self.A, P._pelaje(), 0.05)
        self.o.modifiers.new("liso", "SUBSURF").render_levels = 1
        self.o["lado"] = sx
        c = np.tile((*P._lineal(color), 0.0), (self.A * self.B, 1)).astype(np.float32)
        c[-self.A * (2 if arriba else 1):, :3] = P._lineal(tinta)
        self.o.data.color_attributes.new("tono", "FLOAT_COLOR", "POINT").data.foreach_set("color", c.ravel())
        C["mallas"].append(self)

    def _forma(self, orilla):
        ini, puntos = 125 if self.arriba else -125, []
        for k in range(self.B):
            u = k / (self.B - 2) * 0.965 if k < self.B - 1 else 1.0         # el último renglón, angosto, es la pestaña
            for j in range(self.A):
                f = math.pi * (0.02 + 0.96 * j / (self.A - 1))
                th = math.radians(P.T.lerp(ini, orilla, u))
                r = 1.045 + 0.02 * (k >= self.B - 2)
                puntos.append((-r * math.cos(f), -r * math.sin(f) * math.cos(th), r * math.sin(f) * math.sin(th)))
        return puntos

    def dobla(self, C):
        g, ojo = C["gesto"], C[f"ojo{self.sx}"]
        orilla = P.T.lerp(g[0], -26, C["parpadea"]) if self.arriba else P.T.lerp(g[1], -19, C["parpadea"])
        self.o.hide_render = bool(abs(orilla) > 84)
        self.o.location, self.o.scale = ojo.location, (ojo.scale.x, ojo.scale.y * 1.10, ojo.scale.z)
        self.o.rotation_euler = (0, -self.sx * g[2], 0) if self.arriba else (0, 0, 0)
        P._cambia(self.o, np.array(self._forma(orilla)))


class _Ceja:
    """Una ceja gordita que va pegada a la frente, suba o baje."""
    N, L = 11, 12

    def __init__(self, C, sx, arbol, x, z, largo, grueso, color):
        self.sx, self.arbol, self.x, self.z, self.largo, self.grueso = sx, arbol, x, z, largo, grueso
        caras = [(k * self.L + j, k * self.L + (j + 1) % self.L, (k + 1) * self.L + (j + 1) % self.L, (k + 1) * self.L + j) for k in range(self.N - 1) for j in range(self.L)]
        caras += [tuple(reversed(range(self.L))), tuple(range((self.N - 1) * self.L, self.N * self.L))]
        m = bpy.data.meshes.new("cejita")
        m.from_pydata(self._forma(0, 0).tolist(), [], caras)
        self.o = P._suelta("cejita", m)
        P.T._alta(self.o, P.T.mat(color, "liso", 0.75))
        self.o.modifiers.new("liso", "SUBSURF").render_levels = 1
        C["mallas"].append(self)

    def _forma(self, alto, inclina):
        pts = []
        for k in range(self.N):
            u = 2 * k / (self.N - 1) - 1                                  # -1 = junto a la nariz, 1 = hacia la oreja
            x, z = self.sx * (self.x + u * self.largo), self.z + alto + 0.045 * (1 - u * u) + inclina * u * self.largo * 1.1
            p = self.arbol.ray_cast(Vector((x, -3, z)), Vector((0, 1, 0)))[0]
            y = (p.y if p else -0.6) - 0.012
            r = self.grueso * math.sqrt(max(0.03, 1 - abs(u) ** 2.6)) * (1.12 - 0.22 * u)
            pts += [(x, y + 0.8 * r * math.cos(a), z + r * math.sin(a)) for a in (2 * math.pi * j / self.L for j in range(self.L))]
        return np.array(pts)

    def dobla(self, C):
        g = C["gesto"]
        P._cambia(self.o, self._forma(g[3] if self.sx < 0 else g[4], g[5] if self.sx < 0 or g[3] == g[4] else -0.1))


class _Rostro:
    """La piel de la cabeza: la boca se abre y sonríe, y los cachetes suben con la sonrisa."""

    def __init__(self, o, raiz, linea, ancho, cachete, sigue=()):
        self.o, self.v, self.sigue = o, P._todos(o), sigue
        x, y, z = raiz.T
        ax, zl = np.abs(x), linea(np.abs(x))
        delante, abajo = P._suave((-0.42 - y) / 0.25), z < zl
        self.perfil = lambda a: np.clip(1 - (x / (ancho * a)) ** 2, 0, 1) ** 0.5
        self.baja = abajo * delante * (1 - 0.45 * P._suave((zl - z) / 0.30)) * P._suave((0.60 - ax) / 0.3)
        self.sube = ~abajo * delante * P._suave(1 - (z - zl) / 0.13)
        self.esquina = P._suave((ax - 0.10) / (ancho - 0.10)) * P._campana(np.maximum(0, ax - ancho), 0.10) * P._campana(z - zl, 0.12) * delante
        self.cachete = P._campana(ax - cachete[0], 0.20) * P._campana(z - cachete[1], 0.16) * P._suave((-0.2 - y) / 0.3)
        self.lado = np.sign(x)

    def dobla(self, C):
        v, g = self.v.copy(), C["gesto"]
        abre, risa = max(g[8], max(0.0, C["boca"].scale.z - 0.035) * 1.75), g[6]
        p = self.perfil(0.90 + 0.14 * max(0, risa))
        v[:, 2] += self.sube * p * abre * 0.16 - self.baja * p * abre
        v[:, 2] += self.esquina * (0.075 * risa if risa > 0 else 0.10 * risa) + self.cachete * 0.045 * max(0, risa)
        v[:, 0] += self.lado * (self.esquina * 0.035 + self.cachete * 0.025) * max(0, risa)
        v[:, 1] -= self.cachete * 0.035 * max(0, risa)
        P._cambia(self.o, v)
        for o, z, cuanto in self.sigue:
            o.location.z = z - abre * cuanto


def _ojos(C, donde, tam, color, parpado, tinta):
    """Los dos ojos con su brillo y sus párpados."""
    T, C["ojera"], m = P.T, (donde, tam), _ojo(color)
    luz = T.mat((255, 255, 255), "luz", 0.3, 1.5)
    for sx in (-1, 1):
        ojo = C[f"ojo{sx}"] = T.vacio("ojo")
        globo = C[f"globo{sx}"] = T.esfera((0, 0, 0), 1.0, m, 48)
        globo["iris"] = 1.0
        C[f"luz{sx}"] = [T.esfera(Vector(p).normalized() * 0.99, r, luz, 16) for p, r in (((0.30, -0.86, 0.38), 0.165), ((-0.27, -0.90, -0.30), 0.075))]
        for q in [globo] + C[f"luz{sx}"]:
            q.parent = ojo
        for k in ("pupila", "brillo", "parpado", "ceja", "aro"):          # mover_cochi las mueve, pero aquí ya no se ven
            C[f"{k}{sx}"] = T.vacio(k)
        C[f"arco{sx}"] = []
        for arriba in (True, False):
            _Parpado(C, sx, parpado, tinta, arriba)
    C["puente"] = T.vacio("puente")


def _rendija(boca, ancho, atras=-0.60):
    """Lo que se le resta a la cabeza para abrir la boca."""
    n = 32
    raja = [ancho * k / (n // 2) for k in range(-(n // 2), n // 2 + 1)]
    pts = [(x, y, float(boca(abs(x))) + dz * max(0.25, 1 - (x / ancho) ** 2)) for x in raja for y, dz in ((-1.4, -0.012), (atras, -0.012), (atras, 0.012), (-1.4, 0.012))]
    caras = [(4 * k + a, 4 * k + (a + 1) % 4, 4 * k + 4 + (a + 1) % 4, 4 * k + 4 + a) for k in range(n) for a in range(4)] + [(3, 2, 1, 0), tuple(4 * n + a for a in range(4))]
    m = bpy.data.meshes.new("rendija")
    m.from_pydata(pts, [], caras)
    return P._suelta("rendija", m)


def _arbol(m):
    return BVHTree.FromPolygons([p.co.copy() for p in m.vertices], [tuple(p.vertices) for p in m.polygons])


def _al_frente(arbol, x, z, sale=0.0):
    p = arbol.ray_cast(Vector((x, -3, z)), Vector((0, 1, 0)))[0]
    return Vector((x, (p.y if p else -0.6) - sale, z))


def pug(C):
    """La cabeza de Pugberto."""
    from . import sketch3d
    T, esfera, mat = P.T, P.T.esfera, P.T.mat
    b, tinta = mat(P.LEON, "liso", 0.8), mat((44, 28, 26), "liso", 0.4)
    partes = [esfera((0, 0.05, 1.40), (0.93, 0.84, 0.80), b, 48), esfera((0, -0.62, 0.99), (0.40, 0.32, 0.27), b), esfera((0, -0.74, 0.80), (0.23, 0.20, 0.13), b),
              esfera((0, 0.02, 0.62), (0.52, 0.48, 0.36), b)]
    for sx in (-1, 1):
        partes += [esfera((sx * 0.155, -0.79, 0.995), (0.225, 0.21, 0.165), b), esfera((sx * 0.46, -0.20, 1.03), (0.47, 0.50, 0.40), b)]
    orejas = []
    for sx in (-1, 1):                                                          # orejas dobladas; nacen de la misma piel
        filas = (((0.30, -0.20, 2.02), (0.54, -0.04, 2.04), (0.78, 0.22, 1.84)), ((0.46, -0.44, 2.08), (0.76, -0.24, 2.16), (0.99, 0.08, 1.93)),
                 ((0.64, -0.62, 1.93), (0.94, -0.40, 2.00), (1.12, -0.10, 1.80)), ((0.80, -0.70, 1.74), (1.02, -0.52, 1.77), (1.13, -0.28, 1.65)),
                 ((0.97, -0.71, 1.54), (1.01, -0.67, 1.51), (1.04, -0.60, 1.54)))
        o = sketch3d._malla("oreja", [Vector((sx * x, y, z)) for f in filas for x, y, z in f], 3, b, 0.10)
        o.modifiers.new("lisa", "SUBSURF").levels = 3
        orejas.append(len(partes))
        partes.append(o)
    boca = lambda x: 0.868 + np.where(x < 0.12, 2.6, 1.7) * (x - 0.12) ** 2         # la boquita de perro: una "w" que termina en sonrisa
    m, arboles = P._une(partes, 0.021, 7, [_rendija(boca, 0.33)])
    v, n = P._puntos(m)
    arbol = _arbol(m)
    x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2]
    dentro = P._lejos_de(arboles[-1], v) < 0.003
    es_oreja = P._suave((0.035 - np.minimum(*(P._lejos_de(arboles[k], v) for k in orejas))) / 0.03) * P._suave((x - 0.42) / 0.14)
    frente = P._suave((-0.30 - y) / 0.25)
    # dos arruguitas de pug en la frente, suaves: lo justo para que se sepa qué perro es
    h = np.maximum(0.60 * P._campana(z - (1.86 + 0.06 * np.cos(np.minimum(3.1, np.abs(x - 0.26) * 6))), 0.040) * P._suave((0.52 - x) / 0.2),
                   0.45 * P._campana(z - (1.99 + 0.04 * np.cos(np.minimum(3.1, np.abs(x - 0.18) * 7))), 0.036) * P._suave((0.36 - x) / 0.2)) * (1 - es_oreja) * frente
    c = P._pinta(np.tile(P._lineal(P.LEON), (len(v), 1)), P._lineal(P.CREMA), (1.02 - z) / 0.45)
    c = P._pinta(c, P._lineal(P.CREMA), 0.55 * P._campana(x, 0.16) * P._suave((z - 1.35) / 0.2) * P._suave((1.95 - z) / 0.3) * frente)
    ojo = np.sqrt(((x - 0.40) / 0.36) ** 2 + ((z - 1.41) / 0.39) ** 2)
    c = P._pinta(c, P._lineal((150, 104, 78)), 0.75 * np.clip((1.10 - ojo) / 0.30, 0, 1) * frente)      # sombrita alrededor del ojo
    hocico = np.sqrt((x / 0.43) ** 2 + ((z - 0.98) / 0.285) ** 2)
    c = P._pinta(c, P._lineal(P.NEGRO), frente * np.clip((1.10 - hocico) / 0.20, 0, 1))
    c = P._pinta(c, P._lineal((250, 150, 130)), 0.75 * P._campana(x - 0.62, 0.13) * P._campana(z - 1.09, 0.10) * frente)      # chapitas
    c = P._pinta(c, P._lineal(P.OREJA), es_oreja)
    c = P._pinta(c, P._lineal((48, 30, 30)), 0.9 * P._campana(z - boca(x), 0.014) * P._suave((0.35 - x) / 0.03) * P._suave((-0.6 - y) / 0.1))      # raya de la boca
    c *= (1 - 0.30 * h)[:, None]
    c[dentro] = P._lineal((150, 40, 52))
    v = v - n * (0.030 * h)[:, None]
    libre = (~dentro) * (ojo > 0.80) * (np.sqrt(x ** 2 + (z - 1.14) ** 2) > 0.13) * (np.abs(z - boca(x)) > 0.02)
    peina = lambda p: np.stack((np.sign(p[:, 0]) * (0.25 + 0.7 * np.clip(-p[:, 1], 0, 1)), 0.75 + 0 * p[:, 1], -0.55 + 0.75 * np.clip((p[:, 2] - 1.35) / 0.4, 0, 1)), 1)
    piel, raiz = P._hecha("cabeza", m, v, c, P._pelaje(), [P._mechones(v, n, m, c, 34000, lambda p: 0.026 + 0 * p[:, 0], peina, 0.0040, 3, libre.astype(np.float32), 0.10)])
    nariz = mat((34, 24, 26), "liso", 0.14)
    mn, _ = P._une([esfera((0, -1.0, 1.145), (0.140, 0.085, 0.080), nariz, 32)] + [esfera((sx * 0.07, -1.01, 1.125), (0.070, 0.075, 0.062), nariz, 24) for sx in (-1, 1)], 0.013, 5)
    P._hecha("nariz", mn, P._puntos(mn)[0], None, nariz)
    P._trazo([_al_frente(arbol, 0, q, 0.002) for q in (1.08, 1.03, 0.98, 0.94, 0.912)], 0.010, tinta)
    _ojos(C, (0.40, -0.655, 1.41), (0.275, 0.185, 0.305), (150, 84, 36), (236, 188, 136), (58, 38, 34))
    for sx in (-1, 1):
        _Ceja(C, sx, arbol, 0.40, 1.775, 0.165, 0.046, (92, 62, 48))
    # lentes redondos y delgados
    oro = mat((240, 190, 76), "metal")
    C["lentes"] = (0.40, -0.965, 1.405)
    for sx in (-1, 1):
        r = lambda f, a: math.copysign(abs(f(a)) ** 0.85, f(a))
        aro = C[f"aro{sx}"] = P._trazo([(0.325 * r(math.cos, a), 0.0, 0.315 * r(math.sin, a)) for a in (2 * math.pi * k / 48 for k in range(48))], 0.015, oro, True)
        mica, pata = esfera((0, 0, 0), (0.318, 0.006, 0.308), P._mica(), 32), P._trazo([(sx * 0.325, 0, 0.05), (sx * 0.43, 0.10, 0.06), (sx * 0.52, 0.45, 0.07), (sx * 0.55, 0.8, 0.03)], 0.013, oro)
        mica.parent = pata.parent = aro
    C["puente"] = P._trazo([(-0.085, 0, 0.09), (-0.04, -0.02, 0.115), (0.04, -0.02, 0.115), (0.085, 0, 0.09)], 0.015, oro)
    lengua = esfera((0, -0.83, 0.82), (0.135, 0.15, 0.040), mat((255, 128, 138), "liso", 0.3), 24)
    C["mallas"].append(_Rostro(piel, raiz, boca, 0.33, (0.60, 1.08), [(lengua, 0.835, 0.80)]))


def chango(C):
    """La cabeza de don Terco."""
    T, esfera, mat = P.T, P.T.esfera, P.T.mat
    b, tinta = mat(P.PELO, "liso", 0.8), mat((58, 30, 24), "liso", 0.4)
    partes = [esfera((0, 0.05, 1.44), (0.88, 0.82, 0.80), b, 48), esfera((0, -0.60, 0.92), (0.47, 0.42, 0.32), b, 48), esfera((0, -0.66, 0.78), (0.34, 0.30, 0.18), b),
              esfera((0, 0.02, 0.62), (0.52, 0.48, 0.36), b), esfera((0, -0.90, 1.125), (0.12, 0.12, 0.075), b, 24)]
    for sx in (-1, 1):
        partes += [esfera((sx * 0.43, -0.20, 1.00), (0.45, 0.47, 0.40), b)]
    for a, largo in ((-0.42, 0.24), (0.05, 0.36), (0.50, 0.22)):                    # el copete
        partes.append(P._tubo_de([(0.22 * a, -0.28, 2.08), (0.40 * a, -0.34, 2.10 + largo * 0.55), (0.75 * a + 0.05, -0.46, 2.10 + largo)], [0.105, 0.080, 0.022], 16))
    orejas = []
    for sx in (-1, 1):
        orejas += [len(partes), len(partes) + 1]
        partes += [T.toro((sx * 1.03, 0.0, 1.40), 0.24, 0.070, b, (math.pi / 2, 0, sx * 0.25)), esfera((sx * 1.0, 0.05, 1.40), (0.25, 0.06, 0.25), b, 32)]
    boca = lambda x: 0.862 + 0.62 * x ** 2
    cortes = [_rendija(boca, 0.36)]
    for sx in (-1, 1):
        cortes.append(esfera((sx * 0.048, -1.03, 1.118), (0.021, 0.07, 0.017), b, 20))
        cortes[-1].rotation_euler.y = sx * 0.35
    m, arboles = P._une(partes, 0.021, 7, cortes)
    v, n = P._puntos(m)
    arbol = _arbol(m)
    x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2]
    dentro, hoyos = P._lejos_de(arboles[-3], v) < 0.003, np.minimum(*(P._lejos_de(a, v) for a in arboles[-2:])) < 0.003
    corte = dentro | hoyos
    es_oreja = P._suave((0.04 - np.min([P._lejos_de(arboles[k], v) for k in orejas], 0)) / 0.03) * P._suave((x - 0.80) / 0.06)
    frente = P._suave((-0.25 - y) / 0.2)
    # la cara en forma de corazón
    d = np.minimum(np.sqrt(((x - 0.33) / 0.43) ** 2 + ((z - 1.42) / 0.42) ** 2), np.sqrt((x / 0.56) ** 2 + ((z - 0.90) / 0.40) ** 2))
    cara = np.maximum(frente * np.clip((1.06 - d) / 0.06, 0, 1), 0)
    adentro = es_oreja * P._suave((0.215 - np.sqrt((x - 1.03) ** 2 + (z - 1.40) ** 2)) / 0.04) * (y < 0.03)
    pelo = np.tile(P._lineal(P.PELO), (len(v), 1))
    c = P._pinta(P._pinta(pelo, P._lineal(P.CARA), cara), P._lineal((246, 176, 146)), np.maximum(adentro, 0))
    ojo = np.sqrt(((x - 0.35) / 0.34) ** 2 + ((z - 1.40) / 0.37) ** 2)
    c = P._pinta(c, P._lineal((214, 150, 112)), 0.65 * np.clip((1.10 - ojo) / 0.30, 0, 1) * frente)
    c = P._pinta(c, P._lineal((255, 226, 194)), 0.8 * P._campana(x, 0.34) * P._campana(z - 0.92, 0.20) * cara)            # hocico más claro
    c = P._pinta(c, P._lineal((250, 142, 120)), 0.70 * P._campana(x - 0.50, 0.12) * P._campana(z - 1.06, 0.09) * cara)       # chapitas
    c = P._pinta(c, P._lineal((232, 158, 124)), 0.6 * P._campana(x, 0.12) * P._campana(z - 1.135, 0.06) * cara)            # nariz
    c = P._pinta(c, P._lineal((92, 42, 36)), 0.9 * P._campana(z - boca(x), 0.013) * P._suave((0.38 - x) / 0.03) * P._suave((-0.55 - y) / 0.1))
    c[dentro], c[hoyos] = P._lineal((150, 40, 52)), P._lineal((110, 56, 44))
    con_pelo = (1 - np.clip(cara * 2, 0, 1)) * (1 - adentro) * ~corte
    alto = lambda p: np.clip((p[:, 2] - 1.9) / 0.3, 0, 1)
    peina = lambda p: np.stack((np.sign(p[:, 0]) * 0.45, 0.65 - 0.9 * alto(p), -0.7 + 1.6 * np.clip((p[:, 2] - 1.5) / 0.5, 0, 1)), 1)
    piel, raiz = P._hecha("cabeza", m, v, c, P._pelaje(), [P._mechones(v, n, m, pelo, 30000, lambda p: 0.045 + 0.02 * alto(p), peina, 0.0046, 3, con_pelo.astype(np.float32), 0.13)],
                          np.maximum(cara, np.maximum(adentro, corte)))
    _ojos(C, (0.35, -0.625, 1.40), (0.255, 0.185, 0.285), (140, 78, 34), (248, 196, 156), (70, 40, 32))
    for sx in (-1, 1):
        _Ceja(C, sx, arbol, 0.36, 1.735, 0.165, 0.052, (74, 44, 32))
    lengua = esfera((0, -0.80, 0.80), (0.19, 0.17, 0.045), mat((255, 128, 138), "liso", 0.3), 24)
    curva = [0.25 * k / 8 for k in range(-8, 9)]                                   # los dientes: una sola tirita blanca, de caricatura
    dientes = P._tubo_de([_al_frente(arbol, q, float(boca(abs(q))) + 0.055, -0.060) for q in curva], [(0.018, 0.048 * math.sqrt(max(0.05, 1 - (q / 0.262) ** 2))) for q in curva], 14)
    P.T._alta(dientes, mat((255, 252, 244), "liso", 0.25))
    C["mallas"].append(_Rostro(piel, raiz, boca, 0.36, (0.50, 1.06), [(lengua, 0.815, 0.80)]))
