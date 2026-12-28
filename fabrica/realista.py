"""La calle realista: jacarandas, adoquín, neblina y cámara de cine para las tomas fuertes (el gancho y el final).

La puesta en escena no cambia: en esas tomas se guarda la sala y en su lugar aparece la calle, con su luz y su lente.
`marcar` escoge las tomas (se llama al planear), `construir` arma la calle, `vestir` la prende o la apaga en cada
cuadro y `camara` baja la cámara y le da los giros. Si algo falta o falla, la toma sale en la sala, como siempre."""
import math
import random
from pathlib import Path

ESCENARIOS = ("casa",)                    # de dónde se puede salir a la calle
S = 1.95                                  # tamaño de la calle junto a los personajes
LENTE = 27                                # abierto y de cerca: así se siente el espacio
ABRE, GIRO = math.radians(26), 1.15       # cuánto rodea a los personajes, y cuánto voltea en el cambio de lugar
T = bpy = np = Matrix = Vector = None      # se cargan al construir: marcar no necesita Blender


# ------------------------------------------------------------------ qué tomas
def _puede(tk, e):
    return e.get("escenario") in ESCENARIOS and not any(tk.get(k) for k in ("cae", "faltan", "entra")) \
        and tk["cosa"] not in ("cuentota", "panza", "chancla", "calculadora", "ticket", "calendario") \
        and not any(e.get(k) for k in ("contador", "cuenta", "calendario", "hormigas"))


