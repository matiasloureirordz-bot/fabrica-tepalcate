"""Lo que se ve del ambiente en 3D: gotas de sudor, vaho, lluvia, hojas, la mosca, la olla, la pelota, el humo, los apagones,
y las orejas y la corbata movidas por el viento. Qué pasa, cuándo y cómo reaccionan se decide en ambiente.py."""
import math

import bpy
import numpy as np
from mathutils import Vector

from . import acciones
from . import ambiente as amb
from . import pugberto as P

CAE, ALTO = 9.0, 9.0                         # la lluvia: qué tan rápido cae y cada cuánto se repite el dibujo


class _Orejas:
    """Las orejas (y el copete de don Terco) se mecen: la raíz se queda y la punta llega más lejos."""

    def __init__(self, C):
        self.o = next(q.o for q in C["mallas"] if type(q).__name__ == "_Rostro")
        v = P._todos(self.o)
        fuera = np.sqrt((v[:, 0] / 0.90) ** 2 + ((v[:, 1] - 0.05) / 0.84) ** 2 + ((v[:, 2] - 1.43) / 0.77) ** 2) - 1.06
        arriba = P._suave((v[:, 2] - 1.42) / 0.12) if C["quien"] != "tepalcate" else P._suave((np.abs(v[:, 0]) - 0.66) / 0.12) * P._suave((v[:, 2] - 1.36) / 0.1)
        self.w = P._suave(fuera / 0.42) * arriba
        if C["quien"] == "tepalcate":            # la punta de la oreja del pug cuelga: es la que más se mueve
            self.w = np.maximum(self.w, 0) * (0.5 + 0.8 * P._suave((2.0 - v[:, 2]) / 0.6))
        self.lado = np.sign(v[:, 0])

    def dobla(self, C):
        v, f, t = C.get("viento", (0.0, 0.0, 0.0))[0], C.get("viento", (0, 0, 0))[1], C.get("viento", (0, 0, 0))[2]
        if abs(v) + abs(f) < 1e-3:
            return
        x = P._todos(self.o).astype(np.float64)
        onda = np.sin(t * 9 + 1.3 * self.lado + 2.2 * x[:, 2])
        x[:, 0] += self.w * (0.13 * v + 0.05 * v * onda + f)
        x[:, 1] += self.w * 0.05 * v * np.cos(t * 7.4 + self.lado)
        x[:, 2] += self.w * (0.07 * v + 0.045 * v * np.sin(t * 8.1 + 1.9 * self.lado)) + self.w * 0.5 * abs(f)
        P._cambia(self.o, x)


class _Corbata:
    def __init__(self, o):
        self.o, self.v = o, P._todos(o).astype(np.float64)
        self.w = np.clip((1.12 - self.v[:, 2]) / 0.45, 0, 1) ** 1.4

    def dobla(self, C):
        v, f, t = C.get("viento", (0.0, 0.0, 0.0))
        x = self.v.copy()
        x[:, 0] += self.w * (0.20 * v + 0.07 * v * np.sin(t * 8.6 + 3 * x[:, 2]) + 1.2 * f)
        x[:, 1] -= self.w * (0.10 * v + 0.05 * v * np.sin(t * 10.3 + 4 * x[:, 2]) + 0.5 * abs(f))
        x[:, 2] += self.w * 0.10 * v
        P._cambia(self.o, x)


def _gotas(T):
    """La lluvia: rayitas en una sola malla que se repite cada ALTO."""
    rng = np.random.default_rng(5)
    n, puntos, caras = 520, [], []
    for k in range(n):
        x, y, z = rng.uniform(-5, 5), rng.uniform(-2.2, 5.5), rng.uniform(0, ALTO)
        for piso in (0, ALTO):
            i, a, largo = len(puntos), 0.0042, 0.24
            puntos += [(x - a, y, z + piso), (x + a, y, z + piso), (x + a + 0.02, y, z + piso + largo), (x - a + 0.02, y, z + piso + largo)]
            caras.append((i, i + 1, i + 2, i + 3))
    m = bpy.data.meshes.new("lluvia")
    m.from_pydata(puntos, [], caras)
    o = bpy.data.objects.new("lluvia", m)
    bpy.context.scene.collection.objects.link(o)
    return T._alta(o, T.mat((214, 232, 250), "luz", 0.3, 0.75))


