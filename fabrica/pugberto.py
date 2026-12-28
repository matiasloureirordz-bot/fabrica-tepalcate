"""El Lic. Pugberto (pug abogado) y don Terco (chimpancé, su cliente) en 3D.

Regresan el mismo diccionario de piezas que hacer_cochi, así que los acomoda mover_cochi: por dentro, Pugberto ocupa el
papel "tepalcate" (el protagonista). Para regresar a Tepalcate: ajustes.yaml, protagonista: tepalcate.

No están armados por partes. El saco con sus mangas es una sola tela, y la cabeza con orejas, cejas y boca es una sola piel
con pelo. mover_cochi solo dice dónde van las manos, qué tan alta está cada ceja y cuánto se abre la boca; `peinar` dobla
las mallas para llegar ahí, justo antes de cada foto.

La cara va colgada de "cabeza", una pieza vacía más arriba y más chica: ahí caben el cuello, el traje y las piernas."""
import math
import random
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

T = None                                   # el motor 3D (tresd.py) se pone aquí solo
ALTO, CHICO = 0.84, 0.76                   # cuánto sube la cabeza y de qué tamaño queda
LEON, CREMA, NEGRO = (206, 168, 126), (234, 210, 176), (40, 33, 33)
PELO, CARA, CANAS = (62, 42, 32), (196, 142, 108), (206, 196, 184)
VIVOS = []                                 # los personajes armados en esta escena

# el brazo en reposo: sale del hombro hacia abajo y hacia afuera
HOMBRO, RUMBO, LARGO = np.array((0.58, -0.05, 1.08)), np.array((0.88, -0.12, -0.44)), 0.78
RUMBO = RUMBO / np.linalg.norm(RUMBO)
HUESO, PIERNA = 0.50, 0.12                 # largo de cada mitad del brazo, y cuánto se estiran las piernas


