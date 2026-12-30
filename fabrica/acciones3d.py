"""Lo que se ve de las acciones (ver acciones.py): los pasos, el polvo que levantan, la cáscara de plátano, quien se estampa contra la cámara y la cámara que
gira, se cae de lado y al final alguien levanta."""
import math

import bpy
from mathutils import Euler, Matrix, Vector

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
    R = {"grieta": _grieta(T), "polvo": [_polvo(T) for _ in range(14)], "soplos": _soplos(plan), "cascara": _cascara(T)}
    T._COL[0] = None
    return R


def _polvo(T):
    """Una bocanada de polvo: sin orilla, y se va desvaneciendo (el alfa del objeto)."""
    from . import ambiente3d
    m = bpy.data.materials.get("polvo")
    if not m:
        m = ambiente3d._claro("polvo", (0.80, 0.71, 0.58), 0.42)
        nt = m.node_tree
        alfa = nt.nodes["Principled BSDF"].inputs["Alpha"]
        quien, por = nt.nodes.new("ShaderNodeObjectInfo"), nt.nodes.new("ShaderNodeMath")
        por.operation = "MULTIPLY"
        nt.links.new(alfa.links[0].from_socket, por.inputs[0])
        nt.links.new(quien.outputs["Alpha"], por.inputs[1])
        nt.links.new(por.outputs[0], alfa)
    o = T.esfera(T.LEJOS, 1.0, m, 24)
    o.visible_shadow = False
    return o


def _soplos(plan):
    """(segundo, x, y, tamaño) de cada pisada fuerte y de cada golpe contra el piso."""
    sale = []
    for a in plan["acciones"]:
        if a["que"] not in ac.FUERTES:
            continue
        for quien in a["ruta"]:
            p, anduvo, v, _ = ac._camino(plan, quien)
            i, f = int(a["ini"] * 30), min(len(p) - 1, int((a["ini"] + a["dur"]) * 30))
            n = [int(x / ac.PASO) for x in anduvo[i:f]]
            sale += [((i + k) / 30, *p[i + k], 0.13 + 0.05 * min(3.0, math.hypot(*v[i + k]))) for k in range(1, len(n)) if n[k] > n[k - 1]]
        if a["que"] == "resbalon":
            t = a["ini"] + ac.AZOTA
            x, y, _ = ac.sitio(plan, a["quien"], t)
            sale += [(t, x + 0.75 * math.cos(g), y + 0.6 * math.sin(g), 0.34) for g in (0.3, 1.5, 2.7, 3.9, 5.1)]
    return sorted(sale)


def _cascara(T):
    """La cáscara de plátano: cuatro tiras abiertas y su rabito."""
    from . import sketch3d
    antes = set(bpy.context.scene.objects)
    amarillo, cafe = T.mat((246, 200, 44), "liso", 0.4), T.mat((96, 66, 30), "liso", 0.7)
    for k in range(4):
        g, pts = math.pi / 2 * k + 0.4 + 0.3 * T.azar(k, 3), []
        for j in range(8):
            u = j / 7
            r, z, ancho = 0.03 + 0.34 * u, 0.12 * (1 - u) ** 2 + 0.018 + 0.05 * math.sin(math.pi * u), 0.075 * math.sin(math.pi * min(1, 0.25 + 0.72 * u)) + 0.004
            for s in (-1, 0, 1):
                pts.append(Vector((r * math.cos(g) - s * ancho * math.sin(g), r * math.sin(g) + s * ancho * math.cos(g), z - 0.012 * abs(s))))
        sketch3d._malla("tira", pts, 3, amarillo, 0.014)
    T.tubo(T.cilindro((0, 0, 0), 0.022, 1, cafe, redondo=0.004, lados=10), (0, 0, 0.11), (0.03, 0.01, 0.20))
    raiz = T.vacio("cascara")
    T.hijos(raiz, antes | {raiz})
    raiz.location = T.LEJOS
    return raiz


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


def _mano(t, k):
    """El pulso de quien trae la cámara en la mano: nunca se repite igual."""
    return math.sin(t * 3.7 + k * 2.1) + 0.6 * math.sin(t * 7.9 + k * 4.7) + 0.3 * math.sin(t * 15.1 + k * 1.3)