def _claro(nombre, color, alfa):
    """Humo o vaho: blanco, transparente y más ralo en la orilla."""
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True  # noqa
    nt = m.node_tree
    b, capa, resta, por = nt.nodes["Principled BSDF"], nt.nodes.new("ShaderNodeLayerWeight"), nt.nodes.new("ShaderNodeMath"), nt.nodes.new("ShaderNodeMath")
    pot = nt.nodes.new("ShaderNodeMath")
    resta.operation, pot.operation, por.operation = "SUBTRACT", "POWER", "MULTIPLY"
    capa.inputs["Blend"].default_value = 0.5
    resta.inputs[0].default_value, pot.inputs[1].default_value, por.inputs[1].default_value = 1.0, 1.6, alfa
    for a, d in ((capa.outputs["Facing"], resta.inputs[1]), (resta.outputs[0], pot.inputs[0]), (pot.outputs[0], por.inputs[0]), (por.outputs[0], b.inputs["Alpha"])):
        nt.links.new(a, d)
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (*color, 1), 1.0
    b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*color, 1), 0.35
    return m


def _mosca(T):
    negro, ala = T.mat((22, 22, 30), "liso", 0.25), _claro("ala", (0.80, 0.86, 0.95), 0.45)
    T.esfera((0, 0, 0), (0.055, 0.080, 0.052), negro, 20)
    T.esfera((0, -0.085, 0.012), (0.044, 0.040, 0.042), T.mat((30, 26, 34), "liso", 0.3), 18)
    for sx in (-1, 1):
        T.esfera((sx * 0.032, -0.105, 0.026), 0.026, T.mat((170, 34, 40), "liso", 0.15), 14)
        for y in (-0.04, 0.0, 0.04):
            T.tubo(T.cilindro((0, 0, 0), 0.006, 1, negro, redondo=0, lados=6), (sx * 0.03, y, -0.03), (sx * 0.085, y * 1.5, -0.062))
    alas = []
    for sx in (-1, 1):
        o = T.esfera((sx * 0.045, 0.050, 0.045), (0.036, 0.078, 0.004), ala, 16)
        o.rotation_euler = (0.2, 0, sx * 0.5)
        alas.append(o)
    return alas


def _olla(T):
    peltre, orilla = T.mat((40, 96, 176), "liso", 0.18), T.mat((246, 246, 250), "liso", 0.2)
    T.cilindro((0, 0, 0.0), 0.40, 0.46, peltre, redondo=0.35)
    T.toro((0, 0, 0.235), 0.40, 0.030, orilla)
    T.cilindro((0, 0, 0.225), 0.37, 0.02, T.mat((18, 24, 40), "liso", 0.5), redondo=0)
    for sx in (-1, 1):
        T.toro((sx * 0.44, 0, 0.10), 0.09, 0.024, orilla, (math.pi / 2, 0, 0))
    for k in range(9):
        a = 0.7 * k
        T.esfera((0.402 * math.cos(a), 0.402 * math.sin(a), -0.12 + 0.05 * (k % 5)), (0.018,) * 3, orilla, 8)


def _pelota(T):
    m = T.mat((250, 250, 246), "liso", 0.35)
    T.esfera((0, 0, 0), 0.30, m, 40)
    for k, c in enumerate(((226, 52, 56), (38, 120, 210), (250, 196, 40))):
        T.toro((0, 0, 0), 0.292, 0.035, T.mat(c, "liso", 0.35), (k * 1.05, k * 2.1, 0))