def marcar(plan, ajustes):
    """Apunta en el plan las primeras y las últimas tomas que salen a la calle. Regresa cuántas."""
    r = (ajustes.get("imagen") or {}).get("realista") or {}
    ts = plan.get("tomas") or []
    for tk in ts:
        tk.pop("realista", None)
    if not r.get("activo") or not plan.get("corta") or len(ts) < 6:
        return 0
    for lista, tope in ((ts[:len(ts) // 3], r.get("segundos_gancho", 3.0)), (ts[::-1][:len(ts) // 3], r.get("segundos_final", 3.5))):
        lleva = 0.0
        for tk in lista:
            dur = tk["fin"] - tk["ini"]
            if not _puede(tk, plan["escenas"][tk["escena"]]) or lleva + dur > float(tope) + (1.5 if not lleva else 0):
                break
            tk["realista"] = True
            lleva += dur
    return sum(bool(tk.get("realista")) for tk in ts)


def separar(plan):
    """Entre la sala y la calle no se viaja: se voltea la cámara de golpe."""
    antes = None
    for tk in plan.get("tomas") or []:
        if antes is not None and bool(antes.get("realista")) != bool(tk.get("realista")):
            tk["fluida"] = False
        antes = tk


# ------------------------------------------------------------------ la calle
def _foto(nt, archivo, color, vector=None):
    i = nt.nodes.new("ShaderNodeTexImage")
    i.image = bpy.data.images.load(str(T.TEXTURAS / "calle" / archivo), check_existing=True)
    i.image.colorspace_settings.name = "sRGB" if color else "Non-Color"
    if vector:
        i.projection, i.projection_blend = "BOX", 0.1
        nt.links.new(vector, i.inputs["Vector"])
    return i.outputs["Color"]


def _pared(nombre, tam, tinte=(1, 1, 1), brillo=1.0, gris=1.0):
    """Material fotografiado: color, brillo y relieve de verdad. `tam` = cuánto cubre una foto."""
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True  # noqa
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    co, mp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / tam,) * 3
    nt.links.new(co.outputs["Object"], mp.inputs["Vector"])
    v = mp.outputs["Vector"]
    hs, mz = nt.nodes.new("ShaderNodeHueSaturation"), nt.nodes.new("ShaderNodeMixRGB")
    hs.inputs["Saturation"].default_value, hs.inputs["Value"].default_value = gris, 1.0 if gris == 1 else 1.25
    mz.blend_type, mz.inputs[0].default_value, mz.inputs[2].default_value = "MULTIPLY", 1.0, (*tinte, 1)
    nt.links.new(_foto(nt, nombre + "-color.jpg", True, v), hs.inputs["Color"])
    nt.links.new(hs.outputs[0], mz.inputs[1])
    nt.links.new(mz.outputs[0], b.inputs["Base Color"])
    x = nt.nodes.new("ShaderNodeMath")
    x.operation, x.inputs[1].default_value = "MULTIPLY", brillo
    nt.links.new(_foto(nt, nombre + "-brillo.jpg", False, v), x.inputs[0])
    nt.links.new(x.outputs[0], b.inputs["Roughness"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Distance"].default_value, bp.inputs["Strength"].default_value = 0.055, 0.9
    nt.links.new(_foto(nt, nombre + "-relieve.jpg", False, v), bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def _jacaranda():
    """El árbol fotografiado de Poly Haven, aligerado, con las hojas pintadas de flor de jacaranda."""
    d = np.load(T.TEXTURAS / "calle" / "jacaranda.npz")
    v, f, uv, cual = d["v"].astype(np.float32) * (20 / 32000), d["f"], d["u"].astype(np.float32) / 4000, d["m"]
    me = bpy.data.meshes.new("jacaranda")
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    me.loops.add(f.size)
    me.loops.foreach_set("vertex_index", f.ravel())
    me.polygons.add(len(f))
    me.polygons.foreach_set("loop_start", np.arange(0, f.size, 3, dtype=np.int32))
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.ravel())
    me.polygons.foreach_set("material_index", cual.astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
    for archivo in ("ramas", "tronco", "hojas"):
        m = bpy.data.materials.new(archivo)
        m.use_nodes = True  # noqa
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Roughness"].default_value = 0.85 if archivo != "hojas" else 0.6
        foto = _foto(nt, archivo + ".jpg", True)
        if archivo == "hojas":
            bw, rp = nt.nodes.new("ShaderNodeRGBToBW"), nt.nodes.new("ShaderNodeValToRGB")
            rp.color_ramp.elements[0].color = (0.20, 0.09, 0.38, 1)
            rp.color_ramp.elements[1].position, rp.color_ramp.elements[1].color = 0.22, (0.66, 0.40, 0.92, 1)
            nt.links.new(foto, bw.inputs[0])
            nt.links.new(bw.outputs[0], rp.inputs[0])
            foto = rp.outputs[0]
            pasa, mz = nt.nodes.new("ShaderNodeBsdfTranslucent"), nt.nodes.new("ShaderNodeMixShader")      # la luz atraviesa los pétalos
            mz.inputs[0].default_value = 0.55
            nt.links.new(foto, pasa.inputs[0])
            nt.links.new(b.outputs[0], mz.inputs[1])
            nt.links.new(pasa.outputs[0], mz.inputs[2])
            nt.links.new(mz.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
        nt.links.new(foto, b.inputs["Base Color"])
        me.materials.append(m)
    me.update()
    return me


def _casas(azar):
    colores = ((.85, .30, .14), (.93, .62, .16), (.16, .36, .62), (.80, .22, .36), (.90, .83, .70))
    muros = [_pared("muro", 5, c) for c in colores]
    bases = [_pared("muro", 5, tuple(v * 0.45 for v in c)) for c in colores]
    cantera = _pared("muro", 3, (.72, .68, .60))
    madera, fierro, vidrio, barro = T.mat((78, 46, 26), "madera"), T.mat((24, 24, 28), "metal"), T.mat((26, 30, 36), "liso", 0.12), T.mat((176, 88, 50), "barro")
    hojas = T.mat((52, 104, 44), "liso", 0.7)
    for s in (-1, 1):
        for k in range(9):
            alto, y, c = azar.uniform(6.0, 8.2), (-10 + k * 7.5) * S * 0.62, (k * 2 + (s > 0)) % 5
            L, x = 7.5 * S * 0.31, s * 12.6
            caja = lambda dx, yy, z, a, b, h, m, r=0.02: T.cubo((x - s * dx, y + yy, z), (a, b, h), m, r)
            caja(0, 0, alto / 2, 0.3, L - 0.02, alto / 2, muros[c], 0.03)
            caja(0.05, 0, 0.7, 0.3, L - 0.02, 0.7, bases[c], 0.02)                     # guardapolvo
            caja(0.1, 0, alto, 0.34, L, 0.13, cantera, 0.03)                           # cornisa
            caja(0.1, -L * 0.45, 2.15, 0.26, 1.0, 2.15, cantera, 0.03)                 # puerta con su marco
            caja(0.14, -L * 0.45, 1.98, 0.25, 0.78, 1.98, madera)
            for q in (-0.38, 0.38):
                for z in (1.0, 2.9):
                    caja(0.18, -L * 0.45 + q, z, 0.24, 0.27, 0.72, madera, 0.03)
            caja(0.1, L * 0.42, 3.1, 0.26, 1.18, 1.35, cantera, 0.03)                  # ventana con reja y macetas
            caja(0.14, L * 0.42, 3.1, 0.25, 0.98, 1.15, vidrio)
            for q in range(7):
                caja(0.45, L * 0.42 - 0.9 + 0.3 * q, 3.1, 0.018, 0.018, 1.2, fierro, 0)
            for z in (2.0, 3.1, 4.2):
                caja(0.45, L * 0.42, z, 0.018, 0.98, 0.018, fierro, 0)
            for q in (-0.6, 0.0, 0.6) if k % 2 else (0.35,):
                T.cono((x - s * 0.62, y + L * 0.42 + q, 1.62), 0.17, 0.34, barro, (math.pi, 0, 0), 0.7)
                for j in range(7):
                    a = j * 2.4
                    T.esfera((x - s * 0.62 + 0.13 * math.cos(a), y + L * 0.42 + q + 0.13 * math.sin(a), 1.88 + 0.05 * (j % 3)), (0.12, 0.12, 0.1), hojas, 12)


def construir(M):
    """Arma la calle, su cielo, su luz y su neblina, todo apagado. Regresa el juego de piezas."""
    global T, bpy, np, Matrix, Vector
    import bpy as _bpy
    import numpy as _np
    from mathutils import Matrix as _Matrix, Vector as _Vector
    from . import lugares_reales as lugares, sketch3d
    _T = sketch3d.T
    T, bpy, np, Matrix, Vector = _T, _bpy, _np, _Matrix, _Vector
    sc, azar = bpy.context.scene, random.Random(4)
    R = {"col": T.coleccion("calle"), "sala": sc.world, "exp": sc.view_settings.exposure, "prendida": False}
    lugar = M["plan"].get("lugar") or "jacarandas"
    if lugar != "jacarandas":                       # un lugar de foto: trae su propio piso, fondo y luz
        try:
            R["mundo"], d = lugares.construir(T, R["col"], lugar, M["plan"].get("fotos_lugar") or "trabajo/lugares")
        finally:
            T._COL[0] = None
            R["col"].hide_render = True
        R.update(aire=[], neblina=None, rebotes=sc.cycles.max_bounces, luz=d["luz"])
        return R
    try:
        T.plano((0, 34, 0), (13.8, 150), _pared("adoquin", 2.9, (1.0, .86, .72), 0.95, 0.25))
        cemento = _pared("muro", 4.5, (.55, .53, .50))
        for s in (-1, 1):
            T.cubo((s * 9.6, 34, 0.13), (2.75, 75, 0.17), cemento, 0.05)
        _casas(azar)
        arbol, k = _jacaranda(), 0
        for y in (4.5, 20, 37, 56, 78, 101):
            for s in (-1, 1):
                o = bpy.data.objects.new("jacaranda", arbol)
                o.location = (s * 8.8, y + azar.uniform(-2, 2) + (3 if s > 0 else 0), 0.25)
                o.scale, o.rotation_euler = (azar.uniform(.86, 1.05),) * 3, (0, 0, azar.uniform(0, 6.28))
                R["col"].objects.link(o)
                k += 1
        R["aire"] = _petalos(R["col"], azar)
        sol = bpy.data.lights.new("sol", "SUN")
        sol.energy, sol.angle, sol.color = 9, 0.03, (1, .86, .66)
        frente = bpy.data.lights.new("frente", "AREA")
        frente.energy, frente.size, frente.color = 520, 6, (1, .93, .85)
        for d, loc, giro in ((sol, (0, 0, 30), (math.radians(50), 0, math.radians(128))),
                             (frente, (-5, -8.8, 5.2), (Vector((0, 0, 1.4)) - Vector((-5, -8.8, 5.2))).to_track_quat("-Z", "Y").to_euler())):
            o = bpy.data.objects.new(d.name, d)
            o.location, o.rotation_euler = loc, giro
            R["col"].objects.link(o)
    finally:
        T._COL[0] = None
        R["col"].hide_render = True
    w = R["mundo"] = bpy.data.worlds.new("calle")
    w.use_nodes = True  # noqa
    n, L = w.node_tree.nodes, w.node_tree.links
    env, mp, tc = n.new("ShaderNodeTexEnvironment"), n.new("ShaderNodeMapping"), n.new("ShaderNodeTexCoord")
    env.image = bpy.data.images.load(str(T.TEXTURAS / "calle" / "cielo.hdr"))
    mp.inputs["Rotation"].default_value = (0, 0, 2.2)
    L.new(tc.outputs["Generated"], mp.inputs[0])
    L.new(mp.outputs[0], env.inputs[0])
    L.new(env.outputs[0], n["Background"].inputs[0])
    n["Background"].inputs[1].default_value = 1.0
    # la luz sale de la foto del cielo, pero lo que ve la cámara es un cielo azul y despejado
    azul, sube, mira, rayo, junta = (n.new(x) for x in ("ShaderNodeValToRGB", "ShaderNodeSeparateXYZ", "ShaderNodeBackground", "ShaderNodeLightPath", "ShaderNodeMixShader"))
    e = azul.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = 0.5, (.62, .86, 1.0, 1), 0.72, (.05, .30, .95, 1)
    L.new(tc.outputs["Generated"], sube.inputs[0])
    alto = n.new("ShaderNodeMapRange")
    alto.inputs["From Min"].default_value = -1
    L.new(sube.outputs["Z"], alto.inputs["Value"])
    L.new(alto.outputs[0], azul.inputs[0])
    L.new(azul.outputs[0], mira.inputs[0])
    L.new(rayo.outputs["Is Camera Ray"], junta.inputs[0])
    L.new(n["Background"].outputs[0], junta.inputs[1])
    L.new(mira.outputs[0], junta.inputs[2])
    L.new(junta.outputs[0], n["World Output"].inputs[0])
    w.mist_settings.start, w.mist_settings.depth, w.mist_settings.falloff = 14, 120, "QUADRATIC"
    sc.view_layers[0].use_pass_mist = True
    g = R["neblina"] = bpy.data.node_groups.new("neblina", "CompositorNodeTree")
    g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    capa, sale, mz, ma, bl = (g.nodes.new(x) for x in ("CompositorNodeRLayers", "NodeGroupOutput", "ShaderNodeMix", "ShaderNodeMath", "CompositorNodeBlur"))
    mz.data_type, ma.operation, ma.inputs[1].default_value = "RGBA", "MULTIPLY", 0.3
    ancho = sc.render.resolution_x
    bl.inputs["Size"].default_value = (ancho / 120, ancho / 120)
    g.links.new(capa.outputs["Mist"], bl.inputs["Image"])
    g.links.new(bl.outputs[0], ma.inputs[0])
    g.links.new(ma.outputs[0], mz.inputs[0])
    colores = [i for i in mz.inputs if i.type == "RGBA"]
    g.links.new(capa.outputs["Image"], colores[0])
    colores[1].default_value = (.95, .93, 1.0, 1)
    g.links.new([o for o in mz.outputs if o.type == "RGBA"][0], sale.inputs[0])
    sc.render.compositor_device = "CPU"
    R["rebotes"] = sc.cycles.max_bounces
    return R


def _petalos(col, azar):
    mallas = []
    for c in ((126, 92, 190), (150, 115, 210), (100, 70, 165)):
        me = bpy.data.meshes.new("petalo")
        me.from_pydata([(0, 0, 0), (.035, .04, .012), (.04, .1, .024), (0, .13, .008), (-.04, .1, .024), (-.035, .04, .012)], [], [(0, 1, 2, 3), (0, 3, 4, 5)])
        me.materials.append(T.mat(c, "liso", 0.6))
        mallas.append(me)

    def uno(p, giro):
        o = bpy.data.objects.new("petalo", azar.choice(mallas))
        o.location, o.rotation_euler, o.scale = p, giro, (azar.uniform(.6, 1.1),) * 3
        col.objects.link(o)
        return o
    for i in range(6500):                              # el tapete: más tupido junto a las banquetas
        x = azar.choice((-1, 1)) * (6.7 - abs(azar.gauss(0, 2.2))) if i % 5 else azar.uniform(-6.6, 6.6)
        if abs(x) < 6.7:
            uno((x, -9 + 58 * azar.random() ** 1.6, .012), (azar.uniform(-.25, .25), azar.uniform(-.25, .25), azar.uniform(0, 6.28)))
    for _ in range(900):
        uno((azar.choice((-1, 1)) * azar.uniform(7.1, 12), azar.uniform(-6, 48), .32), (0, 0, azar.uniform(0, 6.28)))
    return [(uno((azar.uniform(-6, 6), azar.uniform(-6, 16), 0), (0, 0, 0)), [azar.uniform(0, 6.28) for _ in range(3)], azar.uniform(0, 9), azar.uniform(.5, 1.0)) for _ in range(150)]


# ------------------------------------------------------------------ cuadro por cuadro
def vestir(M, tk, t):
    """Prende la calle si la toma es de afuera y la apaga si no. Va después de poner la luz de la sala."""
    R = M.get("calle")
    if not R:
        return
    va, sc = bool(tk and tk.get("realista")), bpy.context.scene
    if va != R["prendida"]:
        R["prendida"], R["col"].hide_render = va, not va
        sc.world = R["mundo"] if va else R["sala"]
        sc.view_settings.view_transform = "AgX" if va else "Standard"
        sc.view_settings.look = "AgX - Punchy" if va else "None"
        sc.view_settings.exposure = R.get("luz", 0.95) if va else R["exp"]
        sc.compositing_node_group = R["neblina"] if va else None
        sc.cycles.max_bounces = max(4, R["rebotes"]) if va else R["rebotes"]
    if va:
        for d, _ in M["luces"]:
            d.energy = 0
        for o, g, z, v in R["aire"]:                    # los pétalos caen sin parar
            o.location.z = 9 - (z + v * t * 1.1) % 9
            o.rotation_euler = (g[0] + 2.5 * v * t, g[1] + 1.8 * v * t, g[2] + t)


def camara(M, tk, tlt):
    """La cámara que puso el sketch, pero más abajo, más cerca y con lente abierto; a media toma rodea a los
    personajes de golpe y vuelve a frenar."""
    if not (M.get("calle") and tk and tk.get("realista")):
        return
    for s in M["S"].values():                            # la sala se guarda hasta aquí: el sketch la prende al acomodar a su gente
        s["col"].hide_render = True
    cam, cd = M["cam"], M["cam"].data
    ve = cam.rotation_euler.to_matrix() @ Vector((0, 0, -1))
    lejos = cd.dof.focus_distance
    centro = cam.location + ve * lejos                   # lo que está viendo
    cara = cd.lens > 45
    lente = 34 if cara else LENTE
    d = (cam.location - centro) * (lente / cd.lens) * (1.0 if cara else 0.88)
    d.z *= 0.75 if cara else 0.22                        # casi a ras del piso
    dur = tk["fin"] - tk["ini"]
    if dur >= 1.1 and tk.get("camara") != "telenovela":
        k, medio = tlt - 0.5 * dur, 0.5
        s = 1 / (1 + math.exp(-k * 17))
        lado = 1 if tk["n"] % 2 else -1
        ang = lado * ABRE * (0.6 if cara else 1.0) * (s - medio + 0.10 * k / dur)
        d = Matrix.Rotation(ang, 3, "Z") @ d
        d *= 1 + 0.10 * math.exp(-(k / 0.13) ** 2)       # en la carrera se aleja un poco: el frenón se siente más
    corre = (M["aj"].get(tk["n"]) or {}).get("corre")
    if corre:                                            # se recorre de lado para que el grupo quede al centro (ver centrar)
        s = 1 / (1 + math.exp(max(-40.0, min(40.0, -(tlt - 0.5 * dur) * 17))))
        x = corre[0] + (corre[1] - corre[0]) * 2 * s if s < 0.5 else corre[1] + (corre[2] - corre[1]) * (2 * s - 1)
        centro = centro + (-d).cross(Vector((0, 0, 1))).normalized() * x * d.length * cd.sensor_width * 9 / 16 / lente
    p = centro + d
    p.z = max(p.z, 0.3)
    cam.location, cam.rotation_euler = p, (centro - p).to_track_quat("-Z", "Y").to_euler()
    cd.lens, cd.dof.focus_distance, cd.dof.aperture_fstop = lente, max(0.3, (centro - p).length), 1.4
    M["U"]["letrero"].location = T.LEJOS                 # afuera no hay letrero de "Mi casa"


def centrar(aj, vistas, deben):
    """Con lo que midió el ensayo en tres momentos de la toma, cuánto recorrer la cámara para que nadie quede en la orilla."""
    corre = aj.get("corre") or [0.0, 0.0, 0.0]
    aj["corre"] = [c + (min(x[0] for x in q) + max(x[2] for x in q) - 1) / 2 if q else c for c, q in zip(corre, map(deben, vistas))]


def cambia(antes, llega):
    return bool(antes.get("realista")) != bool(llega.get("realista"))


def voltear(M, u, antes_del_corte, flotan):
    """El cambio de lugar: la cámara voltea de golpe hacia un lado y termina de llegar en la otra escena."""
    cam = M["cam"]
    a = Matrix.LocRotScale(cam.location, cam.rotation_euler.to_quaternion(), None)
    ang = -GIRO * u if antes_del_corte else GIRO * (1 - u)
    cam.rotation_euler = (Matrix.Rotation(ang, 3, "Z") @ cam.rotation_euler.to_matrix()).to_euler()
    b = Matrix.LocRotScale(cam.location, cam.rotation_euler.to_quaternion(), None)
    for o in flotan:                                     # los letreros van pegados a la cámara
        o.matrix_basis = b @ a.inverted() @ o.matrix_basis