def camara(M, t):
    """Mueve la cámara que puso la toma: la rodea y la ladea en el pleito, la avienta con el golpe y la tira al piso."""
    a = ac.fuerte(M["plan"], t, LEVANTA)
    if not a or M.get("ensaya") or not M.get("acciones"):
        return
    cam, cd = M["cam"], M["cam"].data
    if a["que"] not in ac.CHOCA:                         # nadie le pega a la cámara: solo la acompaña y brinca con el sentonazo
        u = t - a["ini"]
        if u < a["dur"]:
            r, v = cam.rotation_euler.to_matrix(), u - ac.AZOTA
            g = math.exp(-v / 0.13) if v > 0 else 0.0
            cam.location += r @ Vector((_mano(t, 1) * 0.02, _mano(t, 2) * 0.02 - 0.09 * g * math.cos(v * 46), 0))
            cam.rotation_euler = (r @ Matrix.Rotation(-0.05 * ac._tramo(u, ac.PISA, a["dur"] - 0.2, 0.5, 0.3), 3, "X")).to_euler()
        return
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
        pelea = a["que"] == "pleito"
        ang = lado * w * (0.24 * math.sin(1.5 * (u - 0.35)) if pelea else 0.55 * math.sin(2.1 * (u - 0.35)))
        d = Matrix.Rotation(ang, 3, "Z") @ (cam.location - eje) * (1 - (0.24 + 0.14 * ac._s((u - ac.SUELTAN) / 1.2) if pelea else 0.14) * w)
        cam.location = eje + d
        r = Matrix.Rotation(ang, 3, "Z") @ cam.rotation_euler.to_matrix() @ Matrix.Rotation(lado * w * (0.13 if pelea else 0.20) * math.sin(2.6 * u), 3, "Z")
        cam.rotation_euler = r.to_euler()
        p = [ac.sitio(M["plan"], q, t) for q in ("tepalcate", "terco")]      # y los sigue: siempre van a media pantalla
        cam.location += Vector((sum(q[0] for q in p) / 2 - ac.CENTRO[0], 0.5 * (sum(q[1] for q in p) / 2 - ac.CENTRO[1]), 0)) * w
        cam.location += r @ Vector((0.035 * _mano(t, 1), 0.035 * _mano(t, 2), 0)) * w
        for k, (g, pega, _, _, en) in enumerate(ac.golpes(a)):      # cada trancazo la hace brincar, para donde va el puño
            v = u - g
            if en != "falla" and 0 < v < 0.5:
                x = 1 if p[0][0] < p[1][0] else -1
                x *= 1 if pega == "tepalcate" else -1
                s = math.exp(-v / 0.09)
                cam.location += r @ Vector((0.07 * x * s * math.cos(v * 40), 0.03 * s * math.sin(v * 60 + k), 0))
                cam.rotation_euler = (cam.rotation_euler.to_matrix() @ Matrix.Rotation(0.030 * x * s * math.cos(v * 34), 3, "Z")).to_euler()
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
    for o in [R["grieta"], R["cascara"]] + R["polvo"]:
        o.location = T.LEJOS
    a = ac.fuerte(plan, t)
    if not a or M.get("ensaya"):
        return
    cam, u, choca = M["cam"], t - a["ini"], ac.CHOCA.get(a["que"], 1e9)
    r = cam.rotation_euler.to_matrix()
    vivos = [q for q in R["soplos"] if 0 <= t - q[0] < 0.75][-len(R["polvo"]):]
    for k, (o, (ini, x, y, tam)) in enumerate(zip(R["polvo"], vivos)):
        v = (t - ini) / 0.75
        crece = tam * (0.45 + 1.25 * (1 - (1 - v) ** 3))
        o.location, o.scale = (x + 0.12 * (T.azar(int(ini * 30), 1) - 0.5), y, 0.05 + 0.45 * crece + 0.16 * v), (crece * 1.25, crece * 1.1, crece * 0.75)
        o.color = (1, 1, 1, (1 - v) ** 1.6)
    if a["que"] == "resbalon":
        return _resbala(M, a, u, t)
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
        R["grieta"].matrix_basis = Matrix.LocRotScale(cam.location + r @ Vector((0.075 * lado, 0.15, -0.30)), (r @ Matrix.Rotation(lado, 3, "Z")).to_quaternion(), (0.42 * 20 / max(20, cd.lens),) * 3)


def _resbala(M, a, u, t):
    """El cuerpo entero da la vuelta como el del actor, y la cáscara sale disparada."""
    C, raiz, plan = M["K"]["gente"][a["quien"]], M["K"]["gente"][a["quien"]]["raiz"], M["plan"]
    x, y, _ = ac.sitio(plan, a["quien"], a["ini"] + ac.PISA)
    g = next(g for g in a["graba"] if g.get("cae"))
    ex, ey = x + 0.35 * math.sin(g["eje"]), y - 0.35 * math.cos(g["eje"])      # justo donde va a poner el pie
    v = u - ac.PISA
    if v <= 0:
        lugar, giro = Vector((ex, ey, 0.0)), (0, 0, 0.3)
    else:                                                # vuela dando vueltas y cae más allá
        f = min(1.0, v / 0.8)
        lugar = Vector((ex + 1.1 * f * a["lado"], ey - 0.5 * f, max(0.0, 5.2 * f * (1 - f) * 0.7)))
        giro = (9.4 * f, 6.28 * f, 0.3 + 5 * f)
    M["acciones"]["cascara"].matrix_basis = Matrix.LocRotScale(lugar, Euler(giro if v <= 0 or f < 1 else (0, 0, 5.3)), Vector((1, 1, 1)))
    tira = ac.tirado(plan, a["quien"], t)
    if tira:
        R, (px, py), z, w = tira
        E = raiz.scale.x
        entero = Matrix([[float(q) for q in f] for f in R]).to_quaternion()
        antes = raiz.matrix_basis.decompose()
        lugar = Vector((px, py, z)) - entero @ Vector((0, 0, 0.62 * E))
        raiz.matrix_basis = Matrix.LocRotScale(antes[0].lerp(lugar, w), antes[1].slerp(entero, w), antes[2])


def pies(C, r):
    """Los zapatos dan el paso; el pantalón los sigue (ver pugberto._Piernas)."""
    fase, anda = (r or {}).get("pasos") or (0.0, 0.0)
    C["paso"] = {}
    for sx in (-1, 1):
        f = fase + (0 if sx > 0 else math.pi)
        g = (r or {}).get("pies", {}).get(sx, (0.0, 0.0, 0.0))      # donde los puso el actor de la grabación
        d = (g[0], g[1] - 0.20 * anda * math.cos(f), g[2] + 0.13 * anda * max(0.0, math.sin(f)))
        C["paso"][sx] = d
        for o in C.get("pies", {}).get(sx, ()):
            o.delta_location = d