def construir(M):
    """Arma solo lo que este video necesita."""

    T, A = P.T, M["plan"].get("ambiente")
    if not A or not M.get("K"):
        return None
    clima, sucesos = A["clima"], {s["que"] for s in A["sucesos"]}
    T._COL[0] = T.coleccion("ambiente")
    R = {"raices": [], "sudor": {}, "vaho": {}, "hojas": []}
    for quien, C in M["K"]["gente"].items():
        if "cabeza" not in C:
            continue
        C["mallas"].append(_Orejas(C))
        corbata = next((o for o in C["tronco"].children_recursive if o.name.startswith("corbata")), None)
        if corbata and quien == "tepalcate":
            C["mallas"].append(_Corbata(corbata))
        if clima == "calor":
            agua = T.mat((176, 222, 255), "liso", 0.04)
            R["sudor"][quien] = [T.esfera(T.LEJOS, 0.05, agua, 14) for _ in range(4)]
            for o in R["sudor"][quien]:
                o.parent = C["cabeza"]
        if clima == "frio":
            R["vaho"][quien] = [T.esfera(T.LEJOS, 0.1, _claro("vaho", (0.95, 0.97, 1.0), 0.11), 20) for _ in range(8)]
    if clima == "lluvia":
        R["lluvia"] = _gotas(T)
        R["anillos"] = [T.toro(T.LEJOS, 0.12, 0.007, T.mat((220, 236, 250), "liso", 0.1)) for _ in range(34)]
    if clima == "viento" or "rafaga" in sucesos:
        colores = ((206, 120, 44), (226, 168, 60), (150, 90, 40), (246, 244, 236))
        for k in range(16):
            u = np.linspace(0, 1, 7)
            ancho = 0.085 * np.sin(np.pi * np.clip(u, 0.02, 0.98)) ** 0.7
            pts = [(s * a, 0.26 * (q - 0.5), 0.05 * math.sin(3 * q) + 0.02 * abs(s)) for q, a in zip(u, ancho) for s in (-1, 0, 1)]
            from . import sketch3d
            R["hojas"].append(sketch3d._malla("hoja", pts, 3, T.mat(colores[k % 4], "tela" if k % 4 < 3 else "papel"), 0.006))
    if "mosca" in sucesos:
        g = T._grupo("mosca", lambda: R.__setitem__("alas", _mosca(T)))
        R["mosca"] = g["raiz"]
    if "olla" in sucesos:
        R["olla"] = T._grupo("olla", lambda: _olla(T))["raiz"]
    if "pelota" in sucesos:
        R["pelota"] = T._grupo("pelota", lambda: _pelota(T))["raiz"]
    if "humo" in sucesos:
        humo = _claro("humo", (0.86, 0.84, 0.82), 0.30)
        R["humo"] = [T.esfera(T.LEJOS, 0.3, humo, 24) for _ in range(22)]
    T._COL[0] = None
    if "humo" in R or R["vaho"]:
        bpy.context.scene.cycles.transparent_max_bounces = 40      # con menos, donde se enciman muchas bolas de humo se ve un círculo
    return R


def _guardar(T, R):
    for k in ("lluvia", "mosca", "olla", "pelota"):
        if k in R:
            R[k].location = T.LEJOS
    for o in R.get("humo", []) + R.get("anillos", []) + R["hojas"] + [q for x in (*R["sudor"].values(), *R["vaho"].values()) for q in x]:
        o.location = T.LEJOS


def _en_su_cabeza(C, p):
    return C["raiz"].matrix_basis @ C["tronco"].matrix_basis @ C["cabeza"].matrix_basis @ Vector(p)


