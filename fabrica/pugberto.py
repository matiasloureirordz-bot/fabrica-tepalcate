"""El Lic. Pugberto (pug abogado) y don Terco (chimpancé, su cliente) en 3D.

Regresan el mismo diccionario de piezas que hacer_cochi, así que se mueven con mover_cochi sin cambiar nada: por dentro,
Pugberto ocupa el papel "tepalcate" (el protagonista). Para regresar a Tepalcate: ajustes.yaml, protagonista: tepalcate.

La cara va colgada de "cabeza", una pieza vacía más arriba y más chica: ahí caben el cuello, el traje y las piernas."""
import math
import random
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

T = None                                   # el motor 3D (tresd.py) se pone aquí solo
ALTO, CHICO = 0.84, 0.76                   # cuánto sube la cabeza y de qué tamaño queda
LEON, CREMA, NEGRO = (206, 168, 126), (234, 210, 176), (46, 38, 38)


# ------------------------------------------------------------------ piel de una sola pieza
def _une(partes, color, arruga=None, fino=0.03, vueltas=5):
    """Une las bolas en una sola pieza lisa. `color(p)` = color de cada punto; `arruga(p)` = qué tan hundido va (0 a 1)."""
    deps = bpy.context.evaluated_depsgraph_get()
    puntos, caras = [], []
    for o in partes:
        m = bpy.data.meshes.new_from_object(o.evaluated_get(deps))
        m.transform(T._mundo(o))
        n = len(puntos)
        puntos += [v.co.copy() for v in m.vertices]
        caras += [tuple(i + n for i in p.vertices) for p in m.polygons]
        bpy.data.meshes.remove(m)
        bpy.data.objects.remove(o)
    m = bpy.data.meshes.new("piel")
    m.from_pydata(puntos, [], caras)
    o = bpy.data.objects.new("piel", m)
    bpy.context.scene.collection.objects.link(o)
    a = o.modifiers.new("une", "REMESH")
    a.mode, a.voxel_size = "VOXEL", fino
    a = o.modifiers.new("lisa", "SMOOTH")
    a.factor, a.iterations = 0.5, vueltas
    if arruga:
        a = o.modifiers.new("fina", "SUBSURF")
        a.levels = a.render_levels = 1
    lisa = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o)
    normales = [v.normal.copy() for v in lisa.vertices]
    tono = lisa.color_attributes.new("tono", "FLOAT_COLOR", "POINT")
    for v, n in zip(lisa.vertices, normales):
        h = arruga(v.co) if arruga else 0.0
        c = [k * (1 - 0.72 * max(0.0, h)) for k in color(v.co)]
        tono.data[v.index].color = (*c, 1)
        if h:
            v.co -= n * 0.055 * h
    lisa.materials.clear()
    lisa.update()
    o = bpy.data.objects.new("piel", lisa)
    bpy.context.scene.collection.objects.link(o)
    return T._alta(o, _pelaje())


