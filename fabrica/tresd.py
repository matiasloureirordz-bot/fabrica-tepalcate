"""Motor 3D (Blender): construye a Tepalcate, los escenarios y los objetos con
figuras simples y materiales con textura, y dibuja cada cuadro con cámara real,
zoom y fondo desenfocado. Usa el mismo plan del director que el motor 2D.

Uso:  python -m fabrica.tresd plan.json carpeta_cuadros [primer_cuadro ultimo_cuadro]
      python -m fabrica.tresd plan.json carpeta_cuadros 3/20      (la parte 3 de 20, para repartir entre máquinas)
Los cuadros que ya existen no se vuelven a dibujar (se puede retomar)."""
import json, math, os, sys, time
from pathlib import Path
import re
import bpy
from mathutils import Matrix, Vector
try:
    from . import acciones, acciones3d, ambiente3d, encuadre, lugares, pugberto, realista, sketch3d, tomas as tomas_mod, variedad
except ImportError:
    import acciones, acciones3d, ambiente3d, encuadre, lugares, pugberto, realista, sketch3d, tomas as tomas_mod, variedad
sketch3d.T = pugberto.T = sys.modules[__name__]        # el sketch y Pugberto usan los mismos materiales y figuras que este motor

RAIZ = Path(__file__).resolve().parent.parent
FUENTE = str(RAIZ / "fuentes" / "FredokaFabrica-Bold.ttf")
LEJOS = (0, 0, -60)                      # donde se guardan las cosas que no salen

# posición del director -> (x, profundidad, giro)
LUGARES = {
    "centro": (0, 0, 0), "izquierda": (-1.25, 0, 0.18), "derecha": (1.25, 0, -0.18),
    "cerca": (0, -2.9, 0), "lejos_izq": (-1.35, 2.5, 0.15), "lejos_der": (1.35, 2.5, -0.15),
    "asomado": (-1.15, -3.3, 0.55), "ticket": (-1.3, -2.9, 0.6),
}
POSES = {
    "abajo": ((95, 735), (805, 735), 0), "senalar_arriba": ((95, 735), (905, 330), 0),
    "senalar_abajo": ((95, 735), (900, 850), 0), "arriba": ((5, 345), (895, 345), 0),
    "cadera": ((180, 705), (720, 705), 1), "tapar_ojos": ((335, 470), (565, 470), 2),
    "calculadora": ((95, 735), (850, 585), 0), "pensar": ((95, 735), (585, 700), 2),
    "cargar": ((150, 250), (750, 250), 0), "pagar": ((95, 735), (870, 600), 0), "mostrar": ((95, 735), (905, 560), 0),
    "baston": ((10, 650), (720, 705), 0), "mostrar_baston": ((10, 650), (905, 530), 0),
}
AMBIENTE = {   # escenario: (color del cielo/ambiente, fuerza, luz principal, color de luz)
    "tienda": ((0.95, 0.88, 0.75), 0.30, 750, (1, 0.95, 0.85)), "banco": ((0.8, 0.86, 0.95), 0.32, 700, (0.95, 0.97, 1)),
    "casa": ((1, 0.84, 0.72), 0.28, 700, (1, 0.9, 0.78)), "calle": ((0.55, 0.78, 1), 0.55, 800, (1, 0.97, 0.88)),
    "oficina": ((0.3, 0.33, 0.5), 0.2, 650, (1, 0.93, 0.82)), "mercado": ((1, 0.9, 0.62), 0.4, 800, (1, 0.95, 0.8)),
    "noche": ((0.05, 0.07, 0.2), 0.25, 520, (1, 0.85, 0.6)), "empeno": ((0.85, 0.8, 0.9), 0.3, 700, (1, 0.94, 0.9)),
    "cobranza": ((1, 0.86, 0.76), 0.26, 640, (1, 0.91, 0.8)),
}
COLOR_LETRERO = {"tienda": (200, 40, 40), "banco": (24, 60, 120), "casa": (120, 70, 30), "calle": (30, 110, 70),
                 "oficina": (240, 190, 40), "mercado": (220, 60, 120), "noche": (240, 190, 40), "empeno": (110, 40, 130),
                 "cobranza": (196, 30, 70)}


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def suave(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def rebote(x):
    x = clamp(x)
    return 1 + 2.9 * (x - 1) ** 3 + 1.9 * (x - 1) ** 2


def lerp(a, b, x):
    return a + (b - a) * x


def azar(a, b):
    return ((a * 7919 + b * 104729 + 13) * 2654435761 % 4294967296) / 4294967296


def rgb(c):
    return tuple((v / 255) ** 2.2 for v in c)


# ------------------------------------------------------------------ materiales con textura
TEXTURAS = Path(__file__).resolve().parent.parent / "texturas"
_MATS = {}


def mat(color, tipo="liso", rough=0.5, fuerza=0.0):
    """Materiales: liso, barro, madera, tela, yeso, losa, metal, papel, carton, luz."""
    llave = (tuple(color), tipo, rough, fuerza)
    if llave in _MATS:
        return _MATS[llave]
    m = bpy.data.materials.new(tipo)
    m.use_nodes = True  # noqa
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    c = rgb(color) + (1,)
    b.inputs["Base Color"].default_value = c
    b.inputs["Roughness"].default_value = rough

    def nodo(clase, **props):
        n = nt.nodes.new(clase)
        for k, v in props.items():
            if k in n.inputs:
                n.inputs[k].default_value = v
            else:
                setattr(n, k, v)
        return n

    def relieve(altura, fuerza_r, dist=0.02):
        bp = nodo("ShaderNodeBump")
        bp.inputs["Strength"].default_value = fuerza_r
        bp.inputs["Distance"].default_value = dist
        nt.links.new(altura, bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])

    def tono(fac, bajo, alto):
        r = nodo("ShaderNodeMixRGB")
        r.inputs["Color1"].default_value = tuple(v * bajo for v in c[:3]) + (1,)
        r.inputs["Color2"].default_value = tuple(min(1, v * alto) for v in c[:3]) + (1,)
        nt.links.new(fac, r.inputs["Fac"])
        nt.links.new(r.outputs["Color"], b.inputs["Base Color"])

    coord = nodo("ShaderNodeTexCoord")

    def foto(tam):
        """Textura fotografiada (Poly Haven, CC0) en grises, pegada por los tres lados de la pieza. `tam` = metros que cubre."""
        im = nodo("ShaderNodeTexImage", projection="BOX", projection_blend=0.2)
        im.image = bpy.data.images.load(str(TEXTURAS / f"{tipo}.jpg"), check_existing=True)
        im.image.colorspace_settings.name = "Non-Color"
        mp = nodo("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / tam,) * 3
        nt.links.new(coord.outputs["Object"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], im.inputs["Vector"])
        return im.outputs["Color"]

    if tipo == "barro":                       # barro pintado: poros, manchas y brillo de esmalte
        n2 = nodo("ShaderNodeTexNoise", Scale=2.2, Detail=3.0)
        nt.links.new(coord.outputs["Object"], n2.inputs["Vector"])
        relieve(foto(1.6), 0.3, 0.02)
        tono(n2.outputs["Fac"], 0.72, 1.22)
        b.inputs["Roughness"].default_value = 0.42
        if "Coat Weight" in b.inputs:
            b.inputs["Coat Weight"].default_value = 0.35
            b.inputs["Coat Roughness"].default_value = 0.25
    elif tipo == "madera":
        veta = foto(2.4)
        tono(veta, 0.5, 1.45)
        relieve(veta, 0.25, 0.01)
        b.inputs["Roughness"].default_value = 0.5
    elif tipo == "tela":
        hilo = foto(1.1)
        tono(hilo, 0.65, 1.3)
        relieve(hilo, 0.6, 0.012)
        b.inputs["Roughness"].default_value = 0.95
    elif tipo == "yeso":
        muro = foto(3.2)
        tono(muro, 0.82, 1.14)
        relieve(muro, 0.35, 0.015)
        b.inputs["Roughness"].default_value = 0.9
    elif tipo in ("papel", "carton"):
        n1 = nodo("ShaderNodeTexNoise", Scale={"papel": 45.0, "carton": 25.0}[tipo], Detail=6.0)
        nt.links.new(coord.outputs["Object"], n1.inputs["Vector"])
        relieve(n1.outputs["Fac"], {"papel": 0.12, "carton": 0.3}[tipo])
        tono(n1.outputs["Fac"], 0.86, 1.08)
        b.inputs["Roughness"].default_value = 0.9
    elif tipo == "losa":                      # piso de losetas con junta
        lad = nodo("ShaderNodeTexBrick", offset=0.0)
        lad.inputs["Scale"].default_value = 1.0
        lad.inputs["Color1"].default_value = c
        lad.inputs["Color2"].default_value = tuple(v * 0.8 for v in c[:3]) + (1,)
        lad.inputs["Mortar"].default_value = tuple(v * 0.35 for v in c[:3]) + (1,)
        lad.inputs["Mortar Size"].default_value = 0.025
        lad.inputs["Brick Width"].default_value = 1.4
        lad.inputs["Row Height"].default_value = 1.4
        nt.links.new(coord.outputs["Object"], lad.inputs["Vector"])
        mz = nodo("ShaderNodeMixRGB", blend_type="OVERLAY")
        mz.inputs["Fac"].default_value = 0.5
        nt.links.new(lad.outputs["Color"], mz.inputs["Color1"])
        nt.links.new(foto(2.8), mz.inputs["Color2"])
        nt.links.new(mz.outputs["Color"], b.inputs["Base Color"])
        relieve(lad.outputs["Fac"], -0.6, 0.03)
        b.inputs["Roughness"].default_value = 0.5
    elif tipo == "metal":
        b.inputs["Metallic"].default_value = 1.0
        b.inputs["Roughness"].default_value = 0.28
        n1 = nodo("ShaderNodeTexNoise", Scale=30.0, Detail=4.0)
        nt.links.new(coord.outputs["Object"], n1.inputs["Vector"])
        relieve(n1.outputs["Fac"], 0.08)
    elif tipo == "luz":
        b.inputs["Emission Color"].default_value = c
        b.inputs["Emission Strength"].default_value = fuerza
    _MATS[llave] = m
    return m


TINTA = (40, 20, 10)

# ------------------------------------------------------------------ figuras
_COL = [None]


def _alta(o, m=None, suave_=True):
    if m is not None:
        o.data.materials.append(m)
    if suave_ and hasattr(o.data, "polygons"):
        o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    if _COL[0] is not None:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        _COL[0].objects.link(o)
    return o


def _mundo(o):
    """Dónde está la pieza en este momento. `matrix_world` se queda en el cuadro anterior hasta que Blender revisa la escena."""
    m = o.matrix_basis
    return _mundo(o.parent) @ o.matrix_parent_inverse @ m if o.parent else m.copy()


_MOLDES = {}


def _de_molde(clave, crear, loc, rot, escala=(1, 1, 1), mover=(0, 0, 0)):
    """Una pieza nueva copiada de su molde. Crear cada pieza desde cero obliga a Blender a revisar toda la escena
    y con cientos de piezas eso tardaba medio minuto."""
    if clave not in _MOLDES:
        crear()
        o = bpy.context.object
        _MOLDES[clave] = o.data.copy()
        bpy.data.objects.remove(o)
    malla = _MOLDES[clave].copy()
    malla.transform(Matrix.Translation(mover) @ Matrix.Diagonal((*escala, 1)))
    o = bpy.data.objects.new(clave[0], malla)
    o.location, o.rotation_euler = loc, rot
    if _COL[0] is None:
        bpy.context.scene.collection.objects.link(o)
    return o


def esfera(loc, esc, m, seg=40):
    o = _de_molde(("Sphere", seg), lambda: bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2), loc, (0, 0, 0))
    o.scale = esc if isinstance(esc, (tuple, list)) else (esc, esc, esc)
    return _alta(o, m)


def cubo(loc, esc, m, redondo=0.04, rot=(0, 0, 0), pivote=False):
    o = _de_molde(("Cube",), bpy.ops.mesh.primitive_cube_add, (0, 0, 0) if pivote else loc, rot, esc, loc if pivote else (0, 0, 0))
    if redondo:
        md = o.modifiers.new("b", "BEVEL")
        md.width = redondo
        md.segments = 3
        md.harden_normals = True
    return _alta(o, m, bool(redondo))


def cilindro(loc, r, h, m, rot=(0, 0, 0), redondo=0.3, lados=40):
    o = _de_molde(("Cylinder", lados), lambda: bpy.ops.mesh.primitive_cylinder_add(radius=1, depth=1, vertices=lados), loc, rot, (r, r, h))
    if redondo:
        md = o.modifiers.new("b", "BEVEL")
        md.width = min(r, h) * redondo
        md.segments = 4
    return _alta(o, m)


def cono(loc, r, h, m, rot=(0, 0, 0), punta=0.15):
    return _alta(_de_molde(("Cone", punta), lambda: bpy.ops.mesh.primitive_cone_add(radius1=1, radius2=punta, depth=1, vertices=32),
                           loc, rot, (r, r, h)), m)


def toro(loc, R, r, m, rot=(0, 0, 0)):
    return _alta(_de_molde(("Torus", R, r), lambda: bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r), loc, rot), m)


def plano(loc, tam, m, rot=(0, 0, 0)):
    return _alta(_de_molde(("Plane",), lambda: bpy.ops.mesh.primitive_plane_add(size=1), loc, rot, (tam[0], tam[1], 1)), m, False)


def vacio(nombre):
    o = bpy.data.objects.new(nombre, None)
    (_COL[0] or bpy.context.scene.collection).objects.link(o)
    return o


_FUENTE = [None]


def texto(cuerpo, loc, tam, m, grosor=0.06, alinear="CENTER", rot=(math.pi / 2, 0, 0)):
    """Letras 3D con la fuente de la fábrica, de pie y mirando a la cámara."""
    if _FUENTE[0] is None:
        _FUENTE[0] = bpy.data.fonts.load(FUENTE)
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body = cuerpo
    cu.font = _FUENTE[0]
    cu.align_x = alinear
    cu.align_y = "CENTER"
    cu.size = tam
    cu.extrude = grosor
    cu.bevel_depth = 0.012
    cu.materials.append(m)
    o = bpy.data.objects.new("txt", cu)
    o.location = loc
    o.rotation_euler = rot
    (_COL[0] or bpy.context.scene.collection).objects.link(o)
    return o


def tubo(o, a, b):
    """Coloca un cilindro de largo 1 entre dos puntos (para brazos y grietas)."""
    a, b = Vector(a), Vector(b)
    o.location = (a + b) / 2
    o.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
    o.scale = (1, 1, max(0.01, (b - a).length))


def coleccion(nombre):
    c = bpy.data.collections.new(nombre)
    bpy.context.scene.collection.children.link(c)
    _COL[0] = c
    return c


def hijos(raiz, antes):
    for o in bpy.context.scene.objects:
        if o not in antes and o.parent is None and o is not raiz:
            o.parent = raiz


# ------------------------------------------------------------------ Tepalcate
PROTAGONISTA = ["tepalcate"]               # quién hace el papel principal (lo dice el plan)
CLIENTE, SALA = ["terco"], ["despacho"]    # con quién platica Pugberto y en qué lugar (variedad.py)


def hacer_cochi(quien="tepalcate"):
    """Tepalcate, o alguien de su familia: el mismo molde con otro barro, otro pelo y otra ropa."""
    if quien == "terco":
        from . import clientes
        return clientes.hacer(CLIENTE[0])
    if quien == "tepalcate" and PROTAGONISTA[0] == "pugberto":
        return pugberto.hacer()
    antes = set(bpy.context.scene.objects)
    raiz = vacio("cochi" if quien == "tepalcate" else quien)
    antes.add(raiz)
    tonos = {"tepalcate": ((217, 119, 43), (165, 80, 26), (236, 150, 74))}.get(quien) or sketch3d.BARROS[quien]
    barro, barro_osc, barro_luz = (mat(c, "barro") for c in tonos)
    metal = sketch3d.AROS.get(quien) or mat((25, 25, 35), "metal")
    metal = metal if quien == "tepalcate" else mat(*metal)
    tinta = mat(TINTA, "liso", 0.3)
    blanco = mat((255, 250, 240), "liso", 0.25)
    C = {"raiz": raiz, "quien": quien}
    C["cuerpo"] = esfera((0, 0, 1.0), (1.25, 1.0, 0.95), barro, 64)
    for sx in (-1, 1):
        for y in (-0.45, 0.45):
            cilindro((sx * 0.6, y, 0.22), 0.2, 0.5, barro_osc)
        cono((sx * 0.72, -0.22, 1.93), 0.3, 0.6, barro, (math.radians(-10), math.radians(sx * 20), 0))
        cono((sx * 0.71, -0.33, 1.9), 0.17, 0.4, barro_osc, (math.radians(-10), math.radians(sx * 20), 0))
        C[f"ojo{sx}"] = esfera((sx * 0.48, -0.86, 1.27), (0.25, 0.13, 0.25), blanco)
        C[f"pupila{sx}"] = esfera((0, 0, 0), (0.1, 0.05, 0.1), tinta, 24)
        C[f"brillo{sx}"] = esfera((0, 0, 0), 0.03, mat((255, 255, 255), "luz", 0.3, 1.5), 12)
        C[f"parpado{sx}"] = esfera((0, 0, 0), (0.275, 0.15, 0.2), barro_luz, 32)
        C[f"arco{sx}"] = []                                                          # trazo del ojo cerrado
        pa = []
        for k in range(9):
            a = math.radians(20 + 140 * k / 8)
            dx, dz = 0.19 * math.cos(a), 0.13 * math.sin(a) - 0.06
            pa.append((sx * 0.48 + dx, -0.885 - 0.15 * math.sqrt(max(0, 1 - (dx / 0.275) ** 2 - (dz / 0.28) ** 2)), 1.27 + dz))
        for p0, p1 in zip(pa, pa[1:]):
            q = cilindro((0, 0, 0), 0.02, 1, tinta, redondo=0, lados=10)
            tubo(q, p0, p1)
            C[f"arco{sx}"].append(q)
        C[f"ceja{sx}"] = cilindro((0, 0, 0), 0.035, 0.42, tinta, redondo=0.9)
        C[f"aro{sx}"] = toro((0, 0, 0), 0.31, 0.034 if quien == "mama" else 0.022, metal, (math.pi / 2, 0, 0))
        esfera((sx * 0.13, -1.37, 0.84), (0.055, 0.035, 0.085), tinta, 16)
        # flores pintadas (relieve) a los lados
        for (fx, fz, col, r) in () if quien != "tepalcate" else ((0.98, 0.7, (255, 255, 255) if sx < 0 else (70, 150, 230), 0.11), (0.8, 0.42, (240, 90, 120) if sx < 0 else (255, 255, 255), 0.085)):
            x = sx * fx
            y = -math.sqrt(max(0.0, 1 - (x / 1.25) ** 2 - ((fz - 1) / 0.95) ** 2)) - 0.01
            for k in range(5):
                a = k * 2 * math.pi / 5 + 0.3
                esfera((x + r * math.cos(a), y, fz + r * math.sin(a)), (r * 0.72, 0.03, r * 0.72), mat(col, "liso", 0.4), 16)
            esfera((x, y - 0.025, fz), (r * 0.5, 0.03, r * 0.5), mat((255, 205, 40), "liso", 0.4), 16)
            esfera((x - sx * r * 1.5, y + 0.03, fz - r * 1.3), (r * 0.9, 0.025, r * 0.4), mat((46, 125, 70), "liso", 0.5), 16)
    cilindro((0, -1.12, 0.84), 0.33, 0.5, barro_luz, (math.pi / 2, 0, 0))
    C["puente"] = cilindro((0, 0, 0), 0.02, 0.36, metal, (0, math.pi / 2, 0), 0)
    if quien != "tepalcate":
        sketch3d.vestir(C, quien, barro_osc, tinta)
    else:
        cubo((0, -0.05, 1.935), (0.3, 0.05, 0.03), tinta, 0.02)                         # ranura
    pts = [(0.3, -0.07, 1.93), (0.42, -0.3, 1.86), (0.36, -0.48, 1.78), (0.52, -0.6, 1.66), (0.47, -0.72, 1.55)]
    for a, b in zip(pts, pts[1:]) if quien == "tepalcate" else ():                    # grieta
        tubo(cilindro((0, 0, 0), 0.016, 1, tinta, redondo=0), a, b)
    C["boca"] = esfera((0, -0.93, 0.47), (0.16, 0.06, 0.03), tinta, 24)
    C["lengua"] = esfera((0, -0.97, 0.42), (0.09, 0.03, 0.04), mat((230, 90, 90)), 16)
    C["gota"] = esfera((0.95, -0.5, 1.75), (0.08, 0.08, 0.13), mat((120, 200, 255), "liso", 0.1), 16)
    C["vapor"] = [esfera(LEJOS, 0.1, mat((250, 250, 252), "liso", 0.9), 16) for _ in range(16)]
    for n, sx in (("i", -1), ("d", 1)):                                               # brazos
        C[f"brazo1{n}"] = cilindro((0, 0, 0), 0.085, 1, barro, redondo=0)
        C[f"brazo2{n}"] = cilindro((0, 0, 0), 0.085, 1, barro, redondo=0)
        C[f"codo{n}"] = esfera((0, 0, 0), 0.088, barro, 20)
        C[f"mano{n}"] = esfera((0, 0, 0), 0.14, barro_osc, 24)
    hijos(raiz, antes)
    return C


def cara(C):
    """De dónde cuelga la cara: la raíz, o la cabeza en quien la tiene aparte (Pugberto y don Terco)."""
    return _mundo(C.get("cabeza") or C["raiz"])


def _mano3(p, frente):
    x, y = p
    return Vector(((x - 450) / 365 * 1.25, -0.25 - 0.78 * frente, 1.0 - (y - 540) / 270 * 0.95))


