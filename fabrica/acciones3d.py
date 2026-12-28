"""Lo que se ve de las acciones (ver acciones.py): los pasos, la nube de polvo, quien se estampa contra la cámara y la cámara que
gira, se cae de lado y al final alguien levanta."""
import math

import bpy
from mathutils import Matrix, Vector

from . import acciones as ac

LEVANTA = 0.60                             # segundos que tarda la cámara en enderezarse en la toma siguiente


def _T():
    from . import pugberto
    return pugberto.T


def construir(M):
    """Las grietas del vidrio y la nube del pleito, solo si hacen falta. A todos les apunta cuáles son sus zapatos."""
    T, plan = _T(), M["plan"]
    if not M.get("K") or not plan.get("ambiente"):
        return None
    for C in M["K"]["gente"].values():
        if "tronco" in C and "pies" not in C:
            C["pies"] = {-1: [], 1: []}
            for o in C["raiz"].children:
                if o.type != "EMPTY" and o is not C["tronco"]:
                    xs = [(o.matrix_basis @ Vector(c)).x for c in o.bound_box]
                    zs = [(o.matrix_basis @ Vector(c)).z for c in o.bound_box]
                    medio = (min(xs) + max(xs)) / 2
                    if abs(medio) > 0.12 and max(zs) < 0.45:      # el pantalón va de lado a lado: ese lo dobla _Piernas
                        C["pies"][1 if medio > 0 else -1].append(o)
    if not any(a["que"] in ac.FUERTES for a in plan.get("acciones") or ()):
        return {}
    T._COL[0] = T.coleccion("acciones")
    R = {"grieta": _grieta(T), "nube": [T.esfera(T.LEJOS, 0.3, T.mat((236, 226, 208), "liso", 0.9), 24) for _ in range(20)],
         "chispas": [_estrella(T, c) for c in ((255, 206, 50), (255, 120, 60), (255, 255, 255)) * 3]}
    T._COL[0] = None
    return R


def _estrella(T, color):
    from . import sketch3d
    pts = []
    for k in range(11):
        g, r = math.pi * k / 5 + math.pi / 2, 0.17 if k % 2 == 0 else 0.075
        pts += [Vector((0, 0, 0)), Vector((r * math.cos(g), 0, r * math.sin(g)))]
    return sketch3d._malla("chispa", pts, 2, T.mat(color, "liso", 0.3), 0.03)


def _grieta(T):
    """Rayas delgadas que salen del golpe, en un vidrio de 1 x 1 pegado al lente."""
    v, c = [], []
    def raya(a, b, g):
        a, b = Vector(a), Vector(b)
        n = Vector((-(b - a).y, (b - a).x)).normalized() * g
        i = len(v)
        v.extend([(*(a + n), 0), (*(a - n), 0), (*(b - n * 0.4), 0), (*(b + n * 0.4), 0)])
        c.append((i, i + 1, i + 2, i + 3))
    for k in range(11):
        g, p, ultimo = 2 * math.pi * (k + 0.6 * T.azar(k, 1)) / 11, Vector((0, 0)), None
        for j in range(3 + k % 3):
            g += 0.5 * (T.azar(k, j + 5) - 0.5)
            q = p + Vector((math.cos(g), math.sin(g))) * (0.09 + 0.13 * T.azar(j, k))
            raya(p, q, 0.0042 / (1 + 0.5 * j))
            if j and T.azar(k, j) > 0.45:
                h = g + 1.1 * (1 if T.azar(j, 9) > 0.5 else -1)
                raya(q, q + Vector((math.cos(h), math.sin(h))) * 0.09, 0.0016)
            p = q
    m = bpy.data.meshes.new("grieta")
    m.from_pydata(v, [], c)
    o = bpy.data.objects.new("grieta", m)
    T._COL[0].objects.link(o)
    mat = bpy.data.materials.new("grieta")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    luz, sal = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
    luz.inputs["Color"].default_value, luz.inputs["Strength"].default_value = (0.93, 0.97, 1.0, 1), 0.9
    nt.links.new(luz.outputs[0], sal.inputs[0])
    m.materials.append(mat)
    for k in ("visible_diffuse", "visible_glossy", "visible_shadow", "visible_transmission"):
        setattr(o, k, False)
    o.location = T.LEJOS
    return o


def _cae(u, choca):
    """0 = la cámara en su lugar, 1 = tirada en el piso, con su rebote."""
    k = (u - choca - ac.PEGADO - 0.30) / ac.CAE
    return 0.0 if k <= 0 else k * k if k < 1 else 1 - 0.13 * abs(math.sin((k - 1) * 4.2)) * math.exp(-(k - 1) * 2.4)