def poner(M, t):
    """Acomoda todo lo del ambiente para el segundo `t`. Va al final, cuando los personajes ya están en su lugar."""
    R = M.get("ambiente")
    if not R:
        return
    T, plan = P.T, M["plan"]
    A, K = plan["ambiente"], M["K"]
    _guardar(T, R)
    azar = T.azar
    for quien, C in K["gente"].items():
        if "cabeza" not in C:
            continue
        frena = sum(0.16 * math.sin(9 * u) * math.exp(-u / 0.4) for u in (t - s["ini"] - 0.1 for s in A["sucesos"] if s["que"] == "frenon") if u > 0)
        salta = sum(0.05 * SUSTO.get(s["que"], 0) * math.sin(14 * u) * math.exp(-u / 0.25) for s in A["sucesos"] for u in (t - s["ini"] - 0.35,) if u > 0)
        C["viento"] = (amb.fuerza_viento(plan, t), frena + salta + (acciones.inercia(plan, quien, t) if quien in ("tepalcate", "terco") else 0.0), t)
        C["sucio"] = True
        presente = C["raiz"].location.z > -30
        for k, o in enumerate(R["sudor"].get(quien, ())):       # nacen en la frente, resbalan por la sien y se caen
            u = (t / 2.6 + azar(k, len(quien))) % 1
            sx, pug = (-1, 1)[k % 2], quien == "tepalcate"
            a = 0.58 + 0.30 * azar(k, 7) + 0.10 * u
            z = (1.80 if pug else 1.84) - 0.55 * u ** 1.8
            r = math.sqrt(max(0.05, 1 - ((z - 1.43) / 0.76) ** 2))
            tam = 0.052 * min(1, u / 0.15) * min(1, (1 - u) / 0.08)
            o.location = (sx * 0.89 * r * math.sin(a * 1.35), 0.05 - 0.84 * r * math.cos(a * 1.35), z)
            o.scale = (tam, tam, tam * 1.45)
        if quien in R["vaho"] and presente:
            for k, o in enumerate(R["vaho"][quien]):
                u = (t / 1.7 + azar(3, len(quien))) % 1 * 1.7 - 0.05 * k
                if 0 < u < 0.95:
                    p = _en_su_cabeza(C, (0.06 * math.sin(k * 2.4), -1.55, 0.78))
                    o.location = p + Vector((0.34 * (azar(k, 2) - 0.5) * (0.4 + u) + 0.16 * u, -0.34 * u - 0.04 * k * u, 0.50 * u + 0.05 * math.sin(k)))
                    o.scale = ((0.05 + 0.20 * u) * (1 - (u / 0.95) ** 3),) * 3
    if "lluvia" in R:
        R["lluvia"].location = (0.3, 0, -((t * CAE) % ALTO))
        for k, o in enumerate(R["anillos"]):
            v = t / 0.42 + azar(k, 1)
            n, u = int(v), v % 1
            o.location = (-3.2 + 6.4 * azar(n, k), -4 + 7 * azar(k, n + 3), 0.035)
            o.scale = (0.2 + 1.2 * u, 0.2 + 1.2 * u, max(0.05, 1 - u))
    v = amb.fuerza_viento(plan, t)
    for k, o in enumerate(R["hojas"]):
        rapido = k >= 7                                        # estas solo salen con la ráfaga
        if rapido and v < 0.95 and A["clima"] == "viento" or A["clima"] != "viento" and v < 0.05:
            continue
        vuelta = 5.2 + 3 * azar(k, 1) if not rapido else 1.5 + azar(k, 1)
        u = (t / vuelta + azar(k, 2)) % 1
        o.location = (-5 + 10 * u, -3.2 + 5.5 * azar(k, 3), 0.5 + 3.4 * azar(k, 4) + 0.35 * math.sin(u * 14 + k))
        o.rotation_euler = (t * 4 + k, 2 * math.sin(t * 3 + k), t * 2.6 + 2 * k)
    for s in A["sucesos"]:
        u = t - s["ini"]
        if not 0 <= u < s["dur"] + (1.2 if s["que"] == "olla" else 0):
            continue
        p, parada = amb.lugar(s, t, plan)
        if s["que"] == "mosca":
            o, C = R["mosca"], K["gente"]["tepalcate"]
            if C["raiz"].location.z > -30:                     # cerca de la nariz sigue a la nariz de verdad
                nariz = _en_su_cabeza(C, (0.02, -1.20, 1.31))
                cerca = 1.0 if parada else max(0.0, 1 - min(abs(u - 0.95), abs(u - 2.05)) / 0.3)
                p = Vector(p).lerp(nariz, T.suave(cerca))
            o.location, o.scale = p, (1.45,) * 3
            o.rotation_euler = (0.5, 0, 0.3 * math.sin(t * 6)) if parada else (0.2 * math.sin(t * 13), 0.3 * math.sin(t * 17), 1.2 + math.sin(t * 5))
            for sx, q in zip((-1, 1), R["alas"]):
                q.rotation_euler = (0.2, sx * (0.0 if parada and (u * 2) % 1 > 0.25 else 0.7 * math.sin(t * 400)), sx * 0.5)
        elif s["que"] == "olla":
            o, v_, z = R["olla"], u - 0.30, p[2]
            if v_ > 0:
                z = 0.27 + 0.75 * abs(math.sin(v_ * 11)) * math.exp(-v_ * 4.5)
            baila = math.exp(-max(0, v_) * 2.2)
            o.location = (p[0] + 0.10 * s["lado"] * max(0, v_), p[1], z)
            o.rotation_euler = (0.5 * baila * math.sin(t * 21), 0.6 * baila * math.cos(t * 19), 2 * u)
            if u > s["dur"]:                                   # se va cuando ya nadie la ve
                o.location.z = 0.27
        elif s["que"] == "pelota":
            o = R["pelota"]
            o.location, o.rotation_euler = p, (0.3, s["lado"] * u * 9, 0.2)
        elif s["que"] == "humo":
            for k, o in enumerate(R["humo"]):
                w = u - 0.045 * k
                if 0 < w < 2.0:
                    q = w / 2.0
                    o.location = (2.3 - 3.0 * q + 0.6 * (azar(k, 1) - 0.5), 1.2 - 2.0 * q + 0.8 * (azar(k, 2) - 0.5), 1.1 + 1.4 * q + 0.7 * (azar(k, 3) - 0.5))
                    o.scale = ((0.16 + 0.52 * q) * min(1, w / 0.2) * (1 - q ** 4),) * 3
    sala = M["S"].get("cobranza") or {}
    for k, q in enumerate(sala.get("papeles", ())):            # el papel picado también siente el aire
        fuerte = 0.10 + 0.35 * v
        q.rotation_euler = (math.pi / 2 + fuerte * math.sin(t * (1.5 + 3 * v) + k * 0.9) - 0.25 * v, 0, 0.4 * fuerte * math.sin(t * 1.1 + k))
    f = amb.luz(plan, t)
    if sala.get("lampara"):
        sala["lampara"].energy = R.setdefault("foco", sala["lampara"].energy) * f
    if f != 1.0:
        for d, _ in M["luces"]:
            d.energy *= f
        for n in ("contra", "cara"):
            K[n].energy *= f
        q = M["fondo"].inputs["Strength"]
        q.default_value *= f


def sacudir(M, t):
    """La cámara también siente el golpe: brinca tantito con el trueno, la olla y el frenón, y se mece en el camión."""
    A = (M["plan"].get("ambiente") or {}) if M.get("ambiente") else {}
    cam, x, z = M["cam"], 0.0, 0.0
    if A.get("clima") == "traqueteo":
        x, z = 0.012 * math.sin(t * 2.3), 0.014 * math.sin(t * 7.3)
    for s in A.get("sucesos", ()):
        u = t - s["ini"] - {"olla": 0.30, "trueno": 0.10}.get(s["que"], 0.0)
        if u > 0 and s["que"] in ("olla", "trueno"):
            a = 0.045 * math.exp(-u / 0.13)
            x, z = x + a * math.sin(u * 71), z + a * math.sin(u * 93)
        if u > 0 and s["que"] == "frenon":
            x += 0.22 * math.sin(min(math.pi, u * 5)) * math.exp(-u / 0.5)
    if x or z:
        cam.location += cam.rotation_euler.to_matrix() @ Vector((x, z, 0))


SUSTO = {k: v[2] for k, v in amb.SUCESOS.items()}