def mover_cochi(C, e, tl, t, prev_lugar):
    x, y, giro = e.get("sitio") or LUGARES[e["posicion"]]
    z, sq = 0.0, 1.0
    ent = e["entrada"]
    k = clamp(tl / 0.45)
    if ent == "brincar" and prev_lugar:
        px, py, pg = LUGARES[prev_lugar]
        s = suave(k)
        x, y, giro = lerp(px, x, s), lerp(py, y, s), lerp(pg, giro, s)
        z = math.sin(math.pi * k) * 1.1
    elif ent in ("caminar_izq", "caminar_der"):
        x = lerp(-5.5 if ent == "caminar_izq" else 5.5, x, suave(k))
        z = abs(math.sin(k * math.pi * 3)) * 0.3 * (1 - k)
        giro += (0.7 if ent == "caminar_izq" else -0.7) * (1 - k)
    elif ent == "caer":
        if tl < 0.3:
            z = 8 * (1 - (tl / 0.3) ** 2)
        elif tl < 0.6:
            u = (tl - 0.3) / 0.3
            z = 0.3 * math.sin(u * math.pi)
            sq = 1 - 0.25 * math.sin(min(1, u * 2) * math.pi)
    elif ent == "asomar":
        x = lerp(-5.5, x, rebote(k))
    gag, gt = e.get("gag"), tl - e["t_gag"] if e.get("gag") else -1.0
    if gt < 0:
        gag = None
    expr = "shock" if gag in ("ojos_saltones", "desmayo") else "enojo" if gag == "vapor" else e["expresion"]
    shock = expr == "shock"
    if shock:
        expr = "susto"
    if tl > 0.5:
        u = tl - 0.5
        if expr == "enojo":
            z += abs(math.sin(u * math.pi * 3.2)) * 0.2 * (1 - ((e.get("ambiente") or {}).get("quieto") or 0.0))
        elif expr == "susto":
            x += 0.03 * math.sin(u * 30) * max(0.35, 1 - u)      # tiembla, pero sin parpadear de un cuadro a otro
        elif expr == "risa":
            z += abs(math.sin(u * math.pi * 4.5)) * 0.12
            giro += 0.08 * math.sin(u * 9)
        else:
            sq *= 1 + 0.02 * math.sin(u * 7)
            giro += 0.06 * math.sin(u * 2.2) * (1 - ((e.get("ambiente") or {}).get("quieto") or 0.0))
    r = C["raiz"]
    E = 0.82 * e.get("talla", 1.0)
    sq *= e.get("aplasta", 1.0)
    z += e.get("sube", 0.0)
    caida = 0.0
    if gag == "desmayo":                          # se queda tieso, se va de lado y rebota una vez
        u = clamp((gt - 0.25) / 0.45)
        caida = u * u - 0.07 * math.sin(math.pi * clamp((gt - 0.7) / 0.25))
        x += 0.35 * caida
        z = 1.02 * E * caida
    elif gag == "vapor":
        x += 0.05 * math.sin(gt * 70)
        z += 0.03 * abs(math.sin(gt * 55))
    r.location = (x, y, z)
    r.rotation_euler = (0, math.radians(88) * caida, giro * (1 - caida))
    r.scale = (E * (1 + (1 - sq) * 0.6), E * (1 + (1 - sq) * 0.6), E * sq)
    # cara
    hablando = e.get("habla") in (None, C.get("quien", "tepalcate")) and any(a <= t < b for a, b in e["palabras"])
    abre = e.get("abre")                             # sketch: la boca sigue el volumen de la voz grabada
    abierta = hablando and (int(t * 6) % 2 == 0 if abre is None else abre > 0.12)
    parpadeo = expr != "risa" and (t % 2.9) < 0.14 and not gag
    cerrado = {"desconfiado": 0.5, "sorpresa": 0.0, "enojo": 0.35, "risa": 1.0, "satisfecho": 0.6, "susto": 0.0, "dolor": 0.9}[expr]
    if parpadeo:
        cerrado = 1.0
    mx, my = e["mira"]
    baja = 0.0
    if expr in ("susto", "sorpresa"):
        baja = 0.09 * clamp(tl / 0.35)
    cej = {"desconfiado": (0.03, 0.12, -0.1), "sorpresa": (0.16, -0.12, -0.12), "enojo": (0.0, 0.42, 0.42),
           "risa": (0.1, -0.15, -0.15), "satisfecho": (0.08, -0.08, -0.08), "susto": (0.17, -0.3, -0.3), "dolor": (-0.02, 0.3, 0.3)}[expr]
    for sx in (-1, 1):
        ex = sx * 0.48
        gr = 0.045 if shock else 0.07 if expr in ("sorpresa", "susto") else 0.1
        C[f"pupila{sx}"].location = (ex + mx / 300 + (0.03 if expr == "desconfiado" else 0), -0.985, 1.25 - my / 260 - 0.05 * cerrado)
        C[f"pupila{sx}"].scale = (gr, 0.05, gr)
        C[f"brillo{sx}"].location = (ex + mx / 300 + 0.035, -1.03, 1.29 - my / 260 - 0.05 * cerrado)
        C[f"brillo{sx}"].hide_render = cerrado > 0.9
        for q in (C[f"pupila{sx}"], *C[f"pupila{sx}"].children):
            q.hide_render = cerrado > 0.9
        C[f"parpado{sx}"].location = (ex, -0.875, 1.27 + 0.34 * (1 - cerrado))
        C[f"parpado{sx}"].hide_render = cerrado < 0.05
        for q in C[f"arco{sx}"]:
            q.hide_render = cerrado <= 0.9
        C[f"parpado{sx}"].scale = (0.275, 0.15, 0.2 + 0.08 * cerrado)
        alto, inc = cej[0], cej[1] if sx < 0 else cej[2]
        C[f"ceja{sx}"].location = (ex, -0.98, 1.66 + alto) if abre is None else (ex, -0.99, 1.62 + 0.45 * alto)      # en el sketch, pegadas a los lentes
        C[f"ceja{sx}"].rotation_euler = (0, math.pi / 2 + sx * inc * -(1 if expr != "desconfiado" else -sx), 0)
        C[f"aro{sx}"].location = (ex, -1.0, 1.25 - baja)
        # los ojos se le salen de los lentes y se quedan temblando
        sale = (rebote(gt / 0.3) * (0.62 + 0.05 * math.sin(gt * 40)) * (1 - 0.75 * suave((gt - 1.5) / 0.4))) if gag == "ojos_saltones" else 0.0
        C[f"ojo{sx}"].scale = (0.25 * (1 + 0.3 * sale), 0.13 + 0.42 * sale, 0.25 * (1 + 0.3 * sale))
        C[f"ojo{sx}"].location = (ex, -0.86 - 0.28 * sale, 1.27)
        if sale:
            for k in ("pupila", "brillo"):
                C[f"{k}{sx}"].location.y = -0.86 - 0.28 * sale - (0.13 + 0.42 * sale) - (0.0 if k == "pupila" else 0.045)
            C[f"aro{sx}"].location.z -= 0.0
    C["puente"].location = (0, -1.0, 1.27 - baja)
    for j, o in enumerate(C["vapor"]):              # vapor por las orejas
        u = (gt * 1.6 - j * 0.09) % 0.72 / 0.72
        if gag == "vapor" and gt * 1.6 > j * 0.09:
            sx = -1 if j % 2 else 1
            o.location = (sx * (0.95 + 1.0 * u), -0.3 + 0.12 * math.sin(j * 3), 2.1 + 0.75 * u + 0.1 * math.sin(j * 5))
            o.scale = (0.08 + 0.24 * u * (1.25 - u),) * 3
        else:
            o.location = LEJOS
    risa = expr in ("risa", "satisfecho")
    if abierta or expr in ("sorpresa", "susto") or (expr == "risa" and hablando):
        C["boca"].scale = (0.17 if not risa else 0.24, 0.07, 0.13 if abierta else 0.09)
        if abierta and abre is not None:
            C["boca"].scale = ((0.19 if not risa else 0.25) - 0.05 * abre, 0.07, 0.05 + 0.11 * abre)
        C["lengua"].hide_render = False
    else:
        C["boca"].scale = (0.2 if risa else 0.15, 0.06, 0.035)
        C["lengua"].hide_render = True
    if "labios" in C:
        a, _, h = C["boca"].scale
        C["labios"].scale = (a + 0.035, 0.05, h + 0.032)
    C["gota"].hide_render = expr != "susto"
    C["gota"].location = (0.95, -0.5, 1.75 - 0.25 * ((t * 1.3) % 1))
    # brazos
    (li, ld, modo), (pi_, pd, pmodo) = POSES[e["brazos"]], POSES[e["brazos_prev"]]
    s = suave(tl / 0.3)
    fr, pfr = (1.0 if modo == 2 else 0.0), (1.0 if pmodo == 2 else 0.0)
    mi = _mano3(pi_, pfr).lerp(_mano3(li, fr), s)
    md = _mano3(pd, pfr).lerp(_mano3(ld, fr), s)
    if "cabeza" in C:                              # tiene cuerpo de persona: manos más altas y menos abiertas
        mi, md = (Vector((p.x * 0.84, p.y, p.z * C["estira"])) for p in (mi, md))
    br = e["brazos"]
    if br.startswith("senalar"):
        o = 0.06 * math.sin(tl * 9)
        md.z += o if br == "senalar_arriba" else -o
        md.y -= 0.5 if br == "senalar_abajo" else 0.15
    elif br == "arriba":
        o = 0.07 * math.sin(tl * 10)
        mi.x -= o
        md.x += o
    elif br == "calculadora":
        md.y -= 0.55
        md.z += 0.03 * math.sin(tl * 26)
    elif br == "pagar":                           # estira la mano hacia la cámara con el dinero
        md.y -= 0.55 + 0.08 * math.sin(tl * 6)
    espejo = x > 0.4 and br in ("senalar_arriba", "senalar_abajo", "calculadora", "pensar", "pagar")
    if espejo:
        mi, md = Vector((-md.x, md.y, md.z)), Vector((-mi.x, mi.y, mi.z))
    if "mallas" in C:                              # un solo cuerpo, con sus articulaciones: la malla se dobla justo antes de la foto
        mi, md = pugberto.articula(C, e, tl, t, expr, espejo)
    for n, sx, mano in (("i", -1, mi), ("d", 1, md)):
        hx, hy, hz = C.get("hombro", (1.02, -0.3, 0.86))
        hombro = Vector((sx * hx, hy, hz))
        codo = (hombro + mano) / 2 + Vector((sx * (0.42 if modo else 0.1), -0.12, -0.12))
        tubo(C[f"brazo1{n}"], hombro, codo)
        tubo(C[f"brazo2{n}"], codo, mano)
        C[f"codo{n}"].location = codo
        C[f"mano{n}"].location = mano
    mano_activa = mi if espejo else md
    return dict(x=x, y=y, z=z, giro=giro, E=E, manos=(mi, md), espejo=espejo, mano=r.matrix_basis @ mano_activa if False else Vector((x, y, z)) + Vector((mano_activa.x * E, mano_activa.y * E, mano_activa.z * E)))


# ------------------------------------------------------------------ invitados
def hacer_invitado(tipo):
    antes = set(bpy.context.scene.objects)
    raiz = vacio(tipo)
    antes.add(raiz)
    piel = mat({"vendedor": (240, 200, 160), "cobrador": (220, 180, 140), "tia": (235, 190, 150),
                "vecino": (200, 150, 110)}[tipo], "liso", 0.45)
    ropa = mat({"vendedor": (200, 40, 40), "cobrador": (90, 96, 110), "tia": (150, 70, 170),
                "vecino": (230, 150, 40)}[tipo], "tela")
    pelo = mat({"vendedor": (40, 30, 30), "cobrador": (30, 30, 40), "tia": (90, 60, 40),
                "vecino": (70, 70, 70)}[tipo], "tela")
    tinta = mat(TINTA, "liso", 0.3)
    brazos, cuernos = [], []
    for sx in (-1, 1):
        cilindro((sx * 0.2, 0, 0.42), 0.11, 0.8, mat((50, 60, 110), "tela"), redondo=0.5)
        esfera((sx * 0.2, -0.08, 0.08), (0.16, 0.24, 0.09), tinta, 16)
        esfera((sx * 0.17, -0.44, 2.02), (0.05, 0.03, 0.065), tinta, 16)
        b = cilindro((0, 0, 0), 0.085, 1, ropa, redondo=0)
        brazos.append((sx, b, esfera((sx * 0.58, -0.12, 0.82), 0.1, piel, 16)))
        tubo(b, (sx * 0.42, 0, 1.45), (sx * 0.58, -0.12, 0.85))
        rojo = mat((190, 20, 25), "liso", 0.3)
        x, z = (0.49, 2.56) if tipo == "cobrador" else (0.27, 2.52)      # con sombrero, salen por el ala
        c = cono((sx * x, -0.12, z), 0.1, 0.36, rojo, (0, math.radians(sx * 22), 0))
        cuernos.append(c)
    cilindro((0, 0, 1.15), 0.46, 0.95, ropa, redondo=0.8)
    esfera((0, 0, 1.98), (0.48, 0.46, 0.48), piel, 40)
    esfera((0, -0.47, 1.9), (0.06, 0.05, 0.05), piel, 12)
    boca = esfera((0, -0.43, 1.76), (0.13, 0.04, 0.03), tinta, 16)
    if tipo == "vendedor":
        esfera((0, 0.05, 2.15), (0.5, 0.48, 0.36), pelo, 32)
        cono((0, -0.47, 1.25), 0.09, 0.5, mat((250, 210, 60), "tela"), (math.pi, 0, 0), 0.5)
    elif tipo == "cobrador":
        cilindro((0, 0, 2.38), 0.62, 0.05, pelo, redondo=0.3)
        cilindro((0, 0, 2.55), 0.36, 0.32, pelo, redondo=0.2)
        cubo((0.45, -0.4, 1.1), (0.2, 0.02, 0.27), mat((255, 250, 235), "papel"), 0.01)
        for sx in (-1, 1):
            c = cilindro((sx * 0.17, -0.44, 2.14), 0.02, 0.2, tinta, (0, math.pi / 2 + sx * 0.4, 0), 0)
    elif tipo == "vecino":        # gorra y bigote
        cilindro((0, 0.02, 2.32), 0.47, 0.18, mat((40, 90, 170), "tela"), redondo=0.5)
        cubo((0, -0.42, 2.26), (0.34, 0.22, 0.03), mat((40, 90, 170), "tela"), 0.03)
        cubo((0, -0.47, 1.83), (0.14, 0.03, 0.035), pelo, 0.02)
    else:
        esfera((0, 0.06, 2.12), (0.5, 0.48, 0.4), pelo, 32)
        esfera((0, 0.1, 2.58), 0.2, pelo, 20)
        cubo((0, -0.42, 1.05), (0.3, 0.04, 0.36), mat((255, 240, 245), "tela"), 0.02)
    hijos(raiz, antes)
    raiz.location = LEJOS
    return {"raiz": raiz, "boca": boca, "brazos": brazos, "cuernos": cuernos}


def _bola_de_paja():
    antes = set(bpy.context.scene.objects)
    raiz = vacio("paja")
    antes.add(raiz)
    m = [mat(c, "tela") for c in ((196, 152, 84), (170, 126, 66), (216, 176, 104))]
    for k in range(17):
        toro((0.05 * math.sin(k * 7), 0.05 * math.cos(k * 5), 0.05 * math.sin(k * 3)), 0.3 + 0.1 * azar(k, 1), 0.012, m[k % 3], (k * 0.9, k * 1.7, k * 0.4))
    hijos(raiz, antes)
    raiz.location = LEJOS
    return raiz