def _tirada(M, a):
    """Dónde queda la cámara en el piso: de lado, viendo a quien sigue parado."""
    otro = "tepalcate" if a["quien"] == "terco" else "terco"
    x, y, _ = ac.sitio(M["plan"], otro, a["ini"] + a["dur"] - 0.05)
    p, ve = Vector((x * 0.55, y - 4.4, 0.42)), Vector((x, y, 0.95))
    return p, ((ve - p).to_track_quat("-Z", "Y").to_matrix() @ Matrix.Rotation(a["lado"] * math.radians(76), 3, "Z")).to_quaternion()


def camara(M, t):
    """Mueve la cámara que puso la toma: la rodea y la ladea en el pleito, la avienta con el golpe y la tira al piso."""
    a = ac.fuerte(M["plan"], t, LEVANTA)
    if not a or M.get("ensaya") or not M.get("acciones"):
        return
    cam, cd = M["cam"], M["cam"].data
    u, choca, lado = t - a["ini"], ac.CHOCA[a["que"]], a["lado"]
    if u >= a["dur"]:                                    # la levantan: de ladeada a derecha, con un bamboleo
        k = (u - a["dur"]) / LEVANTA
        p, q = _tirada(M, a)
        w = 1 - ac._s(k * 1.15)
        r = cam.rotation_euler.to_quaternion()
        cam.location = cam.location.lerp(p, w)
        cam.rotation_euler = (r.slerp(q, w) @ Matrix.Rotation(0.10 * lado * math.sin(k * 9) * (1 - k), 3, "Z").to_quaternion()).to_euler()
        cd.lens += (30 - cd.lens) * w
        return
    # alrededor del pleito: gira, se ladea y tiembla como en mano
    w = ac._tramo(u, 0.35, choca - 0.35, 0.45, 0.30) if a["que"] != "camarazo" else 0.0
    if w:
        eje = Vector((*ac.CENTRO, 0.9))
        ang = lado * w * (0.42 * math.sin(1.7 * (u - 0.35)) if a["que"] == "pleito" else 0.55 * math.sin(2.1 * (u - 0.35)))
        d = Matrix.Rotation(ang, 3, "Z") @ (cam.location - eje) * (1 - 0.14 * w)
        cam.location = eje + d
        r = Matrix.Rotation(ang, 3, "Z") @ cam.rotation_euler.to_matrix() @ Matrix.Rotation(lado * w * 0.20 * math.sin(2.6 * u), 3, "Z")
        cam.rotation_euler = r.to_euler()
        cam.location += r @ Vector((0.05 * math.sin(u * 17), 0.05 * math.sin(u * 23 + 1), 0)) * w
    ojo = ac._tramo(u, choca - ac.VUELA, choca + ac.PEGADO + 0.35, ac.VUELA, 0.25)      # de cerca, lente bien abierto
    cd.lens += (20 - cd.lens) * ojo
    cd.shift_y *= 1 - ojo
    v = u - choca
    if v > 0:                                            # el golpe la empuja, la ladea y la hace vibrar
        r = cam.rotation_euler.to_matrix()
        g = math.exp(-v / 0.12)
        cam.location += r @ Vector((0.05 * g * math.sin(v * 80), 0.05 * g * math.sin(v * 97), 0.30 * ac._s(v / 0.08)))
        cam.rotation_euler = (r @ Matrix.Rotation(-lado * (0.16 * ac._s(v / 0.07) + 0.05 * math.sin(v * 14) * math.exp(-v * 3)), 3, "Z")).to_euler()
    k = _cae(u, choca)
    if k:
        p, q = _tirada(M, a)
        cam.location = cam.location.lerp(p, k)
        cam.rotation_euler = cam.rotation_euler.to_quaternion().slerp(q, k).to_euler()
        cd.lens += (30 - cd.lens) * k
        cd.dof.focus_distance, cd.dof.aperture_fstop = 4.4, 6.0