# ------------------------------------------------------------------ mallas de una sola pieza
def _suave(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def _campana(x, ancho):
    return np.exp(-(x / ancho) ** 2)


def _saca(o):
    """La malla de una pieza ya con sus modificadores; la pieza se borra."""
    m = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    m.transform(T._mundo(o))
    bpy.data.objects.remove(o)
    return m


def _suelta(nombre, m):
    o = bpy.data.objects.new(nombre, m)
    bpy.context.scene.collection.objects.link(o)
    return o


def _une(partes, fino=0.024, vueltas=6, cortes=()):
    """Une las piezas en una sola malla lisa, sin juntas. `cortes` = piezas que se le restan (la boca).
    Regresa la malla y un árbol por pieza, para saber de qué pieza salió cada punto."""
    bpy.context.view_layer.update()
    puntos, caras, arboles = [], [], []
    for o in partes:
        m = _saca(o)
        v, c = [p.co.copy() for p in m.vertices], [tuple(p.vertices) for p in m.polygons]
        arboles.append(BVHTree.FromPolygons(v, c))
        caras += [tuple(i + len(puntos) for i in q) for q in c]
        puntos += v
        bpy.data.meshes.remove(m)
    m = bpy.data.meshes.new("una")
    m.from_pydata(puntos, [], caras)
    o = _suelta("una", m)
    a = o.modifiers.new("une", "REMESH")
    a.mode, a.voxel_size = "VOXEL", fino
    a = o.modifiers.new("lisa", "SMOOTH")
    a.factor, a.iterations = 0.5, vueltas
    if cortes:
        o = _suelta("una", _saca(o))
        for q in cortes:
            a = o.modifiers.new("corta", "BOOLEAN")
            a.operation, a.object, a.solver = "DIFFERENCE", q, "EXACT"
        bpy.context.view_layer.update()
        m = _saca(o)
        arboles += [BVHTree.FromPolygons([p.co.copy() for p in q.vertices], [tuple(p.vertices) for p in q.polygons]) for q in map(_saca, cortes)]
    else:
        m = _saca(o)
    m.materials.clear()
    return m, arboles


def _puntos(m):
    v = np.empty(len(m.vertices) * 3, np.float32)
    m.vertices.foreach_get("co", v)
    n = np.empty(len(m.vertices) * 3, np.float32)
    m.vertices.foreach_get("normal", n)
    return v.reshape(-1, 3), n.reshape(-1, 3)


def _lejos_de(arbol, v):
    return np.array([arbol.find_nearest(p)[3] for p in v.tolist()], np.float32)


def _lineal(c):
    return np.array(T.rgb(c), np.float32)


def _pinta(base, color, u):
    return base + (np.asarray(color, np.float32) - base) * _suave(u)[:, None]


def _mechones(v, n, m, tono, cuantos, largo, rumbo, grueso, semilla=1, donde=None):
    """Pelitos: hojitas de dos tramos que nacen de la piel y se acuestan hacia `rumbo`. Regresa puntos, caras, colores y raíces."""
    azar = np.random.default_rng(semilla)
    m.calc_loop_triangles()
    tri = np.empty(len(m.loop_triangles) * 3, np.int32)
    m.loop_triangles.foreach_get("vertices", tri)
    tri = tri.reshape(-1, 3)
    a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    if donde is not None:
        area = area * donde[tri].min(1)
    k = azar.choice(len(tri), cuantos, p=area / area.sum())
    r1, r2 = np.sqrt(azar.random(cuantos)), azar.random(cuantos)
    w = np.stack((1 - r1, r1 * (1 - r2), r1 * r2), 1)[:, :, None]
    mezcla = lambda x: (x[tri[k]] * w).sum(1)
    p, nn, col = mezcla(v), mezcla(n), mezcla(tono)
    nn /= np.linalg.norm(nn, axis=1)[:, None] + 1e-6
    d = rumbo(p) + azar.normal(0, 0.32, (cuantos, 3))
    d = d - nn * (d * nn).sum(1)[:, None]
    d /= np.linalg.norm(d, axis=1)[:, None] + 1e-6
    lado = np.cross(d, nn)
    L = (largo(p) * azar.uniform(0.65, 1.25, cuantos))[:, None]
    g = grueso * azar.uniform(0.7, 1.3, cuantos)[:, None]
    medio = p + d * L * 0.5 + nn * L * 0.30
    punta = p + d * L + nn * L * 0.34
    pts = np.stack((p - lado * g - nn * 0.004, p + lado * g - nn * 0.004, medio + lado * g * 0.75, medio - lado * g * 0.75, punta), 1).reshape(-1, 3)
    i = np.arange(cuantos)[:, None] * 5
    caras = [tuple(f) for f in (i + np.array((0, 1, 2, 3))).tolist()] + [tuple(f) for f in (i + np.array((3, 2, 4))).tolist()]
    luz = azar.uniform(0.72, 1.3, cuantos)[:, None]
    col = np.repeat(col * luz, 5, 0)
    col[4::5] *= 1.18
    return pts.astype(np.float32), caras, col, np.repeat(p, 5, 0)


def _hecha(nombre, m, v, tono, material, pelos=(), pelona=None):
    """La pieza final: piel (o tela) y pelo en una sola malla. Cada punto recuerda dónde estaba en reposo, para que la
    textura no resbale cuando se dobla. `pelona` = 1 donde la piel no tiene pelo. Regresa la pieza y la raíz de cada punto."""
    caras, raiz, total = [tuple(p.vertices) for p in m.polygons], [v], len(v)
    vs, cs = [v], [tono if tono is not None else np.ones((len(v), 3), np.float32)]
    lisas = len(caras)
    for p, f, c, r in pelos:
        caras += [tuple(i + total for i in q) for q in f]
        vs.append(p)
        cs.append(c)
        raiz.append(r)
        total += len(p)
    v, c = np.concatenate(vs), np.concatenate(cs)
    vello = np.ones((total, 1))
    if pelona is not None:
        vello[:len(pelona), 0] = 1 - pelona
    q = bpy.data.meshes.new(nombre)
    q.from_pydata(v.tolist(), [], caras)
    q.attributes.new("reposo", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", v.astype(np.float32).ravel())
    q.color_attributes.new("tono", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.concatenate((np.clip(c, 0, 1), vello), 1).astype(np.float32).ravel())
    o = _suelta(nombre, q)
    T._alta(o, material)
    if len(caras) > lisas:
        q.materials.append(_pelaje(True))
        i = np.zeros(len(caras), np.int32)
        i[lisas:] = 1
        q.polygons.foreach_set("material_index", i)
    return o, np.concatenate(raiz)


def _pelaje(pelito=False):
    """Piel con pelo corto: el color sale de la pieza."""
    nombre = "pelito" if pelito else "pelaje"
    if nombre in bpy.data.materials:
        return bpy.data.materials[nombre]
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True  # noqa
    nt = m.node_tree
    b, nuevo, liga = nt.nodes["Principled BSDF"], nt.nodes.new, nt.links.new
    tono = nuevo("ShaderNodeVertexColor")
    tono.layer_name = "tono"
    b.inputs["Roughness"].default_value = 0.55 if pelito else 0.8
    b.inputs["Sheen Weight"].default_value = 0.25
    if pelito:
        liga(tono.outputs["Color"], b.inputs["Base Color"])
        return m
    ata, pelo, poro, osc, cla, mez, bump, liso = (nuevo("ShaderNode" + x) for x in ("Attribute", "TexNoise", "TexVoronoi", "VectorMath", "VectorMath", "MixRGB", "Bump", "Bump"))
    ata.attribute_name = "reposo"
    pelo.inputs["Scale"].default_value, pelo.inputs["Detail"].default_value, poro.inputs["Scale"].default_value = 34.0, 4.0, 62.0
    vello = tono.outputs["Alpha"]                    # 1 = piel con pelo; 0 = piel pelona: pareja, con poros finos y algo de brillo

    def cuenta(que, a, b):
        x = nuevo("ShaderNodeMath")
        x.operation = que
        for k, y in enumerate((a, b)):
            if isinstance(y, float):
                x.inputs[k].default_value = y
            else:
                liga(y, x.inputs[k])
        return x.outputs[0]
    for q in (pelo, poro):
        liga(ata.outputs["Vector"], q.inputs["Vector"])
    for q, f in ((osc, 0.6), (cla, 1.3)):
        q.operation = "SCALE"
        q.inputs["Scale"].default_value = f
        liga(tono.outputs["Color"], q.inputs[0])
        liga(q.outputs[0], mez.inputs["Color1" if q == osc else "Color2"])
    liga(cuenta("ADD", 0.5, cuenta("MULTIPLY", cuenta("SUBTRACT", pelo.outputs["Fac"], 0.5), cuenta("ADD", 0.22, cuenta("MULTIPLY", vello, 0.78)))), mez.inputs["Fac"])
    liga(mez.outputs["Color"], b.inputs["Base Color"])
    liga(cuenta("ADD", 0.52, cuenta("MULTIPLY", vello, 0.28)), b.inputs["Roughness"])
    bump.inputs["Distance"].default_value, liso.inputs["Distance"].default_value = 0.012, 0.006
    liga(cuenta("MULTIPLY", vello, 0.4), bump.inputs["Strength"])
    liga(cuenta("SUBTRACT", 0.32, cuenta("MULTIPLY", vello, 0.32)), liso.inputs["Strength"])
    liga(pelo.outputs["Fac"], bump.inputs["Height"])
    liga(poro.outputs["Distance"], liso.inputs["Height"])
    liga(liso.outputs["Normal"], bump.inputs["Normal"])
    liga(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def _de_lado(o):
    """De qué lado de la cara está una pieza del ojo."""
    x = o.location.x or (sum(p.co.x for p in o.data.splines[0].points) if o.type == "CURVE" else 0) or o.get("lado", 0)
    return 1 if x > 0 else -1 if x < 0 else 0


def _piel(c):
    """Piel sin pelo: poros y manchitas, para los párpados."""
    m = T.mat(c, "liso", 0.75).copy()
    nt = m.node_tree
    b, ruido, mez, bump = nt.nodes["Principled BSDF"], nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeMixRGB"), nt.nodes.new("ShaderNodeBump")
    co = nt.nodes.new("ShaderNodeTexCoord")
    ruido.inputs["Scale"].default_value, ruido.inputs["Detail"].default_value = 9.0, 6.0
    base = np.array(T.rgb(c))
    mez.inputs["Color1"].default_value, mez.inputs["Color2"].default_value = (*(base * 0.62), 1), (*np.minimum(base * 1.25, 1), 1)
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.22, 0.02
    for a, d in ((co.outputs["Object"], ruido.inputs["Vector"]), (ruido.outputs["Fac"], mez.inputs["Fac"]), (mez.outputs["Color"], b.inputs["Base Color"]),
                 (ruido.outputs["Fac"], bump.inputs["Height"]), (bump.outputs["Normal"], b.inputs["Normal"])):
        nt.links.new(a, d)
    return m


def _fija(m):
    """El mismo material, pero con la textura pegada a la tela aunque se doble."""
    nombre = m.name + "_fija"
    if nombre in bpy.data.materials:
        return bpy.data.materials[nombre]
    q = m.copy()
    q.name = nombre
    nt = q.node_tree
    if m.name == "hawaiana":                       # el estampado se corta en la costura de la manga
        base, dibujos = nt.nodes["Principled BSDF"].inputs["Base Color"], []
        foto = next(n for n in nt.nodes if n.type == "TEX_IMAGE").image
        for nombre in ("corte", "manga"):
            a, mp, im = (nt.nodes.new("ShaderNode" + x) for x in ("Attribute", "Mapping", "TexImage"))
            a.attribute_name, im.image = nombre, foto
            mp.inputs["Scale"].default_value = (0.62,) * 3
            nt.links.new(a.outputs["Vector"], mp.inputs["Vector"])
            nt.links.new(mp.outputs["Vector"], im.inputs["Vector"])
            dibujos.append(im)
        a, corta, mez = (nt.nodes.new("ShaderNode" + x) for x in ("Attribute", "Math", "MixRGB"))
        a.attribute_name, corta.operation = "costura", "GREATER_THAN"
        corta.inputs[1].default_value = 0.3
        nt.links.new(a.outputs["Fac"], corta.inputs[0])
        nt.links.new(corta.outputs[0], mez.inputs["Fac"])
        nt.links.new(dibujos[0].outputs["Color"], mez.inputs["Color1"])
        nt.links.new(dibujos[1].outputs["Color"], mez.inputs["Color2"])
        nt.links.new(mez.outputs["Color"], base)
        return q
    for n in [n for n in nt.nodes if n.type == "TEX_COORD"]:
        a = nt.nodes.new("ShaderNodeAttribute")
        a.attribute_name = "reposo"
        for l in list(nt.links):
            if l.from_node == n:
                nt.links.new(a.outputs["Vector"], l.to_socket)
    return q


def _trazo(puntos, grueso, m, cerrado=False):
    """Una línea redonda de una sola pieza."""
    cu = bpy.data.curves.new("trazo", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", grueso, 3, True
    sp = cu.splines.new("POLY")
    sp.points.add(len(puntos) - 1)
    for q, p in zip(sp.points, puntos):
        q.co = (*p, 1)
    sp.use_cyclic_u = cerrado
    cu.materials.append(m)
    o = bpy.data.objects.new("trazo", cu)
    bpy.context.scene.collection.objects.link(o)
    return T._alta(o, suave_=False)


def _mica():
    """Vidrio delgado: casi no se ve, solo refleja."""
    if "mica" not in bpy.data.materials:
        m = bpy.data.materials.new("mica")
        m.use_nodes = True  # noqa
        nt = m.node_tree
        claro, brillo, mez, fr = (nt.nodes.new("ShaderNode" + x) for x in ("BsdfTransparent", "BsdfGlossy", "MixShader", "Fresnel"))
        brillo.inputs["Roughness"].default_value, fr.inputs["IOR"].default_value = 0.03, 1.045
        nt.links.new(fr.outputs[0], mez.inputs[0])
        nt.links.new(claro.outputs[0], mez.inputs[1])
        nt.links.new(brillo.outputs[0], mez.inputs[2])
        nt.links.new(mez.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    return bpy.data.materials["mica"]


# ------------------------------------------------------------------ doblar las mallas
def _giros(a, b):
    """Las matrices que llevan la dirección `a` a cada dirección de `b` por el camino más corto."""
    c = b @ a
    x = np.cross(np.broadcast_to(a, b.shape), b)
    k = np.zeros((len(b), 3, 3))
    k[:, 0, 1], k[:, 0, 2], k[:, 1, 0] = -x[:, 2], x[:, 1], x[:, 2]
    k[:, 1, 2], k[:, 2, 0], k[:, 2, 1] = -x[:, 0], -x[:, 1], x[:, 0]
    return np.eye(3) + k + (k @ k) / np.maximum(1 + c, 0.06)[:, None, None]


def _hueso(hombro, codo, mano, eje, n=48):
    """El brazo: hombro, codo y muñeca. Los dos huesos van derechos y solo se redondea el codo. Regresa los puntos y el giro
    en cada punto; el giro pasa de uno a otro, así la tela no se tuerce de golpe."""
    h, c, m = (np.array(x, float) for x in (hombro, codo, mano))
    u, f = np.linspace(0, 1, n), 0.2
    a, b = c + (h - c) * 2 * f, c + (m - c) * 2 * f
    w = np.clip((u - 0.5 + f) / (2 * f), 0, 1)[:, None]
    p = np.where((u < 0.5 - f)[:, None], h + (c - h) * 2 * u[:, None], np.where((u > 0.5 + f)[:, None], c + (m - c) * (2 * u[:, None] - 1),
                                                                             (1 - w) ** 2 * a + 2 * w * (1 - w) * c + w ** 2 * b))
    d = np.gradient(p, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None] + 1e-9
    G = [_giros(eje, d[:1])[0]]
    for k in range(1, n):
        G.append(_giros(d[k - 1], d[k:k + 1])[0] @ G[-1])
    return p, np.array(G)


def _sobre(eje, a):
    """Giros alrededor de un eje, uno por cada ángulo."""
    x, y, z = eje
    k = np.array(((0, -z, y), (z, 0, -x), (-y, x, 0)))
    a = np.asarray(a, float)[:, None, None]
    return np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * (k @ k)


class _Brazos:
    """Una malla que sigue a los dos brazos: la tela de las mangas, los puños o las manos. También dobla la muñeca y los dedos."""
    NUDILLO, DEDO = 0.105, 0.185                         # a qué distancia de la muñeca se doblan los dedos

    def __init__(self, o, v, raiz, peso=None):
        self.o, self.v, self.lados = o, v.astype(np.float64), {}
        for n, sx in (("i", -1), ("d", 1)):
            eje, h = RUMBO * (sx, 1, 1), HOMBRO * (sx, 1, 1)
            w = (raiz[:, 0] * sx > 0) * (1.0 if peso is None else peso)
            i = np.flatnonzero(w > 0.001)
            w, s = w[i], (self.v[i] - h) @ eje / LARGO
            g = Vector(eje).to_track_quat("Z", "Y")
            a_lo_ancho, palma = np.array(g @ Vector((1, 0, 0))), np.array(g @ Vector((0, -1, 0)))
            fuera = self.v[i] - h - np.outer(np.clip(s, 0, 1) * LARGO, eje)      # desde el hueso; pasando la muñeca, desde la muñeca
            self.lados[n] = (i, w[:, None], s, fuera, eje, a_lo_ancho, palma)

    def dobla(self, C):
        v = self.v.copy()
        for n, (i, w, s, fuera, eje, ancho, palma) in self.lados.items():
            if ("hueso", n) not in C:
                C["hueso", n] = _hueso(*C["brazos"][n], eje)
            p, G = C["hueso", n]
            q = C["manos"][n]
            lejos = (s - 1) * LARGO
            if lejos.max() > 0.02:                       # muñeca y dedos
                fuera = fuera.copy()
                for donde, ang in ((self.DEDO, q["dedos"] * 1.1), (self.NUDILLO, q["dedos"]), (0.0, q["muneca"])):
                    k = np.flatnonzero(lejos > donde - 0.03)
                    eje_ = eje * donde
                    R = _sobre(ancho * q["signo"], ang * _suave((lejos[k] - donde + 0.03) / 0.06))
                    fuera[k] = eje_ + np.einsum("nij,nj->ni", R, fuera[k] - eje_)
            final = G[-1]                                # la palma mira a donde debe: se tuerce el antebrazo, no la muñeca
            quiere, d = np.array(q["palma"], float), final @ eje
            mira, quiere = final @ palma, quiere - d * (quiere @ d)
            gira = math.atan2(np.cross(mira, quiere) @ d, mira @ quiere) * min(1.0, np.linalg.norm(quiere) / 0.35)
            fuera = np.einsum("nij,nj->ni", _sobre(eje, gira * _suave((s - 0.30) / 0.65)), fuera)
            x = np.clip(s, 0, 1) * (len(p) - 1)
            k = np.minimum(x.astype(int), len(p) - 2)
            f = (x - k)[:, None]
            g = G[k] * (1 - f)[:, :, None] + G[k + 1] * f[:, :, None]
            atras = np.einsum("nij,j->ni", g, eje) * (np.minimum(s, 0) * LARGO)[:, None]
            fuera_ = fuera - np.outer(np.minimum(s, 0) * LARGO, eje)
            v[i] = v[i] * (1 - w) + (p[k] * (1 - f) + p[k + 1] * f + atras + np.einsum("nij,nj->ni", g, fuera_)) * w
        _cambia(self.o, v)


class _Piernas:
    """El pantalón y las piernas: los pies se quedan plantados, la cadera sigue al tronco y las rodillas se doblan."""

    def __init__(self, o):
        self.o, self.v = o, _todos(o).astype(np.float64)
        z = self.v[:, 2]
        self.w = _suave((z - 0.15) / 0.36)[:, None]
        self.rodilla = _campana(z - 0.27, 0.11)

    def dobla(self, C):
        M = np.array(C["tronco"].matrix_basis)
        v = self.v + self.w * (self.v @ M[:3, :3].T + M[:3, 3] - self.v)
        for sx in (-1, 1):
            lado = self.v[:, 0] * sx > 0
            v[lado, 1] -= C["rodillas"][sx] * self.rodilla[lado]
            v[lado, 0] += sx * 0.25 * C["rodillas"][sx] * self.rodilla[lado]
        _cambia(self.o, v)


def _cambia(o, v):
    o.data.vertices.foreach_set("co", v.astype(np.float32).ravel())
    o.data.update()


class _Rostro:
    """La piel de la cabeza: las cejas suben, bajan y se inclinan, y la boca se abre en la misma piel."""

    def __init__(self, o, v, raiz, linea, ancho, cejas=1.60, sigue=(), filo=0.5):
        self.o, self.v, self.sigue = o, v, sigue
        x, y, z = raiz.T
        frente = _suave((-0.42 - y) / 0.25)
        self.ceja = {}
        for sx in (-1, 1):
            w = _campana(x - sx * 0.44, 0.25) * _campana(z - cejas, 0.125) * frente
            self.ceja[sx] = (w, w * (x - sx * 0.46))
        zl = linea(np.abs(x))
        delante = _suave((-0.50 - y) / 0.35)
        abajo = z < zl
        self.perfil = lambda a: np.clip(1 - (x / (ancho * a)) ** 2, 0, 1) ** filo      # `filo`: qué tan puntiagudas quedan las comisuras
        self.baja = abajo * delante * (1 - 0.45 * _suave((zl - z) / 0.32)) * _suave((0.62 - np.abs(x)) / 0.3)
        self.sube = ~abajo * delante * _suave(1 - (z - zl) / 0.16)
        self.comisura = _campana(np.abs(x) - ancho, 0.12) * _campana(z - zl, 0.13) * delante
        self.lado = np.sign(x)

    def dobla(self, C):
        v, b = self.v.copy(), C["boca"].scale
        abre = max(0.0, b.z - 0.035) * 1.75
        risa, triste = (C["expr"] in ("risa", "satisfecho")) * 1.0, (C["expr"] in ("susto", "enojo")) * 1.0
        for sx, (w, inclina) in self.ceja.items():
            q = C[f"ceja{sx}"]
            v[:, 2] += w * np.clip((q.location.z - 1.62) * 1.5, -0.08, 0.16) - inclina * math.tan(q.rotation_euler.y - math.pi / 2) * 1.35
            v[:, 1] -= w * 0.05 * (C["expr"] == "enojo")
        p = self.perfil(0.92 + 0.14 * risa)
        v[:, 2] += self.sube * p * abre * 0.22 - self.baja * p * abre
        v[:, 2] += self.comisura * (0.085 * risa - 0.05 * triste)
        v[:, 0] += self.comisura * self.lado * 0.045 * risa
        _cambia(self.o, v)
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
        ini, fin = (125, T.lerp(64, -42, cerrado)) if self.arriba else (-125, T.lerp(-62, -44, cerrado))
        puntos = []
        for k in range(self.B):
            for j in range(self.A):
                f = math.pi * (0.02 + 0.96 * j / (self.A - 1))
                borde = fin + (0 if self.arriba else 10 * math.sin(f))
                th = math.radians(T.lerp(ini, borde, k / (self.B - 1)))
                r = 1.045 + 0.02 * (k == self.B - 1)
                puntos.append((-r * math.cos(f), -r * math.sin(f) * math.cos(th), r * math.sin(f) * math.sin(th)))
        return puntos

    def dobla(self, C):
        ojo = C[f"ojo{self.sx}"]
        self.o.location, self.o.scale = ojo.location, (ojo.scale.x, ojo.scale.y * 1.34, ojo.scale.z)      # libra la pupila
        _cambia(self.o, np.array(self._forma(1 - T.clamp((C[f"parpado{self.sx}"].location.z - 1.27) / 0.34))))


def peinar():
    """Dobla las mallas de quien se haya movido desde la última foto. Se llama justo antes de dibujar."""
    for C in VIVOS:
        if C.get("sucio"):
            for n in ("i", "d"):
                C.pop(("hueso", n), None)
            for q in C["mallas"]:
                q.dobla(C)
            C["sucio"] = False


# ------------------------------------------------------------------ actuar: nunca se quedan tiesos
def _resorte(u):
    """Llega rápido, se pasa tantito y se asienta."""
    return 0.0 if u <= 0 else 1 - math.exp(-6.2 * u) * math.cos(6.5 * u)


# a dónde van las manos cuando no tienen encargo: (lugar, hacia dónde mira la palma, qué tan cerrados los dedos); x hacia afuera
LIBRES = {"satisfecho": ((0.90, -0.34, 0.45), (-1, 0.1, 0), 0.40), "desconfiado": ((0.89, -0.36, 0.46), (-1, 0.1, 0), 0.45), "sorpresa": ((0.88, -0.62, 0.86), (-0.3, -0.6, 0.6), 0.10),
          "susto": ((0.66, -0.80, 1.00), (-0.2, -1, 0.1), 0.25), "enojo": ((0.84, -0.42, 0.66), (-0.8, 0, -0.5), 1.15), "risa": ((0.62, -0.80, 0.78), (-0.6, 0.6, 0.2), 0.45)}
PLATICA = ((0.70, -0.80, 0.86), (-0.55, -0.1, 0.8), 0.22)


def _frase(palabras, t):
    """Qué tanto está hablando (sube y baja suave) y el golpe de voz que le toca a cada mano."""
    habla, golpe = 0.0, {-1: 0.0, 1: 0.0}
    for k, (a, b) in enumerate(palabras):
        habla = max(habla, 1 - float(_suave(max(a - 0.12 - t, t - b, 0) / 0.40)))
        lado = 1 if (k * 7 // 3) % 3 else -1
        golpe[lado] = max(golpe[lado], (0.55 + 0.45 * ((k * 37) % 10) / 10) * math.exp(-((t - a - 0.10) / 0.17) ** 2))
    return habla, golpe


def _quiere(pose, cara, palabras, t, fase, espejo):
    """Dónde irían las manos en este instante con esta pose, esta cara y esta frase."""
    habla, golpe = _frase(palabras, t)
    izq, der, modo = T.POSES[pose]
    lugares = {-1: izq, 1: der}
    if espejo:
        lugares = {-1: (900 - der[0], der[1]), 1: (900 - izq[0], izq[1])}
    manos = {}
    for sx, p in lugares.items():
        f, g = fase + 1.9 * sx, golpe[sx]
        if p[1] == 735:                                      # mano libre
            L, P, dedos = LIBRES.get(cara, LIBRES["satisfecho"])
            k = habla * (0.92 if sx > 0 else 0.80)
            lugar = Vector(L).lerp(Vector(PLATICA[0]), k) + Vector((0.10, -0.06, 0.24)) * g
            palma, dedos = Vector(P).lerp(Vector(PLATICA[1]), k), T.lerp(dedos, PLATICA[2], k) - 0.2 * g
            tiembla = 0.018 * math.sin(t * 31 + f) if cara == "susto" else 0.0
            lugar += Vector((0.5 * tiembla, 0, tiembla))
            if cara == "risa":
                lugar.z += 0.05 * math.sin(t * 13 + f) * (1 - k)
            muneca = 0.12 + 0.22 * math.sin(t * 2.1 + f - 0.7) - 0.5 * g
        else:
            q = T._mano3(p, 1.0 if modo == 2 else 0.0)
            lugar = Vector((q.x * 0.84 * sx, q.y, q.z * 1.38))
            palma, dedos, muneca = Vector((-0.2, -0.45, 1.0)), 0.15, 0.15 * math.sin(t * 2.3 + f)
            if pose in ("arriba", "cargar"):
                if pose == "arriba":                          # brazos al aire: cada uno a su ritmo, con la mano que llega después
                    lugar += Vector((0.16 * math.sin(t * 6.1 + f), 0.10 * math.sin(t * 4.3 + f), -0.10 + 0.17 * math.sin(t * 8.7 + 1.1 * f)))
                    muneca = 0.50 * math.sin(t * 8.7 + 1.1 * f - 1.1)
                palma, dedos = Vector((0, -1, 0.1)), 0.15 + 0.15 * math.sin(t * 8.7 + 1.1 * f - 1.8)
            elif pose in ("mostrar", "pagar", "calculadora"):
                lugar.y -= 0.30 + (0.35 if pose != "mostrar" else 0.0)
                lugar = lugar.lerp(Vector(PLATICA[0]) + Vector((0.16, 0, 0.14)), 0.35 * habla) + Vector((0.08, -0.04, 0.20)) * g
                muneca -= 0.45 * g
            elif pose == "cadera":
                lugar, palma, dedos = Vector((0.80, -0.30, 0.68)), Vector((-0.8, 0.2, -0.5)), 0.95
            elif pose == "pensar":                            # la mano en la barbilla, que da golpecitos
                lugar, palma = Vector((0.24, -0.98, 1.13 + 0.025 * math.sin(t * 5))), Vector((-0.2, 0.9, 0.3))
                dedos = 0.75 + 0.15 * math.sin(t * 5 - 1)
            elif pose == "tapar_ojos":
                palma = Vector((0, 1, 0))
            elif pose.startswith("senalar"):
                lugar.y -= 0.5 if pose == "senalar_abajo" else 0.15
                lugar.z += 0.07 * math.sin(t * 7)
                palma, muneca = Vector((-0.6, 0, -0.6)), 0.25 * math.sin(t * 7 - 1)
        lugar += Vector((0.022 * math.sin(t * 1.7 + f), 0.026 * math.sin(t * 1.25 + 2 * f), 0.024 * math.sin(t * 2.05 + 1.3 * f)))
        manos[sx] = (lugar, palma, dedos, muneca)
    return manos, habla, golpe


def articula(C, e, tl, t, expr, espejo):
    """Hombros, codos, muñecas, dedos, cintura, cabeza y rodillas de este instante. Regresa las dos manos."""
    fase = 0.0 if C["quien"] == "tepalcate" else 2.4
    dice = e["palabras"] if e.get("habla") in (None, C["quien"]) else ()
    ahora, habla, golpe = _quiere(e["brazos"], expr, dice, t, fase, espejo)
    antes = e.get("antes") or dict(brazos=e["brazos_prev"], expresion=expr, palabras=dice)
    desde = e.get("desde", tl)
    previo = _quiere(antes["brazos"], antes["expresion"], antes["palabras"], t, fase, espejo) if desde < 1.1 else (ahora, habla, golpe)
    k = _resorte(desde)
    habla = T.lerp(previo[1], habla, min(1, k))
    golpe = {sx: T.lerp(previo[2][sx], golpe[sx], min(1, k)) for sx in golpe}
    da = golpe[-1] + golpe[1]
    # la cintura carga el peso de un pie al otro; la cabeza va por su cuenta
    vaiven = math.sin(t * 1.45 + fase)
    tronco, cab = C["tronco"], C["cabeza"]
    arriba = sum(max(0.0, ahora[sx][0].z - 1.2) for sx in (-1, 1))
    baja = 0.022 * (1 + math.sin(t * 2.9 + fase)) + 0.035 * da
    tronco.location = (0.045 * vaiven, 0.0, PIERNA - baja + 0.02 * min(1, arriba))
    tronco.rotation_euler = (0.035 * habla + 0.03 * da, 0.040 * vaiven, 0.05 * math.sin(t * 0.9 + fase) + 0.08 * (golpe[1] - golpe[-1]))
    cab.rotation_euler = (0.045 * da + 0.015 * math.sin(t * 1.9 + fase), -0.035 * vaiven + 0.035 * math.sin(t * 1.1 + 2 * fase), 0.05 * math.sin(t * 0.75 + fase) - 0.04 * (golpe[1] - golpe[-1]))
    C["rodillas"] = {sx: 0.03 + 1.1 * baja + 0.05 * max(0.0, -sx * vaiven) for sx in (-1, 1)}
    C["brazos"], C["manos"], salen = {}, {}, []
    for n, sx in (("i", -1), ("d", 1)):
        ks = _resorte(desde - (0.05 if sx < 0 else 0.0))                     # un brazo arranca antes que el otro
        (a, pa, da_, ma), (b, pb, db, mb) = previo[0][sx], ahora[sx]
        mano = a.lerp(b, ks) + Vector((0, -0.22, 0)) * math.sin(math.pi * T.clamp(ks)) * min(1, (b - a).length)      # la mano viaja en arco
        mano = Vector((mano.x * sx, mano.y, mano.z))
        hombro = Vector(HOMBRO * (sx, 1, 1))
        sube = T.clamp((mano.z - 1.0) / 0.9)
        hombro += Vector((-0.03 * sx * sube, -0.05 * T.clamp((-0.5 - mano.y) / 0.4), 0.07 * sube + 0.012 * math.sin(t * 2.0 + fase)))
        va = mano - hombro
        tope = 2 * HUESO * 0.965                                             # el codo nunca se estira del todo
        va *= tope * math.tanh(va.length / tope * 1.25) / va.length if va.length > 0.62 * tope else 1.0
        mano, largo = hombro + va, va.length
        eje, polo = va.normalized(), Vector((sx * 0.80, 0.50, -0.50 + 0.12 * math.sin(t * 1.6 + fase + sx)))
        polo = (polo - eje * polo.dot(eje)).normalized()
        codo = hombro + va * 0.5 + polo * math.sqrt(max(0.004, HUESO ** 2 - (largo / 2) ** 2))
        u = T.clamp(ks)
        palma = pa.lerp(pb, u)
        C["brazos"][n] = (hombro, codo, mano)
        C["manos"][n] = dict(palma=(palma.x * sx, palma.y, palma.z), dedos=max(0.0, T.lerp(da_, db, u)), signo=1.0,
                             muneca=T.lerp(ma, mb, u) + 0.6 * math.sin(math.pi * T.clamp((desde - 0.05) / 0.4)) * min(1, (b - a).length))
        salen.append(tronco.matrix_basis @ mano)
    C.update(expr=expr, sucio=True)
    return salen


# ------------------------------------------------------------------ cuerpo
PERFIL = ((0.30, 0.64, 0.50), (0.42, 0.68, 0.55), (0.60, 0.72, 0.60), (0.78, 0.73, 0.60), (0.95, 0.71, 0.54), (1.10, 0.66, 0.47), (1.22, 0.53, 0.40), (1.31, 0.42, 0.36), (1.38, 0.38, 0.35))


def _torso(a, z, s=0.0):
    """Punto de la ropa: `a` = grados desde el frente, `z` = altura, `s` = qué tanto sale."""
    for (z0, x0, y0), (z1, x1, y1) in zip(PERFIL, PERFIL[1:]):
        if z <= z1:
            break
    u = T.clamp((z - z0) / (z1 - z0))
    rx, ry = T.lerp(x0, x1, u) + s, T.lerp(y0, y1, u) + s
    a = math.radians(a)
    q = lambda v: math.copysign(abs(v) ** 0.88, v)
    return Vector((rx * q(math.sin(a)), -ry * q(math.cos(a)), z))


def _tela(izq, der, zs, m, s=0.02, n=10, grueso=0.02):
    """Una pieza de tela pegada al torso, entre dos orillas que cambian con la altura."""
    from . import sketch3d
    pts = [_torso(T.lerp(izq(z), der(z), k / (n - 1)), z, s) for z in zs for k in range(n)]
    return sketch3d._malla("tela", pts, n, m, grueso)


def _alturas(a, b, n=12):
    return [T.lerp(a, b, k / (n - 1)) for k in range(n)]


def _tubo_de(ejes, radios, lados=28):
    """Un tubo cerrado de grueso variable que pasa por `ejes` (para mangas, dedos y piernas)."""
    pts, caras = [], []
    for k, (p, r) in enumerate(zip(ejes, radios)):
        p = Vector(p)
        d = (Vector(ejes[min(k + 1, len(ejes) - 1)]) - Vector(ejes[max(k - 1, 0)])).normalized()
        g = d.to_track_quat("Z", "Y")
        rx, ry = r if isinstance(r, tuple) else (r, r)
        pts += [p + g @ Vector((rx * math.cos(2 * math.pi * j / lados), ry * math.sin(2 * math.pi * j / lados), 0)) for j in range(lados)]
    n = len(ejes)
    for k in range(n - 1):
        caras += [(k * lados + j, k * lados + (j + 1) % lados, (k + 1) * lados + (j + 1) % lados, (k + 1) * lados + j) for j in range(lados)]
    caras += [tuple(reversed(range(lados))), tuple(range((n - 1) * lados, n * lados))]
    m = bpy.data.meshes.new("tubo")
    m.from_pydata([tuple(p) for p in pts], [], caras)
    return _suelta("tubo", m)


def _en_brazo(sx, s, x=0.0, y=0.0):
    """Punto del brazo en reposo: `s` = 0 en el hombro y 1 en la muñeca; `x`, `y` = hacia los lados."""
    e = Vector(RUMBO * (sx, 1, 1))
    g = e.to_track_quat("Z", "Y")
    return Vector(HOMBRO * (sx, 1, 1)) + e * (s * LARGO) + g @ Vector((x, y, 0))


def _prenda(C, tela, hasta, r0, r1, s0=0.0, borde=0.35):
    """El saco o la camisa: torso y mangas en una sola tela, con sus arrugas."""
    n, zs = 56, _alturas(0.0, 1.0, 26)
    baja = lambda a: borde - 0.03 * math.cos(math.radians(a)) + 0.05 * T.clamp(1 - abs(((a + 180) % 360) - 180) / 24)      # se abre un poco al frente
    pts, caras = [], []
    for u in zs:
        pts += [_torso(360 * k / n, T.lerp(baja(360 * k / n), 1.38, u), 0.014 * math.exp(-(u / 0.03) ** 2)) for k in range(n)]
    for r in range(len(zs) - 1):
        caras += [(r * n + k, r * n + (k + 1) % n, (r + 1) * n + (k + 1) % n, (r + 1) * n + k) for k in range(n)]
    caras += [tuple(reversed(range(n))), tuple(range((len(zs) - 1) * n, len(zs) * n))]
    m = bpy.data.meshes.new("torso")
    m.from_pydata([tuple(p) for p in pts], [], caras)
    partes = [_suelta("torso", m)]
    for sx in (-1, 1):
        ss = [-0.22, -0.08, 0.06, 0.2, hasta * 0.55, hasta * 0.8, hasta * 0.93, hasta * 0.985, hasta]
        g = lambda s: T.lerp(r0, r1, T.clamp(s / hasta))
        partes.append(_tubo_de([_en_brazo(sx, s) for s in ss], [r0 * 0.72, r0 * 0.96, r0, g(0.2), g(hasta * 0.55), g(hasta * 0.8), g(hasta * 0.93), g(hasta) + 0.012, g(hasta) + 0.008]))
    m, arboles = _une(partes, 0.024, 9)
    v, nn = _puntos(m)
    peso = _suave(_lejos_de(arboles[0], v) / 0.13)      # lo que ya salió del torso sigue al brazo
    h = np.zeros(len(v))
    for sx in (-1, 1):                                                  # arrugas del codo, de la axila y de la cintura
        d = v - HOMBRO * (sx, 1, 1)
        s = d @ (RUMBO * (sx, 1, 1)) / LARGO
        r = np.linalg.norm(d - np.outer(s * LARGO, RUMBO * (sx, 1, 1)), axis=1)
        manga = (r < r0 * 1.25) * (v[:, 0] * sx > 0)
        giro = np.arctan2(v[:, 1] + 0.1, v[:, 2])
        h += manga * _campana(s - 0.52 * min(1, hasta), 0.17) * np.sin(s * 62 + 2.2 * np.sin(giro * 2.0)) * 0.011
        h += _campana(np.linalg.norm(v - (sx * 0.62, -0.30, 0.93), axis=1), 0.20) * np.sin((v[:, 0] * sx * 0.75 + v[:, 2]) * 46) * 0.010
    h += _campana(v[:, 2] - 0.60, 0.10) * _suave((np.abs(v[:, 0]) - 0.16) / 0.2) * np.sin(v[:, 2] * 60 + np.abs(v[:, 0]) * 14) * 0.006
    o, raiz = _hecha("ropa", m, v + nn * h[:, None], None, _fija(tela))
    corte, manga = np.stack((np.arctan2(v[:, 0], -v[:, 1]) * 0.66, v[:, 2], 0 * h), 1), np.zeros((len(v), 3))
    for sx in (-1, 1):                                  # el estampado: plano en el torso y a lo largo de cada manga
        i, eje = v[:, 0] * sx > 0, RUMBO * (sx, 1, 1)
        d = v[i] - HOMBRO * (sx, 1, 1)
        s = d @ eje
        d = d - np.outer(s, eje)
        manga[i] = np.stack((np.arctan2(d[:, 2], -d[:, 1]) * r0 + 0.3 * sx, 0.55 - s, 0 * s), 1)
    for nombre, x in (("corte", corte), ("manga", manga), ("costura", np.repeat(peso[:, None], 3, 1))):
        o.data.attributes.new(nombre, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", x.astype(np.float32).ravel())
    C["mallas"].append(_Brazos(o, v + nn * h[:, None], raiz, peso))
    return o


def _dedos(sx, chico, largo, pulgar=True):
    """Palma y dedos de una mano en reposo, al final del brazo."""
    chico, largo = chico * 0.98, largo + 0.08
    p = [T.esfera(_en_brazo(sx, 1.10), 1.0, T.mat(LEON, "liso"), 24)]
    p[0].data.transform(Vector(RUMBO * (sx, 1, 1)).to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Diagonal((0.145, 0.095, 0.145, 1)))
    puntas = []
    for k in range(4):
        x = (k - 1.5) * 0.080
        fin = 1.24 + largo - 0.03 * abs(k - 1.4)
        ejes = [_en_brazo(sx, 1.08, x * 0.8), _en_brazo(sx, 1.20, x * 1.1, 0.012), _en_brazo(sx, fin, x * 1.25)]
        p.append(_tubo_de(ejes, [chico, chico * 1.05, chico * 0.72], 14))
        p.append(T.esfera(ejes[-1], chico * 0.80, T.mat(LEON, "liso"), 14))
        p.append(T.esfera(ejes[-1] + Vector(RUMBO * (sx, 1, 1)) * chico * 0.75, chico * 0.42, T.mat(LEON, "liso"), 12))      # uña
        puntas.append(ejes[-1])
    if pulgar:
        ejes = [_en_brazo(sx, 1.02, -0.06 * sx, -0.02), _en_brazo(sx, 1.13, -0.16 * sx, -0.05), _en_brazo(sx, 1.23, -0.19 * sx, -0.065)]
        p += [_tubo_de(ejes, [chico, chico, chico * 0.8], 14), T.esfera(ejes[-1], chico * 0.85, T.mat(LEON, "liso"), 14)]
        puntas.append(ejes[-1])
    return p, puntas


def _piernas(tela, z0, r, abajo):
    """El pantalón: cadera y dos piernas en una sola tela."""
    p = [T.esfera((0, 0, 0.52), (0.60, 0.46, 0.26), tela, 32)]
    for sx in (-1, 1):
        p.append(_tubo_de([(sx * 0.27, 0, 0.55), (sx * 0.285, 0, 0.36), (sx * 0.295, -0.01, 0.2), (sx * 0.30, -0.02, z0)], [r, r * 0.95, r * 0.9, abajo]))
    m, _ = _une(p, 0.026, 5)
    v, n = _puntos(m)
    v = v + n * (_campana(v[:, 2] - z0 - 0.05, 0.09) * np.sin(v[:, 2] * 85 + v[:, 0] * 9) * 0.010)[:, None]
    return _hecha("pantalon", m, v, None, _fija(tela))[0]


# ------------------------------------------------------------------ cara
def _ojos(C, ojo_color, parpado, tinta, iris_=1.0, blanco=(250, 244, 234)):
    """Ojos y párpados en los lugares que usa mover_cochi."""
    mat, esfera = T.mat, T.esfera
    for sx in (-1, 1):
        C[f"ojo{sx}"] = esfera((sx * 0.48, -0.86, 1.27), (0.25, 0.13, 0.25), mat(blanco, "liso", 0.08))
        pu = C[f"pupila{sx}"] = esfera((0, 0, 0), (0.1, 0.05, 0.1), mat((10, 7, 6), "liso", 0.05), 24)
        for r, y, c in ((2.0, 0.42, [x * 0.45 for x in ojo_color]), (1.82, 0.34, ojo_color), (1.35, 0.2, [min(255, x * 1.35) for x in ojo_color])):
            iris = esfera((0, y, 0), (r * iris_, 0.8, r * iris_), mat(c, "liso", 0.08), 32)
            iris.parent = pu
        C[f"brillo{sx}"] = esfera((0, 0, 0), 0.036, mat((255, 255, 255), "luz", 0.3, 1.6), 12)
        C[f"parpado{sx}"] = T.vacio("parpado")
        for k in ("pupila", "brillo", "parpado"):
            C[f"{k}{sx}"]["lado"] = sx
        C["mallas"] += [_Parpado(sx, parpado, True), _Parpado(sx, parpado, False)]
        pa = []
        for k in range(11):
            a = math.radians(20 + 140 * k / 10)
            dx, dz = 0.19 * math.cos(a), 0.13 * math.sin(a) - 0.06
            pa.append((sx * 0.48 + dx, -0.905 - 0.15 * math.sqrt(max(0, 1 - (dx / 0.275) ** 2 - (dz / 0.28) ** 2)), 1.27 + dz))
        C[f"arco{sx}"] = [_trazo(pa, 0.02, tinta)]
        C[f"ceja{sx}"] = T.vacio("ceja")


def _nuevo(nombre, quien):
    antes = set(bpy.context.scene.objects)
    raiz = T.vacio(nombre)
    antes.add(raiz)
    # hombro, cuánto suben las manos, por dónde sale la polilla y a qué altura mira la cámara: los leen mover_cochi y sketch3d
    C = {"raiz": raiz, "quien": quien, "hombro": tuple(HOMBRO), "estira": 1.38, "salida": (0.34, -0.55, 1.0 + PIERNA), "centro": 1.36 + PIERNA, "mallas": [], "expr": "desconfiado"}
    cab = C["cabeza"] = T.vacio("cabeza")
    cab.location, cab.scale = (0, 0, ALTO), (CHICO,) * 3
    for lado in ("i", "d"):                    # mover_cochi los coloca; quien se dobla es la malla
        for k in ("brazo1", "brazo2", "codo", "mano"):
            C[k + lado] = T.vacio(k)
    C["boca"], C["lengua"] = T.vacio("boca"), T.vacio("lengua")
    VIVOS[:] = [q for q in VIVOS if q["quien"] != quien] + [C]
    return C, antes, set(bpy.context.scene.objects)


def _termina(C, antes, antes_cab, cara):
    """Lo que usan los chistes del motor, y cada pieza colgada de su lugar."""
    C["gota"] = T.esfera((0.95, -0.5, 1.75), (0.08, 0.08, 0.13), T.mat((120, 200, 255), "liso", 0.1), 16)
    C["vapor"] = [T.esfera(T.LEJOS, 0.1, T.mat((250, 250, 252), "liso", 0.9), 16) for _ in range(16)]
    for o in cara + [C["gota"]] + C["vapor"]:
        if o.parent is None:
            o.parent = C["cabeza"]
    for k in ("ceja-1", "ceja1", "boca", "lengua"):
        C[k].parent = C["cabeza"]
    tronco = C["tronco"] = T.vacio("tronco")                 # de la cadera para arriba; las piernas y los pies se quedan en la raíz
    for o in set(bpy.context.scene.objects) - antes - C.pop("piernas") - {tronco}:
        if o.parent is None:
            o.parent = tronco
    T.hijos(C["raiz"], antes)
    return C


# ------------------------------------------------------------------ Lic. Pugberto
def _surcos_pug(v):
    """Las arrugas del pug: arcos sobre las cejas, el rombo del centro, el pliegue de la nariz y el del cachete."""
    x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2]
    h = np.zeros(len(v))
    arco = lambda c, k: np.cos(np.minimum(3.1, np.abs(x - c) * k))
    lineas = ((z - (1.71 + 0.12 * arco(0.42, 4.6)), 0.0, 0.80, 1.0), (z - (1.84 + 0.11 * arco(0.36, 4.2)), 0.04, 0.70, 0.8),
              (z - (1.98 + 0.07 * arco(0.26, 4.5)), 0.06, 0.5, 0.5))
    for d, x0, x1, fuerza in lineas:
        h = np.maximum(h, fuerza * _campana(d, 0.030) * _suave((x1 - x) / 0.16) * _suave((x - x0) / 0.08 + 0.35) * (z > 1.5))
    h = np.maximum(h, 0.9 * _campana(x - 0.07 - 0.13 * np.clip((z - 1.46) / 0.3, 0, 1), 0.028) * _suave((z - 1.42) / 0.06) * _suave((1.80 - z) / 0.1))
    h = np.maximum(h, 0.6 * _campana(x, 0.024) * _suave((z - 1.74) / 0.05) * _suave((2.02 - z) / 0.1))
    h = np.maximum(h, 0.75 * _campana(np.sqrt((x / 0.60) ** 2 + ((z - 0.90) / 0.44) ** 2) - 1.02, 0.045) * _suave((z - 0.55) / 0.2) * _suave((1.2 - z) / 0.12) * (x > 0.3))
    h *= _suave((-0.22 - y) / 0.2)
    return np.maximum(h, 0.5 * _campana(z - 0.50 - 0.05 * np.cos(x * 5), 0.03) * _suave((-0.2 - y) / 0.2))      # papada


def hacer():
    """El Lic. Pugberto: traje azul marino, corbata dorada, lentes dorados y todas las arrugas de la frente."""
    from . import sketch3d
    mat, esfera, cubo = T.mat, T.esfera, T.cubo
    C, antes, antes_cab = _nuevo("cochi", "tepalcate")
    tinta = mat((20, 15, 15), "liso", 0.35)
    oro, seda = mat((226, 176, 70), "metal"), mat((206, 154, 62), "liso", 0.32)
    b = mat(LEON, "liso", 0.8)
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
    m, arboles = _une(partes, 0.021, 5, cortes)
    v, n = _puntos(m)
    x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2]
    dentro = np.minimum(*(_lejos_de(a, v) for a in arboles[cuantas:])) < 0.003
    oreja = np.minimum(*(_lejos_de(arboles[k], v) for k in orejas))
    es_oreja = _suave((0.035 - oreja) / 0.03) * _suave((x - 0.42) / 0.14)
    h = _surcos_pug(v) * (1 - es_oreja) * ~dentro
    # color: león, crema abajo, antifaz negro y orejas negras
    c = _pinta(np.tile(_lineal(LEON), (len(v), 1)), _lineal(CREMA), (0.86 - z) / 0.4)
    c = _pinta(c, _lineal((168, 128, 90)), 0.55 * _suave((z - 1.75) / 0.4))
    frente = _suave((-0.30 - y) / 0.25)
    d = np.minimum(np.sqrt((x / 0.60) ** 2 + ((z - 0.90) / 0.42) ** 2), np.sqrt(((x - 0.46) / 0.36) ** 2 + ((z - 1.25) / 0.32) ** 2))
    d = d + 0.05 * np.sin(x * 31 + z * 17) * np.sin(z * 43)
    c = _pinta(c, _lineal(NEGRO), frente * np.clip((1.14 - d) / 0.24, 0, 1))
    c = _pinta(c, _lineal((84, 60, 46)), 0.85 * _campana(x - 0.44, 0.24) * _campana(z - 1.625, 0.055) * frente)      # cejas pintadas en el pelo
    c = _pinta(c, _lineal((36, 29, 30)), es_oreja)
    c *= (1 - 0.62 * np.clip(h, 0, 1))[:, None]
    c[dentro] = _lineal((96, 18, 28))
    v = v - n * (0.05 * h)[:, None]
    libre = (~dentro) * (np.sqrt((x - 0.48) ** 2 + ((y + 0.86) / 0.9) ** 2 + (z - 1.27) ** 2) > 0.27) * (np.sqrt(x ** 2 + (y + 1.12) ** 2 + (z - 1.17) ** 2) > 0.16)
    peina = lambda p: np.stack((np.sign(p[:, 0]) * (0.25 + 0.7 * np.clip(-p[:, 1], 0, 1)), 0.75 + 0 * p[:, 1], -0.55 + 0.75 * np.clip((p[:, 2] - 1.35) / 0.4, 0, 1)), 1)
    largo = lambda p: 0.040 + 0.045 * np.clip((0.95 - p[:, 2]) / 0.4, 0, 1) * (p[:, 1] > -0.7)
    piel, raiz = _hecha("cabeza", m, v, c, _pelaje(), [_mechones(v, n, m, c, 30000, largo, peina, 0.0052, 3, libre.astype(np.float32))])
    # nariz mojada, con sus hoyitos y la línea que baja a la boca
    nariz = mat((16, 13, 14), "liso", 0.16)
    np_ = [esfera((0, -1.12, 1.17), (0.155, 0.10, 0.10), nariz, 32)] + [esfera((sx * 0.085, -1.15, 1.15), (0.078, 0.082, 0.078), nariz, 24) for sx in (-1, 1)]
    cor = [esfera((sx * 0.088, -1.235, 1.135), (0.030, 0.05, 0.020), nariz, 20) for sx in (-1, 1)]
    mn, _ = _une(np_, 0.013, 3, cor)
    vn, nn = _puntos(mn)
    _hecha("nariz", mn, vn, None, nariz)
    _trazo([(0, -1.15, 1.08), (0, -1.168, 0.98), (0, -1.165, 0.86), (0, -1.14, 0.78)], 0.010, tinta)
    for sx in (-1, 1):
        for k in range(7):                                                      # bigotes
            q = Vector((sx * (0.22 + 0.05 * (k % 3)), -1.12 + 0.02 * (k % 3), 0.98 - 0.055 * (k // 3) - 0.01 * k))
            esfera(q, 0.011, tinta, 8)
            f = Vector((sx * (0.30 + 0.04 * (k % 2)), -0.16, 0.05 - 0.05 * (k // 2)))
            _trazo([q, q + f * 0.5 + Vector((0, 0, 0.02)), q + f + Vector((0, 0, -0.03))], 0.0032, tinta)
        aro = [(0.30 * math.copysign(abs(math.cos(a)) ** 0.62, math.cos(a)), -0.09, 0.205 * math.copysign(abs(math.sin(a)) ** 0.62, math.sin(a)) - 0.03) for a in (2 * math.pi * k / 48 for k in range(48))]
        C[f"aro{sx}"] = _trazo(aro, 0.015, oro, True)
        mica = esfera((0, -0.09, -0.03), (0.29, 0.006, 0.195), _mica(), 32)
        pata = _trazo([(sx * 0.30, -0.09, 0.03), (sx * 0.40, -0.04, 0.04), (sx * 0.47, 0.45, 0.06), (sx * 0.46, 0.8, 0.02)], 0.013, oro)
        mica.parent = pata.parent = C[f"aro{sx}"]
    _ojos(C, (92, 52, 26), _piel((74, 54, 44)), tinta)
    C["puente"] = _trazo([(-0.18, -0.09, 0.0), (-0.09, -0.12, 0.05), (0, -0.135, 0.065), (0.09, -0.12, 0.05), (0.18, -0.09, 0.0)], 0.015, oro)
    lengua = esfera((0, -0.99, 0.725), (0.15, 0.15, 0.030), mat((226, 104, 112), "liso", 0.25), 24)
    dientes = [esfera((sx * 0.085, -1.095, 0.735), (0.020, 0.018, 0.034), mat((250, 244, 226), "liso", 0.2), 14) for sx in (-1, 1)]      # los de abajo se le asoman
    C["mallas"].append(_Rostro(piel, _todos(piel), raiz, linea, 0.27, sigue=[(lengua, 0.700, 0.75)] + [(q, 0.722, 0.93) for q in dientes]))
    cara = [o for o in bpy.context.scene.objects if o not in antes_cab]
    # traje
    azul, sombra, camisa = mat((34, 46, 84), "tela"), mat((26, 36, 68), "tela"), mat((246, 246, 250), "liso", 0.6)
    C["cuerpo"] = _prenda(C, azul, 0.90, 0.175, 0.128)
    punos_, manos, colores = [], [], []
    for sx in (-1, 1):
        punos_.append(_tubo_de([_en_brazo(sx, s) for s in (0.80, 0.93, 0.955, 0.96)], [0.108, 0.116, 0.116, 0.104]))
        p, puntas = _dedos(sx, 0.040, 0.0)
        manos += p + [_tubo_de([_en_brazo(sx, 0.84), _en_brazo(sx, 1.05)], [0.082, 0.086])]
        colores += puntas
    m, _ = _une(punos_, 0.018, 2)
    v, n = _puntos(m)
    o, r = _hecha("punos", m, v, None, camisa)
    C["mallas"].append(_Brazos(o, v, r))
    _mano(C, manos, colores, LEON, (168, 128, 92), NEGRO, 5200, 0.034)
    antes_piernas = set(bpy.context.scene.objects)
    C["mallas"].append(_Piernas(_piernas(sombra, 0.10, 0.235, 0.215)))
    _zapatos()
    C["piernas"] = set(bpy.context.scene.objects) - antes_piernas
    v_ = lambda z: 36 * T.clamp((z - 0.70) / 0.56) ** 0.8                          # abertura del saco
    _tela(lambda z: -v_(z) - 2, v_, _alturas(0.70, 1.36, 18), camisa, 0.012, 16, 0.012)
    for sx in (-1, 1):
        muesca = lambda z: 17 * T.suave((z - 0.74) / 0.2) - (9 if 1.075 < z < 1.105 else 0)
        _tela(lambda z: sx * (v_(z) - 1.5), lambda z: sx * (v_(z) + muesca(z)), _alturas(0.71, 1.33, 30), azul, 0.026, 10, 0.022)
        _trazo([_torso(sx * (v_(z) + muesca(z) - 1.6), z, 0.040) for z in _alturas(0.80, 1.05, 12)], 0.0035, sombra)      # pespunte
        cuello = [Vector((sx * x_, y_, z_)) for x_, y_, z_ in ((0.02, -0.40, 1.37), (0.17, -0.38, 1.44), (0.36, -0.20, 1.47), (0.44, 0.04, 1.46),
                                                               (0.10, -0.49, 1.22), (0.27, -0.45, 1.27), (0.43, -0.26, 1.34), (0.50, 0.04, 1.35))]
        o = sketch3d._malla("cuello", cuello, 4, camisa, 0.03)
        o.modifiers.new("liso", "SUBSURF").render_levels = 2
    T.cubo((0, -0.475, 1.265), (0.078, 0.05, 0.07), seda, 0.035, (0.25, 0, 0))                       # nudo
    ancho = lambda z: 0.055 + 0.075 * T.clamp((1.2 - z) / 0.36) if z > 0.80 else 0.13 * T.clamp((z - 0.66) / 0.14)
    pts = [_torso(0, z, 0.045 + 0.03 * T.clamp((1.2 - z) / 0.3)) + Vector((k * ancho(z), 0.02 * abs(k), 0)) for z in _alturas(1.23, 0.665, 18) for k in (-1, -0.5, 0, 0.5, 1)]
    sketch3d._malla("corbata", pts, 5, seda, 0.03)
    T.cubo(_torso(0, 0.93, 0.098), (0.115, 0.012, 0.012), oro, 0.006)                                   # pisacorbata
    for z in (0.60, 0.47):
        T.cilindro(_torso(4, z, 0.022), 0.034, 0.024, mat((16, 18, 30), "liso", 0.3), (math.pi / 2, 0, 0), 0.4, 20)
        for dx in (-0.01, 0.01):
            q = _torso(4, z, 0.036)
            esfera((q.x + dx, q.y, q.z), 0.005, mat((90, 96, 130), "liso", 0.6), 8)
    _trazo([_torso(1.5 + 7 * T.clamp((0.52 - z) / 0.14) ** 2, z, 0.012) for z in _alturas(0.70, 0.385)], 0.006, tinta)      # orilla del saco
    for sx in (-1, 1):                                                                                   # bolsas de abajo
        _tela(lambda z: sx * 32, lambda z: sx * 60, _alturas(0.515, 0.58, 4), azul, 0.016, 8, 0.016)
        _trazo([_torso(sx * a, 0.582, 0.016) for a in _alturas(32, 60, 8)], 0.005, tinta)
    _tela(lambda z: 43, lambda z: 62, _alturas(0.93, 0.965, 3), azul, 0.012, 6, 0.014)
    _pañuelo(seda)
    p, n = _torso(-34, 1.10, 0.050), Vector((-0.45, -0.89, 0.12)).normalized()                            # pin: la balanza de la justicia
    T.cilindro(p, 0.062, 0.018, oro, n.to_track_quat("Z", "Y").to_euler(), 0.3, 40)
    lado, alza = Vector((0, 0, 1)).cross(n).normalized(), Vector((0, 0, 1))
    for linea_ in ([(0, -0.034), (0, 0.036)], [(-0.034, 0.024), (0.034, 0.024)], [(-0.018, -0.036), (0.018, -0.036)],
                   [(-0.050, -0.004), (-0.034, 0.024), (-0.018, -0.004), (-0.050, -0.004)], [(0.050, -0.004), (0.034, 0.024), (0.018, -0.004), (0.050, -0.004)]):
        _trazo([p + n * 0.012 + lado * a + alza * z for a, z in linea_], 0.0042, tinta)
    return _termina(C, antes, antes_cab, cara)


def _todos(o):
    v = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get("co", v)
    return v.reshape(-1, 3)


def _mano(C, partes, puntas, color, sombra, unas, pelos, largo, desde=0.0):
    """Las dos manos (con antebrazo, si es de pelo) en una sola piel."""
    m, _ = _une(partes, 0.0125, 3)
    v, n = _puntos(m)
    c = np.tile(_lineal(color), (len(v), 1))
    s = np.where(v[:, 0] > 0, (v - HOMBRO) @ RUMBO, (v - HOMBRO * (-1, 1, 1)) @ (RUMBO * (-1, 1, 1))) / LARGO
    c = _pinta(c, _lineal(sombra), (s - 1.12) / 0.2)
    d = np.min([np.linalg.norm(v - np.array(p + Vector(RUMBO * (math.copysign(1, p.x), 1, 1)) * 0.040), axis=1) for p in puntas], 0)
    una = d < 0.025
    c[una] = _lineal(unas)
    eje = lambda p: np.where(p[:, :1] > 0, RUMBO, RUMBO * (-1, 1, 1))
    cuanto = lambda p: largo * (1 - 0.75 * np.clip((np.where(p[:, 0] > 0, (p - HOMBRO) @ RUMBO, (p - HOMBRO * (-1, 1, 1)) @ (RUMBO * (-1, 1, 1))) / LARGO - 0.95) / 0.15, 0, 1))
    o, r = _hecha("manos", m, v, c, _pelaje(), [_mechones(v, n, m, c, pelos, cuanto, eje, 0.0045, 5, ((~una) * (s < 1.2) * (s > desde)).astype(np.float32))])
    C["mallas"].append(_Brazos(o, _todos(o), r))


def _zapatos():
    cuero, suela = T.mat((26, 18, 16), "liso", 0.18), T.mat((14, 11, 11), "liso", 0.7)
    for sx in (-1, 1):
        m, _ = _une([T.esfera((sx * 0.31, -0.24, 0.115), (0.17, 0.25, 0.095), cuero, 32), T.esfera((sx * 0.305, 0.0, 0.12), (0.155, 0.19, 0.11), cuero, 32),
                     _tubo_de([(sx * 0.30, 0, 0.1), (sx * 0.30, -0.02, 0.24)], [0.15, 0.165])], 0.02, 4)
        v, n = _puntos(m)
        v[:, 2] = np.maximum(v[:, 2], 0.045)
        _hecha("zapato", m, v, None, cuero)
        s = T.esfera((sx * 0.31, -0.13, 0.03), (0.166, 0.335, 0.034), suela, 32)
        s.data.polygons.foreach_set("use_smooth", [True] * len(s.data.polygons))
        for k in range(3):                                                       # agujetas
            y = -0.15 - 0.055 * k
            _trazo([(sx * 0.31 - 0.055, y, 0.205 - 0.012 * k), (sx * 0.31, y - 0.01, 0.222 - 0.012 * k), (sx * 0.31 + 0.055, y, 0.205 - 0.012 * k)], 0.009, suela)


def _pañuelo(seda):
    """El pañuelo doblado derecho, con un segundo doblez asomándose atrás."""
    for alto, s in ((0.052, 0.024), (0.066, 0.014)):
        _tela(lambda z: 45, lambda z: 60, _alturas(0.94, 0.965 + alto, 5), seda, s, 10, 0.012)


# ------------------------------------------------------------------ don Terco
def _surcos_terco(v, boca):
    """Las arrugas de un chimpancé viejo: ceño, patas de gallo, ojeras, nariz y las rayitas de los labios."""
    x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2]
    h = np.zeros(len(v))

    def raya(d, ancho, fuerza, *orillas):
        nonlocal h
        for o in orillas:
            fuerza = fuerza * _suave(o)
        h = np.maximum(h, fuerza * _campana(d, ancho))
    # ceño: dos rayas hondas entre las cejas y tres arcos que siguen la frente
    raya(x - 0.055 - 0.05 * np.clip((z - 1.52) / 0.25, 0, 1), 0.018, 0.9, (z - 1.46) / 0.08, (1.80 - z) / 0.08)
    for k in range(3):
        raya(z - (1.70 + 0.058 * k + 0.035 * np.cos(x * 6.5) + 0.008 * np.sin(x * 23 + k)), 0.014, 0.62 - 0.13 * k, (0.70 - 0.06 * k - x) / 0.14, (x - 0.06) / 0.05)
    # raíz de la nariz
    for k in range(3):
        raya(z - (1.44 - 0.052 * k - 0.35 * x), 0.012, 0.5, (0.17 - x) / 0.05)
    # ojeras y patas de gallo: arcos alrededor del ojo
    ox, oz = (x - 0.41), (z - 1.30)
    r = np.sqrt((ox / 1.08) ** 2 + oz ** 2)
    giro = np.arctan2(oz, ox)
    for k in range(3):
        raya(r - (0.262 + 0.046 * k), 0.012, 0.75 - 0.17 * k, (-0.05 - oz) / 0.08)
    raya(np.sin(giro * 11), 0.30, 0.42, (r - 0.24) / 0.05, (0.42 - r) / 0.08, (ox - 0.10) / 0.08)
    # del lado de la nariz al cachete, y los pliegues del hocico
    for k in range(3):
        raya(z - (1.06 - 0.075 * k - 0.62 * (x - 0.16)), 0.014, 0.70 - 0.13 * k, (x - 0.17) / 0.07, (0.60 - x) / 0.12, (z - 0.70) / 0.06)
    # rayitas de los labios
    labio = z - boca(x)
    raya(np.sin(x * 74 + 1.3 * np.sin(x * 21)), 0.34, 0.30, (0.165 - np.abs(labio)) / 0.05, (np.abs(labio) - 0.045) / 0.03, (0.40 - x) / 0.08)
    return h * _suave((-0.42 - y) / 0.12)


def _hawaiana():
    """La camisa: roja con flores amarillas y hojas."""
    im, d, _ = T._lienzo(1024, 1024, (206, 24, 34))
    azar = random.Random(5)
    for k in range(18):
        x, y, r, g = 341 * (k % 3) + 170 * (k // 3 % 2) + azar.uniform(-30, 30), 171 * (k // 3) + azar.uniform(-20, 20), azar.uniform(58, 80), azar.uniform(0, 6)
        for ox in (-1024, 0, 1024):
            for oy in (-1024, 0, 1024):
                cx, cy = x + ox, y + oy
                if not (-200 < cx < 1224 and -200 < cy < 1224):
                    continue
                for j in range(4):
                    a = g + j * 1.57 + 0.5
                    d.polygon([(cx + r * 0.7 * math.cos(a - 0.3), cy + r * 0.7 * math.sin(a - 0.3)), (cx + r * 1.75 * math.cos(a), cy + r * 1.75 * math.sin(a)),
                               (cx + r * 0.7 * math.cos(a + 0.3), cy + r * 0.7 * math.sin(a + 0.3))], fill=(58, 128, 62))
                for j in range(5):
                    a = g + j * 1.2566
                    px, py, q = cx + r * 0.58 * math.cos(a), cy + r * 0.58 * math.sin(a), r * 0.46
                    d.ellipse((px - q, py - q, px + q, py + q), fill=(250, 196, 38), outline=(226, 140, 24), width=5)
                d.ellipse((cx - r * 0.24, cy - r * 0.24, cx + r * 0.24, cy + r * 0.24), fill=(214, 70, 30))
                d.line((cx, cy, cx + r * 0.6 * math.cos(g + 0.6), cy + r * 0.6 * math.sin(g + 0.6)), fill=(255, 236, 130), width=11)
    ruta = T.Path(T._CARPETA[0]) / "sk_hawaiana.png"
    im.save(ruta)
    m = bpy.data.materials.new("hawaiana")
    m.use_nodes = True  # noqa
    nt = m.node_tree
    n, co, mp = (nt.nodes.new("ShaderNode" + x) for x in ("TexImage", "TexCoord", "Mapping"))
    n.image = bpy.data.images.load(str(ruta), check_existing=False)
    n.projection, n.projection_blend = "BOX", 0.15
    mp.inputs["Scale"].default_value = (0.62,) * 3
    nt.links.new(co.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    nt.links.new(n.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.7
    return m


def hacer_terco():
    """Don Terco: chimpancé, camisa hawaiana, cadena de oro y bermudas."""
    from . import sketch3d
    mat, esfera = T.mat, T.esfera
    C, antes, antes_cab = _nuevo("terco", "terco")
    tinta, oro, camisa = mat((26, 16, 12), "liso", 0.4), mat((230, 180, 70), "metal"), _hawaiana()
    b = mat(PELO, "liso", 0.8)
    partes = [esfera((0, 0.05, 1.46), (0.86, 0.82, 0.80), b, 48), esfera((0, -0.68, 0.86), (0.49, 0.44, 0.37), b, 48), esfera((0, -0.84, 0.60), (0.38, 0.24, 0.15), b),
              esfera((0, 0.0, 0.74), (0.66, 0.60, 0.36), b), esfera((0, 0.0, 0.50), (0.50, 0.47, 0.36), b), esfera((0, -0.62, 0.54), (0.36, 0.32, 0.15), b),
              esfera((0, -0.80, 1.26), (0.13, 0.20, 0.28), b), esfera((0, -0.94, 1.09), (0.17, 0.15, 0.13), b), esfera((0, -0.76, 1.60), (0.30, 0.25, 0.10), b)]
    for sx in (-1, 1):
        # cuenca del ojo, arco de la ceja, pómulo, cachete y aletas de la nariz
        partes += [esfera((sx * 0.41, -0.79, 1.30), (0.262, 0.195, 0.262), b, 40), esfera((sx * 0.38, -0.77, 1.615), (0.37, 0.27, 0.115), b), esfera((sx * 0.42, -0.58, 1.10), (0.32, 0.30, 0.24), b), esfera((sx * 0.42, -0.73, 1.49), (0.29, 0.245, 0.13), b),
                   esfera((sx * 0.50, -0.12, 0.98), (0.42, 0.5, 0.42), b), esfera((sx * 0.10, -1.03, 1.075), (0.088, 0.082, 0.070), b, 24)]
    boca = lambda x: 0.752 - 0.075 * np.minimum(np.abs(x) / 0.36, 1.3) ** 2                      # la raya de la boca: trompa de malhumorado
    frente_de = lambda x, z: -0.68 - 0.44 * math.sqrt(max(0.02, 1 - ((z - 0.86) / 0.37) ** 2 - (x / 0.49) ** 2))
    for dz, r, hasta in ((0.052, 0.052, 0.33), (-0.056, 0.060, 0.29)):                              # labio de arriba y labio de abajo
        eje = [hasta * k / 8 for k in range(-8, 9)]
        partes.append(_tubo_de([(x, frente_de(x, boca(x) + dz) + 0.020, float(boca(x)) + dz) for x in eje], [r * (0.45 + 0.55 * math.sqrt(max(0, 1 - (x / hasta) ** 2))) for x in eje], 16))
    orejas = []
    for sx in (-1, 1):
        orejas += [len(partes)]
        partes += [T.toro((sx * 1.02, 0.0, 1.42), 0.23, 0.055, b, (math.pi / 2, 0, sx * 0.25)), ]
        orejas += [len(partes)]
        partes += [esfera((sx * 1.0, 0.04, 1.42), (0.24, 0.05, 0.24), b, 32)]
        orejas += [len(partes)]
        partes += [esfera((sx * 0.92, -0.05, 1.36), (0.09, 0.06, 0.12), b, 24)]
    raja = [0.355 * k / 14 for k in range(-14, 15)]                                                # la rendija de la boca sigue la misma raya
    pts = [(x, y, float(boca(x)) + dz * (1 - (x / 0.375) ** 2)) for x in raja for y, dz in ((-1.4, -0.013), (-0.62, -0.013), (-0.62, 0.013), (-1.4, 0.013))]
    caras = [(4 * k + a, 4 * k + (a + 1) % 4, 4 * k + 4 + (a + 1) % 4, 4 * k + 4 + a) for k in range(28) for a in range(4)] + [(3, 2, 1, 0), (112, 113, 114, 115)]
    rendija = bpy.data.meshes.new("rendija")
    rendija.from_pydata(pts, [], caras)
    cortes = [_suelta("rendija", rendija)]
    for sx in (-1, 1):                                                                            # hoyos de la nariz y aberturas de los ojos
        cortes.append(esfera((sx * 0.082, -1.095, 1.060), (0.026, 0.06, 0.042), b, 20))
        cortes[-1].rotation_euler.y = sx * 0.55
    for sx in (-1, 1):
        cortes.append(esfera((sx * 0.41, -1.02, 1.292), (0.196, 0.30, 0.142), b, 40))
        cortes[-1].rotation_euler.y = sx * 0.10
    linea = boca
    cuantas = len(partes)
    m, arboles = _une(partes, 0.021, 5, cortes)
    v, n = _puntos(m)
    x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2]
    dentro, hoyos = _lejos_de(arboles[cuantas], v) < 0.003, np.minimum(*(_lejos_de(a, v) for a in arboles[cuantas + 1:cuantas + 3])) < 0.003
    cuenca = np.minimum(*(_lejos_de(a, v) for a in arboles[cuantas + 3:])) < 0.003
    corte = dentro | hoyos | cuenca
    oreja = np.min([_lejos_de(arboles[k], v) for k in orejas], 0)
    es_oreja = _suave((0.04 - oreja) / 0.03) * _suave((x - 0.80) / 0.06)
    h = _surcos_terco(v, boca) * ~corte
    frente = _suave((-0.25 - y) / 0.2)
    d = np.minimum(np.sqrt(((x - 0.36) / 0.46) ** 2 + ((z - 1.37) / 0.40) ** 2), np.sqrt((x / 0.54) ** 2 + ((z - 0.88) / 0.36) ** 2))
    d = d + 0.035 * np.sin(x * 27 + z * 9) * np.sin(z * 31 + 1)                                     # la orilla del pelo no es una línea
    frente = frente * (1 - _suave((1.02 - z) / 0.12) * _suave((y + 0.56) / 0.12))                      # atrás del hocico ya es patilla
    cara_ = np.maximum(frente * np.clip((1.12 - d) / 0.12, 0, 1), es_oreja)
    canas = 0.9 * np.clip((0.66 - z) / 0.12, 0, 1) * np.clip((0.55 - x) / 0.2, 0, 1) * frente * (z > 0.36)
    pelo = _pinta(np.tile(_lineal(PELO), (len(v), 1)), _lineal(CANAS), canas)                       # el color del pelo
    c = _pinta(pelo * 0.8, _lineal(CARA), cara_)                                                    # y el de la piel
    ox = np.sqrt(((x - 0.41) / 0.30) ** 2 + ((z - 1.29) / 0.28) ** 2)
    c = _pinta(c, _lineal((160, 106, 80)), 0.75 * np.clip((1.18 - ox) / 0.35, 0, 1) * frente)          # ojeras
    c = _pinta(c, _lineal((218, 164, 128)), 0.65 * _campana(x, 0.30) * _campana(z - 0.92, 0.13) * frente * cara_)      # hocico más claro
    c = _pinta(c, _lineal((204, 128, 104)), 0.45 * _campana(x - 0.46, 0.14) * _campana(z - 1.00, 0.10) * frente * cara_)      # cachetes
    c = _pinta(c, _lineal((158, 96, 74)), 0.5 * _campana(x, 0.16) * _campana(z - 1.07, 0.07) * frente)      # nariz
    labio = z - boca(x)
    c = _pinta(c, _lineal((176, 104, 90)), 0.85 * _campana(labio + 0.004, 0.062) * _suave((0.40 - x) / 0.08) * frente)      # labios
    azar = np.random.default_rng(4)
    for _ in range(46):                                                                             # pecas y manchas de la edad
        px, pz, pr = azar.uniform(-0.62, 0.62), azar.uniform(0.86, 1.72), azar.uniform(0.008, 0.019)
        c = _pinta(c, _lineal((132, 84, 62)), 0.55 * _campana(np.hypot(v[:, 0] - px, z - pz), pr) * frente * cara_)
    c = _pinta(c, _lineal((166, 108, 84)), es_oreja * _suave((0.21 - np.sqrt((x - 1.02) ** 2 + (z - 1.42) ** 2)) / 0.05) * 0.8)
    c *= (1 - 0.60 * np.clip(h, 0, 1))[:, None]
    c[dentro], c[hoyos], c[cuenca] = _lineal((96, 18, 28)), _lineal((36, 16, 13)), _lineal((112, 66, 52))
    v = v - n * (0.034 * h)[:, None]
    con_pelo = np.clip(1.25 - 1.5 * cara_, 0, 1) * ~corte
    lados = _suave((x - 0.42) / 0.2) * _suave((1.35 - z) / 0.3)                                       # patillas largas
    peina = lambda p: np.stack((np.sign(p[:, 0]) * 0.45, 0.65 - 0.9 * np.clip((p[:, 2] - 1.9) / 0.3, 0, 1), -0.7 + 1.5 * np.clip((p[:, 2] - 1.5) / 0.5, 0, 1)), 1)
    largo = lambda p: 0.11 + 0.12 * np.clip((p[:, 2] - 1.85) / 0.3, 0, 1) + 0.05 * np.clip((0.9 - p[:, 2]) / 0.3, 0, 1) + 0.05 * _suave((np.abs(p[:, 0]) - 0.42) / 0.2) * _suave((1.35 - p[:, 2]) / 0.3)
    ceja = _campana(x - 0.40, 0.24) * _campana(z - 1.665, 0.040) * frente * ~corte
    pelusa = cara_ * ~corte * frente * (np.abs(labio) > 0.10) * (ox > 1.1) * (1 - es_oreja)
    piel, raiz = _hecha("cabeza", m, v, c, _pelaje(), [
        _mechones(v, n, m, pelo, 34000, largo, peina, 0.0052, 3, (con_pelo * (1 + 0.4 * lados)).astype(np.float32)),
        _mechones(v, n, m, pelo, 1300, lambda p: 0.060 + 0 * p[:, 0], lambda p: np.stack((np.sign(p[:, 0]), 0 * p[:, 0], 0.45 + 0 * p[:, 0]), 1), 0.0040, 9, (ceja * (ceja > 0.3)).astype(np.float32)),
        _mechones(v, n, m, c * 0.8, 1500, lambda p: 0.022 + 0 * p[:, 0], peina, 0.0016, 11, pelusa.astype(np.float32))],      # pelusa que casi no se ve
        cara_ * ~corte)
    for sx in (-1, 1):
        C[f"aro{sx}"] = T.vacio("sin_lentes")
    previas = set(bpy.context.scene.objects)
    _ojos(C, (112, 60, 24), _piel((164, 108, 82)), tinta, 0.86, (238, 226, 208))
    for sx in (-1, 1):                                                                              # ojos más chicos y hundidos en su cuenca
        k, lugar = 0.80, T.vacio("cuenca")
        lugar.scale, lugar.location = (k,) * 3, (sx * (0.41 - 0.48 * k), -0.785 + 0.86 * k, 1.295 - 1.27 * k)
        for o in set(bpy.context.scene.objects) - previas:
            if o.parent is None and o is not lugar and not o.name.startswith(("ceja", "cuenca")) and _de_lado(o) == sx:
                o.parent = lugar
    C["puente"] = T.vacio("sin_puente")
    lengua = esfera((0, -0.88, 0.70), (0.21, 0.17, 0.034), mat((206, 92, 100), "liso", 0.25), 24)
    marfil, dientes = mat((240, 228, 198), "liso", 0.22), []
    for k in range(8):                                                                            # la hilera de arriba, pareja y escondida tras el labio
        a = (k - 3.5) * 0.052
        dientes.append(esfera((a, frente_de(a, 0.80) + 0.075, float(boca(a)) + 0.052), (0.030, 0.022, 0.046 if k not in (1, 6) else 0.056), marfil, 14))
    C["mallas"].append(_Rostro(piel, _todos(piel), raiz, linea, 0.35, 1.62, sigue=[(lengua, 0.705, 0.58)], filo=0.85))
    cara = [o for o in bpy.context.scene.objects if o not in antes_cab]
    beige = mat((206, 180, 136), "tela")
    C["cuerpo"] = _prenda(C, camisa, 0.50, 0.20, 0.205, borde=0.34)
    manos, puntas = [], []
    for sx in (-1, 1):
        p, q = _dedos(sx, 0.044, 0.05)
        manos += p + [_tubo_de([_en_brazo(sx, s) for s in (0.12, 0.4, 0.62, 0.8, 1.05)], [0.13, 0.13, 0.135, 0.118, 0.092])]
        puntas += q
    _mano(C, manos, puntas, PELO, (84, 60, 50), (34, 26, 24), 13000, 0.085, 0.36)      # bajo la manga no hace falta pelo: se asomaría por la axila
    # piernas de pelo con pies que también agarran, y las bermudas encima
    antes_piernas, pies = set(bpy.context.scene.objects), []
    for sx in (-1, 1):
        pies += [_tubo_de([(sx * 0.29, 0, 0.40), (sx * 0.30, 0, 0.12)], [0.15, 0.125]), esfera((sx * 0.31, -0.13, 0.085), (0.155, 0.27, 0.085), b, 32)]
        for k in range(5):
            pies.append(_tubo_de([(sx * 0.31 + (k - 2) * 0.055, -0.30, 0.08), (sx * 0.31 + (k - 2) * 0.068, -0.44 + 0.012 * abs(k - 2), 0.062)], [0.042, 0.034], 12))
            pies.append(esfera((sx * 0.31 + (k - 2) * 0.068, -0.44 + 0.012 * abs(k - 2), 0.062), 0.036, b, 12))
    m, _ = _une(pies, 0.018, 3)
    v, n = _puntos(m)
    v[:, 2] = np.maximum(v[:, 2], 0.012)
    c = _pinta(np.tile(_lineal(PELO), (len(v), 1)), _lineal((120, 86, 68)), (-0.22 - v[:, 1]) / 0.14)
    o, _ = _hecha("pies", m, v, c, _pelaje(), [_mechones(v, n, m, c, 5000, lambda p: 0.075 + 0 * p[:, 0], lambda p: np.tile((0.0, -0.3, -1.0), (len(p), 1)), 0.0055, 6, (v[:, 1] > -0.24).astype(np.float32))])
    C["mallas"] += [_Piernas(o), _Piernas(_piernas(beige, 0.20, 0.25, 0.245))]
    C["piernas"] = set(bpy.context.scene.objects) - antes_piernas
    v_ = lambda z: 27 * T.clamp((z - 0.84) / 0.45) ** 0.8                         # pecho peludo
    _tela(lambda z: -v_(z), v_, _alturas(0.84, 1.36, 16), mat(PELO, "tela"), 0.010, 14, 0.012)
    _pecho(v_)
    for sx in (-1, 1):
        cuello = [Vector((sx * x_, y_, z_)) for x_, y_, z_ in ((0.18, -0.38, 1.41), (0.30, -0.28, 1.47), (0.42, -0.06, 1.48), (0.44, 0.10, 1.46),
                                                               (0.25, -0.53, 1.10), (0.43, -0.47, 1.15), (0.55, -0.24, 1.28), (0.54, 0.08, 1.33))]
        o = sketch3d._malla("cuello", cuello, 4, camisa, 0.035)
        o.modifiers.new("liso", "SUBSURF").render_levels = 2
    _trazo([_torso(3.5, z, 0.012) for z in _alturas(0.83, 0.385)], 0.006, mat((120, 14, 22), "tela"))
    for k in range(27):                                                          # cadena de oro
        q = _torso(-34 + 68 * k / 26, 1.27 - 0.25 * math.sin(math.pi * k / 26), 0.05)
        T.toro(q, 0.024, 0.008, oro, (math.pi / 2 if k % 2 else 0.4, 0.3, 0))
    for z in (0.76, 0.62, 0.48):
        T.cilindro(_torso(0.5, z, 0.018), 0.028, 0.02, mat((250, 240, 220), "liso", 0.3), (math.pi / 2, 0, 0), 0.4, 20)
    return _termina(C, antes, antes_cab, cara)


def _pecho(v_):
    """El pelo del pecho que se asoma por la camisa."""
    azar, pts, caras = random.Random(8), [], []
    for _ in range(1500):
        z = azar.uniform(0.86, 1.34)
        p = _torso(azar.uniform(-1, 1) * v_(z) * 0.94, z, 0.014)
        d = Vector((azar.gauss(0, 0.35), -0.30, -1 + azar.gauss(0, 0.2))).normalized() * azar.uniform(0.05, 0.10)
        i = len(pts)
        pts += [p + Vector((-0.004, 0, 0)), p + Vector((0.004, 0, 0)), p + d]
        caras.append((i, i + 1, i + 2))
    m = bpy.data.meshes.new("pecho")
    m.from_pydata([tuple(p) for p in pts], [], caras)
    T._alta(_suelta("pecho", m), T.mat((70, 48, 37), "liso", 0.6))


# ------------------------------------------------------------------ el despacho
def _diploma():
    im, d, f = T._lienzo(900, 660, (250, 240, 212))
    d.rectangle((18, 18, 881, 641), outline=(150, 110, 40), width=10)
    d.rectangle((38, 38, 861, 621), outline=(150, 110, 40), width=3)
    for y, tam, texto, color in ((125, 74, "UNIVERSIDAD PATITO", (120, 30, 40)), (225, 44, "otorga el título de", T.TINTA), (325, 108, "LICENCIADO", T.TINTA), (425, 60, "Pugberto", (30, 50, 110)), (520, 38, "(debe dos materias)", (120, 90, 80))):
        d.text((450, y), texto, font=T._cabe(d, f, texto, tam, 780), fill=color, anchor="mm")
    d.ellipse((730, 490, 830, 590), fill=(200, 40, 50))
    return im


def _aviso():
    im, d, f = T._lienzo(900, 520, (246, 214, 120))
    d.rectangle((14, 14, 885, 505), outline=T.TINTA, width=12)
    d.text((450, 165), "CONSULTA $500", font=T._cabe(d, f, "CONSULTA $500", 130, 800), fill=(180, 30, 40), anchor="mm")
    d.text((450, 330), "PREGUNTAR TAMBIÉN", font=T._cabe(d, f, "PREGUNTAR TAMBIÉN", 92, 800), fill=T.TINTA, anchor="mm")
    d.text((450, 425), "ES CONSULTA", font=T._cabe(d, f, "ES CONSULTA", 92, 800), fill=T.TINTA, anchor="mm")
    return im


def _librero(x0, x1, alto, caoba, semilla):
    """Un librero lleno, con uno que otro libro ladeado."""
    azar = random.Random(semilla)
    tonos = ((122, 28, 34), (30, 56, 92), (34, 82, 62), (150, 98, 40), (84, 44, 80), (60, 40, 34), (176, 64, 40))
    cx, ancho = (x0 + x1) / 2, (x1 - x0) / 2
    T.cubo((cx, 5.93, alto / 2), (ancho, 0.05, alto / 2), T.mat((58, 28, 20), "madera"), 0)
    for x in (x0, x1):
        T.cubo((x, 5.62, alto / 2), (0.07, 0.36, alto / 2), caoba, 0.02)
    T.cubo((cx, 5.6, alto + 0.06), (ancho + 0.16, 0.42, 0.09), caoba, 0.03)
    n = round(alto / 0.82)
    oro = T.mat((226, 176, 70), "metal")
    for k in range(n):
        z = 0.1 + k * (alto - 0.1) / n
        T.cubo((cx, 5.62, z), (ancho, 0.34, 0.035), caoba, 0.01)
        x = x0 + 0.12
        while x < x1 - 0.2:
            g, h = azar.uniform(0.045, 0.085), azar.uniform(0.40, 0.60)
            if azar.random() < 0.06:
                x += 0.2
                continue
            T.cubo((x + g, 5.52, z + 0.035 + h / 2), (g * 0.96, 0.2, h / 2), T.mat(tonos[azar.randrange(7)], "tela"), 0, (0, 0.13 if azar.random() < 0.08 else 0, 0))
            for dz in (0.16, 0.84) if g > 0.06 else ():
                T.cubo((x + g, 5.317, z + 0.035 + h * dz), (g * 0.97, 0.004, 0.012), oro, 0)
            x += 2 * g + 0.006


def despacho(S, carpeta):
    """El despacho del licenciado. Toma el lugar de la sala: los guiones siguen diciendo "casa"."""
    from . import sketch3d
    T._CARPETA[0] = str(carpeta)
    mat, cubo, cilindro, esfera, plano = T.mat, T.cubo, T.cilindro, T.esfera, T.plano
    s = {"col": T.coleccion("esc_cobranza"), "papeles": []}
    caoba, oscura, oro, cuero = mat((132, 66, 40), "madera"), mat((92, 44, 28), "madera"), mat((226, 176, 70), "metal"), mat((66, 34, 28), "liso", 0.32)
    piso = plano((0, 0, 0), (60, 60), mat((142, 84, 50), "madera"))
    piso.rotation_euler = (0, 0, math.pi / 2)
    for k in range(-14, 15):
        cubo((k * 0.85, 0, 0.001), (0.012, 14, 0.004), mat((70, 38, 22), "liso", 0.8), 0)
    plano((0, 6, 8), (40, 20), mat((112, 158, 142), "yeso"), (math.pi / 2, 0, 0))
    cubo((0, 5.95, 0.68), (15, 0.05, 0.68), caoba, 0.02)
    for z, g in ((1.38, 0.05), (0.12, 0.12)):
        cubo((0, 5.9, z), (15, 0.09, g), oscura, 0.02)
    for k in range(-9, 10):
        cubo((k * 1.1, 5.88, 0.75), (0.42, 0.02, 0.44), oscura, 0.02)
        cubo((k * 1.1, 5.86, 0.75), (0.34, 0.02, 0.36), caoba, 0.02)
    _librero(-2.55, -0.55, 4.6, caoba, 4)
    _librero(2.75, 5.0, 4.6, caoba, 9)
    # tapete, con filo dorado
    cubo((0, -0.55, 0.012), (3.3, 2.0, 0.012), mat((116, 26, 40), "tela"), 0)
    for r, c in ((0.93, (214, 164, 74)), (0.90, (116, 26, 40)), (0.72, (150, 44, 52)), (0.69, (116, 26, 40))):
        cubo((0, -0.55, 0.026 + 0.002 * (1 - r)), (3.3 * r, 2.0 * r - 0.06, 0.002), mat(c, "tela"), 0)
    # ventana con persiana
    cubo((-4.3, 5.95, 3.35), (1.1, 0.03, 1.35), mat((255, 238, 205), "luz", 0.3, 1.7), 0)
    for k in range(14):
        cubo((-4.3, 5.84, 2.1 + 0.19 * k), (1.12, 0.06, 0.012), mat((236, 222, 196), "madera"), 0, (0.6, 0, 0))
    for x in (-5.45, -3.15):
        cubo((x, 5.88, 3.35), (0.07, 0.08, 1.45), oscura, 0.02)
    for z in (1.95, 4.78):
        cubo((-4.3, 5.88, z), (1.22, 0.08, 0.07), oscura, 0.02)
    sketch3d._cuadro("diploma", _diploma(), 1.1, 3.55, 1.65, oro, giro=0.05)
    sketch3d._cuadro("consulta", _aviso(), 1.1, 2.15, 1.5, oscura, giro=-0.02)
    # escritorio con lámpara de latón, expedientes y mazo
    cubo((0.95, 4.15, 0.98), (1.35, 0.55, 0.06), caoba, 0.03)
    cubo((0.95, 4.1, 0.5), (1.25, 0.45, 0.46), oscura, 0.03)
    for sx in (-1, 1):
        cubo((0.95 + sx * 0.82, 3.64, 0.52), (0.32, 0.02, 0.34), caoba, 0.02)
        esfera((0.95 + sx * 0.82, 3.6, 0.6), 0.035, oro, 12)
    cilindro((1.85, 4.1, 1.07), 0.17, 0.06, oro, redondo=0.3)
    cilindro((1.85, 4.1, 1.35), 0.025, 0.55, oro, redondo=0)
    p = cilindro((1.85, 3.95, 1.68), 0.15, 0.62, mat((30, 120, 82), "luz", 0.2, 0.5), (0, math.pi / 2, 0), 0.4)
    p.scale.x = 0.11
    s["lampara"] = sketch3d._punto_de_luz((1.85, 3.7, 1.6), 60, (1.0, 0.80, 0.5), 0.2)
    for k in range(9):
        cubo((0.15 + 0.03 * math.sin(k * 5), 4.1, 1.08 + 0.055 * k), (0.32, 0.24, 0.026), mat(((222, 178, 110), (250, 240, 214), (206, 150, 90))[k % 3], "papel"), 0, (0, 0, 0.18 * math.sin(k * 3)))
    # sillón de cuero con botones
    cubo((-3.9, 3.9, 0.55), (0.85, 0.7, 0.32), cuero, 0.2)
    cubo((-3.9, 4.5, 1.35), (0.85, 0.24, 0.95), cuero, 0.22)
    for sx in (-1, 1):
        cubo((-3.9 + sx * 0.86, 3.95, 0.85), (0.2, 0.7, 0.36), cuero, 0.18)
        for k in range(3):
            esfera((-3.9 + sx * 0.32, 4.24, 1.1 + 0.36 * k), 0.035, oro, 12)
    # la balanza de la justicia, cargada para el lado del dinero
    x, y = 4.1, 4.6
    cilindro((x, y, 0.45), 0.34, 0.9, caoba, redondo=0.15)
    cilindro((x, y, 0.95), 0.2, 0.08, oro, redondo=0.3)
    cilindro((x, y, 1.6), 0.035, 1.3, oro, redondo=0)
    esfera((x, y, 2.28), 0.07, oro, 20)
    T.tubo(cilindro((0, 0, 0), 0.025, 1, oro, redondo=0, lados=12), (x - 0.6, y, 2.02), (x + 0.6, y, 2.34))
    for sx, z in ((-1, 2.02), (1, 2.34)):
        for g in (-0.2, 0.2):
            T.tubo(cilindro((0, 0, 0), 0.008, 1, oro, redondo=0, lados=8), (x + sx * 0.6, y, z), (x + sx * 0.6 + g, y, z - 0.6))
        esfera((x + sx * 0.6, y, z - 0.6), (0.25, 0.25, 0.05), oro, 24)
    for k in range(7):
        cilindro((x - 0.6 + 0.05 * math.sin(k * 4), y, 1.47 + 0.045 * k), 0.13, 0.04, oro, redondo=0.2, lados=24)
    for nombre in ("cobranza", "hogar"):
        s[nombre] = T.vacio(nombre)
    T._COL[0] = None
    S["cobranza"] = s


def tomos():
    """Lo que hace de banquito en el despacho: dos libros de leyes gordos."""
    def hacer():
        for z, alto, w, color, giro in ((0.24, 0.24, 0.92, (122, 28, 34), 0.05), (0.74, 0.25, 0.86, (30, 66, 96), -0.04)):
            m = T.mat(color, "tela")
            T.cubo((0, 0, z), (w * 0.96, 0.56, alto - 0.05), T.mat((244, 234, 206), "papel"), 0, (0, 0, giro))
            for dz in (-1, 1):
                T.cubo((0, 0, z + dz * (alto - 0.025)), (w, 0.62, 0.027), m, 0.012, (0, 0, giro))
            T.cubo((0, -0.6, z), (w, 0.03, alto), m, 0.02, (0, 0, giro))
            T.texto("LEYES" if z < 0.5 else "MÁS LEYES", (0, -0.64, z), 0.27, T.mat((226, 176, 70), "metal"), 0.008)
    return T._grupo("banco", hacer)["raiz"]