# ------------------------------------------------------------------ escenarios
def hacer_escenarios():
    S = {}
    madera = mat((120, 80, 50), "madera")
    cajas = [(230, 70, 70), (70, 150, 230), (250, 200, 60), (90, 180, 110), (240, 240, 240)]

    def base(nombre, pared, piso, tipo_piso="losa"):
        c = coleccion("esc_" + nombre)
        p = plano((0, 0, 0), (60, 60), mat(piso, tipo_piso, fuerza=1))
        w = plano((0, 6, 10), (60, 20), mat(pared, "yeso"), (math.pi / 2, 0, 0))
        cubo((0, 5.95, 0.18), (30, 0.06, 0.18), mat(tuple(int(v * 0.6) for v in pared), "madera", fuerza=1), 0.02)
        S[nombre] = {"col": c}
        return S[nombre]

    def estante(x, y, ancho, alto, filas, semilla):
        cubo((x, y + 0.3, alto / 2), (ancho / 2, 0.08, alto / 2), madera, 0.02)
        for sx in (-1, 1):
            cubo((x + sx * ancho / 2, y, alto / 2), (0.07, 0.4, alto / 2), madera, 0.02)
        for f in range(filas + 1):
            zb = 0.12 + f * (alto - 0.2) / filas
            cubo((x, y, zb), (ancho / 2, 0.4, 0.05), madera, 0.02)
            if f == filas:
                break
            px = x - ancho / 2 + 0.3
            k = 0
            while px < x + ancho / 2 - 0.25:
                h = 0.2 + azar(semilla + f, k) * 0.22
                w = 0.13 + azar(semilla + f, k + 50) * 0.1
                cubo((px, y - 0.05, zb + 0.05 + h), (w, 0.22, h), mat(cajas[(k + f + semilla) % 5], "carton"), 0.02)
                px += w * 2 + 0.08
                k += 1

    base("tienda", (244, 226, 190), (196, 150, 104))
    estante(-3.4, 5.3, 3.6, 4.6, 4, 1)
    estante(3.4, 5.3, 3.6, 4.6, 4, 7)
    cubo((-3.9, 2.6, 0.55), (0.9, 0.6, 0.55), mat((200, 40, 40), "madera"), 0.05)

    s = base("banco", (214, 224, 236), (150, 160, 176))
    for x in (-4.6, -2.6, 2.6, 4.6):
        cilindro((x, 5.2, 2.6), 0.4, 5.2, mat((240, 244, 250), "yeso"), redondo=0.05, lados=20)
        cubo((x, 5.2, 0.2), (0.55, 0.55, 0.2), mat((200, 208, 222), "yeso"), 0.04)
        cubo((x, 5.2, 5.2), (0.6, 0.6, 0.18), mat((200, 208, 222), "yeso"), 0.04)
    cubo((0, 5.6, 1.7), (1.7, 0.3, 1.7), mat((90, 100, 124), "metal"), 0.08)
    cilindro((0, 5.25, 1.7), 1.05, 0.25, mat((150, 160, 180), "metal"), (math.pi / 2, 0, 0), 0.2)
    s["rueda"] = cubo((0, 5.05, 1.7), (0.7, 0.05, 0.07), mat((60, 66, 80), "metal"), 0.03)
    s["rueda2"] = cubo((0, 5.05, 1.7), (0.07, 0.05, 0.7), mat((60, 66, 80), "metal"), 0.03)
    s["pct"] = [texto("%", LEJOS, 0.7, mat((24, 60, 120), "liso", 0.4), 0.05) for _ in range(5)]

    s = base("casa", (250, 214, 190), (170, 110, 72), "madera")
    cubo((-2.9, 5.9, 3.2), (1.5, 0.08, 1.5), mat((170, 215, 250), "luz", 0.3, 1.2), 0.0)
    for a in ((1.6, 0.1), (0.1, 1.6)):
        cubo((-2.9, 5.8, 3.2), (a[0], 0.1, a[1]), mat((250, 250, 245), "madera"), 0.02)
    for sx in (-1, 1):
        cubo((-2.9 + sx * 1.55, 5.8, 3.2), (0.1, 0.12, 1.65), mat((250, 250, 245), "madera"), 0.02)
        cubo((-2.9, 5.8, 3.2 + sx * 1.55), (1.65, 0.12, 0.1), mat((250, 250, 245), "madera"), 0.02)
    sofa = mat((90, 130, 170), "tela")
    cubo((2.9, 4.6, 0.6), (2.0, 0.85, 0.45), sofa, 0.2)
    cubo((2.9, 5.3, 1.3), (2.0, 0.3, 0.9), sofa, 0.25)
    for sx in (-1, 1):
        cubo((2.9 + sx * 2.0, 4.7, 0.95), (0.3, 0.85, 0.7), sofa, 0.2)
    cilindro((2.6, 5.85, 4.1), 0.62, 0.1, mat((255, 253, 245), "liso", 0.3), (math.pi / 2, 0, 0), 0.2)
    toro((2.6, 5.8, 4.1), 0.62, 0.05, mat(TINTA), (math.pi / 2, 0, 0))
    s["manecilla"] = cubo((0, 0, 0.24), (0.025, 0.02, 0.24), mat((200, 40, 40)), 0.0, pivote=True)
    s["manecilla"].location = (2.6, 5.72, 4.1)
    s["hora"] = cubo((0, 0, 0.16), (0.04, 0.02, 0.16), mat(TINTA), 0.0, pivote=True)
    s["hora"].location = (2.6, 5.73, 4.1)
    cilindro((-4.4, 4.9, 0.4), 0.4, 0.8, mat((180, 90, 50), "barro"), redondo=0.2)
    for k in range(5):
        esfera((-4.4 + 0.35 * math.cos(k * 1.3), 4.9 + 0.2 * math.sin(k * 2), 1.2 + 0.25 * (k % 3)), (0.3, 0.3, 0.45), mat((60, 140, 80), "tela"), 16)

    def ciudad(nombre, noche):
        s = base(nombre, (26, 30, 60) if noche else (150, 205, 240), (52, 54, 74) if noche else (120, 122, 130))
        bpy.data.objects.remove(next(o for o in s["col"].objects if abs(o.location.y - 6) < 0.01 and o.location.z > 5))
        x = -11.0
        k = 0
        while x < 11:
            w = 1.3 + azar(k, 1) * 1.0
            h = 4.5 + azar(k, 2) * 6
            col = (40 + int(azar(k, 3) * 30), 44, 80) if noche else (200 - int(azar(k, 3) * 60), 190 - int(azar(k, 4) * 50), 180)
            cubo((x + w, 9 + azar(k, 5) * 3, h / 2), (w, 1.2, h / 2), mat(col, "yeso"), 0.03)
            for vz in range(int(h / 0.9) - 1):
                for vx in range(int(w * 2 / 0.75)):
                    on = azar(k * 31 + vz, vx) > (0.45 if noche else 0.0)
                    m = mat((255, 220, 110), "luz", 0.3, 3.0) if (noche and on) else mat((30, 34, 60) if noche else (235, 240, 250), "liso", 0.15)
                    cubo((x + 0.4 + vx * 0.75, 9 + azar(k, 5) * 3 - 1.22, 0.9 + vz * 0.9), (0.22, 0.03, 0.28), m, 0.0)
            x += w * 2 + 0.15
            k += 1
        cubo((0, 6.3, 0.12), (30, 1.2, 0.12), mat((170, 170, 175), "yeso"), 0.03)
        if noche:
            esfera((4.5, 20, 13), 1.3, mat((250, 240, 200), "luz", 0.3, 4.0))
            s["luces"] = [esfera(LEJOS, 0.035, mat((230, 240, 120), "luz", 0.3, 4.0), 8) for _ in range(10)]
        else:
            esfera((5, 20, 14), 1.6, mat((255, 225, 90), "luz", 0.3, 5.0))
            s["nubes"] = []
            for j in range(3):
                antes = set(bpy.context.scene.objects)
                n = vacio("nube")
                antes.add(n)
                for dx, dz, r in ((0, 0, 0.8), (0.9, 0.25, 0.95), (1.9, 0, 0.8), (1.0, -0.2, 0.85)):
                    esfera((dx, 0, dz), (r, r * 0.6, r * 0.7), mat((255, 255, 255), "yeso"), 16)
                hijos(n, antes)
                s["nubes"].append(n)
            antes = set(bpy.context.scene.objects)
            bus = vacio("camion")
            antes.add(bus)
            cubo((0, 0, 1.25), (2.2, 0.75, 0.85), mat((240, 130, 40), "liso", 0.35), 0.2)
            cubo((0, -0.02, 1.55), (2.0, 0.76, 0.35), mat((200, 232, 250), "liso", 0.1), 0.05)
            for rx in (-1.3, 1.3):
                cilindro((rx, -0.6, 0.42), 0.42, 0.3, mat((30, 30, 34), "tela"), (math.pi / 2, 0, 0), 0.3)
            hijos(bus, antes)
            s["camion"] = bus
        return s
    ciudad("calle", False)
    ciudad("noche", True)

    s = base("oficina", (60, 66, 92), (108, 80, 60), "madera")
    cubo((1.2, 4.6, 1.5), (3.6, 0.9, 0.08), madera, 0.03)
    for x in (-2.1, 4.5):
        cubo((x, 4.6, 0.72), (0.1, 0.8, 0.72), madera, 0.02)
    cubo((2.2, 4.9, 2.75), (1.25, 0.06, 0.8), mat((30, 34, 46), "liso", 0.3), 0.04)
    cubo((2.2, 4.83, 2.75), (1.15, 0.02, 0.7), mat((230, 236, 246), "luz", 0.3, 1.0), 0.0)
    cubo((2.2, 4.9, 1.8), (0.12, 0.08, 0.22), mat((30, 34, 46)), 0.02)
    s["barras"] = [cubo((0, 0, 0), (0.5, 0.02, 0.08), mat((60, 110, 210), "luz", 0.3, 1.0), 0.0) for _ in range(4)]
    cilindro((-0.6, 4.4, 1.75), 0.16, 0.34, mat((240, 240, 240), "liso", 0.2), redondo=0.2)
    cubo((0.4, 4.3, 1.62), (0.4, 0.3, 0.03), mat((255, 253, 245), "papel"), 0.0, (0, 0, 0.3))
    estante(-4.2, 5.3, 2.4, 4.4, 4, 11)

    s = base("mercado", (255, 222, 140), (180, 140, 110))
    for i, x in enumerate((-4.4, 0.0, 4.4)):
        cubo((x, 4.6, 0.75), (1.9, 0.8, 0.75), madera, 0.04)
        for sx in (-1, 1):
            cilindro((x + sx * 1.8, 4.0, 2.2), 0.06, 4.4, madera, redondo=0)
        for j in range(6):
            col = (230, 70, 70) if j % 2 == 0 else (255, 255, 255)
            cubo((x - 1.65 + j * 0.66, 4.3, 4.3), (0.33, 1.1, 0.04), mat(col, "tela"), 0.0, (math.radians(18), 0, 0))
        for j in range(18):
            col = [(240, 120, 40), (230, 60, 60), (110, 180, 80), (250, 210, 70)][(j // 5 + i) % 4]
            esfera((x - 1.5 + (j % 6) * 0.6, 4.25 + (j // 6) * 0.35, 1.68 + (j // 6) * 0.06), 0.24, mat(col, "barro"), 16)

    s = base("empeno", (226, 210, 232), (140, 110, 140))
    cubo((0, 4.9, 0.8), (4.2, 0.6, 0.8), mat((110, 40, 130), "madera"), 0.04)
    for k in range(13):
        cilindro((-4.0 + k * 0.67, 4.7, 2.9), 0.05, 2.7, mat((150, 150, 160), "metal"), redondo=0)
    cubo((0, 4.7, 4.3), (4.3, 0.12, 0.1), mat((150, 150, 160), "metal"), 0.02)
    estante(0, 5.6, 7.0, 3.9, 3, 21)
    _COL[0] = None
    return S


def animar_escenario(S, tipo, t):
    s = S[tipo]
    if tipo == "cobranza":
        return sketch3d.animar_oficina(s, t)
    if tipo == "banco":
        for k, o in enumerate((s["rueda"], s["rueda2"])):
            o.rotation_euler = (0, t * 0.8, 0)
        for j, o in enumerate(s["pct"]):
            u = (t * 0.2 + azar(j, 7)) % 1
            o.location = (-3.6 + azar(j, 8) * 7.2, 3.5 + azar(j, 9) * 1.2, 0.6 + u * 4.5)
            o.scale = (math.sin(u * math.pi),) * 3
            o.rotation_euler = (math.pi / 2, 0, math.sin(t + j) * 0.4)
    elif tipo == "casa":
        s["manecilla"].rotation_euler = (0, t * 3.1, 0)
        s["hora"].rotation_euler = (0, t * 0.26, 0)
    elif tipo == "calle":
        for j, n in enumerate(s["nubes"]):
            n.location = (((j * 7 + t * (0.5 + j * 0.2)) % 22) - 11, 14, 11 + j * 1.4)
        s["camion"].location = (((t * 4.5) % 26) - 13, 7.6, 0)
    elif tipo == "noche":
        for j, o in enumerate(s["luces"]):
            o.location = (-3.5 + azar(j, 5) * 7 + 0.5 * math.sin(t * 0.6 + j), 1.5 + azar(j, 6) * 3.5, 0.5 + azar(j, 7) * 2.2 + 0.3 * math.cos(t * 0.8 + j * 2))
            o.scale = (0.035 * (0.4 + 0.6 * abs(math.sin(t * 2.4 + j * 1.7))),) * 3
    elif tipo == "oficina":
        for j, o in enumerate(s["barras"]):
            largo = (1.0 - j * 0.16) * (0.55 + 0.45 * math.sin(t * 2.6 + j * 1.3) ** 2)
            o.scale = (largo, 1, 1)
            o.location = (1.25 + largo * 0.5, 4.8, 3.2 - j * 0.3)


# ------------------------------------------------------------------ utilería
def hacer_utileria(plan, carpeta):
    U = {}
    _COL[0] = coleccion("utileria")
    oro = mat((250, 200, 50), "metal")
    U["monedas"] = []
    for k in range(34):
        m = cilindro(LEJOS, 0.24, 0.05, oro, redondo=0.4, lados=24)
        U["monedas"].append(m)
    U["billetes"] = [cubo(LEJOS, (0.36, 0.17, 0.006), mat((120, 190, 110), "papel"), 0.0) for _ in range(14)]
    U["hojas"] = [cubo(LEJOS, (0.14, 0.004, 0.17), mat((255, 253, 245), "papel"), 0.0) for _ in range(8)]
    # pantalla
    antes = set(bpy.context.scene.objects)
    tv = vacio("pantalla")
    antes.add(tv)
    cubo((0, 0, 0.95), (1.0, 0.07, 0.6), mat((30, 34, 46), "liso", 0.3), 0.04)
    cubo((0, -0.075, 0.95), (0.92, 0.01, 0.52), mat((90, 170, 240), "luz", 0.3, 1.6), 0.0)
    cono((-0.25, -0.09, 0.7), 0.45, 0.5, mat((70, 150, 90), "luz", 0.3, 1.0), (0, 0, 0), 0.0).scale = (1, 0.02, 1)
    esfera((0.5, -0.09, 1.2), (0.13, 0.01, 0.13), mat((255, 225, 90), "luz", 0.3, 2.0), 16)
    cubo((0, 0, 0.27), (0.07, 0.05, 0.12), mat((30, 34, 46)), 0.02)
    cubo((0, 0, 0.12), (0.4, 0.2, 0.04), mat((30, 34, 46)), 0.03)
    hijos(tv, antes)
    tv.location = LEJOS
    U["pantalla"] = tv
    # calculadora
    antes = set(bpy.context.scene.objects)
    ca = vacio("calculadora")
    antes.add(ca)
    cubo((0, 0, 0), (0.26, 0.05, 0.36), mat((70, 80, 100), "liso", 0.4), 0.05)
    cubo((0, -0.05, 0.2), (0.2, 0.012, 0.09), mat((200, 235, 200), "luz", 0.3, 1.0), 0.01)
    for fy in range(3):
        for fx in range(3):
            cubo((-0.14 + fx * 0.14, -0.055, 0.02 - fy * 0.13), (0.05, 0.015, 0.045), mat((240, 120, 60) if fx == 2 and fy == 2 else (235, 235, 240)), 0.015)
    U["calc_num"] = texto("0", (0, -0.066, 0.2), 0.1, mat(TINTA, "liso", 0.5), 0.002)
    U["calc_num"].data.bevel_depth = 0.0
    hijos(ca, antes)
    ca.location = LEJOS
    U["calculadora"] = ca
    # cartel de cifras
    antes = set(bpy.context.scene.objects)
    ct = vacio("cartel")
    antes.add(ct)
    U["tabla"] = cubo((0, 0.09, 0), (1, 0.05, 0.5), mat((255, 250, 235), "luz", 0.6, 0.75), 0.06)
    U["borde"] = cubo((0, 0.13, 0), (1, 0.05, 0.5), mat(TINTA, "liso", 0.4), 0.06)
    U["cifra_roja"] = texto("0", (0, 0, 0), 0.8, mat((225, 35, 35), "luz", 0.4, 0.55), 0.07)
    U["cifra_negra"] = texto("0", (0, 0, 0), 0.8, mat(TINTA, "liso", 0.35), 0.07)
    # código de color: rojo brilla (dinero que se va), verde ahorro, azul precio normal, amarillo cifra clave
    U["mat_cifra"] = {"rojo": U["cifra_roja"].material_slots[0].material, "negro": U["cifra_negra"].material_slots[0].material,
                      "verde": mat((30, 165, 70), "luz", 0.4, 0.35), "azul": mat((35, 110, 225), "luz", 0.4, 0.3),
                      "amarillo": mat(TINTA, "liso", 0.35)}
    U["mat_tabla"] = {"normal": U["tabla"].material_slots[0].material, "amarillo": mat((255, 214, 40), "luz", 0.5, 0.6)}
    hijos(ct, antes)
    ct.location = LEJOS
    U["cartel"] = ct
    # calendario
    antes = set(bpy.context.scene.objects)
    cal = vacio("calendario")
    antes.add(cal)
    cubo((0, 0, 0.75), (0.8, 0.12, 0.75), mat((255, 253, 245), "papel"), 0.06)
    cubo((0, -0.01, 1.28), (0.82, 0.13, 0.24), mat((210, 50, 50), "liso", 0.4), 0.06)
    U["cal_titulo"] = texto("SEMANA", (0, -0.15, 1.27), 0.27, mat((255, 255, 255), "liso", 0.4), 0.02)
    U["cal_num"] = texto("1", (0, -0.13, 0.55), 0.85, mat(TINTA, "liso", 0.35), 0.04)
    U["cal_rojo"] = texto("1", (0, -0.13, 0.55), 0.85, mat((200, 40, 40), "liso", 0.35), 0.04)
    for sx in (-1, 1):
        toro((sx * 0.45, -0.02, 1.53), 0.09, 0.022, mat((120, 120, 130), "metal"), (0, math.pi / 2, 0))
    hijos(cal, antes)
    cal.location = LEJOS
    U["calendario"] = cal
    # ticket (la imagen la dibuja el mismo código del motor 2D)
    if plan.get("ticket"):
        from . import dibujo
        tk = plan["ticket"]
        ruta = str(Path(carpeta) / "ticket.png")
        dibujo.ticket(tk["concepto"], tk["contado"], tk["abonos"]).save(ruta)
        m = bpy.data.materials.new("ticket")
        m.use_nodes = True  # noqa
        nt = m.node_tree
        img = nt.nodes.new("ShaderNodeTexImage")
        img.image = bpy.data.images.load(ruta)
        b = nt.nodes["Principled BSDF"]
        nt.links.new(img.outputs["Color"], b.inputs["Base Color"])
        nt.links.new(img.outputs["Alpha"], b.inputs["Alpha"])
        b.inputs["Roughness"].default_value = 0.8
        U["ticket"] = plano((0, 0, 0), (3.6, 3.6 * 980 / 900), m, (math.pi / 2, 0, 0))
        U["ticket"]["textos"] = [0.0, 0.0, 1.0, 1.0]
        U["impresora"] = cubo(LEJOS, (2.05, 0.35, 0.3), mat((50, 52, 64), "liso", 0.35), 0.08)
    # letrero colgante con focos
    antes = set(bpy.context.scene.objects)
    le = vacio("letrero")
    antes.add(le)
    U["let_tabla"] = cubo((0, 0, 0), (1, 0.08, 0.42), mat((200, 40, 40), "madera", fuerza=1), 0.06)
    U["let_marco"] = cubo((0, 0.04, 0), (1, 0.08, 0.42), mat(TINTA, "liso", 0.4), 0.06)
    U["let_txt"] = texto("", (0, -0.1, 0), 0.5, mat((255, 255, 255), "liso", 0.4), 0.03)
    U["cuerdas"] = [cilindro((0, 0, 1.5), 0.02, 3, mat(TINTA), redondo=0, lados=8) for _ in range(2)]
    U["focos"] = [esfera((0, -0.1, 0), 0.075, None, 12) for _ in range(22)]
    for f in U["focos"]:
        f.data.materials.append(None)
    hijos(le, antes)
    le.location = LEJOS
    U["letrero"] = le
    U["foco_on"] = mat((255, 235, 140), "luz", 0.3, 9.0)
    U["foco_off"] = mat((190, 120, 40), "liso", 0.4)
    U["let_mats"] = {k: mat(v, "madera", fuerza=1) for k, v in COLOR_LETRERO.items()}
    U["anchos"] = {}
    U["tam_cifras"] = float(plan.get("cifras", {}).get("tamano", 1.0))
    _COL[0] = None
    return U


def _ancho(U, obj, cuerpo, tam):
    """Mide cuánto mide un texto para ajustar su cartel."""
    llave = (obj.name, cuerpo)
    if llave not in U["anchos"]:
        obj.data.body = cuerpo
        obj.data.size = tam
        obj.scale = (1, 1, 1)
        bpy.context.view_layer.update()
        xs = [v[0] for v in obj.bound_box]              # medida propia, sin el tamaño del cartel padre
        U["anchos"][llave] = max(0.05, max(xs) - min(xs))
    return U["anchos"][llave]


def poner_letrero(U, e, t, corre=(0.0, 0.0)):
    """corre = cuánto se mueve para salir completo en esta toma; None = en esta toma no sale."""
    le = U["letrero"]
    txt = (e.get("fondo_letrero") or "").upper()
    if not txt or corre is None:
        le.location = LEJOS
        return
    w = _ancho(U, U["let_txt"], txt, 0.5)
    k = min(1.0, 4.4 / w)
    U["let_txt"].data.body = txt
    U["let_txt"].data.size = 0.5 * k
    W = w * k / 2 + 0.3
    for o, extra in ((U["let_tabla"], 0.0), (U["let_marco"], 0.07)):
        o.scale = (W + extra, 1, 1 + extra * 1.6)
    le.location = (corre[0], 2.2, 4.35 + corre[1] + 0.03 * math.sin(t * 1.7))
    le.rotation_euler = (math.radians(-6), 0, 0.012 * math.sin(t * 1.3))
    U["let_tabla"].active_material = U["let_mats"][e["escenario"]]
    for sx, c in zip((-1, 1), U["cuerdas"]):
        c.location = (sx * W * 0.7, 0, 1.9)
    n = len(U["focos"])
    per = 2 * (2 * W + 0.84)
    fase = int(t * 6)
    for j, f in enumerate(U["focos"]):
        s = j * per / n
        if s < 2 * W:
            p = (-W + s, 0.42)
        elif s < 2 * W + 0.84:
            p = (W, 0.42 - (s - 2 * W))
        elif s < 4 * W + 0.84:
            p = (W - (s - 2 * W - 0.84), -0.42)
        else:
            p = (-W, -0.42 + (s - 4 * W - 0.84))
        f.location = (p[0] * 1.03, -0.12, p[1] * 1.08)
        f.material_slots[0].material = U["foco_on"] if (j + fase) % 3 == 0 else U["foco_off"]


def _cartel(U, texto_, color, loc, escala, ancho_final=None, alinear_izq=False):
    ct = U["cartel"]
    if color is True:
        color = "rojo"
    elif not color:
        color = "negro"
    a, b = U["cifra_roja"], U["cifra_negra"]
    b.location = LEJOS
    a.material_slots[0].material = U["mat_cifra"].get(color, U["mat_cifra"]["rojo"])
    U["tabla"].material_slots[0].material = U["mat_tabla"]["amarillo" if color == "amarillo" else "normal"]
    w = _ancho(U, a, ancho_final or texto_, 0.8)
    k = min(1.0, 3.3 / w)
    a.data.body = texto_
    a.data.align_x = "LEFT" if alinear_izq else "CENTER"
    a.data.size = 0.8 * k
    # letras chicas, casi planas y pegadas a la tabla: con el mismo grueso que las grandes se empastan y no se leen
    g = 0.07 if k > 0.85 else 0.012
    a.data.extrude, a.data.bevel_depth = g, 0.012 if k > 0.85 else 0.003
    a.location = (-w * k / 2 if alinear_izq else 0, 0 if k > 0.85 else 0.025, 0)
    W = w * k / 2 + 0.28
    U["tabla"].scale = (W, 1, 1.1 * max(k, 0.55))
    U["borde"].scale = (W + 0.07, 1, 1.1 * max(k, 0.55) + 0.14)
    ancho = 2 * (W + 0.07)
    _frente_a_camara(ct, loc, escala * min(0.72 * U["tam_cifras"], 1.88 / ancho), math.radians(-3))


def _frente_a_camara(obj, cam, escala, giro=0.0, abajo=0.86, lejos=3.4, t=0.0):
    """Pone un objeto flotando frente a la cámara, siempre en el mismo lugar y del mismo tamaño en la pantalla
    (debajo de los subtítulos), con cualquier lente, y a la distancia donde la cámara enfoca para que se lea."""
    cd = cam.data
    dist = min(lejos * cd.lens / 32, 0.85 * cd.dof.focus_distance)
    # con la cámara a ras del piso el cartel quedaría enterrado: se acerca (se ve igual en pantalla) hasta librar el piso
    fondo = cam.rotation_euler.to_matrix() @ Vector((0.0, -(abajo + 0.45) * dist / lejos * 32 / cd.lens + cd.shift_y * 36 / cd.lens * dist, -dist))
    q = clamp((cam.location.z - 0.03) / max(1e-6, -fondo.z), 0.05, 1.0) if fondo.z < 0 else 1.0
    dist *= q
    k = dist / lejos * 32 / cd.lens                   # mismo tamaño en pantalla que con el lente de 32
    baja = -cd.shift_y * 36 / cd.lens * dist          # si el encuadre subió la escena, el cartel no se mueve
    cd.dof.aperture_fstop = max(cd.dof.aperture_fstop, 11.0 / q)
    m = Matrix.Translation(cam.location) @ cam.rotation_euler.to_matrix().to_4x4()
    local = Matrix.Translation((0.0, -(abajo - 0.02 * math.sin(t * 3)) * k - baja, -dist)) @ Matrix.Rotation(-math.pi / 2 + math.radians(8), 4, "X") \
        @ Matrix.Rotation(giro, 4, "Y") @ Matrix.Scale(max(escala * k, 0.001), 4)
    obj.matrix_world = m @ local


def poner_objetos(U, C, e, tl, t, c, plan, cam):
    dur = e["dur"]
    cx, cy = c["x"], c["y"]
    zona = cam
    for k in ("cartel", "calendario", "pantalla", "calculadora"):
        U[k].location = LEJOS
    for grupo in ("monedas", "billetes", "hojas"):
        for o in U[grupo]:
            o.location = LEJOS
    if "ticket" in U:
        U["ticket"].location = LEJOS
        U["impresora"].location = LEJOS
    ob = e.get("objeto")
    if e["bloque"] == "ticket" and "ticket" in U:
        a, b = e["t_imprime"]
        k = clamp((tl - a) / (b - a))
        alto = 3.6 * 980 / 900
        U["ticket"].location = (0.6, -0.2, 0.4 + alto * (k - 0.5) + 0.03 * math.sin(tl * 40) * (k < 1))
        U["impresora"].location = (0.6, -0.2, 0.3)
        return
    if e["brazos"] == "calculadora":
        U["calculadora"].location = c["mano"] + Vector((0, -0.08, 0.3))
        U["calculadora"].rotation_euler = (math.radians(-15), 0, 0)
        U["calculadora"].scale = (1.1,) * 3
        _marcar(U, e.get("en_calculadora"))
    if ob == "pantalla" or e["brazos"] == "cargar":
        tv = U["pantalla"]
        if e["brazos"] == "cargar":
            tv.location = (cx, cy - 0.1, c["z"] + 1.95 * c["E"])
            tv.scale = (0.95,) * 3
            tv.rotation_euler = (0, 0, c["giro"])
        else:
            lado = 1 if cx <= 0 else -1
            tv.location = (lerp(lado * 6, cx + lado * 1.75, rebote((tl - 0.1) / 0.45)), cy - 0.6, 0)
            tv.scale = (1.15,) * 3
            tv.rotation_euler = (0, 0, -lado * 0.3 + 0.1 * math.sin(tl * 6) * clamp(1 - tl))
    if e.get("calendario"):
        a, b = e["t_cuenta"]
        N = int(e["calendario"])
        n = max(1, int(round(1 + (N - 1) * suave((tl - a) / (b - a)))))
        fin = tl >= b
        s = rebote(tl / 0.25) * (1 + 0.15 * clamp(1 - (tl - b) / 0.2) * fin)
        cal = U["calendario"]
        _frente_a_camara(cal, cam, s * 0.5, 0.05 * math.sin(tl * 3), abajo=1.3)
        base_h = _mundo(cal)
        for o, ver in ((U["cal_num"], not fin), (U["cal_rojo"], fin)):
            o.data.body = str(n)
            o.hide_render = not ver
        for j, h in enumerate(U["hojas"]):
            u = (tl - a - j * (b - a) / 8) / 0.55
            if 0 <= u < 1:
                sg = 1 if j % 2 else -1
                h.matrix_world = base_h @ Matrix.Translation((sg * (0.6 + u * 2.6), -0.3, 1.0 + math.sin(u * math.pi) * 1.0 - u * 1.2)) \
                    @ Matrix.Rotation(sg * u * 4, 4, "Y") @ Matrix.Rotation(u * 3, 4, "X")
    elif e.get("contador"):
        cfg = e["contador"]
        a, b = e["t_cuenta"]
        v = lerp(float(cfg.get("desde", 0)), float(cfg.get("hasta", 0)), suave((tl - a) / (b - a)))
        fmt = lambda x: f"{cfg.get('prefijo', '$')}{x:,.0f}{cfg.get('sufijo', '')}"
        fin = tl >= b
        s = rebote(tl / 0.22) * (1 + 0.18 * clamp(1 - (tl - b) / 0.22) * fin)
        _cartel(U, fmt(v), tomas_mod.color_cifra(e, fin), zona, s, fmt(float(cfg.get("hasta", 0))))
    elif e.get("cuenta") and tl >= e["t_cuenta"][0]:     # la tabla sale ya con números, nunca vacía
        a, b = e["t_cuenta"]
        txt = e["cuenta"]
        n = max(1, int(len(txt) * clamp((tl - a) / (b - a))))
        fin = tl >= b
        s = rebote((tl - a) / 0.22 + 0.2) * (1 + 0.12 * clamp(1 - (tl - b) / 0.22) * fin)
        _cartel(U, txt[:n] or " ", fin, zona, s, txt, True)
    elif e.get("cifra") and tl >= e.get("t_cartel", 0.3):
        _cartel(U, e["cifra"], tomas_mod.color_cifra(e), zona, rebote((tl - e.get("t_cartel", 0.3)) / 0.24))
    ranura = Vector((cx, cy, c["z"] + 1.95 * c["E"]))
    if ob == "billetes_salen":
        j = 0
        while 0.15 + j * 0.17 < dur and j < len(U["billetes"]) * 3:
            u = (tl - 0.15 - j * 0.17) / 1.2
            if 0 <= u < 1:
                sg = 1 if j % 2 else -1
                o = U["billetes"][j % len(U["billetes"])]
                o.location = ranura + Vector((sg * (0.8 + azar(j, 1) * 1.8) * u, -(0.5 + azar(j, 2) * 3.5) * u, 4.2 * u - 5.5 * u * u))
                o.rotation_euler = (u * 7 + j, u * 5, sg * u * 6)
            j += 1
    elif ob == "monedas_entran":
        j = 0
        while 0.2 + j * 0.32 < dur:
            u = (tl - 0.2 - j * 0.32) / 0.3
            if 0 <= u < 1:
                o = U["monedas"][j % len(U["monedas"])]
                o.location = ranura + Vector(((azar(j, 3) - 0.5) * 1.2 * (1 - u), 0, 5.5 * (1 - u * u) + 0.05))
                o.rotation_euler = (math.pi / 2, 0, u * 9 + j)
            j += 1
    elif ob == "monedas_caen":
        for j, o in enumerate(U["monedas"]):
            u = (tl + 0.4 - j * 0.085) / 0.9
            if u >= 0:
                x, y = -2.8 + azar(j, 2) * 5.6, -6.5 + azar(j, 4) * 8
                if abs(x - cx) < 1.2 and abs(y - cy) < 1.0:
                    y -= 2.2
                z = 9 * (1 - u * u)
                rebota = 0.5 * abs(math.sin((u - 1) * 7)) * math.exp(-(u - 1) * 4) if u > 1 else 0
                o.location = (x, y, max(z, 0.03) + rebota)
                o.rotation_euler = ((u * 9 + j) if u < 1 else 0, (u * 5) if u < 1 else 0, j)


def _marcar(U, texto_):
    """Escribe en la pantalla de la calculadora, del tamaño que quepa."""
    U["calc_num"].data.body = texto_ or "0"
    U["calc_num"].data.size = min(0.16, 0.66 / max(1, len(texto_ or "0")))


def poner_invitado(I, e, tl, t, cx):
    for tipo, g in I.items():
        if tipo != e.get("invitado"):
            g["raiz"].location = LEJOS
            continue
        lado = 1 if cx <= 0 else -1
        gx = lado * (1.2 if e.get("habla") else 1.55)      # en el sketch platican de cerca
        if not e["invitado_sigue"]:
            gx = lerp(lado * 6, gx, rebote(tl / 0.4))
        g["raiz"].location = (gx, 0.5, 0.05 * abs(math.sin(t * 5)))
        g["raiz"].rotation_euler = (0, 0, -lado * 0.45 + 0.08 * math.sin(t * 2.3))
        g["raiz"].scale = (0.92,) * 3
        if e.get("habla"):                           # comedia: mueve la boca y las manos solo cuando le toca hablar
            dice = e["habla"] == tipo and any(a <= t < b for a, b in e["palabras"])
            habla = dice and int(t * 7) % 2 == 0
            k = suave(tl / 0.25) if e["habla"] == tipo else 0.0
            for sx, brazo, mano in g["brazos"]:
                abajo, arriba = Vector((sx * 0.58, -0.12, 0.85)), Vector((sx * (0.86 + 0.05 * math.sin(t * 9 + sx)), -0.42, 1.5 + 0.17 * math.sin(t * 8 + 1.6 * sx)))
                p = abajo.lerp(arriba, k)
                tubo(brazo, Vector((sx * 0.42, 0, 1.45)), p)
                mano.location = p
            g["boca"].scale = (0.15, 0.04, 0.11 if habla else 0.03)
        else:
            habla = tipo != "cobrador" and int(t * 5) % 2 == 0
            g["boca"].scale = (0.13, 0.04, 0.09 if habla else 0.03)
        crece = rebote((t - e["ini"] - e["t_gag"]) / 0.3) if e.get("gag") == "cuernos" and t - e["ini"] >= e["t_gag"] else 0.0
        for c in g["cuernos"]:
            c.hide_render = crece <= 0.01
            c.scale = (max(0.01, crece),) * 3


# ------------------------------------------------------------------ cámara y luces
def poner_camara(cam, e, tl, c, fuerza):
    k = clamp(tl / e["dur"])
    modo = e["camara"]
    cx, cy = c["x"], c["y"]
    hay_inv = bool(e.get("invitado"))
    hay_dato = any(e.get(x) for x in ("cifra", "contador", "cuenta", "calendario"))
    obj = Vector((0.0 if hay_inv else cx * 0.7, cy * 0.75, 1.05))
    lejos, cerca = (10.4, 8.6) if hay_inv else (9.2, 7.0) if hay_dato else (8.8, 5.6)
    if e["bloque"] == "ticket":
        obj, lejos, cerca = Vector((0.3, -0.6, 1.9)), 10.0, 8.6
        hay_dato = False
    kk = suave(k)
    d = lerp(lejos, cerca, kk) if modo == "acercar" else lerp(cerca, lejos, kk) if modo == "alejar" else (lejos + cerca) / 2
    lado = lerp(-1.6, 1.6, kk) * fuerza if modo == "paneo" else (0.9 if int(e["ini"] * 10) % 2 else -0.9) * (1 - 0.5 * kk)
    alto = 2.5 + 0.5 * (d - 6) / 4
    for tg in e["golpes"]:
        u = (tl - tg) / 0.35
        if 0 <= u < 1:
            d -= 1.1 * fuerza * (1 - u) ** 2
    pos = obj + Vector((lado, -d, alto - obj.z))
    for tt, amp in e["temblores"]:
        u = (tl - tt) / 0.4
        if 0 <= u < 1:
            pos += Vector((math.sin(tl * 95), 0, math.cos(tl * 71))) * amp / 110 * fuerza * (1 - u)
    mira = obj + Vector((0, 0, -0.75))
    cam.location = pos
    cam.rotation_euler = (mira - pos).to_track_quat("-Z", "Y").to_euler()
    cd = cam.data
    foco = Vector((cx, cy - 0.8, 1.0))
    cd.dof.focus_distance = (foco - pos).length
    cd.dof.aperture_fstop = 11.0 if hay_dato else 5.6 if (hay_dato or hay_inv or e["bloque"] == "ticket") else 2.0


# ------------------------------------------------------------------ hormigas (videos de curiosidad sobre hormigas)
MODOS_HORMIGAS = ("marchan", "conquistan", "planeta", "monton", "cargan", "bascula", "suben")
N_HORMIGAS = 70


def _quitina(color, rough=0.22, brillo=0.7):
    """Caparazón de hormiga: brillante, con capa transparente encima y un poco de luz que atraviesa."""
    llave = ("quitina", tuple(color), rough, brillo)
    if llave in _MATS:
        return _MATS[llave]
    m = bpy.data.materials.new("quitina")
    m.use_nodes = True  # noqa
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = rgb(color) + (1,)
    b.inputs["Roughness"].default_value = rough
    for nombre, v in (("Coat Weight", brillo), ("Coat Roughness", 0.08), ("Specular IOR Level", 0.6),
                      ("Subsurface Weight", 0.08), ("Subsurface Radius", (0.3, 0.1, 0.05))):
        if nombre in b.inputs:
            b.inputs[nombre].default_value = v
    # pequeñas imperfecciones en la superficie
    nt = m.node_tree
    tx = nt.nodes.new("ShaderNodeTexNoise")
    tx.inputs["Scale"].default_value = 90.0
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.12
    nt.links.new(tx.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    _MATS[llave] = m
    return m


def _segmento(a, b, r1, r2, m, lados=10):
    """Pieza de pata o antena: cono redondeado entre dos puntos, con bolita en la articulación."""
    a, b = Vector(a), Vector(b)
    bpy.ops.mesh.primitive_cone_add(radius1=r1, radius2=r2, depth=1, vertices=lados)
    o = _alta(bpy.context.object, m)
    o.location = (a + b) / 2
    o.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
    o.scale = (1, 1, max(0.005, (b - a).length))
    return [o, esfera(tuple(b), r2 * 1.15, m, 10)]


def _hormiga_malla(nombre, fase):
    """Hormiga obrera con anatomía real (Formica): cabeza con mandíbulas y antenas acodadas,
    mesosoma alargado, pecíolo (cintura), gáster con anillos y 6 patas de 3 partes que salen
    del tórax. 'fase' alterna los trípodes de patas para que camine."""
    cuerpo = _quitina((96, 32, 15))
    gaster = _quitina((58, 20, 10), 0.2, 0.8)
    patas = _quitina((110, 45, 20), 0.35, 0.4)
    ojo = _quitina((12, 10, 10), 0.05, 1.0)
    P = []
    # gáster (abdomen) en forma de gota, un poco caído hacia atrás
    g = esfera((0, -0.24, 0.155), (0.088, 0.13, 0.082), gaster, 32)
    g.rotation_euler = (math.radians(-14), 0, 0)
    P.append(g)
    for yy, rr in ((-0.18, 0.9), (-0.245, 0.97)):           # bordes de los segmentos, apenas marcados
        an = esfera((0, yy, 0.157 + (yy + 0.24) * 0.24), (0.087 * rr, 0.012, 0.081 * rr), gaster, 24)
        an.rotation_euler = (math.radians(-14), 0, 0)
        P.append(an)
    # pecíolo: cuello fino y nodo levantado
    P += _segmento((0, -0.115, 0.165), (0, -0.07, 0.16), 0.022, 0.018, cuerpo)
    n = esfera((0, -0.085, 0.195), (0.028, 0.02, 0.04), cuerpo, 16)
    P.append(n)
    # mesosoma: pronoto grande adelante, propodeo atrás
    P.append(esfera((0, 0.07, 0.175), (0.05, 0.075, 0.052), cuerpo, 24))     # pronoto
    P.append(esfera((0, -0.01, 0.165), (0.038, 0.06, 0.04), cuerpo, 20))     # meso y propodeo
    P.append(esfera((0, 0.125, 0.17), (0.03, 0.03, 0.03), cuerpo, 14))      # cuello
    # cabeza en forma de corazón vista de frente
    for sx in (-1, 1):
        P.append(esfera((sx * 0.03, 0.2, 0.19), (0.052, 0.068, 0.06), cuerpo, 24))
    P.append(esfera((0, 0.235, 0.182), (0.045, 0.045, 0.045), cuerpo, 20))  # clípeo
    for sx in (-1, 1):
        e = esfera((sx * 0.072, 0.215, 0.21), (0.018, 0.026, 0.022), ojo, 16)  # ojos compuestos a los lados
        P.append(e)
        # mandíbulas: triángulos curvos que se cruzan al frente
        P += _segmento((sx * 0.03, 0.26, 0.165), (sx * 0.05, 0.3, 0.16), 0.016, 0.012, cuerpo)
        P += _segmento((sx * 0.05, 0.3, 0.16), (sx * 0.012, 0.325, 0.158), 0.012, 0.003, cuerpo)
        # antena acodada: escapo largo hacia arriba y afuera, funículo hacia adelante y abajo, punta en mazo
        base = Vector((sx * 0.03, 0.25, 0.215))
        codo = base + Vector((sx * 0.07, 0.03, 0.1))
        f1 = codo + Vector((sx * 0.04, 0.08, 0.0))
        f2 = f1 + Vector((sx * 0.02, 0.06, -0.04))
        P += _segmento(base, codo, 0.009, 0.007, patas, 8)
        P += _segmento(codo, f1, 0.006, 0.007, patas, 8)
        P += _segmento(f1, f2, 0.007, 0.011, patas, 8)
        # patas: coxa, fémur (sube), tibia (baja al piso), tarso (en el piso)
        for j, py in enumerate((0.09, 0.04, -0.01)):
            adelante = (0.05, 0.0, -0.06)[j]
            paso = 0.045 if (j + (sx > 0)) % 2 == fase else -0.045
            cx_ = Vector((sx * 0.03, py, 0.14))
            cadera = cx_ + Vector((sx * 0.03, 0, -0.02))
            rodilla = cadera + Vector((sx * 0.17, adelante * 0.7 + paso * 0.5, 0.05))
            tobillo = rodilla + Vector((sx * 0.13, adelante + paso, -0.16))
            garra = tobillo + Vector((sx * 0.07, adelante * 0.5 + paso * 0.3, -0.012))
            P += _segmento(cx_, cadera, 0.014, 0.012, patas, 8)
            P += _segmento(cadera, rodilla, 0.012, 0.009, patas, 8)
            P += _segmento(rodilla, tobillo, 0.008, 0.006, patas, 8)
            P += _segmento(tobillo, garra, 0.005, 0.004, patas, 6)
    bpy.ops.object.select_all(action="DESELECT")
    for p in P:
        p.select_set(True)
    bpy.context.view_layer.objects.active = P[0]
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.join()
    o = bpy.context.object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)   # el origen queda entre las patas, en el piso
    o.name = nombre
    malla = o.data
    bpy.data.objects.remove(o)
    return malla


def _caratula(ruta):
    """Carátula de báscula de cocina dibujada a mano: marcas cada 100 g, números por kilo."""
    from PIL import Image, ImageDraw, ImageFont
    S = 1024
    im = Image.new("RGB", (S, S), (232, 228, 218))
    d = ImageDraw.Draw(im)
    c = S / 2
    d.ellipse((8, 8, S - 8, S - 8), fill=(248, 246, 238), outline=(40, 40, 46), width=14)
    f = ImageFont.truetype(FUENTE, 70)
    fp = ImageFont.truetype(FUENTE, 46)
    for k in range(0, 101):
        ang = math.radians(-150 + 300 * k / 100)
        largo = 70 if k % 20 == 0 else 46 if k % 10 == 0 else 26
        r1, r2 = 440, 440 - largo
        p1 = (c + r1 * math.sin(ang), c - r1 * math.cos(ang))
        p2 = (c + r2 * math.sin(ang), c - r2 * math.cos(ang))
        d.line([p1, p2], fill=(200, 40, 40) if k > 80 else (30, 30, 36), width=8 if k % 10 == 0 else 4)
        if k % 20 == 0:
            r3 = 300
            x, y = c + r3 * math.sin(ang), c - r3 * math.cos(ang)
            d.text((x, y), str(k // 20), font=f, fill=(30, 30, 36), anchor="mm")
    d.text((c, c + 170), "kg", font=fp, fill=(90, 90, 96), anchor="mm")
    d.text((c, c - 160), PROTAGONISTA[0].upper(), font=fp, fill=(200, 40, 40), anchor="mm")
    im.save(ruta)
    m = bpy.data.materials.new("caratula")
    m.use_nodes = True  # noqa
    nt = m.node_tree
    img = nt.nodes.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(ruta)
    b = nt.nodes["Principled BSDF"]
    nt.links.new(img.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.35
    return m


def _hacer_bascula(H, carpeta):
    """Báscula mecánica de cocina: cuerpo de lámina esmaltada, bisel cromado, carátula con números,
    aguja roja con eje, y tazón de acero inoxidable arriba."""
    antes = set(bpy.context.scene.objects)
    ba = vacio("bascula")
    antes.add(ba)
    esmalte = mat((232, 228, 218), "liso", 0.25)
    cromo = mat((225, 228, 235), "metal")
    inox = mat((200, 204, 212), "metal")
    oscuro = mat((40, 40, 46), "liso", 0.4)
    # cuerpo: trapecio redondeado (más ancho abajo)
    c = cubo((0, 0, 0.62), (0.62, 0.42, 0.6), esmalte, 0.12)
    md = c.modifiers.new("t", "SIMPLE_DEFORM")
    md.deform_method = "TAPER"
    md.factor = -0.25
    md.deform_axis = "Z"
    cubo((0, 0, 0.05), (0.68, 0.48, 0.05), oscuro, 0.04)                          # base de hule
    for sx in (-1, 1):
        for sy in (-1, 1):
            cilindro((sx * 0.5, sy * 0.33, 0.01), 0.07, 0.04, oscuro, redondo=0.3)  # patitas
    # carátula al frente
    caratula = _caratula(str(Path(carpeta) / "caratula.png"))
    plano((0, -0.435, 0.68), (0.82, 0.82), caratula, (math.pi / 2, 0, 0))
    toro((0, -0.445, 0.68), 0.41, 0.035, cromo, (math.pi / 2, 0, 0))              # bisel cromado
    cilindro((0, -0.45, 0.68), 0.035, 0.03, cromo, (math.pi / 2, 0, 0))           # eje
    # columna y plato de soporte
    cilindro((0, 0, 1.27), 0.09, 0.12, cromo)
    cilindro((0, 0, 1.35), 0.4, 0.04, cromo, redondo=0.4)
    hijos(ba, antes)
    ba.location = LEJOS
    H["bascula"] = ba
    # aguja con su propio eje para que gire desde el centro
    antes = set(bpy.context.scene.objects)
    eje = vacio("aguja")
    antes.add(eje)
    roja = mat((215, 30, 30), "liso", 0.3)
    cubo((0, 0, 0.16), (0.014, 0.008, 0.2), roja, 0.004)
    cono((0, 0, 0.38), 0.022, 0.06, roja, (0, 0, 0), 0.05)
    cubo((0, 0, -0.06), (0.02, 0.008, 0.06), roja, 0.004)
    hijos(eje, antes)
    eje.parent = ba
    eje.location = (0, -0.47, 0.68)
    H["aguja"] = eje
    # tazón de acero (cono invertido con borde)
    antes = set(bpy.context.scene.objects)
    taz = vacio("plato")
    antes.add(taz)
    bpy.ops.mesh.primitive_cone_add(radius1=0.32, radius2=0.72, depth=0.34, vertices=64, location=(0, 0, 0.17), end_fill_type="NOTHING")
    o = _alta(bpy.context.object, inox)
    md = o.modifiers.new("g", "SOLIDIFY")
    md.thickness = 0.02
    md = o.modifiers.new("s", "SUBSURF")
    md.levels = 1
    md.render_levels = 2
    cilindro((0, 0, 0.005), 0.32, 0.01, inox, redondo=0)
    toro((0, 0, 0.34), 0.72, 0.02, inox)
    hijos(taz, antes)
    taz.location = LEJOS
    H["plato"] = taz


def hacer_hormigas(carpeta):
    H = {}
    _COL[0] = coleccion("hormigas")
    H["mallas"] = [_hormiga_malla("hormiga_a", 0), _hormiga_malla("hormiga_b", 1)]
    H["todas"] = []
    for k in range(N_HORMIGAS):
        o = bpy.data.objects.new(f"hormiga{k}", H["mallas"][0])
        _COL[0].objects.link(o)
        o.location = LEJOS
        H["todas"].append(o)
    rojo = mat((220, 40, 40), "tela")
    palo = mat((120, 80, 40), "madera")
    H["banderitas"] = []
    for k in range(10):
        antes = set(bpy.context.scene.objects)
        b = vacio("banderita")
        antes.add(b)
        cilindro((0, 0, 0.3), 0.012, 0.6, palo, redondo=0, lados=8)
        cubo((0.09, 0, 0.52), (0.09, 0.006, 0.06), rojo, 0.0)
        hijos(b, antes)
        b.location = LEJOS
        H["banderitas"].append(b)
    # bandera grande
    antes = set(bpy.context.scene.objects)
    bg = vacio("bandera")
    antes.add(bg)
    cilindro((0, 0, 1.1), 0.035, 2.2, palo, redondo=0, lados=12)
    cubo((0.42, 0, 1.9), (0.42, 0.01, 0.27), rojo, 0.0)
    esfera((-0.0, -0.02, 1.9), (0.12, 0.02, 0.12), mat((40, 15, 10)), 12)   # silueta de hormiga en la bandera
    hijos(bg, antes)
    bg.location = LEJOS
    H["bandera"] = bg
    # planeta
    antes = set(bpy.context.scene.objects)
    pl = vacio("planeta")
    antes.add(pl)
    esfera((0, 0, 0), 1.0, mat((60, 130, 220), "liso", 0.35), 48)
    for k in range(9):
        th, ph = azar(k, 11) * math.tau, (azar(k, 12) - 0.5) * 2.4
        p = Vector((math.cos(ph) * math.cos(th), math.cos(ph) * math.sin(th), math.sin(ph))) * 0.93
        o = esfera(tuple(p), (0.32 + azar(k, 13) * 0.2, 0.3, 0.12), mat((90, 175, 80), "liso", 0.6), 20)
        o.rotation_euler = p.to_track_quat("Z", "Y").to_euler()
    hijos(pl, antes)
    pl.location = LEJOS
    H["planeta"] = pl
    _hacer_bascula(H, carpeta)
    H["migas"] = [cubo(LEJOS, (0.07, 0.07, 0.05), mat((240, 200, 110), "papel"), 0.02) for _ in range(20)]
    _COL[0] = None
    return H


def _poner_hormiga(H, k, pos, rumbo, t, camina=True, inclina=None):
    o = H["todas"][k]
    o.data = H["mallas"][int(t * 10 + k) % 2] if camina else H["mallas"][0]
    o.location = pos
    if inclina is not None:
        o.rotation_euler = inclina
    else:
        o.rotation_euler = (0, 0, rumbo - math.pi / 2)
    o.scale = (1.05,) * 3


def poner_hormigas(H, e, tl, t, c):
    for o in H["todas"] + H["banderitas"] + H["migas"]:
        o.location = LEJOS
    for k in ("bandera", "planeta", "bascula", "plato"):
        H[k].location = LEJOS
    modo = e.get("hormigas")
    if modo not in MODOS_HORMIGAS:
        return
    cx, cy = c["x"], c["y"]
    lado = -1 if cx > 0.3 else 1                 # las cosas grandes van del lado libre
    dur = e["dur"]
    if modo in ("marchan", "cargan"):
        n = 34
        for k in range(n):
            s = (tl * 2.2 - k * 0.3)              # distancia recorrida por cada hormiga
            if s < 0:
                continue
            x = -3.6 + s
            y = cy - 0.9 + 0.18 * math.sin(s * 1.7 + k) + (0.35 if k % 2 else 0)
            if x > 5.5:
                continue
            _poner_hormiga(H, k, (x, y, 0.0), 0.0, t)
            if modo == "cargan" and k < len(H["migas"]):
                H["migas"][k].location = (x, y, 0.52)
                H["migas"][k].rotation_euler = (0, 0, k)
    elif modo == "conquistan":
        filas, cols = 5, 7
        llegada = clamp(tl / max(1.2, dur * 0.6))
        for f in range(filas):
            for col in range(cols):
                k = f * cols + col
                x0 = lado * 0.4 + (col - cols / 2) * 0.6 + (0.3 if f % 2 else 0)
                y0 = cy - 0.6 - f * 0.62
                x = x0 - lado * 6 * (1 - suave(llegada))
                _poner_hormiga(H, k, (x, y0, 0.0), 0.0 if lado < 0 else math.pi, t, llegada < 1)
                if col % 2 == 0 and f % 2 == 0 and k // 4 < len(H["banderitas"]):
                    b = H["banderitas"][k // 4]
                    b.location = (x, y0, 0.25)
                    b.rotation_euler = (0, 0.1 * math.sin(t * 6 + k), 0)
        u = clamp((tl - dur * 0.6) / 0.35)
        if u > 0:
            H["bandera"].location = (cx + lado * 1.9, cy - 0.4, 3.5 * (1 - rebote(u)))
            H["bandera"].rotation_euler = (0, 0.05 * math.sin(t * 4), 0)
    elif modo == "planeta":
        p = Vector((cx + lado * 1.15, cy - 1.5, 1.8))
        r = 0.8 * rebote(tl / 0.4)
        pl = H["planeta"]
        pl.location = p
        pl.scale = (r,) * 3
        gir = tl * 0.6
        pl.rotation_euler = (0.3, 0, gir)
        vis = int(N_HORMIGAS * clamp(tl / max(1.0, dur * 0.8)))
        rot = pl.rotation_euler.to_matrix()
        for k in range(vis):
            th, ph = azar(k, 21) * math.tau + tl * 0.3, (azar(k, 22) - 0.5) * 2.6
            n_ = Vector((math.cos(ph) * math.cos(th), math.cos(ph) * math.sin(th), math.sin(ph)))
            n_ = rot @ n_
            if n_.y > 0.15:                       # solo las que se ven del lado de la cámara
                continue
            pos = p + n_ * r * 1.0
            q = n_.to_track_quat("Z", "Y").to_euler()
            _poner_hormiga(H, k, pos, 0, t, True, q)
            H["todas"][k].scale = (0.9,) * 3
    elif modo == "monton":
        vis = int(N_HORMIGAS * clamp(tl / max(1.0, dur * 0.7)))
        for k in range(vis):
            ang = azar(k, 31) * math.tau
            fin_r = 1.35 + azar(k, 32) * 1.6
            u = clamp((tl - k * 0.02) / 1.2)
            rr = lerp(7.0, fin_r, suave(u))
            pos = (cx + math.cos(ang) * rr, cy - 0.2 + math.sin(ang) * rr * 0.8, 0.0)
            _poner_hormiga(H, k, pos, ang + math.pi, t, u < 1)
    elif modo == "bascula":
        b = Vector((cx + lado * 1.55, cy - 0.7, 0))
        E = 1.1
        H["bascula"].location = b
        H["bascula"].scale = (E,) * 3
        H["bascula"].rotation_euler = (0, 0, -lado * 0.22)
        vis = int(60 * clamp(tl / max(1.0, dur * 0.75)))
        baja = 0.05 * vis / 60
        H["plato"].location = b + Vector((0, 0, 1.37 * E - baja))
        H["plato"].scale = (E,) * 3
        H["plato"].rotation_euler = H["bascula"].rotation_euler
        tiembla = 0.04 * math.sin(tl * 30) * clamp(1 - (tl - dur * 0.75))
        H["aguja"].rotation_euler = (0, math.radians(-150 + 255 * vis / 60) + tiembla, 0)
        for k in range(vis):
            capa = k // 18
            ang = azar(k, 41) * math.tau
            rr = 0.03 + azar(k, 42) * (0.22 + capa * 0.1)
            alto = 0.05 + capa * 0.16 + max(0.0, 0.25 - rr) * 1.5     # se amontonan en un cerro que asoma del tazón
            pos = H["plato"].location + Vector((math.cos(ang) * rr * E, math.sin(ang) * rr * E, alto * E))
            _poner_hormiga(H, k, pos, ang, t, False)
            o = H["todas"][k]
            o.scale = (0.6,) * 3
            o.rotation_euler = (azar(k, 43) * 0.5 - 0.25, azar(k, 44) * 0.5 - 0.25, ang)
    elif modo == "suben":
        E = c["E"]
        vis = int(22 * clamp(tl / max(1.0, dur * 0.6)))
        for k in range(vis):
            u = clamp((tl - k * 0.05) / 2.0)
            ang = (azar(k, 51) - 0.5) * 2.2           # alrededor del frente del cuerpo
            h = lerp(-0.85, -0.25, u * (0.6 + 0.4 * azar(k, 52)))           # se quedan en la panza, no tapan la cara
            rad = math.sqrt(max(0.05, 1 - h * h))
            n_ = Vector((math.sin(ang) * rad * 1.25, -math.cos(ang) * rad * 1.0, h * 0.95))
            pos = Vector((cx, cy, c["z"] + 1.0 * E)) + n_ * E * 1.02
            q = n_.normalized().to_track_quat("Z", "Y").to_euler()
            _poner_hormiga(H, k, pos, 0, t, True, q)
            H["todas"][k].scale = (1.2,) * 3


# ------------------------------------------------------------------ biblioteca de tomas (formato historia)
def _material_imagen(nombre, im, brillo=0.0, rough=0.5):
    """Material con una imagen hecha por código (textos de recibos, pantallas, carátulas)."""
    ruta = str(Path(_CARPETA[0]) / f"tx_{nombre}.png")
    im.save(ruta)
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True  # noqa
    nt = m.node_tree
    img = nt.nodes.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(ruta)
    b = nt.nodes["Principled BSDF"]
    nt.links.new(img.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    if brillo:
        for k in ("Emission Color", "Emission"):
            if k in b.inputs:
                nt.links.new(img.outputs["Color"], b.inputs[k])
                break
        if "Emission Strength" in b.inputs:
            b.inputs["Emission Strength"].default_value = brillo
    return m


_CARPETA = ["/tmp"]


def _limpio(t):
    return re.sub(r"[^a-zA-Z0-9]+", "_", str(t or ""))[:30]


def _lienzo(w, h, fondo):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (w, h), fondo)
    return im, ImageDraw.Draw(im), lambda t: ImageFont.truetype(FUENTE, t)


def _cabe(d, f, texto, tam, ancho):
    while tam > 24 and d.textlength(texto, font=f(tam)) > ancho:
        tam -= 4
    return f(tam)


def _grupo(nombre, construir_fn):
    antes = set(bpy.context.scene.objects)
    g = vacio(nombre)
    antes.add(g)
    extra = construir_fn() or {}
    hijos(g, antes)
    g.location = LEJOS
    return {"raiz": g, **extra}


def _cosa_reloj(texto):
    def hacer():
        rojo = mat((210, 40, 40), "metal")
        cilindro((0, 0, 0.62), 0.5, 0.26, rojo, (math.pi / 2, 0, 0), redondo=0.3, lados=48)
        im, d, f = _lienzo(800, 800, (250, 248, 240))
        d.ellipse((20, 20, 780, 780), outline=(40, 40, 46), width=16)
        for h in range(1, 13):
            a = math.radians(h * 30)
            d.text((400 + 300 * math.sin(a), 400 - 300 * math.cos(a)), str(h), font=f(86), fill=(30, 30, 36), anchor="mm")
        for k in range(60):
            a = math.radians(k * 6)
            r1, r2 = 372, (340 if k % 5 == 0 else 356)
            d.line([(400 + r1 * math.sin(a), 400 - r1 * math.cos(a)), (400 + r2 * math.sin(a), 400 - r2 * math.cos(a))], fill=(30, 30, 36), width=6 if k % 5 == 0 else 3)
        plano((0, -0.135, 0.62), (0.86, 0.86), _material_imagen("reloj", im), (math.pi / 2, 0, 0))
        for sx in (-1, 1):
            esfera((sx * 0.32, 0, 1.12), (0.17, 0.12, 0.12), mat((225, 228, 235), "metal"), 24)
            cilindro((sx * 0.3, 0, 0.12), 0.04, 0.2, mat((40, 40, 46), "metal"), (0, sx * 0.5, 0), redondo=0)
        cubo((0, 0, 1.12), (0.04, 0.04, 0.1), mat((40, 40, 46), "metal"), 0.01)
        hora = vacio("hora"); minuto = vacio("minuto")
        for eje, largo, grueso in ((hora, 0.2, 0.025), (minuto, 0.3, 0.016)):
            p = cubo((0, 0, largo / 2), (grueso, 0.01, largo / 2), mat((30, 30, 36)), 0.005)
            p.parent = eje
            eje.location = (0, -0.15, 0.62)
        esfera((0, -0.16, 0.62), 0.03, mat((210, 40, 40), "metal"), 12)
        return {"hora": hora, "minuto": minuto}
    G = _grupo("reloj", hacer)
    n = re.findall(r"\d+", str(texto))
    G["h"] = int(n[0]) % 12 if n else 7
    return G


def _cosa_papel(nombre, titulo, texto, rojo=True):
    def hacer():
        im, d, f = _lienzo(600, 840, (252, 250, 242))
        d.rectangle((0, 0, 599, 110), fill=(60, 64, 80))
        d.text((300, 55), titulo, font=f(64), fill=(255, 255, 255), anchor="mm")
        for y in range(170, 600, 52):
            d.line((50, y, 550, y), fill=(190, 190, 200), width=6)
        d.text((300, 700), texto or "$ ---", font=_cabe(d, f, texto or "$ ---", 96, 530), fill=(210, 30, 30) if rojo else (30, 30, 36), anchor="mm")
        d.line((300, 790, 560, 790), fill=(40, 40, 60), width=4)
        o = plano((0, 0, 0.62), (0.6, 0.84), _material_imagen(f"{nombre}_{_limpio(texto)}", im, rough=0.85), (math.pi / 2 - 0.12, 0, 0))
        o["textos"] = [0.05, 0.02, 0.95, 0.12, 0.05, 0.75, 0.95, 0.91]
    return _grupo(nombre, hacer)


def _cosa_tarjeta():
    def hacer():
        im, d, f = _lienzo(860, 540, (30, 70, 160))
        for k in range(540):
            d.line((0, k, 860, k), fill=(30 + k // 8, 70 + k // 10, 160 + k // 12))
        d.rounded_rectangle((70, 170, 200, 270), radius=14, fill=(235, 200, 90))
        d.text((70, 330), "**** **** **** 4512", font=f(56), fill=(255, 255, 255))
        d.text((70, 430), PROTAGONISTA[0].upper() + " CARD", font=f(44), fill=(220, 230, 255))
        d.text((790, 80), "CRÉDITO", font=f(40), fill=(255, 255, 255), anchor="rm")
        cubo((0, 0.012, 0.62), (0.43, 0.012, 0.27), mat((30, 70, 160), "liso", 0.25), 0.03)
        o = plano((0, -0.002, 0.62), (0.86, 0.54), _material_imagen("tarjeta", im, rough=0.25), (math.pi / 2, 0, 0))
        o["textos"] = [0.06, 0.58, 0.92, 0.92]
    return _grupo("tarjeta", hacer)


def _cosa_celular(texto):
    def hacer():
        cubo((0, 0.03, 0.62), (0.24, 0.03, 0.46), mat((25, 25, 30), "liso", 0.2), 0.05)
        im, d, f = _lienzo(440, 860, (20, 28, 48))
        d.text((220, 90), "9:41", font=f(60), fill=(255, 255, 255), anchor="mm")
        d.rounded_rectangle((26, 300, 414, 560), radius=30, fill=(245, 245, 250))
        d.text((60, 340), "Aviso de pago", font=f(38), fill=(40, 40, 50))
        d.text((60, 410), texto or "Pago vencido", font=_cabe(d, f, texto or "Pago vencido", 48, 330), fill=(210, 30, 30))
        d.text((60, 480), "Toca para pagar", font=f(30), fill=(110, 110, 120))
        o = plano((0, -0.003, 0.62), (0.44, 0.86), _material_imagen(f"celular_{_limpio(texto)}", im, brillo=1.2, rough=0.1), (math.pi / 2, 0, 0))
        o["textos"] = [0.05, 0.34, 0.95, 0.66]
    return _grupo("celular", hacer)


def _cosa_laptop(texto, dice="Oferta de hoy"):
    def hacer():
        gris = mat((175, 178, 186), "liso", 0.25)
        cubo((0, 0, 0.43), (0.52, 0.34, 0.025), gris, 0.02)                          # base con teclado
        cubo((0, -0.05, 0.458), (0.44, 0.17, 0.004), mat((40, 42, 48), "liso", 0.4), 0.0)
        a = math.radians(-12)
        cubo((0, 0.33, 0.76), (0.52, 0.02, 0.33), gris, 0.02, (a, 0, 0))             # pantalla
        im, d, f = _lienzo(900, 560, (245, 247, 252))
        d.rectangle((0, 0, 900, 70), fill=(40, 110, 220))
        d.text((450, 35), "Tienda en línea", font=f(40), fill=(255, 255, 255), anchor="mm")
        d.text((450, 200), "Laptop", font=f(70), fill=(40, 40, 50), anchor="mm")
        d.text((450, 330), texto or dice, font=_cabe(d, f, texto or dice, 64, 840), fill=(210, 30, 30), anchor="mm")
        d.rounded_rectangle((300, 420, 600, 500), radius=20, fill=(30, 160, 70))
        d.text((450, 460), "Comprar", font=f(40), fill=(255, 255, 255), anchor="mm")
        o = plano((0, 0.305, 0.76), (0.98, 0.6), _material_imagen(f"laptop_{_limpio(texto)}", im, brillo=1.1, rough=0.1), (math.pi / 2 + a, 0, 0))
        o["textos"] = [0.05, 0.25, 0.95, 0.9]
    return _grupo("laptop", hacer)


def _cosa_sobre():
    def hacer():
        papel = mat((236, 220, 180), "papel")
        cubo((0, 0, 0.62), (0.42, 0.02, 0.27), papel, 0.01)
        bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=0.48, depth=0.01, location=(0, -0.03, 0.72), rotation=(math.pi / 2, 0, math.pi))
        s = _alta(bpy.context.object, mat((222, 205, 165), "papel"))
        s.scale = (1, 0.6, 1)
        cilindro((0, -0.05, 0.6), 0.06, 0.02, mat((190, 30, 30), "liso", 0.3), (math.pi / 2, 0, 0))
    return _grupo("sobre", hacer)


def _cosa_llave():
    def hacer():
        oro = mat((235, 190, 60), "metal")
        toro((-0.3, 0, 0.62), 0.14, 0.04, oro, (math.pi / 2, 0, 0))
        cilindro((0.08, 0, 0.62), 0.035, 0.62, oro, (0, math.pi / 2, 0), redondo=0)
        for k, h in enumerate((0.09, 0.06, 0.1)):
            cubo((0.2 + k * 0.09, 0, 0.62 - h / 2 - 0.03), (0.03, 0.025, h / 2), oro, 0.005)
    return _grupo("llave", hacer)


def _cosa_candado():
    def hacer():
        oro = mat((220, 175, 50), "metal")
        cubo((0, 0, 0.5), (0.3, 0.14, 0.26), oro, 0.06)
        t = toro((0, 0, 0.78), 0.2, 0.045, mat((200, 204, 212), "metal"), (math.pi / 2, 0, 0))
        cubo((0, 0, 0.66), (0.26, 0.2, 0.1), oro, 0.0).hide_render = True
        cilindro((0, -0.145, 0.52), 0.04, 0.02, mat((30, 30, 36)), (math.pi / 2, 0, 0), redondo=0)
        cubo((0, -0.145, 0.44), (0.015, 0.01, 0.06), mat((30, 30, 36)), 0.0)
    return _grupo("candado", hacer)


def _cosa_etiqueta(texto):
    def hacer():
        im, d, f = _lienzo(700, 400, (245, 210, 90))
        d.ellipse((40, 170, 100, 230), fill=(120, 90, 40))
        d.text((390, 200), texto or "$", font=_cabe(d, f, texto or "$", 150, 530), fill=(200, 30, 30), anchor="mm")
        cubo((0, 0.01, 0.62), (0.35, 0.008, 0.2), mat((245, 210, 90), "carton"), 0.02)
        o = plano((0, -0.0, 0.62), (0.7, 0.4), _material_imagen(f"etiqueta_{_limpio(texto)}", im, rough=0.8), (math.pi / 2, 0, 0))
        o["textos"] = [0.15, 0.25, 0.97, 0.75]
        cilindro((-0.55, 0, 0.75), 0.008, 0.45, mat((200, 190, 170), "tela"), (0, math.radians(60), 0), redondo=0)
    return _grupo("etiqueta", hacer)


def _cosa_refri():
    def hacer():
        blanco = mat((240, 242, 245), "liso", 0.2)
        cubo((0, 0, 1.15), (0.55, 0.45, 1.15), blanco, 0.1)
        cubo((0, -0.455, 1.55), (0.53, 0.01, 0.01), mat((180, 184, 190), "metal"), 0.0)
        for z in (1.0, 1.95):
            cubo((0.42, -0.5, z), (0.03, 0.04, 0.22), mat((200, 204, 212), "metal"), 0.02)
        esfera((-0.2, -0.46, 1.9), (0.07, 0.02, 0.07), mat((240, 80, 60)), 12)
    return _grupo("refrigerador", hacer)


def _cosa_lavadora():
    def hacer():
        blanco, metal = mat((238, 241, 245), "liso", 0.2), mat((170, 176, 188), "metal")
        cubo((0, 0, 0.82), (0.62, 0.5, 0.82), blanco, 0.09)
        cubo((0, -0.505, 1.36), (0.6, 0.01, 0.012), metal, 0.0)
        cubo((-0.32, -0.5, 1.49), (0.17, 0.03, 0.07), mat((150, 185, 225), "liso"), 0.02)
        acostado = (math.pi / 2, 0, 0)
        cilindro((0.36, -0.52, 1.49), 0.075, 0.09, metal, acostado)
        cilindro((0, -0.5, 0.75), 0.44, 0.1, metal, acostado)
        cilindro((0, -0.54, 0.75), 0.35, 0.08, mat((70, 140, 205), "liso", 0.1), acostado)
        esfera((-0.12, -0.57, 0.68), (0.13, 0.03, 0.11), mat((225, 80, 90), "tela"), 12)       # ropa que se ve por la puerta
        esfera((0.12, -0.57, 0.62), (0.13, 0.03, 0.1), mat((250, 205, 80), "tela"), 12)
        for x, z in ((-0.1, 0.92), (0.08, 0.97), (0.18, 0.84)):
            esfera((x, -0.575, z), (0.035, 0.015, 0.035), mat((235, 248, 255), "liso", 0.1), 10)
    return _grupo("lavadora", hacer)


def _cosa_estufa():
    def hacer():
        blanco, metal, negro = mat((238, 241, 245), "liso", 0.2), mat((170, 176, 188), "metal"), mat((40, 42, 48), "liso", 0.3)
        cubo((0, 0, 0.74), (0.64, 0.5, 0.74), blanco, 0.07)
        cubo((0, 0, 1.49), (0.62, 0.48, 0.02), negro, 0.01)
        cubo((0, 0.45, 1.68), (0.64, 0.05, 0.2), blanco, 0.04)                                 # respaldo
        for x in (-0.3, 0.3):
            for y in (-0.22, 0.2):
                toro((x, y, 1.56), 0.17, 0.022, metal)
                cilindro((x, y, 1.53), 0.07, 0.05, metal)
                for k in range(8):                                                             # llamas azules
                    a = k * math.pi / 4
                    esfera((x + 0.115 * math.cos(a), y + 0.115 * math.sin(a), 1.6), (0.026, 0.026, 0.065), mat((60, 140, 255), "liso", 0.1), 8)
        acostado = (math.pi / 2, 0, 0)
        for x in (-0.46, -0.23, 0.0, 0.23, 0.46):
            cilindro((x, -0.53, 1.31), 0.07, 0.08, negro, acostado)
            cubo((x, -0.575, 1.335), (0.01, 0.006, 0.03), mat((245, 245, 245)), 0.0)
        cubo((0, -0.505, 1.17), (0.6, 0.01, 0.01), metal, 0.0)
        cubo((0, -0.57, 1.05), (0.44, 0.03, 0.03), metal, 0.02)                                # jaladera del horno
        cubo((0, -0.5, 0.58), (0.48, 0.03, 0.34), negro, 0.05)
        cubo((0, -0.53, 0.58), (0.4, 0.012, 0.26), mat((255, 160, 60), "liso", 0.15), 0.03)    # horno prendido
        for z in (0.5, 0.66):
            cubo((0, -0.545, z), (0.39, 0.006, 0.01), mat((120, 70, 40), "metal"), 0.0)
    return _grupo("estufa", hacer)


def _cosa_colchon():
    def hacer():
        tela = mat((235, 235, 250), "tela")
        cubo((0, 0, 0.25), (1.1, 0.7, 0.22), tela, 0.12)
        for x in (-0.7, 0, 0.7):
            for y in (-0.35, 0.35):
                esfera((x, y, 0.47), (0.05, 0.05, 0.02), mat((170, 170, 200), "tela"), 10)
        cubo((0, 0, 0.04), (1.12, 0.72, 0.04), mat((120, 90, 60), "madera"), 0.02)
    return _grupo("colchon", hacer)


def _cosa_moto():
    def hacer():
        negro = mat((30, 30, 34), "liso", 0.6)
        cromo = mat((215, 218, 225), "metal")
        for x in (-0.75, 0.75):
            toro((x, 0, 0.38), 0.3, 0.09, negro, (math.pi / 2, 0, 0))
            cilindro((x, 0, 0.38), 0.17, 0.06, cromo, (math.pi / 2, 0, 0), redondo=0)
        esfera((0.1, 0, 0.9), (0.5, 0.2, 0.2), mat((210, 40, 40), "liso", 0.25), 32)
        cubo((-0.45, 0, 0.95), (0.35, 0.16, 0.06), mat((40, 30, 30), "tela"), 0.04)
        b = cilindro((0, 0, 0), 0.04, 1, cromo, redondo=0)
        tubo(b, (0.75, 0, 0.38), (0.55, 0, 1.25))
        cilindro((0.55, 0, 1.25), 0.03, 0.7, cromo, (math.pi / 2, 0, 0), redondo=0)
        esfera((0.72, 0, 1.05), (0.06, 0.1, 0.1), mat((255, 240, 180), "luz", 0.2, 3.0), 16)
    return _grupo("moto", hacer)


def _cosa_puerta():
    def hacer():
        madera = mat((140, 90, 55), "madera")
        for sx in (-1, 1):
            cubo((sx * 0.62, 0, 1.15), (0.08, 0.12, 1.15), madera, 0.02)
        cubo((0, 0, 2.35), (0.7, 0.12, 0.08), madera, 0.02)
        plano((0, 0.1, 1.15), (1.16, 2.3), mat((255, 220, 150), "luz", 0.3, 2.5), (math.pi / 2, 0, 0))
        eje = vacio("bisagra")
        hoja = cubo((0.55, 0, 1.13), (0.55, 0.04, 1.12), mat((170, 110, 70), "madera"), 0.02)
        perilla = esfera((0.98, -0.08, 1.1), 0.05, mat((230, 190, 70), "metal"), 12)
        for o in (hoja, perilla):
            o.parent = eje
        eje.location = (-0.55, 0, 0)
        return {"bisagra": eje}
    return _grupo("puerta", hacer)


def _cosa_fajo():
    def hacer():
        verde = mat((120, 190, 110), "papel")
        for k in range(10):
            b = cubo((0.01 * math.sin(k), 0, 0.03 + k * 0.022), (0.36, 0.17, 0.008), verde, 0.0)
            b.rotation_euler = (0, 0, 0.04 * math.sin(k * 2))
        cubo((0, 0, 0.14), (0.06, 0.175, 0.12), mat((240, 230, 200), "papel"), 0.0)
    return _grupo("billetes", hacer)


def _cosa_monton(tipo):
    piezas = []
    def hacer():
        if tipo == "monton_recibos":
            m = mat((252, 250, 242), "papel")
            for k in range(90):
                o = cubo((0, 0, 0), (0.42, 0.3, 0.012), m, 0.0)
                piezas.append(o)
        elif tipo == "monton_monedas":
            m = mat((250, 200, 50), "metal")
            for k in range(140):
                piezas.append(cilindro((0, 0, 0), 0.2, 0.06, m, redondo=0.3, lados=24))
        else:
            for k in range(14):
                piezas.append(cubo((0, 0, 0), (0.4, 0.35, 0.3), mat((196, 150, 100), "carton"), 0.03))
        return {"piezas": piezas}
    return _grupo(tipo, hacer)


def _cosa_mesa():
    def hacer():
        madera = mat((150, 100, 60), "madera")
        cilindro((0, 0, 0.56), 0.42, 0.06, madera, redondo=0.3)
        cilindro((0, 0, 0.27), 0.07, 0.54, madera, redondo=0)
        cilindro((0, 0, 0.02), 0.3, 0.04, madera, redondo=0.3)
    return _grupo("mesa", hacer)


def hacer_biblioteca(plan, carpeta):
    """Construye solo las cosas que pide este guion."""
    _CARPETA[0] = str(carpeta)
    _COL[0] = coleccion("biblioteca")
    precio = f"${plan['ticket']['contado']:,.0f}" if plan.get("ticket") else ""
    pedidas = {t["cosa"] for t in plan.get("tomas", [])}
    if any(e.get("objeto") == "pantalla" or e.get("brazos") == "cargar" for e in plan["escenas"]):
        pedidas.add(plan.get("tema"))
    if "etiqueta" in pedidas:
        pedidas.add(plan.get("tema"))
    textos = {}
    for t in plan.get("tomas", []):
        textos.setdefault(t["cosa"], []).append(str(t.get("texto") or ""))       # sin texto también cuenta: no toma el de otra toma
    B = {}
    hechura = {"tarjeta": _cosa_tarjeta, "sobre": _cosa_sobre, "llave": _cosa_llave, "candado": _cosa_candado,
               "refrigerador": _cosa_refri, "lavadora": _cosa_lavadora, "estufa": _cosa_estufa, "colchon": _cosa_colchon, "moto": _cosa_moto, "puerta": _cosa_puerta,
               "billetes": _cosa_fajo, "pezuna": _cosa_fajo,
               "monton_recibos": lambda: _cosa_monton("monton_recibos"), "monton_monedas": lambda: _cosa_monton("monton_monedas"),
               "monton_cajas": lambda: _cosa_monton("monton_cajas")}
    con_texto = {"recibo": lambda x: _cosa_papel("recibo", "PAGARÉ", x or "IIII IIII"), "celular": _cosa_celular,
                 "laptop": lambda x: _cosa_laptop(x, "Llévatela en abonos" if plan.get("ticket") else "Oferta de hoy"), "etiqueta": _cosa_etiqueta, "reloj": _cosa_reloj}
    for k in pedidas:
        if k in con_texto:                    # una pieza por cada texto: la etiqueta dice lo que se oye en esa toma
            varios = list(dict.fromkeys(textos.get(k, [])))
            for x in varios or [""]:           # si la toma no dice qué cantidad, nunca se inventa una: el precio es el del ticket
                B[f"{k}#{x}"] = con_texto[k](x or (precio if k == "etiqueta" else ""))
            B[k] = B[f"{k}#{varios[0] if varios else ''}"]
        elif k in hechura:
            B[k] = hechura[k]()
    B["mesa"] = _cosa_mesa()
    bpy.context.view_layer.update()
    for k, g in B.items():                    # dónde empieza y termina cada cosa chica, para apoyarla en la mesa y no en el aire
        if k.split("#")[0] in CHICAS:
            zs = [p.z - g["raiz"].location.z for h in g["raiz"].children_recursive if h.type == "MESH" and not h.hide_render for p in _esquinas(h)]
            g["base"], g["alto"] = min(zs), max(zs) - min(zs)
    B["lagrima"] = esfera(LEJOS, (0.07, 0.05, 0.1), mat((140, 210, 255), "liso", 0.05), 16)
    _COL[0] = None
    return B


MESA = 0.59                       # altura de la mesita
PEGADAS_AL_PISO = ("lavadora", "estufa", "monedas", "monton_recibos", "monton_monedas", "colchon")
CHICAS = ("laptop", "reloj", "recibo", "tarjeta", "celular", "sobre", "llave", "candado", "etiqueta", "billetes", "calculadora", "calendario")


def toma_en(plan, t):
    tomas = plan.get("tomas") or []
    if not tomas:
        return None, 0.0
    k = next((j for j, x in enumerate(tomas) if t < x["fin"] - 1e-6), len(tomas) - 1)
    return _sin_espalda(plan, tomas[k]), t - tomas[k]["ini"]


def _sin_espalda(plan, tk):
    """Por encima del hombro, la espalda de Tepalcate taparía la cifra de la escena: ahí se usa el plano medio."""
    if tk["plano"] in ("hombro", "desde_atras") and any(plan["escenas"][tk["escena"]].get(x) for x in ("cifra", "contador", "cuenta", "calendario")):
        return dict(tk, plano="medio")
    return tk


def lugar_de_cosa(tk, c, e):
    """Dónde va la cosa de la toma: al lado libre de Tepalcate, o frente a él si Tepalcate da la espalda."""
    lado = -1 if c["x"] > 0.3 else 1
    if tk["plano"] in ("hombro", "desde_atras"):
        return Vector((c["x"] + lado * 1.9, c["y"] + 0.7, 0)), lado          # a un lado: si queda detrás de él, su espalda la tapa
    return Vector((c["x"] + lado * 1.75, c["y"] - 0.55, 0)), lado


def poner_cosa(M, tk, tlt, t, c, e):
    """Coloca y anima la cosa de la toma. Devuelve el punto que la cámara debe ver y su tamaño."""
    B, U = M["B"], M["U"]
    for k, g in B.items():
        (g["raiz"] if isinstance(g, dict) else g).location = LEJOS
    cosa = tk["cosa"]
    if M["aj"].get(tk["n"], {}).get("sin_cosa"):
        return None, 1.0
    if cosa == "ticket" and tk.get("cosa_fondo") != "ticket":       # la cámara mira el ticket que sale de la impresora
        return Vector((0.6, -0.2, 2.1)), 2.4
    if cosa in ("cochi", "ojos", "hormigas", "ticket") + tuple(M["I"].keys()) or tk.get("cosa_fondo") in ("cochi",):
        return None, 1.0
    P, lado = lugar_de_cosa(tk, c, e)
    u = clamp(tlt / 0.35)
    if cosa == "lagrima":
        r = M["C"]["raiz"]
        baja = 0.35 * clamp(tlt / max(0.6, tk["fin"] - tk["ini"]))
        B["lagrima"].location = _mundo(r) @ Vector((0.52, -0.86, 1.02 - baja))
        return _mundo(r) @ Vector((0.3, -0.9, 1.15)), 0.5
    if cosa == "pezuna":
        g = B["pezuna"]["raiz"]
        g.location = c["mano"] + Vector((0, -0.12, 0.12))
        g.rotation_euler = (1.25, 0.15, c["giro"] + 0.1 * math.sin(tlt * 3))
        g.scale = (0.9,) * 3
        return (c["mano"] + Vector((c["x"], c["y"], c["z"] + 1.1))) / 2, 1.25          # se ve de quién es la mano
    if cosa == "ranura":
        mo = U["monedas"][0]
        z0 = c["z"] + 1.95 * c["E"]
        k = (tlt * 0.9) % 1
        mo.location = (c["x"], c["y"] - 0.05, z0 + 1.6 * (1 - k * k))
        mo.rotation_euler = (math.pi / 2, 0, 0)
        return Vector((c["x"], c["y"] - 0.4, z0 - 0.6)), 1.95
    if cosa in ("monedas",):
        for j, o in enumerate(U["monedas"][:24]):
            uu = (tlt + 0.4 - j * 0.06) / 0.8
            if uu >= 0:
                x, y = P.x + (azar(j, 2) - 0.5) * 1.2, P.y + (azar(j, 4) - 0.5) * 0.9
                o.location = (x, y, max(0.03 + 0.012 * (j % 5), 4 * (1 - uu * uu)))
                o.rotation_euler = ((uu * 9 + j) if uu < 1 else 0, 0, j)
        return P + Vector((0, 0, 0.3)), 1.0
    if cosa == "television":
        tv = U["pantalla"]
        tv.location = P + Vector((0, 0, 0)) if tk["plano"] not in ("detalle",) else P
        tv.scale = (1.15,) * 3
        tv.rotation_euler = (0, 0, -lado * 0.25)
        return P + Vector((0, 0, 1.0)), 1.3
    if cosa == "calculadora":
        ca = U["calculadora"]
        ca.location = P + Vector((0, 0, 0.95))
        ca.rotation_euler = (math.radians(-12), 0, -lado * 0.2)
        ca.scale = (1.4,) * 3
        _marcar(U, e.get("en_calculadora"))
        B["mesa"]["raiz"].location = P
        return P + Vector((0, 0, 0.95)), 0.5
    if cosa == "calendario":
        cal = U["calendario"]
        cal.location = P + Vector((0, 0, 0.6))
        cal.rotation_euler = (0, 0, -lado * 0.2)
        cal.scale = (0.75,) * 3
        B["mesa"]["raiz"].location = P
        U["cal_titulo"].data.body = tomas_mod.de_que(e)
        U["cal_num"].data.body = str(e.get("va_en") or 1 + int(tlt * 3))
        U["cal_num"].hide_render, U["cal_rojo"].hide_render = False, True
        return P + Vector((0, 0, 1.25)), 0.8
    if cosa not in B:
        return None, 1.0
    g = B.get(f"{cosa}#{tk.get('texto') or ''}") or B[cosa]
    raiz = g["raiz"]
    if cosa.startswith("monton_"):
        raiz.location = P + Vector((lado * 0.3, 0.2, 0))
        nivel = tk.get("nivel", 1)
        cuanto = clamp((0.4 + 0.25 * (nivel - 1)) + 0.2 * suave(tlt / 0.8), 0.1, 1.0)
        piezas = g["piezas"]                         # cuelgan de la raíz: su lugar se mide desde ella
        vis = int(len(piezas) * cuanto)
        for j, o in enumerate(piezas):
            if j >= vis:
                o.location = LEJOS
                continue
            if cosa == "monton_recibos":
                o.location = Vector((0.04 * math.sin(j * 1.7), 0.04 * math.cos(j * 2.3), 0.012 + j * 0.026))
                o.rotation_euler = (0, 0, 0.25 * math.sin(j * 0.9))
            elif cosa == "monton_monedas":
                torre, alto = j % 7, j // 7
                ang = torre * 0.9
                o.location = Vector((math.cos(ang) * 0.45 * (torre > 0), math.sin(ang) * 0.45 * (torre > 0), 0.03 + alto * 0.062))
            else:
                fila, col = divmod(j, 3)
                o.location = Vector(((col - 1) * 0.82, 0.03 * (fila % 2), 0.3 + fila * 0.6))
                o.rotation_euler = (0, 0, 0.06 * math.sin(j))
        alto = {"monton_recibos": vis * 0.026, "monton_monedas": (vis // 7) * 0.062, "monton_cajas": (vis // 3 + 1) * 0.6}[cosa]
        return raiz.location + Vector((0, 0, max(0.4, alto * 0.6))), max(0.8, alto * 0.6)
    raiz.rotation_euler = (0, 0, -lado * 0.22)
    tema = M["plan"].get("tema")
    if cosa == "etiqueta" and tema in ETIQUETA and tema in B:            # la etiqueta va colgada de lo que se vende
        arriba, enfrente, centro, ancho = ETIQUETA[tema]
        prod = B[tema]["raiz"]
        prod.location = P + Vector((lado * 0.4, 0.3, 0))
        prod.rotation_euler, prod.scale = raiz.rotation_euler.copy(), (1.0,) * 3
        raiz.scale = (1.25,) * 3
        raiz.location = prod.location + Vector((0.12, -enfrente, arriba - 0.62 * 1.25))
        raiz.rotation_euler.y = 0.1
        return prod.location + Vector((0, 0, centro)), ancho
    if cosa in CHICAS:
        B["mesa"]["raiz"].location = P
        raiz.location = P + Vector((0, 0, MESA - g["base"] + 0.12 * (1 - rebote(u))))
        raiz.scale = (1.0,) * 3
        if cosa == "reloj":
            h = g["h"] + tlt * 0.05
            g["minuto"].rotation_euler = (0, math.radians((h % 1) * 360 + tlt * 40), 0)
            g["hora"].rotation_euler = (0, math.radians((h % 12) * 30), 0)
            raiz.rotation_euler.y = 0.05 * math.sin(tlt * 30) * (tlt < 0.6)
        return P + Vector((0, 0, MESA + max(0.2, g["alto"] / 2))), 0.55
    if cosa == "puerta":
        raiz.location = P + Vector((0, 0.4, 0))
        g["bisagra"].rotation_euler = (0, 0, -1.3 * suave(tlt / 0.8))
        return raiz.location + Vector((0, 0, 1.2)), 1.3
    raiz.location = P + Vector((lado * 0.4, 0.3, 0))
    raiz.scale = (1.0,) * 3
    altura = {"refrigerador": 1.2, "lavadora": 0.85, "estufa": 0.9, "colchon": 0.4, "moto": 0.8}.get(cosa, 0.8)
    return raiz.location + Vector((0, 0, altura)), {"refrigerador": 1.4, "lavadora": 1.15, "estufa": 1.25, "colchon": 1.2, "moto": 1.1}.get(cosa, 1.0)


# dónde cuelga la etiqueta en cada producto: (altura, qué tan enfrente, centro que ve la cámara, tamaño)
ETIQUETA = {"refrigerador": (1.3, 0.75, 1.2, 1.4), "lavadora": (0.62, 0.8, 0.85, 1.15), "estufa": (0.6, 0.85, 0.9, 1.25), "colchon": (0.42, 1.0, 0.45, 1.2), "moto": (0.62, 0.75, 0.75, 1.15)}
CARGADO = {"refrigerador": 0.5, "lavadora": 0.6, "estufa": 0.58, "colchon": 0.62, "moto": 0.6}            # tamaño de lo que carga sobre la cabeza


def cargar_tema(M, e, tk, c):
    """Lo que Tepalcate carga o enseña a su lado es el objeto del tema (el motor pone una tele; aquí se cambia)."""
    tema, tv = M["plan"].get("tema"), M["U"]["pantalla"]
    if tema in (None, "television") or tk["cosa"] == "television" or not (e["brazos"] == "cargar" or e.get("objeto") == "pantalla"):
        return
    lugar = tv.location.copy()
    tv.location = LEJOS
    g = M["B"].get(tema)
    if not g or tk["cosa"] == tema:                 # ya se ve en la toma
        return
    raiz = g["raiz"]
    raiz.location = lugar
    raiz.rotation_euler = tv.rotation_euler.copy()
    raiz.scale = (CARGADO.get(tema, 0.9) if e["brazos"] == "cargar" else 1.0,) * 3


def camara_toma(M, tk, tlt, c, O, tam):
    """Cámara según el plano y el movimiento que pide la toma."""
    cam = M["cam"]
    r = M["C"]["raiz"]
    E = c["E"]
    B = Vector((c["x"], c["y"], c["z"] + 1.0 * E))
    F = cara(M["C"]) @ Vector((0, -0.95, 1.3))
    plano, mov = tk["plano"], tk["camara"]
    dur = max(0.5, tk["fin"] - tk["ini"])
    k = clamp(tlt / dur)
    lado = 1 if tk["n"] % 2 else -1
    if tk["cosa"] in M["I"] and plano == "primer_plano":        # la cara que se ve es la del invitado
        plano, O, tam = "detalle", O + Vector((0, 0, 0.12)), 1.0
    if tk["cosa"] == "pezuna" and plano == "detalle":
        plano = "medio"
    if O is None and plano in ("hombro", "desde_atras"):       # sin nada que ver por encima del hombro, saldría solo la espalda
        plano = "medio"
    elif O is None and plano == "detalle" and tk["cosa"] not in ("cochi", "ojos"):
        plano = "primer_plano"
    elif plano in ("hombro", "desde_atras") and tk["cosa"] in PEGADAS_AL_PISO:    # lo que está en el piso quedaría tapado por la espalda
        plano = "medio"
    O = O if O is not None else B
    if tk["cosa"] == "ticket" and plano in ("medio", "general"):             # desde la derecha, para que Tepalcate no tape la cifra
        tgt = O.lerp(B, 0.35); tgt.z = O.z; pos = tgt + Vector((2.2, -5.6, 0.4)); lens, fst = 32, 8
    elif plano == "general":
        tgt = Vector(((B.x + O.x) * 0.5, B.y, 0.35)); pos = tgt + Vector((lado * 1.2, -11.5, 4.0)); lens, fst = 34, 11
    elif plano == "medio":
        tgt = B.lerp(O, 0.5); tgt.z = 1.05; pos = tgt + Vector((lado * 0.8, -6.6, 1.2)); lens, fst = 30, 5.6
    elif plano == "primer_plano":
        cerca = 3.1 if tk["cosa"] == "ojos" else 3.5      # los dos lentes completos
        tgt = F + Vector((0, 0, -0.05)); pos = F + Vector((lado * 0.3, -cerca, 0.18)); lens, fst = 50, 2.0
    elif plano == "detalle":
        if tk["cosa"] in ("cochi", "ojos"):
            O, tam = F, 1.15
        tgt = O.copy(); pos = O + Vector((lado * 0.35 * tam, -2.3 * tam - 0.4, 0.8 * tam)); lens, fst = 55, 2.4
    elif plano == "desde_arriba":
        tgt = O.lerp(B, 0.5 if tk["cosa"] in CHICAS else 0.12) if tk["cosa"] != "cochi" else B.copy()     # picado alto: se ve la cosa y su tamaño
        tgt.z = max(0.3, tgt.z * 0.8)
        dist = 3.0 + 4.5 * min(tam, 1.6)
        pos = tgt + Vector((lado * 0.4, -0.62 * dist, 0.78 * dist)); lens, fst = 38, 8
    elif plano == "al_ras":
        tgt = O.lerp(B, 0.45); tgt.z = 0.55 + 0.45 * min(tam, 1.5)
        pos = tgt + Vector((lado * 0.6, -(2.2 + 2.4 * min(tam, 1.5)), 0)); pos.z = 0.16; lens, fst = 25, 4.0
    elif plano == "hombro":
        tgt = O.copy(); hacia = -1 if O.x > c["x"] else 1
        if tk["cosa"] in CHICAS:
            tgt = O + Vector((hacia * 0.35, 0, 0)); hacia = -hacia * 0.75
        pos = Vector((c["x"] + hacia * max(0.5 * abs(O.x - c["x"]), 1.25 * E), c["y"] - 1.1 - 1.2 * E, 2.3 * E + c["z"])); lens, fst = 30, 4.0
    else:  # desde_atras
        tgt = Vector((c["x"] * 0.6 + O.x * 0.4, c["y"] + 3.0, 1.4)); pos = Vector((c["x"] + lado * 0.3, c["y"] - 4.2, 2.0)); lens, fst = 28, 8.0
    d = pos - tgt
    f = 1.0
    if mov == "acercar":
        f = lerp(1.12, 0.88, suave(k))
    elif mov == "alejar":
        f = lerp(0.88, 1.12, suave(k))
    aj = M["aj"].get(tk["n"], {})
    f *= aj.get("f", 1.0)
    cam.data.shift_y = -aj.get("sube", 0.0)
    pos = tgt + d * f
    pos.z = max(pos.z, 0.16)                      # al alejarse nunca se mete bajo el piso
    perp = Vector((-d.y, d.x, 0)).normalized() if d.length > 0.01 else Vector((1, 0, 0))
    if mov == "telenovela":                        # tan, tan, TAAAN: tres acercamientos de golpe
        pos = tgt + d * f * (1.7 if tlt < 0.38 else 1.32 if tlt < 0.76 else 1.0 - 0.03 * clamp((tlt - 0.76) / 0.5))
    if mov in ("paneo_izq", "paneo_der", "seguir"):
        s = (1 if mov == "paneo_der" else -1) * lerp(-0.5, 0.5, k) * d.length * 0.12
        if mov == "seguir":
            s = 0.25 * math.sin(tlt * 1.6) * d.length * 0.1
        pos += perp * s
        tgt += perp * s * 0.6
    if mov == "temblor":
        a = 0.025 * d.length * 0.3
        pos += Vector((math.sin(tlt * 61) * a, 0, math.cos(tlt * 47) * a))
    elif mov != "quieta":
        pos += Vector((0, 0, 0.03 * math.sin(tlt * 1.3)))
    cam.location = pos
    q = (tgt - pos).to_track_quat("-Z", "Y")
    rodar = math.radians(11) if mov == "ladeada" or tk.get("luz") == "tension" and mov == "temblor" else 0.0
    if rodar:
        from mathutils import Quaternion
        q = q @ Quaternion((0, 0, 1), rodar * lado)
    cam.rotation_euler = q.to_euler()
    cd = cam.data
    cd.lens = lens
    foco = O if plano in ("detalle", "hombro") else F if plano == "primer_plano" else B
    cd.dof.focus_distance = max(0.3, (foco - pos).length)
    cd.dof.aperture_fstop = fst


LUZ = {  # (color del cielo, fuerza, luz x, color de luz) — None = la del escenario
    "dia": None,
    "calida_recuerdo": ((1.0, 0.7, 0.45), 0.35, 0.95, (1.0, 0.78, 0.55)),
    "noche": ((0.04, 0.06, 0.18), 0.22, 0.55, (0.72, 0.8, 1.0)),
    "tension": ((0.4, 0.04, 0.04), 0.3, 0.85, (1.0, 0.36, 0.3)),
    "revelacion": ((1.0, 1.0, 1.0), 0.75, 1.6, (1.0, 1.0, 1.0)),
}


def luz_toma(M, e, tk):
    amb = AMBIENTE[e["escenario"]]
    preset = LUZ.get(tk.get("luz") or "dia")
    if not preset:
        cielo, fuerza, x, color = amb[0], amb[1], 1.0, amb[3]
    else:
        cielo, fuerza, x, color = preset
        if tk.get("luz") == "tension":      # el rojo va ganando conforme avanza la historia
            k = clamp(tk.get("avance", 0.5))
            mez = 0.45 + 0.55 * k
            cielo = tuple(lerp(a, b, mez) for a, b in zip(amb[0], cielo))
            color = tuple(lerp(a, b, mez) for a, b in zip(amb[3], color))
            fuerza = lerp(amb[1], fuerza, mez)
    _cielo(M, tuple(cielo) + (1,), fuerza)
    for d, kk in M["luces"]:
        d.energy = amb[2] * kk * x
        d.color = color


def _luz_de_estudio(nt, fondo):
    """La cámara sigue viendo el cielo liso, pero lo que brilla (lentes, monedas, esmalte) refleja un estudio de verdad
    (Poly Haven, CC0)."""
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(TEXTURAS / "estudio.hdr"), check_existing=True)
    refl = nt.nodes.new("ShaderNodeBackground")
    mez, rayo = nt.nodes.new("ShaderNodeMixShader"), nt.nodes.new("ShaderNodeLightPath")
    nt.links.new(env.outputs["Color"], refl.inputs["Color"])
    nt.links.new(rayo.outputs["Is Glossy Ray"], mez.inputs["Fac"])
    nt.links.new(fondo.outputs["Background"], mez.inputs[1])
    nt.links.new(refl.outputs["Background"], mez.inputs[2])
    nt.links.new(mez.outputs["Shader"], nt.nodes["World Output"].inputs["Surface"])
    return refl


def _cielo(M, color, fuerza):
    M["fondo"].inputs[0].default_value = color
    M["fondo"].inputs[1].default_value = fuerza
    M["reflejo"].inputs["Strength"].default_value = 0.45 * fuerza * sum(color[:3]) / 3      # de noche refleja poco


def construir(plan, carpeta):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MOLDES.clear()                            # la escena vacía borró los de antes
    sc = bpy.context.scene
    conf = plan.get("tresd", {})
    M = {"plan": plan, "aj": {}}               # aj: ajustes de encuadre de cada toma (los decide ensayar)
    PROTAGONISTA[0] = plan.get("protagonista") or "tepalcate"
    CLIENTE[0], SALA[0], lugares.VERSION[0] = variedad.cliente(plan), variedad.sala(plan), variedad.version(plan)
    M["S"] = hacer_escenarios()
    if any(e["escenario"] == "cobranza" for e in plan["escenas"]) or (sketch3d.toca(plan) or plan.get("corta")) and any(e["escenario"] == "casa" for e in plan["escenas"]):
        sketch3d.oficina(M["S"], carpeta)
    _COL[0] = coleccion("personajes")
    M["C"] = hacer_cochi()
    quienes = {e["invitado"] for e in plan["escenas"] if e.get("invitado")}
    quienes |= {x["cosa"] for x in plan.get("tomas", []) if x["cosa"] in ("vendedor", "cobrador", "tia", "vecino")}
    M["K"] = sketch3d.construir(plan, carpeta, M) if sketch3d.toca(plan) else None      # la familia de barro
    if M["K"] and plan.get("corta"):
        sketch3d.platos(plan)
    quienes -= set(sketch3d.BARROS)
    M["I"] = {t: hacer_invitado(t) for t in sorted(quienes)}
    M["U"] = hacer_utileria(plan, carpeta)
    if any(e.get("gag") == "grillos" for e in plan["escenas"]):
        M["paja"] = _bola_de_paja()
    M["H"] = hacer_hormigas(carpeta) if (any(e.get("hormigas") for e in plan["escenas"]) or
                                          any(x["cosa"] == "hormigas" for x in plan.get("tomas", []))) else None
    M["B"] = hacer_biblioteca(plan, carpeta) if plan.get("tomas") else {}
    luces = []
    for loc, energia, tam in (((-4.5, -6, 7), 1.0, 5), ((5, -4, 3.5), 0.28, 7), ((0, 5, 6), 0.4, 4)):
        d = bpy.data.lights.new("luz", "AREA")
        d.size = tam
        o = bpy.data.objects.new("luz", d)
        o.location = loc
        o.rotation_euler = (Vector((0, 0, 1)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)
        luces.append((d, energia))
    M["luces"] = luces
    w = bpy.data.worlds.new("mundo")
    w.use_nodes = True  # noqa
    sc.world = w
    M["fondo"] = w.node_tree.nodes["Background"]
    M["reflejo"] = _luz_de_estudio(w.node_tree, M["fondo"])
    w.cycles.sampling_method = "NONE"          # el estudio solo se refleja, no alumbra: así no hace más lento el dibujo
    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cd.lens = 32
    cd.dof.use_dof = True
    M["cam"] = cam
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = int(conf.get("muestras", 8))
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 2
    sc.cycles.denoising_prefilter = "FAST"
    sc.cycles.use_adaptive_sampling = False
    sc.render.use_persistent_data = True
    sc.render.resolution_x = int(conf.get("ancho", 540))
    sc.render.resolution_y = sc.render.resolution_x * 16 // 9
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.compression = 10
    sc.view_settings.view_transform = "Standard"
    if conf.get("gpu"):
        usar_gpu(sc)
    M["ambiente"] = ambiente3d.construir(M)
    M["acciones"] = acciones3d.construir(M)
    M["calle"] = None
    if any(tk.get("realista") for tk in plan.get("tomas") or []):
        try:
            assert M["K"], "sin la puesta en escena del sketch"
            M["calle"] = realista.construir(M)
        except Exception as ex:                # plan B: esas tomas salen en la sala, como siempre
            print(f"[3D] sin calle realista: {ex}", flush=True)
            for tk in plan["tomas"]:
                tk.pop("realista", None)
        realista.separar(plan)
    return M


def usar_gpu(sc):
    """Si la computadora tiene tarjeta gráfica, la usa (mucho más rápido)."""
    try:
        pref = bpy.context.preferences.addons["cycles"].preferences
        for tipo in ("OPTIX", "CUDA", "METAL", "HIP", "ONEAPI"):
            try:
                pref.compute_device_type = tipo
                pref.get_devices()
                activos = [d for d in pref.devices if d.type != "CPU"]
                if activos:
                    for d in pref.devices:
                        d.use = True
                    sc.cycles.device = "GPU"
                    print(f"[3D] tarjeta gráfica: {activos[0].name} ({tipo})")
                    return True
            except Exception:
                continue
    except Exception:
        pass
    print("[3D] sin tarjeta gráfica: uso el procesador")
    return False


# ------------------------------------------------------------------ transiciones
FLOTAN = ("cartel", "calendario")
ANTES, DESPUES = 0.17, 0.33                   # segundos que la cámara usa para pasar de una toma a la otra


def _piezas(M):
    """Todo lo que se mueve cuando la cámara viaja de una toma a otra: los de la sala, sus cosas y las luces."""
    if "piezas" not in M:
        raices = [M["C"]["raiz"]] + [o for o in M["K"]["raices"] if o is not None]
        M["piezas"] = list({o.name: o for r in raices for o in (r, *r.children_recursive)}.values())
        M["focos_k"] = [o for o in bpy.data.objects if o.type == "LIGHT" and o.data in (M["K"]["contra"], M["K"]["cara"])]
    return M["piezas"]


def _retrato(M):
    cam = M["cam"]
    return ([o.matrix_basis.copy() for o in _piezas(M)], [(o.location.copy(), o.data.energy) for o in M["focos_k"]],
            (cam.location.copy(), cam.rotation_euler.to_quaternion(), cam.data.lens, cam.data.shift_y, cam.data.dof.focus_distance, cam.data.dof.aperture_fstop))


def _mezclar(M, a, b, u):
    """Deja la escena entre dos retratos: u = 0 es el primero y u = 1 el segundo."""
    for o, x, y in zip(_piezas(M), a[0], b[0]):
        if x == y or (x.translation.z < -30) != (y.translation.z < -30):      # lo que solo está en una toma, se queda como en la que manda
            continue
        (p, q, r), (p2, q2, r2) = x.decompose(), y.decompose()
        o.matrix_basis = Matrix.LocRotScale(p.lerp(p2, u), q.slerp(q2, u), r.lerp(r2, u))
    for o, (p, w), (p2, w2) in zip(M["focos_k"], a[1], b[1]):
        if p.z > -30 and p2.z > -30:
            o.location, o.data.energy = p.lerp(p2, u), lerp(w, w2, u)
    cam, (p, q, *x), (p2, q2, *y) = M["cam"], a[2], b[2]
    cam.location, cam.rotation_euler = p.lerp(p2, u), q.slerp(q2, u).to_euler()
    cam.data.lens, cam.data.shift_y, cam.data.dof.focus_distance, cam.data.dof.aperture_fstop = (lerp(i, j, u) for i, j in zip(x, y))


def cambio_en(plan, t):
    """El cambio de toma que está pasando en este instante: (toma que se va, toma que llega) o None."""
    if not plan.get("corta"):
        return None
    ts = plan.get("tomas") or []
    return next(((a, b) for a, b in zip(ts, ts[1:]) if b["ini"] - ANTES < t < b["ini"] + DESPUES), None)


def poner(M, t):
    """Un instante del video. En los videos cortos las tomas no brincan: si comparten la sala, la cámara viaja de una
    a otra; si no, el corte cae a media carrera de la cámara, que termina de llegar en la toma siguiente."""
    c = cambio_en(M["plan"], t)
    if not c:
        return _poner(M, t)
    corte = c[1]["ini"]
    # suave de punta a punta, y a la mitad del viaje justo en el corte
    u = 0.5 * clamp((t - corte + ANTES) / ANTES) ** 2 if t < corte else 1 - 0.5 * (1 - clamp((t - corte) / DESPUES)) ** 2
    va, viene = min(t, corte - 1e-3), max(t, corte + 1e-3)
    if not c[1].get("fluida"):
        _poner(M, t)
        cam = M["cam"]
        if realista.cambia(*c):                              # de la calle a la sala: volteón de cámara
            return realista.voltear(M, u, t < corte, [M["U"][k] for k in FLOTAN if not _guardado(M["U"][k])])
        d = cam.data.dof.focus_distance
        paso = 0.24 * d * u if t < corte else -0.24 * d * (1 - u)
        avance = cam.rotation_euler.to_matrix() @ Vector((0, 0, -1)) * paso
        cam.location += avance
        for k in FLOTAN:                                     # los letreros van pegados a la cámara
            if not _guardado(M["U"][k]):
                M["U"][k].location += avance
        cam.data.dof.focus_distance = max(0.3, d - paso)
        return None
    otra, manda = (viene, va) if t < corte else (va, viene)      # al final se pone la que manda: suyos son letras, bocas y gags
    _poner(M, otra)
    a = _retrato(M)
    _poner(M, manda)
    b = _retrato(M)
    _mezclar(M, *((b, a) if t < corte else (a, b)), u)
    quieto, tl, tt = M["quieto"]
    poner_objetos(M["U"], M["C"], quieto, tl, tt, dict(x=0, y=0, z=0, E=0.82, giro=0, mano=Vector()), M["plan"], M["cam"])


def fotografiar(M, t, fps, destino):
    """Dibuja un cuadro. Mientras la cámara viaja, sale barrido como en una cámara de verdad."""
    sc, cam = bpy.context.scene, M["cam"]
    viaja = cambio_en(M["plan"], t) is not None or acciones.fuerte(M["plan"], t, 0.6) is not None or bool((toma_en(M["plan"], t)[0] or {}).get("realista"))
    # si se pelean o se caen, también salen barridos los cuerpos: cada brazo según lo rápido que va
    fuerte, gente = acciones.fuerte(M["plan"], t), []
    if viaja:
        if fuerte and M["K"]:
            gente = [C for C in M["K"]["gente"].values() if "tronco" in C]
        huesos, mallas = [C[k] for C in gente for k in ("raiz", "tronco", "cabeza")], [q.o for C in gente for q in C["mallas"]]
        lados, gestos = [], []
        for k in (-1, 1):
            corte = (cambio_en(M["plan"], t) or (None, None))[1] or toma_en(M["plan"], t)[0]
            tt = max(0.0, t + 0.25 * k / fps)
            if not corte.get("fluida") and (tt < corte["ini"]) != (t < corte["ini"]) or (toma_en(M["plan"], tt)[0] or {}).get("realista") != (toma_en(M["plan"], t)[0] or {}).get("realista"):      # del otro lado del corte ya es otra toma
                tt = t
            poner(M, tt)
            lados.append((k, cam.location.copy(), cam.rotation_euler.copy(), cam.data.lens, [M["U"][x].matrix_basis.copy() for x in FLOTAN]))
            if gente:
                pugberto.peinar()
                gestos.append(([o.matrix_basis.copy() for o in huesos], [pugberto._todos(o).copy() for o in mallas]))
        poner(M, t)
        antes = cam.rotation_euler.copy()
        flotan = [(j, M["U"][x], M["U"][x].matrix_basis.copy()) for j, x in enumerate(FLOTAN) if not _guardado(M["U"][x])]
        for k, p, r, lente, sueltos in lados:
            r.make_compatible(antes)
            cam.location, cam.rotation_euler, cam.data.lens = p, r, lente
            for quien, que in ((cam, "location"), (cam, "rotation_euler"), (cam.data, "lens")):
                quien.keyframe_insert(que, frame=10 + 0.25 * k)
            for j, o, suya in flotan:
                if sueltos[j].translation.z > -30:
                    o.matrix_basis = sueltos[j]
                    for que in ("location", "rotation_euler", "scale"):
                        o.keyframe_insert(que, frame=10 + 0.25 * k)
        suyas = [o.matrix_basis.copy() for o in huesos]
        for j, k in enumerate((-1, 1) if gente else ()):
            for i, o in enumerate(huesos):
                if (gestos[j][0][i].translation - suyas[i].translation).length < 1.5:      # más que eso no es un movimiento, es un corte
                    m = gestos[j][0][i]
                    o.location, o.scale = m.translation, m.to_scale()
                    o.rotation_euler = m.to_euler("XYZ", suyas[i].to_euler())
                    for que in ("location", "rotation_euler", "scale"):
                        o.keyframe_insert(que, frame=10 + 0.25 * k)
        if gente:
            pugberto.peinar()
            for o, a, b in zip(mallas, gestos[0][1], gestos[1][1]):
                v = o.data.attributes.get("velocity") or o.data.attributes.new("velocity", "FLOAT_VECTOR", "POINT")
                v.data.foreach_set("vector", ((b - a) * 2 * sc.render.fps / sc.render.fps_base).astype("float32").ravel())
        sc.frame_set(10)
    else:
        poner(M, t)
    sc.render.use_motion_blur, sc.render.motion_blur_shutter = viaja, 0.5
    sc.render.filepath = str(destino)
    pugberto.peinar()
    bpy.ops.render.render(write_still=True)
    if viaja:
        cam.animation_data_clear()
        cam.data.animation_data_clear()
        for _, o, suya in flotan:
            o.animation_data_clear()
        for o, suya in zip(huesos, suyas):
            o.animation_data_clear()
            o.matrix_basis = suya
        for o in mallas:
            if o.data.attributes.get("velocity"):
                o.data.attributes.remove(o.data.attributes["velocity"])


def _poner(M, t):
    plan = M["plan"]
    M["C"] = M.setdefault("principal", M["C"])
    esc = plan["escenas"]
    i = next((k for k, e in enumerate(esc) if t < e["fin"] - 1e-6), len(esc) - 1)
    e = esc[i]
    tl = max(0.0, t - e["ini"])
    tk, tlt = toma_en(plan, t)
    if tk:                                   # formato con tomas: la toma manda en cara, invitado, luz y cámara
        e = dict(e)
        e["expresion"] = tk.get("emocion") or e["expresion"]
        es_inv = tk["cosa"] in M["I"]
        duo = e.get("invitado") if e.get("habla") and tk["cosa"] in ("cochi",) + tomas_mod.PARTES_COCHI and tk["plano"] in ("medio", "general", "al_ras", "desde_arriba") else None
        e["invitado"] = tk["cosa"] if es_inv else duo
        if e.get("gag") == "cuernos" and tl >= e["t_gag"]:
            tk = dict(tk, luz="tension")
        e["invitado_sigue"] = bool(tk.get("invitado_sigue"))
        e["hormigas"] = tk.get("hormigas") if tk["cosa"] == "hormigas" else None
        if tk["cosa"] == "calendario":           # el calendario que se enseña lleva la cuenta; no flota otro enfrente
            m = "".join(ch for ch in str(tk.get("texto") or "") if ch.isdigit())
            e["va_en"] = tomas_mod.va_en(e, tl) if e.get("calendario") else m
        if tk["plano"] == "detalle" or tk["cosa"] == "calendario":
            e["calendario"] = None               # en un detalle no se encima el calendario que flota
        e["en_calculadora"] = tomas_mod.en_calculadora(e, tk, tl)
        e["brazos"], e["brazos_prev"] = (tomas_mod.brazos_en_toma(tk, b) for b in (e["brazos"], e["brazos_prev"]))
        if tk["cosa"] != "cochi":
            e["objeto"] = None
            if e["brazos"] == "cargar":
                e["brazos"] = "cadera"               # ya hay algo que ver a su lado
            if tk["cosa"] == "pezuna":
                e["brazos"] = e["brazos_prev"] = "pagar"
            elif e["brazos"] == "calculadora":
                e["brazos"] = e["brazos_prev"] = "abajo"     # la calculadora está en la mesa, o la toma enseña otra cosa
    for nombre, s in M["S"].items():
        s["col"].hide_render = nombre != e["escenario"]
    sketch3d.decorar(M["S"], e["escenario"])
    if M["K"]:
        sketch3d.guardar(M)
    if tk:
        luz_toma(M, e, tk)
    else:
        amb = AMBIENTE[e["escenario"]]
        _cielo(M, amb[0] + (1,), amb[1])
        for d, k in M["luces"]:
            d.energy = amb[2] * k
            d.color = amb[3]
    animar_escenario(M["S"], e["escenario"], t)
    realista.vestir(M, tk, t)
    if tk and M["K"] and sketch3d.es_suya(tk, e):      # sketch de familia: otra puesta en escena, otra cámara
        sketch3d.poner(M, e, tk, tl, tlt, t)
        ambiente3d.poner(M, t)
        realista.camara(M, tk, tlt)
        ambiente3d.sacudir(M, t)
        return acciones3d.poner(M, t)
    prev = esc[i - 1]["posicion"] if (i > 0 and not e["corte"]) else None
    if tk and M["K"] and "cabeza" in M["C"] and tk["cosa"] not in tomas_mod.PARTES_COCHI and e.get("habla") in M["K"]["gente"]:
        M["C"]["raiz"].location = LEJOS                # junto a la cosa se ve a quien está hablando de ella
        M["C"] = M["K"]["gente"][e["habla"]]
    c = mover_cochi(M["C"], e, tl, t, prev)
    if tk and tk["plano"] in ("hombro", "desde_atras") and tk["cosa"] not in ("cochi", "ojos") + PEGADAS_AL_PISO:      # Tepalcate voltea hacia lo que está viendo
        M["C"]["raiz"].rotation_euler.z += math.pi - (0.5 * lugar_de_cosa(tk, c, e)[1] if tk["cosa"] in CHICAS else 0)
    poner_invitado(M["I"], e, tl if not tk else 1.0, t, c["x"])
    poner_letrero(M["U"], e, t, M["aj"].get(tk["n"], {}).get("letrero", (0.0, 0.0)) if tk else (0.0, 0.0))
    if tk:
        O, tam = poner_cosa(M, tk, tlt, t, c, e)
        if e["invitado"] and tk["cosa"] not in tomas_mod.PARTES_COCHI:
            O, tam = M["I"][e["invitado"]]["raiz"].location + Vector((0, 0, 1.6)), 1.2
        camara_toma(M, tk, tlt, c, O, tam)
        poner_objetos(M["U"], M["C"], e, tl, t, c, plan, M["cam"])
        poner_cosa(M, tk, tlt, t, c, e)
        cargar_tema(M, e, tk, c)
        realista.camara(M, tk, tlt)
        if tk["cosa"] == "ticket" and tk["plano"] == "detalle":
            M["C"]["raiz"].location = LEJOS      # la cuenta de cerca se lee sola, sin media cara de Tepalcate en la orilla
        if "ticket" in M["U"] and tk["cosa"] != "ticket" and tk["plano"] in ("primer_plano", "detalle"):
            M["U"]["ticket"].location = M["U"]["impresora"].location = LEJOS      # detrás de una cara saldría a la mitad
    else:
        poner_camara(M["cam"], e, tl, c, float(plan.get("ajustes", {}).get("intensidad_camara", 1.0)))
        poner_objetos(M["U"], M["C"], e, tl, t, c, plan, M["cam"])
    if M.get("H"):
        poner_hormigas(M["H"], e, tl if not tk else tlt, t, c)
    if M.get("paja"):                              # la bola de paja del silencio incómodo
        o, u = M["paja"], (tl - e["t_gag"]) / 1.5 if e.get("gag") == "grillos" else -1
        if 0 <= u <= 1:
            o.location = (lerp(4.2, -4.2, u), -1.5, 0.42 + 0.3 * abs(math.sin(u * math.pi * 3)))
            o.rotation_euler = (0.3, -u * 14, 0.4)
        else:
            o.location = LEJOS


# ------------------------------------------------------------------ ensayo: encuadre de cada toma antes de dibujar
CORRE_LETRERO = [(x, z) for z in (0.0, -0.4, -0.8) for x in (0.0, -0.7, 0.7, -1.4, 1.4, -2.1, 2.1)]


def _proyectar(cam, puntos):
    """Caja en la pantalla (0 a 1, con 0 arriba) de unos puntos del mundo; None si alguno queda detrás de la cámara."""
    inv = (Matrix.Translation(cam.location) @ cam.rotation_euler.to_matrix().to_4x4()).inverted()
    k = cam.data.lens / 36
    xs, ys = [], []
    for p in puntos:
        q = inv @ Vector(p)
        if q.z > -0.05:
            return None
        xs.append(0.5 + q.x / -q.z * k * 16 / 9)
        ys.append(0.5 - q.y / -q.z * k + cam.data.shift_y)
    return (min(xs), min(ys), max(xs), max(ys))


def guardar_todo(M):
    """Quita de la vista a los actores y las cosas de este motor (el sketch de familia pone los suyos)."""
    M["C"]["raiz"].location = LEJOS
    for g in list(M["B"].values()) + list(M["I"].values()):
        (g["raiz"] if isinstance(g, dict) else g).location = LEJOS


def _guardado(o):
    return _mundo(o).translation.z < -30


def _esquinas(o):
    m = _mundo(o)
    return [m @ Vector(v) for v in o.bound_box]


def _familia(M, raiz):
    """Las piezas visibles que cuelgan de `raiz`. Quién cuelga de quién se apunta una sola vez: preguntarlo es lento."""
    if "hijos" not in M:
        M["hijos"] = {}
        for o in bpy.data.objects:
            if o.parent:
                M["hijos"].setdefault(o.parent.name, []).append(o)
    out = []
    for h in M["hijos"].get(raiz.name, []):
        out += [h] * (h.type in ("MESH", "FONT") and not h.hide_render) + _familia(M, h)
    return out


def _cajas_ahora(M, tk):
    """Qué se ve en este instante: letras, letrero, ojos y lo que la toma enseña."""
    letras = tuple(c.body for c in bpy.data.curves if hasattr(c, "body"))
    if letras != M.get("letras"):               # solo un texto nuevo cambia de tamaño y hay que volver a medirlo
        M["letras"] = letras
        bpy.context.view_layer.update()
    cam, U, B = M["cam"], M["U"], M["B"]
    if M["K"] and M["K"]["vista"]:
        return sketch3d.cajas(M)
    textos, completas, bocas = [], [], []
    raices = [g["raiz"] for k, g in B.items() if isinstance(g, dict) and k != "mesa" and not k.startswith("monton") and k != "pezuna"]
    completas += [_proyectar(cam, [p for o in g["piezas"] if not _guardado(o) for p in _esquinas(o)])
                  for k, g in B.items() if k.startswith("monton_") and not _guardado(g["raiz"])]
    raices += [U["pantalla"], U["calculadora"], U["calendario"]]
    for raiz in dict.fromkeys(raices):
        if _guardado(raiz):
            continue
        fam = _familia(M, raiz)
        flota = raiz is U["calendario"] and _mundo(raiz).to_scale().x < 0.6      # el calendario que va frente a la cámara
        if not flota:
            completas.append(_proyectar(cam, [p for o in fam for p in _esquinas(o)]))
        if raiz is U["calendario"]:
            textos += [(_proyectar(cam, _esquinas(o)), flota) for o in (U["cal_titulo"], U["cal_num"])]
        for o in fam:
            textos += [(c, False) for c in _letras(cam, o)]
    if "ticket" in U and not _guardado(U["ticket"]):
        c = _proyectar(cam, [Vector((p.x, p.y, max(p.z, 0.5))) for p in _esquinas(U["ticket"])])      # lo que ya salió de la ranura
        textos.append((c, False))
        completas.append(c)
    if not _guardado(U["cartel"]):
        textos.append((_proyectar(cam, _esquinas(U["borde"])), True))
    for r in [g["raiz"] for g in M["I"].values() if not _guardado(g["raiz"])]:
        completas.append(_proyectar(cam, [_mundo(r) @ Vector((x, 0, z)) for x in (-0.5, 0.5) for z in (1.4, 2.6)]))
        if tk["plano"] in ("primer_plano", "detalle"):      # de cerca, el subtítulo no le tapa la boca ni los ojos
            bocas.append(_proyectar(cam, [_mundo(r) @ Vector((x, -0.45, z)) for x in (-0.24, 0.24) for z in (1.64, 2.1)]))
    r = M["C"]["raiz"]
    de_frente = (_mundo(r).to_3x3() @ Vector((0, -1, 0))).dot(cam.location - _mundo(r).translation) > 0
    ojos = _proyectar(cam, [cara(M["C"]) @ Vector((x, -1.02, z)) for x in (-0.81, 0.81) for z in (0.92, 1.6)]) if de_frente and not _guardado(r) else None
    cuerpo = _proyectar(cam, [_mundo(r) @ Vector((x, y, z)) for x in (-1.12, 1.12) for y in (-0.8, 0.8) for z in (0.0, 1.9 if "cabeza" not in M["C"] else 2.5)])
    letrero, puntos = None, []
    if not _guardado(U["letrero"]):
        puntos = _esquinas(U["let_marco"])
        letrero = _proyectar(cam, puntos)
    return {"textos": [x for x in textos if x[0]], "completas": [x for x in completas if x], "ojos": ojos, "cuerpo": cuerpo, "letrero": letrero, "bocas": [x for x in bocas if x],
            "movido": {k: _proyectar(cam, [p + Vector((k[0], 0, k[1])) for p in puntos]) for k in CORRE_LETRERO} if puntos else {}}


def _letras(cam, o):
    """Los renglones con letras de una pieza con imagen."""
    if "textos" not in o:
        return []
    v = list(o["textos"])
    xs, ys = [p[0] for p in o.bound_box], [p[1] for p in o.bound_box]
    m, out = _mundo(o), []
    for k in range(0, len(v), 4):
        u0, v0, u1, v1 = v[k:k + 4]
        pts = [m @ Vector((lerp(min(xs), max(xs), u), lerp(max(ys), min(ys), w), 0)) for u in (u0, u1) for w in (v0, v1)]
        c = _proyectar(cam, pts)
        if c:
            out.append(c)
    return out


def ensayar(M):
    """Antes de dibujar, prueba cada toma sin dibujarla y corrige su encuadre: se aleja hasta que lo que enseña
    cabe completo, sube la escena para dejarle lugar al subtítulo y mueve (o quita) el letrero si saldría cortado.
    Devuelve las cajas de cada toma para acomodar los subtítulos y para el supervisor."""
    out = []
    plan = M["plan"]
    M["ensaya"] = True                                  # el encuadre se mide sin los golpes a la cámara
    # para medir no hacen falta los escenarios ni los acabados finos: se apagan solo durante el ensayo
    finos = [m for o in bpy.data.objects for m in o.modifiers if m.show_viewport]
    for m in finos:
        m.show_viewport = False
    capas = [bpy.context.view_layer.layer_collection.children[x["col"].name] for x in M["S"].values()]
    for x in capas:
        x.exclude = True
    for tk in (_sin_espalda(plan, x) for x in plan.get("tomas") or []):
        aj = M["aj"][tk["n"]] = {"f": 1.0, "sube": 0.0, "letrero": None}
        dur = tk["fin"] - tk["ini"]
        cara = (tk["plano"] == "primer_plano" and tk["cosa"] not in M["I"]) or (tk["plano"] == "detalle" and tk["cosa"] in ("cochi", "ojos"))
        tiempos = [tk["ini"] + max(min(0.36, 0.6 * dur), f * dur) + 1e-4 for f in (0.0, 0.5, 0.97)]

        def ver():
            r = []
            for t in tiempos:
                _poner(M, t)
                r.append(_cajas_ahora(M, tk))
            return r

        abierto = tk["plano"] in ("medio", "general", "desde_arriba", "al_ras")
        if M["K"]:
            _poner(M, tiempos[0])
            if M["K"]["vista"]:                         # en el sketch manda la puesta: cara de alguien, varios de cuerpo entero o una cosa
                cara, abierto = M["K"]["vista"]["modo"] == "cara", M["K"]["vista"]["modo"] == "elenco"

        def deben(v):
            q = [] if cara else list(v["completas"])
            if tk.get("realista") and M.get("calle") and not cara:      # afuera la tele y lo que se lee caben junto con la gente
                q += [c for c, flota in v["textos"] if not flota] + list(v["bocas"])
            return q + ([v["cuerpo"]] if abierto and v["cuerpo"] else [v["ojos"]] if cara and v["ojos"] else [])      # en planos abiertos cabe entero

        vistas = ver()
        if cara and any(encuadre.cortada(c) for v in vistas for c in v["completas"]):
            aj["sin_cosa"] = True                       # en un acercamiento a la cara no sale media cosa
            vistas = ver()
        fija = M["K"] and M["K"]["vista"] and M["K"]["vista"]["modo"] == "cosa"      # ya viene compuesta
        def centra(v):                                  # en la calle el lente abierto manda a la gente a la orilla
            for _ in range(2 if tk.get("realista") and M.get("calle") and not cara and not fija else 0):
                realista.centrar(aj, v, deben)
                v = ver()
            return v

        vistas = centra(vistas)
        for _ in range(0 if fija else 9):               # alejarse hasta que quepa
            if all(c[0] >= 0.03 and c[2] <= 0.97 and c[3] - c[1] <= 0.6 for v in vistas for c in deben(v)):
                break
            aj["f"] *= 1.09
            vistas = centra(ver())
        if abierto and aj["f"] == 1.0:                  # y acercarse si sobra piso: lo que se cuenta llena el cuadro
            llena = 0.7 if tk["plano"] == "general" and plan.get("formato") != "comedia" else 0.84
            for _ in range(10):
                antes, aj["f"] = (aj["f"], vistas), aj["f"] * 0.94
                vistas = ver()
                if any(c[0] < 0.06 or c[2] > 0.94 or c[3] - c[1] > 0.45 for v in vistas for c in deben(v)) or any(
                        max(c[2] for c in q) - min(c[0] for c in q) > llena for q in map(deben, vistas) if q):
                    aj["f"], vistas = antes
                    break
        # subir la escena para que quede un renglón libre entre 55 y 75% de la altura
        fijas = [c for v in vistas for c, flota in v["textos"] if flota]
        mueven = [c for v in vistas for c, flota in v["textos"] if not flota] + ([v["ojos"] for v in vistas if v["ojos"]] if cara else []) + [c for v in vistas for c in v["bocas"]]

        ensena = [c for v in vistas for c in v["completas"] + ([v["cuerpo"]] if abierto and v["cuerpo"] else [])]

        def estorbo(sube):
            cs = fijas + [(a, b - sube, c, d - sube) for a, b, c, d in mueven]
            mejor = min(sum(encuadre.encima((0.1, y - 0.045, 0.9, y + 0.045), c) for c in cs) for y in encuadre.ALTURAS)
            arriba = sum(max(0.0, 0.02 - c[1]) for c in cs)
            abajo = sum(max(0.0, c[3] - 0.98) for c in cs)
            tapa = sum(encuadre.encima(f, (a, b - sube, c, d - sube)) for f in fijas for a, b, c, d in ensena)      # la cifra no tapa lo que se enseña
            return mejor + 1.5 * tapa / len(vistas) + 5 * arriba + 5 * abajo + 0.25 * abs(sube)
        aj["sube"] = min([0.02 * k for k in range(-4, 17)], key=estorbo) if not fija and (mueven or (fijas and ensena)) else 0.0
        # letrero: completo o nada
        aj["letrero"] = (0.0, 0.0)
        vistas = ver()

        def cabe(corre):
            if tk.get("tapa_letrero"):                  # arriba va un gráfico
                return False
            for v in vistas:
                l = v["movido"].get(corre)
                if not l or encuadre.visible(l) < 0.999 or any(encuadre.encima(q, l) > 0 for q in [x[0] for x in v["textos"]] + v["completas"]):
                    return False
            return True
        aj["letrero"] = next((k for k in CORRE_LETRERO if cabe(k)), None)
        for v in vistas:
            v["letrero"] = v["movido"].get(aj["letrero"])
        cajas = []
        cortes = [0.0] + [(a + b) / 2 - tk["ini"] for a, b in zip(tiempos, tiempos[1:])] + [dur]
        for v, a, b in zip(vistas, cortes, cortes[1:]):          # cada vista vale para su parte de la toma
            cuando = {"desde": round(a, 3), "hasta": round(b, 3)}
            cajas += [{"clase": "texto", "caja": c, **cuando} for c, _ in v["textos"]]
            cajas += [{"clase": k, "caja": v[k], **cuando} for k in ("ojos", "letrero") if v[k]]
            cajas += [{"clase": "boca", "caja": c, **cuando} for c in v["bocas"]]
            cajas += [{"clase": "personaje", "caja": v["cuerpo"], **cuando}] if abierto and v["cuerpo"] else []
        e = plan["escenas"][tk["escena"]]
        out.append({"n": tk["n"], "ini": tk["ini"], "fin": tk["fin"], "cajas": cajas, "cara": cara,
                    "manos_en_ojos": cara and not (M["K"] and M["K"]["vista"]) and tomas_mod.brazos_en_toma(tk, e["brazos"]) == "tapar_ojos", "ajuste": dict(aj)})
    for m in finos:
        m.show_viewport = True
    for x in capas:
        x.exclude = False
    M["ensaya"] = False
    return out


def cuadros_de(plan, tk):
    """Números del primer y del último cuadro de una toma, contados igual que toma_en."""
    fps = int(plan.get("tresd", {}).get("fps", 12))
    total = round(plan["total"] * fps)
    suyos = [n for n in range(max(0, int(tk["ini"] * fps) - 2), min(total, int(tk["fin"] * fps) + 3)) if (toma_en(plan, n / fps)[0] or {}).get("n") == tk["n"]]
    if plan.get("corta"):                     # el viaje de la cámara entre tomas siempre lo dibuja Blender: la IA solo hace lo de en medio
        quietos = [n for n in suyos if cambio_en(plan, n / fps) is None]
        suyos = quietos if len(quietos) > 1 else suyos
    return suyos[0], suyos[-1]


def dibujar_claves(plan, carpeta, escoger):
    """Dibuja el primer y el último cuadro de las tomas que "escoger" elija después de ver el ensayo.
    Son las fotos entre las que actúa la IA (motor_ia.py). El letrero del lugar se quita: la IA deforma las letras."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    M = construir(plan, carpeta)
    cajas = ensayar(M)
    fps, sc, out = int(plan["tresd"]["fps"]), bpy.context.scene, []
    for tk in escoger(cajas):
        a, b = cuadros_de(plan, tk)
        M["aj"][tk["n"]]["letrero"] = None
        fotos = []
        for cual, n in (("primera", a), ("ultima", b)):
            foto = carpeta / f"toma-{tk['n']:02d}-{cual}.png"
            if not foto.exists():
                fotografiar(M, n / fps, fps, foto)
            fotos.append(foto.name)
        out.append({"n": tk["n"], "cuadros": [a, b], "fotos": fotos})
        print(f"[3D] fotos de la toma {tk['n'] + 1}: cuadros {a} y {b}", flush=True)
    return out, cajas


def main():
    plan = json.load(open(sys.argv[1], encoding="utf-8"))
    carpeta = Path(sys.argv[2])
    carpeta.mkdir(parents=True, exist_ok=True)
    fps = int(plan.get("tresd", {}).get("fps", 12))
    total = round(plan["total"] * fps)
    de_la_ia = set()                          # --sin lista.json: cuadros que ya hizo la IA; aquí no se dibujan
    if "--sin" in sys.argv:
        k = sys.argv.index("--sin")
        lista = Path(sys.argv[k + 1])
        del sys.argv[k:k + 2]
        if lista.exists():
            for x in json.loads(lista.read_text(encoding="utf-8")).get("tomas", []):
                de_la_ia |= set(range(x["cuadros"][0], x["cuadros"][1] + 1))
    parte = [int(x) for x in sys.argv.pop(3).split("/")] if len(sys.argv) > 3 and "/" in sys.argv[3] else None
    a = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    b = int(sys.argv[4]) if len(sys.argv) > 4 else total
    sueltos = [int(x) for x in sys.argv[5].split(",")] if len(sys.argv) > 5 else None
    if parte:                                 # salteados, para que a todas las máquinas les toque trabajo parecido
        sueltos = [n for n in range(total) if n not in de_la_ia][parte[0]::parte[1]]
    pendientes = [n for n in (range(a, min(b, total)) if sueltos is None else sueltos) if not (carpeta / f"{n:05d}.png").exists()]
    if not pendientes and (carpeta / "cajas.json").exists():
        return
    M = construir(plan, carpeta)
    t0 = time.time()
    (carpeta / "cajas.json").write_text(json.dumps(ensayar(M)), encoding="utf-8")
    print(f"[3D] ensayo de encuadres: {time.time() - t0:.0f} s", flush=True)
    sc = bpy.context.scene
    t0 = time.time()
    for k, n in enumerate(pendientes):
        fotografiar(M, n / fps, fps, carpeta / f"{n:05d}.png")
        if k % 15 == 0 or len(pendientes) < 15:
            print(f"[3D] cuadro {n} de {total} ({(time.time() - t0) / (k + 1):.1f} s por cuadro)", flush=True)


if __name__ == "__main__":
    main()