def _pelaje():
    """Pelo corto: el color sale de la pieza y el relieve son pelitos peinados hacia abajo."""
    if "pelaje" in bpy.data.materials:
        return bpy.data.materials["pelaje"]
    m = bpy.data.materials.new("pelaje")
    m.use_nodes = True  # noqa
    nt = m.node_tree
    b, nuevo, liga = nt.nodes["Principled BSDF"], nt.nodes.new, nt.links.new
    coord, mapa, pelo, tono, mez, bump = (nuevo("ShaderNode" + x) for x in ("TexCoord", "Mapping", "TexNoise", "VertexColor", "MixRGB", "Bump"))
    tono.layer_name = "tono"
    mapa.inputs["Scale"].default_value = (46, 46, 9)
    pelo.inputs["Scale"].default_value, pelo.inputs["Detail"].default_value = 1.0, 3.0
    liga(coord.outputs["Object"], mapa.inputs["Vector"])
    liga(mapa.outputs["Vector"], pelo.inputs["Vector"])
    oscuro = nuevo("ShaderNodeVectorMath")
    oscuro.operation = "SCALE"
    oscuro.inputs["Scale"].default_value = 0.55
    claro = nuevo("ShaderNodeVectorMath")
    claro.operation = "SCALE"
    claro.inputs["Scale"].default_value = 1.4
    liga(tono.outputs["Color"], oscuro.inputs[0])
    liga(tono.outputs["Color"], claro.inputs[0])
    liga(oscuro.outputs[0], mez.inputs["Color1"])
    liga(claro.outputs[0], mez.inputs["Color2"])
    liga(pelo.outputs["Fac"], mez.inputs["Fac"])
    liga(mez.outputs["Color"], b.inputs["Base Color"])
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.55, 0.02
    liga(pelo.outputs["Fac"], bump.inputs["Height"])
    liga(bump.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.75
    b.inputs["Sheen Weight"].default_value = 0.35
    b.inputs["Sheen Roughness"].default_value = 0.4
    return m


def _mezcla(a, b, u):
    u = T.suave(u)
    return [x + (y - x) * u for x, y in zip(a, b)]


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
        brillo.inputs["Roughness"].default_value, fr.inputs["IOR"].default_value = 0.03, 1.12
        nt.links.new(fr.outputs[0], mez.inputs[0])
        nt.links.new(claro.outputs[0], mez.inputs[1])
        nt.links.new(brillo.outputs[0], mez.inputs[2])
        nt.links.new(mez.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    return bpy.data.materials["mica"]


# ------------------------------------------------------------------ cuerpo de persona chaparrita
PERFIL = ((0.36, 0.60, 0.47), (0.55, 0.70, 0.58), (0.75, 0.735, 0.60), (0.95, 0.72, 0.54), (1.12, 0.66, 0.46), (1.25, 0.46, 0.36), (1.36, 0.30, 0.27))


def _torso(a, z, s=0.0):
    """Punto de la ropa: `a` = grados desde el frente, `z` = altura, `s` = qué tanto sale."""
    for (z0, x0, y0), (z1, x1, y1) in zip(PERFIL, PERFIL[1:]):
        if z <= z1:
            break
    u = T.suave((z - z0) / (z1 - z0)) if z > z0 else 0.0
    rx, ry = T.lerp(x0, x1, u) + s, T.lerp(y0, y1, u) + s
    a = math.radians(a)
    q = lambda v: math.copysign(abs(v) ** 0.86, v)
    return Vector((rx * q(math.sin(a)), -ry * q(math.cos(a)), z))


def _tela(izq, der, zs, m, s=0.02, n=10, grueso=0.02):
    """Una pieza de tela pegada al torso, entre dos orillas que cambian con la altura."""
    from . import sketch3d
    pts = [_torso(T.lerp(izq(z), der(z), k / (n - 1)), z, s) for z in zs for k in range(n)]
    return sketch3d._malla("tela", pts, n, m, grueso)


def _alturas(a, b, n=12):
    return [T.lerp(a, b, k / (n - 1)) for k in range(n)]


def _cuerpo(C, tela, pantalon, zapato, piel_, manga, puno=None, unas=NEGRO):
    """Torso, piernas, brazos y patas. Los brazos los mueve mover_cochi."""
    from . import sketch3d
    n = 48
    C["cuerpo"] = sketch3d._malla("saco", [_torso(360 * k / (n - 1), z) for z in _alturas(0.34, 1.36, 26) for k in range(n)], n, tela, 0.03)
    for sx in (-1, 1):
        T.cilindro((sx * 0.29, 0, 0.27), 0.25, 0.46, pantalon, redondo=0.25)
        T.esfera((sx * 0.3, -0.13, 0.09), (0.2, 0.36, 0.13), zapato, 32)
        h = T.esfera((sx * 0.66, -0.06, 1.08), 1.0, manga, 32)                   # hombro redondo
        h.data.transform(Matrix.Scale(0.162, 4))
    corta = puno is None                       # manga corta: el antebrazo es de pelo
    for lado in ("i", "d"):
        C[f"brazo1{lado}"] = T.cilindro((0, 0, 0), 0.155, 1, manga, redondo=0)
        C[f"brazo2{lado}"] = T.cilindro((0, 0, 0), 0.11 if corta else 0.14, 1, T.mat(piel_, "tela") if corta else manga, redondo=0)
        C[f"codo{lado}"] = T.esfera((0, 0, 0), 0.156 if not corta else 0.125, T.mat(piel_, "tela") if corta else manga, 24)
        if puno:
            p = T.cilindro((0, 0, 0.36), 0.145, 0.13, puno, redondo=0.2)
            p.parent = C[f"brazo2{lado}"]
        m = C[f"mano{lado}"] = T.vacio("mano")
        base = T.mat(piel_, "tela")
        dedos = [T.esfera((0, 0, 0), (0.15, 0.17, 0.14), base, 24)]
        for k in range(4):
            x = -0.105 + 0.07 * k
            y = -0.13 - 0.03 * (1 - abs(k - 1.5) / 1.5)
            dedos.append(T.esfera((x, y, -0.035), (0.05, 0.085, 0.06), base, 16))
            dedos.append(T.esfera((x, y - 0.075, -0.045), (0.02, 0.035, 0.022), T.mat(unas, "liso", 0.25), 12))
        for d in dedos:
            d.parent = m


def _cara(C, cab, ojo_color, parpado, tinta, pestana=None):
    """Ojos, párpados y cejas en los lugares que usa mover_cochi."""
    mat, esfera = T.mat, T.esfera
    for sx in (-1, 1):
        C[f"ojo{sx}"] = esfera((sx * 0.48, -0.86, 1.27), (0.25, 0.13, 0.25), mat((250, 244, 234), "liso", 0.12))
        pu = C[f"pupila{sx}"] = esfera((0, 0, 0), (0.1, 0.05, 0.1), mat((10, 7, 6), "liso", 0.08), 24)
        iris = esfera((0, 0.34, 0), (1.85, 0.8, 1.85), mat(ojo_color, "liso", 0.12), 32)
        iris.parent = pu
        C[f"brillo{sx}"] = esfera((0, 0, 0), 0.036, mat((255, 255, 255), "luz", 0.3, 1.6), 12)
        C[f"parpado{sx}"] = esfera((0, 0, 0), (0.275, 0.15, 0.2), parpado, 32)
        pa = []
        for k in range(11):
            a = math.radians(20 + 140 * k / 10)
            dx, dz = 0.19 * math.cos(a), 0.13 * math.sin(a) - 0.06
            pa.append((sx * 0.48 + dx, -0.885 - 0.15 * math.sqrt(max(0, 1 - (dx / 0.275) ** 2 - (dz / 0.28) ** 2)), 1.27 + dz))
        C[f"arco{sx}"] = [_trazo(pa, 0.02, tinta)]


def _cabeza(C):
    cab = C["cabeza"] = T.vacio("cabeza")
    cab.location, cab.scale = (0, 0, ALTO), (CHICO,) * 3
    return cab


def _comunes(C, cab, antes):
    """Lo que falta para que funcionen los chistes del motor; al final todo queda colgado de la cabeza."""
    C["gota"] = T.esfera((0.95, -0.5, 1.75), (0.08, 0.08, 0.13), T.mat((120, 200, 255), "liso", 0.1), 16)
    C["vapor"] = [T.esfera(T.LEJOS, 0.1, T.mat((250, 250, 252), "liso", 0.9), 16) for _ in range(16)]
    T.hijos(cab, antes)


def _nuevo(nombre, quien):
    antes = set(bpy.context.scene.objects)
    raiz = T.vacio(nombre)
    antes.add(raiz)
    # hombro, cuánto suben las manos y por dónde sale la polilla: mover_cochi los lee de aquí
    return {"raiz": raiz, "quien": quien, "hombro": (0.66, -0.06, 1.08), "estira": 1.38, "salida": (0.34, -0.55, 1.0), "centro": 1.36}, antes


# ------------------------------------------------------------------ Lic. Pugberto
def _surcos_pug(p):
    """Las arrugas de la frente: dos arcos sobre las cejas, el rombo del centro y el pliegue sobre la nariz."""
    if p.y > -0.25 or p.z < 1.3:
        return 0.0
    x, z, h = abs(p.x), p.z, 0.0
    lineas = (
        (z - (1.60 + 0.16 * math.cos(min(3.1, abs(x - 0.42) * 4.6))), 0.0, 0.82, 1.0),        # pliegue de la ceja
        (z - (1.76 + 0.13 * math.cos(min(3.1, abs(x - 0.36) * 4.2))), 0.05, 0.72, 0.8),
        (z - (1.93 + 0.08 * math.cos(min(3.1, abs(x - 0.26) * 4.5))), 0.08, 0.5, 0.55),
        ((x - 0.075 - 0.10 * T.clamp((z - 1.42) / 0.3)) * 1.0, -9, 9, 0.9 if 1.42 < z < 1.72 else 0.0),
        ((x - 0.02) * 1.0, -9, 9, 0.6 if 1.72 < z < 1.98 else 0.0),
    )
    for d, x0, x1, fuerza in lineas:
        if x0 <= x <= x1:
            orilla = min(1.0, (x1 - x) / 0.12, 1.0 if x0 <= 0 else (x - x0) / 0.06 + 0.2)
            h = max(h, fuerza * orilla * math.exp(-(d / 0.028) ** 2))
    return h


def _color_pug(p):
    leon, crema, negro = (T.rgb(c) for c in (LEON, CREMA, NEGRO))
    x, y, z = abs(p.x), p.y, p.z
    c = _mezcla(leon, crema, (1.0 - z) / 0.35 if y > -0.5 or x > 0.55 else 0)
    frente = T.clamp((-0.30 - y) / 0.25)
    hocico = math.sqrt((x / 0.60) ** 2 + ((z - 0.90) / 0.42) ** 2)                 # antifaz: hocico y alrededor de los ojos
    ojos = math.sqrt(((x - 0.46) / 0.37) ** 2 + ((z - 1.25) / 0.33) ** 2)
    d = min(hocico, ojos)
    return _mezcla(c, negro, frente * T.clamp((1.14 - d) / 0.24))


def hacer():
    """El Lic. Pugberto: traje azul marino, corbata dorada, lentes dorados y todas las arrugas de la frente."""
    mat, esfera, cubo = T.mat, T.esfera, T.cubo
    C, antes = _nuevo("cochi", "tepalcate")
    raiz, tinta = C["raiz"], mat((20, 15, 15), "liso", 0.35)
    oro, seda = mat((226, 176, 70), "metal"), mat((206, 154, 62), "liso", 0.32)
    cab = _cabeza(C)
    antes_cab = set(bpy.context.scene.objects)
    b = mat(LEON, "liso", 0.8)
    partes = [esfera((0, 0.05, 1.44), (0.90, 0.84, 0.72), b, 48), esfera((0, -0.72, 0.95), (0.47, 0.42, 0.32), b), esfera((0, -0.74, 0.68), (0.27, 0.27, 0.17), b),
              esfera((0, 0.02, 0.76), (0.72, 0.62, 0.30), b), esfera((0, -0.80, 1.40), (0.21, 0.17, 0.10), b)]
    for sx in (-1, 1):
        partes += [esfera((sx * 0.48, -0.47, 1.30), (0.38, 0.37, 0.36), b), esfera((sx * 0.25, -0.85, 0.87), (0.29, 0.29, 0.29), b),
                   esfera((sx * 0.52, -0.22, 1.02), (0.43, 0.50, 0.42), b), esfera((sx * 0.36, -0.52, 1.68), (0.30, 0.22, 0.13), b)]
    _une(partes, _color_pug, _surcos_pug)
    # nariz con hoyitos y la línea que baja a la boca
    nariz = mat((16, 13, 14), "liso", 0.22)
    esfera((0, -1.12, 1.17), (0.155, 0.10, 0.10), nariz, 32)
    for sx in (-1, 1):
        esfera((sx * 0.085, -1.15, 1.15), (0.075, 0.08, 0.075), nariz, 24)
        esfera((sx * 0.08, -1.222, 1.14), (0.026, 0.016, 0.02), mat((0, 0, 0), "liso", 0.9), 12)
        _trazo([(0, -1.14, 1.08), (0, -1.165, 0.98), (sx * 0.06, -1.165, 0.88), (sx * 0.2, -1.15, 0.80), (sx * 0.36, -1.07, 0.76), (sx * 0.44, -0.97, 0.70)], 0.013, tinta)
        for k in range(5):                                                      # puntitos de los bigotes
            esfera((sx * (0.24 + 0.055 * (k % 3)), -1.135 + 0.02 * (k % 3), 0.98 - 0.055 * (k // 3) - 0.01 * k), 0.012, tinta, 8)
    # orejas negras dobladas
    from . import sketch3d
    for sx in (-1, 1):
        filas = (((0.38, -0.30, 2.00), (0.60, -0.12, 2.07), (0.80, 0.16, 1.93)),
                 ((0.50, -0.46, 2.00), (0.76, -0.26, 2.10), (0.97, 0.06, 1.90)),
                 ((0.62, -0.60, 1.86), (0.90, -0.40, 1.94), (1.08, -0.10, 1.76)),
                 ((0.74, -0.68, 1.68), (0.96, -0.52, 1.72), (1.08, -0.28, 1.60)),
                 ((0.95, -0.71, 1.42), (0.97, -0.69, 1.40), (0.99, -0.66, 1.42)))
        o = sketch3d._malla("oreja", [Vector((sx * x, y, z)) for f in filas for x, y, z in f], 3, mat((40, 33, 34), "tela"), 0.07)
        s = o.modifiers.new("lisa", "SUBSURF")
        s.levels = s.render_levels = 3
        ceja = esfera((0, 0, 0), (0.055, 0.20, 0.25), mat((92, 68, 52), "tela"), 24)      # la ceja es un pliegue más
        C[f"ceja{sx}"] = ceja
        # lentes de rectángulo redondeado
        aro = [(0.30 * math.copysign(abs(math.cos(a)) ** 0.62, math.cos(a)), 0, 0.205 * math.copysign(abs(math.sin(a)) ** 0.62, math.sin(a)) - 0.03) for a in (2 * math.pi * k / 48 for k in range(48))]
        C[f"aro{sx}"] = _trazo(aro, 0.017, oro, True)
        mica = esfera((0, 0, -0.03), (0.29, 0.006, 0.195), _mica(), 32)
        pata = _trazo([(sx * 0.30, 0, 0.03), (sx * 0.40, 0.04, 0.04), (sx * 0.47, 0.45, 0.06), (sx * 0.46, 0.8, 0.02)], 0.015, oro)
        mica.parent = pata.parent = C[f"aro{sx}"]
    _cara(C, cab, (92, 52, 26), mat((158, 118, 86), "tela"), tinta)
    C["puente"] = _trazo([(-0.18, 0, 0.0), (-0.09, -0.03, 0.05), (0, -0.045, 0.065), (0.09, -0.03, 0.05), (0.18, 0, 0.0)], 0.017, oro)
    C["boca"] = esfera((0, -1.045, 0.71), (0.16, 0.06, 0.03), mat((92, 18, 26), "liso", 0.4), 24)
    C["lengua"] = esfera((0, -1.085, 0.67), (0.09, 0.035, 0.035), mat((232, 104, 112), "liso", 0.3), 16)
    _comunes(C, cab, antes_cab | {raiz})
    # traje
    azul, sombra, camisa = mat((34, 46, 84), "tela"), mat((24, 33, 62), "tela"), mat((246, 246, 250), "liso", 0.6)
    _cuerpo(C, azul, sombra, mat((22, 17, 16), "liso", 0.2), LEON, azul, camisa)
    v = lambda z: 34 * T.clamp((z - 0.72) / 0.5) ** 0.8                          # abertura del saco
    _tela(lambda z: -v(z) - 2, v, _alturas(0.72, 1.33), camisa, 0.03, 16)
    for sx in (-1, 1):
        muesca = lambda z: 17 * T.suave((z - 0.76) / 0.2) - (9 if 1.075 < z < 1.105 else 0)
        _tela(lambda z: sx * (v(z) - 2), lambda z: sx * (v(z) + muesca(z)), _alturas(0.73, 1.30, 26), sombra, 0.055, 8, 0.028)
        cuello = [Vector((sx * x, y, z)) for x, y, z in ((0.03, -0.42, 1.31), (0.15, -0.40, 1.40), (0.30, -0.22, 1.43), (0.09, -0.56, 1.20), (0.25, -0.50, 1.24), (0.37, -0.30, 1.34))]
        o = sketch3d._malla("cuello", cuello, 3, camisa, 0.03)
    T.cubo((0, -0.555, 1.235), (0.075, 0.055, 0.065), seda, 0.03, (0.25, 0, 0))                       # nudo
    ancho = lambda z: 0.055 + 0.075 * T.clamp((1.2 - z) / 0.36) if z > 0.80 else 0.13 * T.clamp((z - 0.66) / 0.14)
    pts = [_torso(0, z, 0.085) + Vector((k * ancho(z), 0.02 * abs(k), 0)) for z in _alturas(1.2, 0.665, 16) for k in (-1, -0.5, 0, 0.5, 1)]
    sketch3d._malla("corbata", pts, 5, seda, 0.03)
    T.cubo(_torso(0, 0.93, 0.12), (0.115, 0.012, 0.014), oro, 0.006)                                    # pisacorbata
    for z in (0.60, 0.45):
        p = _torso(3, z, 0.035)
        T.cilindro(p, 0.036, 0.03, mat((16, 18, 30), "liso", 0.3), (math.pi / 2, 0, 0), 0.4, 20)
    _trazo([_torso(1.5 + 9 * T.clamp((0.52 - z) / 0.2) ** 2, z, 0.022) for z in _alturas(0.70, 0.345)], 0.009, tinta)      # orilla del saco
    for sx in (-1, 1):                                                                                   # bolsas de abajo
        _tela(lambda z: sx * 32, lambda z: sx * 60, _alturas(0.52, 0.58, 3), sombra, 0.03, 6)
    _tela(lambda z: 43, lambda z: 62, _alturas(0.95, 0.985, 3), sombra, 0.03, 5)
    for k, (a, alto) in enumerate(((48, 0.09), (54, 0.13), (60, 0.08))):                                 # pañuelo dorado
        q = T.cono(_torso(a, 0.98 + alto / 2, 0.03), 0.055, alto, seda, (0, (k - 1) * 0.35, 0), 0.05)
        q.scale = (1, 0.4, 1)
    p = _torso(-34, 1.12, 0.10)                                                                            # pin: la balanza
    for dx, dz, w, h in ((0, 0.05, 0.05, 0.01), (0, 0, 0.01, 0.055), (0, -0.05, 0.03, 0.01)):
        cubo((p.x + dx, p.y, p.z + dz), (w, 0.012, h), oro, 0.004)
    T.hijos(raiz, antes)
    return C


# ------------------------------------------------------------------ don Terco
PELO, CARA, CANAS = (62, 42, 32), (196, 142, 108), (206, 196, 184)


def _surcos_terco(p):
    """Ceño fruncido, ojeras y las arrugas del hocico."""
    if p.y > -0.4:
        return 0.0
    x, z, h = abs(p.x), p.z, 0.0
    for d, dentro, fuerza in ((z - (1.70 + 0.03 * math.cos(x * 9)), x < 0.62, 0.6), (z - (1.60 - 0.05 * math.cos(x * 5)), x < 0.3, 0.8), (x - 0.085, 1.5 < z < 1.72, 0.8),
                              (z - (0.98 - 0.35 * x), 0.52 > x > 0.26 and p.y < -0.6, 0.5), (z - (1.06 - 0.3 * x), 0.56 > x > 0.24 and p.y < -0.6, 0.45),
                              (z - (0.50 + 0.3 * x * x), x < 0.3, 0.35)):
        if dentro:
            h = max(h, fuerza * math.exp(-(d / 0.024) ** 2))
    return h


def _color_terco(p):
    pelo, cara, canas = (T.rgb(c) for c in (PELO, CARA, CANAS))
    x, y, z = abs(p.x), p.y, p.z
    frente = T.clamp((-0.25 - y) / 0.2)
    ojos = math.sqrt(((x - 0.36) / 0.46) ** 2 + ((z - 1.36) / 0.40) ** 2)
    hocico = math.sqrt((x / 0.56) ** 2 + ((z - 0.86) / 0.40) ** 2)
    c = _mezcla(pelo, canas, 0.8 * T.clamp((0.62 - z) / 0.14) * T.clamp((0.52 - x) / 0.2) * frente)
    return _mezcla(c, cara, frente * T.clamp((1.12 - min(ojos, hocico)) / 0.14))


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
    C, antes = _nuevo("terco", "terco")
    raiz, tinta, oro, camisa = C["raiz"], mat((26, 16, 12), "liso", 0.4), mat((230, 180, 70), "metal"), _hawaiana()
    cab = _cabeza(C)
    antes_cab = set(bpy.context.scene.objects)
    b, piel, oscuro = mat(PELO, "liso", 0.8), mat(CARA, "liso", 0.6), mat((150, 92, 70), "liso", 0.7)
    partes = [esfera((0, 0.05, 1.46), (0.86, 0.82, 0.80), b, 48), esfera((0, -0.70, 0.84), (0.50, 0.42, 0.36), b), esfera((0, -0.86, 0.66), (0.42, 0.24, 0.15), b),
              esfera((0, 0.0, 0.70), (0.66, 0.60, 0.32), b), esfera((0, -0.76, 1.14), (0.24, 0.24, 0.2), b), esfera((0, -0.60, 0.52), (0.34, 0.30, 0.14), b)]
    for sx in (-1, 1):
        partes += [esfera((sx * 0.46, -0.48, 1.28), (0.40, 0.37, 0.36), b), esfera((sx * 0.36, -0.64, 1.60), (0.38, 0.24, 0.13), b), esfera((sx * 0.50, -0.12, 0.98), (0.42, 0.5, 0.42), b)]
    _une(partes, _color_terco, _surcos_terco)
    for k in range(15):                                                          # copete despeinado
        u, fila = (k % 5) / 2 - 1, k // 5
        q = esfera((0.42 * u, -0.42 + 0.26 * fila, 2.17 - 0.10 * u * u - 0.03 * fila), (0.13, 0.10, 0.17), mat(PELO, "tela"), 20)
        q.rotation_euler = (0.75 - 0.5 * fila, 0.75 * u + 0.25 * math.sin(k * 5), 0)
    esfera((0, -1.0, 1.10), (0.16, 0.07, 0.09), oscuro, 24)
    for sx in (-1, 1):
        esfera((sx * 0.07, -1.062, 1.085), (0.045, 0.022, 0.034), mat((20, 8, 8), "liso", 0.9), 16)
        esfera((sx * 1.0, 0.0, 1.42), (0.30, 0.10, 0.36), piel, 32)
        esfera((sx * 1.02, -0.075, 1.42), (0.21, 0.05, 0.26), oscuro, 32)
        esfera((sx * 0.98, -0.09, 1.36), (0.12, 0.05, 0.15), piel, 24)
        C[f"ceja{sx}"] = esfera((0, 0, 0), (0.06, 0.18, 0.27), mat(PELO, "tela"), 24)
        C[f"aro{sx}"] = T.vacio("sin_lentes")
    _trazo([(0.40 * math.sin(a), -1.09 + 0.24 * math.sin(a) ** 2, 0.745 - 0.05 * math.sin(a) ** 2) for a in (-1.35 + 0.27 * k for k in range(11))], 0.012, tinta)
    _cara(C, cab, (120, 66, 26), mat((170, 118, 88), "liso", 0.6), tinta)
    C["puente"] = T.vacio("sin_puente")
    C["boca"] = esfera((0, -1.06, 0.735), (0.16, 0.06, 0.03), mat((92, 18, 26), "liso", 0.4), 24)
    C["lengua"] = esfera((0, -1.10, 0.695), (0.09, 0.035, 0.035), mat((232, 104, 112), "liso", 0.3), 16)
    _comunes(C, cab, antes_cab | {raiz})
    beige, pelo = mat((206, 180, 136), "tela"), mat(PELO, "tela")
    _cuerpo(C, camisa, beige, pelo, PELO, camisa, unas=(34, 26, 24))
    for sx in (-1, 1):
        for k in range(4):                                                       # dedos de los pies, que en él también agarran
            esfera((sx * 0.3 - 0.13 + 0.087 * k, -0.47, 0.06), (0.05, 0.10, 0.055), mat((74, 54, 44), "liso", 0.7), 16)
    v = lambda z: 26 * T.clamp((z - 0.80) / 0.45) ** 0.8
    _tela(lambda z: -v(z), v, _alturas(0.80, 1.33), pelo, 0.028, 14)
    for sx in (-1, 1):
        cuello = [Vector((sx * x, y, z)) for x, y, z in ((0.17, -0.42, 1.36), (0.27, -0.32, 1.43), (0.36, -0.12, 1.45), (0.24, -0.56, 1.10), (0.42, -0.50, 1.14), (0.50, -0.28, 1.27))]
        sketch3d._malla("cuello", cuello, 3, camisa, 0.035)
    cadena = [_torso(-34 + 68 * k / 24, 1.27 - 0.27 * math.sin(math.pi * k / 24), 0.07) for k in range(25)]
    for k, p in enumerate(cadena):
        T.toro(p, 0.026, 0.009, oro, (math.pi / 2 if k % 2 else 0.4, 0.3, 0))
    for z in (0.74, 0.58, 0.43):
        T.cilindro(_torso(2, z, 0.022), 0.03, 0.025, mat((250, 240, 220), "liso", 0.3), (math.pi / 2, 0, 0), 0.4, 20)
    T.hijos(raiz, antes)
    return C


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