def poner(M, t):
    """Va al final de todo, cuando la cámara ya está en su lugar."""
    R, plan = M.get("acciones"), M["plan"]
    if R is None:
        return
    T, K = _T(), M["K"]
    camara(M, t)
    if not R:
        return
    for o in [R["grieta"]] + R["nube"] + R["chispas"]:
        o.location = T.LEJOS
    a = ac.fuerte(plan, t)
    if not a or M.get("ensaya"):
        return
    cam, u, choca = M["cam"], t - a["ini"], ac.CHOCA[a["que"]]
    r = cam.rotation_euler.to_matrix()
    if a["que"] == "pleito":
        w = ac._tramo(u, 0.50, 2.35, 0.25, 0.35)
        for k, o in enumerate(R["nube"]):                # polvo que rueda a la altura de las rodillas
            g = 2 * math.pi * T.azar(k, 1) + u * (2.4 + 1.5 * T.azar(k, 2)) * a["lado"]
            late = 0.5 + 0.5 * math.sin(u * 7 + k * 2.1)
            o.location = (ac.CENTRO[0] + (0.85 + 0.45 * T.azar(k, 3)) * math.cos(g), ac.CENTRO[1] + 0.75 * math.sin(g), 0.10 + 0.75 * T.azar(k, 4) * late)
            o.scale = ((0.20 + 0.16 * late) * w,) * 3
        for k, o in enumerate(R["chispas"]):             # estrellitas que saltan de los manotazos
            v = (u - 0.5) / 0.5 + k / len(R["chispas"])
            n, f = int(v), v % 1
            g = -0.4 + (math.pi + 0.8) * T.azar(n, k)
            o.matrix_basis = Matrix.LocRotScale(Vector((*ac.CENTRO, 1.35)) + Vector((1.15 * f * math.cos(g), -0.55, 0.95 * f * math.sin(g))), (r @ Matrix.Rotation(-math.pi / 2, 3, "X") @ Matrix.Rotation(f * 3, 3, "Y")).to_quaternion(), (w * math.sin(math.pi * f) ** 0.5 + 1e-4,) * 3)
    C = K["gente"][a["quien"]]
    raiz = C["raiz"]
    v = u - (choca - ac.VUELA)
    if v <= 0:
        return
    # vuela de donde estaba hasta pegar la cara en el vidrio, se queda, resbala y desaparece por abajo
    E = raiz.scale.x
    nariz = raiz.matrix_basis.inverted() @ (raiz.matrix_basis @ C["tronco"].matrix_basis @ C["cabeza"].matrix_basis @ Vector((0, -1.02, 1.30)))
    pega = u - choca
    chata = 1 - 0.42 * ac._s(pega / 0.05) * (0.72 + 0.28 * math.exp(-max(0, pega) * 9) * math.cos(max(0, pega) * 38)) if pega > 0 else 1.0
    resbala = max(0.0, pega - 0.18)
    baja = 0.10 * resbala + 4.2 * max(0.0, pega - ac.PEGADO) ** 2
    lado = a["lado"]
    gira = Matrix.Rotation(lado * (0.12 + 0.25 * resbala), 3, "Z")
    Rm = r @ gira @ Matrix((( 1, 0, 0), (0, 0, 1), (0, -1, 0)))      # su frente (-y) hacia el lente y su cabeza para arriba
    esc = Vector((E * (1 + 0.16 * (1 - chata) / 0.42), E * chata, E * (1 + 0.05 * (1 - chata))))
    punto = cam.location + r @ Vector((0.03 * lado, 0.02 - baja, -0.78))
    lugar = punto - Rm @ Vector((nariz.x * esc.x, nariz.y * esc.y, nariz.z * esc.z))
    k = min(1.0, v / ac.VUELA) ** 1.6
    antes = raiz.matrix_basis.decompose()
    arco = Vector((0, 0, 0.35 * math.sin(math.pi * k)))
    if baja > 3.0 or _cae(u, choca) > 0.55:              # ya se cayó: queda tirado junto al otro
        otro = "tepalcate" if a["quien"] == "terco" else "terco"
        x, y, _ = ac.sitio(plan, otro, t)
        raiz.matrix_basis = Matrix.LocRotScale(Vector((x + (1.55 if x < 0 else -1.55), y + 0.35, 0.62 * E)), Matrix.Rotation(math.radians(-84), 3, "X").to_quaternion(), (E,) * 3)
    else:
        raiz.matrix_basis = Matrix.LocRotScale(antes[0].lerp(lugar, k) + arco, antes[1].slerp(Rm.to_quaternion(), ac._s(k * 1.3)), antes[2].lerp(esc, 1.0 if pega > 0 else 0.0))
    cd = cam.data
    if pega < ac.PEGADO + 0.3:
        w = ac._s(v / ac.VUELA)
        cd.dof.focus_distance += (1.25 - cd.dof.focus_distance) * w
        cd.dof.aperture_fstop += (11 - cd.dof.aperture_fstop) * w
    if pega > 0:
        R["grieta"].matrix_basis = Matrix.LocRotScale(cam.location + r @ Vector((0.035 * lado, 0.05, -0.30)), (r @ Matrix.Rotation(lado, 3, "Z")).to_quaternion(), (0.42 * 20 / max(20, cd.lens),) * 3)


def pies(C, r):
    """Los zapatos dan el paso; el pantalón los sigue (ver pugberto._Piernas)."""
    fase, anda = (r or {}).get("pasos") or (0.0, 0.0)
    C["paso"] = {}
    for sx in (-1, 1):
        f = fase + (0 if sx > 0 else math.pi)
        d = (0.0, -0.20 * anda * math.cos(f), 0.13 * anda * max(0.0, math.sin(f)))
        C["paso"][sx] = d
        for o in C.get("pies", {}).get(sx, ()):
            o.delta_location = d
