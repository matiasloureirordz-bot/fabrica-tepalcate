"""El ambiente: qué pasa alrededor de los personajes y cómo reaccionan, para que se vean vivos y en un lugar de verdad.

- El CLIMA dura todo el video (calor, frío, viento, lluvia, traqueteo): se ve en el lugar, se oye y se les nota en el cuerpo.
- Un SUCESO pasa una vez (una mosca, algo que se cae, un trueno). Todos reaccionan como gente: primero los ojos, luego la cabeza,
  luego el cuerpo, cada quien a su tiempo y según su carácter (TEMPLE), y después retoman la plática.

Aquí se decide qué pasa y cuándo (`planear`), se calcula la reacción de cada quien en cada instante (`reaccion`) y se hacen los sonidos.
Lo que se ve (la mosca, la lluvia, las hojas) está en ambiente3d.py. Se apaga o se cambia en ajustes.yaml, "ambiente"."""
import math
import zlib

import numpy as np

from . import acciones, puestas

SR = 44100

CLIMAS = {     # cómo se nota, para el guionista y para la IA de video
    "calor": ("un calorón: sudan, se abanican y se secan la frente", "It is very hot: small sweat drops on the foreheads."),
    "frio": ("un frío de refri: tiemblan, se abrazan y les sale vaho", "It is freezing: the characters shiver a little and their breath is visible."),
    "viento": ("mucho viento: se les mueven las orejas y la corbata, y vuelan hojas", "A steady wind blows from the left: ears and necktie sway softly and a few leaves fly by."),
    "lluvia": ("está lloviendo: se tapan con la mano y parpadean", "It is raining: thin raindrops keep falling."),
    "traqueteo": ("el camión va brincando: todos se mecen y se agarran", "They ride a moving bus: the bodies sway softly with the road."),
}
DE_LA_SALA = {  # qué climas quedan bien en cada lugar; el primero es el más común
    "despacho": ("calor", "frio"), "juzgado": ("calor", "frio"), "taqueria": ("calor",), "playa": ("viento", "calor"), "azotea": ("viento", "frio", "lluvia"),
    "gimnasio": ("calor",), "tienda": ("frio", "calor"), "banco": ("frio", "calor"), "mercado": ("calor", "viento"), "hogar": ("calor", "frio"),
    "camion": ("traqueteo",), "parque": ("viento", "lluvia", "calor"),
}
# suceso: qué pasa (para el guionista) | cuánto dura | qué tanto asusta (0 a 1) | dónde puede pasar (None = en todos lados) | sonidos: (segundo, cuál, volumen)
SUCESOS = {
    "mosca": ("una mosca da vueltas y se le para a Pugberto en la nariz", 3.6, 0.0, None, ((0.0, "mosca", 0.9),)),
    "olla": ("se cae una olla con un ruidazo", 1.5, 1.0, None, ((0.30, "olla", 1.2),)),
    "pelota": ("pasa botando una pelota perdida", 1.9, 0.35, ("playa", "parque", "azotea", "gimnasio", "hogar"), ((0.25, "bote", 0.8), (0.78, "bote", 0.9), (1.31, "bote", 0.8))),
    "frenon": ("el camión se frena de golpe y todos se van de lado", 1.5, 0.6, ("camion",), ((0.0, "frenon", 0.9),)),
    "trueno": ("cae un trueno", 1.6, 1.0, ("azotea", "parque"), ((0.10, "trueno", 1.2),)),
    "apagon": ("se va la luz un momento", 1.7, 0.5, ("despacho", "juzgado", "taqueria", "gimnasio", "tienda", "banco", "hogar", "mercado"), ((0.0, "chispa", 0.9), (1.35, "chispa", 0.7))),
    "humo": ("les llega una bocanada de humo de la plancha y tosen", 2.6, 0.0, ("taqueria", "mercado"), ((0.0, "plancha", 0.9),)),
    "rafaga": ("una ráfaga casi se los lleva", 2.2, 0.25, ("playa", "azotea", "parque", "mercado"), ((0.0, "rafaga", 1.1),)),
}
# carácter: cómo reacciona | segundos que tarda en darse cuenta | qué tan grande reacciona
TEMPLE = {
    "pugberto": ("digno", 0.16, 0.45), "terco": ("bravo", 0.12, 0.9), "michi": ("bravo", 0.08, 0.8), "chuy": ("nervioso", 0.05, 1.2), "toro": ("nervioso", 0.14, 1.25), "panda": ("tranquilo", 0.55, 0.40),
}
GESTOS = {     # dónde va la mano (x hacia afuera, y hacia enfrente es negativo, z = altura), hacia dónde mira la palma, dedos, vaivén (x, y, z), veces por segundo
    "abanica": ((0.50, -0.86, 1.32), (-0.9, 0.5, 0.1), 0.05, (0.13, 0.05, 0.03), 3.6),
    "frente": ((0.40, -0.80, 1.72), (-0.2, 1, 0), 0.35, (0.13, 0.0, 0.0), 0.9),
    "corbata": ((0.07, -0.80, 1.16), (-0.2, 1, 0.2), 0.95, (0.05, 0.0, 0.015), 2.6),
    "abrazo": ((-0.10, -0.80, 0.98), (-0.2, 1, 0), 0.50, (0.0, 0.0, 0.05), 2.2),
    "techo": ((0.42, -0.62, 1.86), (0, -0.2, -1), 0.05, (0.02, 0.0, 0.02), 1.1),
    "lentes": ((0.44, -0.84, 1.50), (-0.6, 0.8, 0), 0.40, (0.01, 0.0, 0.01), 2.0),
    "guardia": ((0.44, -0.84, 1.36), (0, -1, 0.2), 0.10, (0.01, 0.0, 0.015), 7.0),
    "espanta": ((0.46, -0.92, 1.50), (-0.6, -0.7, 0), 0.05, (0.22, 0.06, 0.08), 3.4),
    "agarra": ((0.86, -0.40, 1.30), (0, -1, 0), 0.90, (0.0, 0.0, 0.01), 1.0),
}
DOS_MANOS = ("abrazo", "guardia", "agarra")
DEL_CLIMA = {"calor": ("abanica", "frente", "corbata"), "frio": ("abrazo",), "viento": ("lentes", "corbata"), "lluvia": ("techo",), "traqueteo": ("agarra",)}
LIBRE = ("abajo", "mostrar", "cadera")       # poses en las que las manos pueden dejar lo que hacen


def _s(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def _tramo(t, a, b, entra=0.18, sale=0.35):
    """0 fuera, 1 dentro de [a, b], con entrada y salida suaves."""
    return _s((t - a) / entra) * (1 - _s((t - b) / sale))


def _azar(*x):
    return (zlib.crc32(repr(x).encode()) % 100003) / 100003


# ------------------------------------------------------------------ el plan
def planear(plan, guion, ajustes, techo=False):
    """Decide el clima, el suceso y los gestos de este video, y suma sus sonidos. Queda en plan["ambiente"]. Lo que pida el guion manda."""
    conf = ajustes.get("ambiente") or {}
    plan.pop("ambiente", None), plan.pop("acciones", None)
    if not conf.get("activo", True) or not plan.get("corta") or plan.get("protagonista") != "pugberto":
        return None
    sala, clave = plan.get("sala") or "despacho", guion.get("titulo", "")
    opciones = DE_LA_SALA.get(sala, ("calor",))
    clima = guion.get("clima")
    if clima not in CLIMAS:
        k = _azar(clave, "clima")
        clima = opciones[0] if k < 0.5 or len(opciones) == 1 else opciones[1 + int((k - 0.5) * 2 * (len(opciones) - 1))]
    if clima == "lluvia" and techo:                      # el gancho sale bajo techo: ahí no llueve
        clima = opciones[0]
    A = plan["ambiente"] = {"clima": clima, "sucesos": [], "gestos": [], "temple": {"tepalcate": TEMPLE["pugberto"], "terco": TEMPLE.get(plan.get("cliente") or "terco", TEMPLE["terco"])}}
    for e, g in zip(plan["escenas"], guion.get("escenas") or []):
        if g.get("suceso") in SUCESOS:
            from . import comedia
            A["sucesos"].append(_suceso(plan, g["suceso"], e["ini"] + comedia.al_decir(e, g.get("suceso_palabra"), 0.3)))
    if not A["sucesos"] and int(conf.get("sucesos", 1)) and "suceso" not in guion:
        t0 = _hueco(plan)
        ya = {g.get("gag") for g in guion.get("escenas") or []}
        pueden = [k for k, v in SUCESOS.items() if (v[3] is None or sala in v[3]) and not (k == "olla" and "toquido" in ya)]
        propios = [k for k in pueden if SUCESOS[k][3]]                  # primero lo que solo pasa en ese lugar
        if t0 is not None:
            lista = propios * 2 + [k for k in pueden if k not in propios]
            A["sucesos"].append(_suceso(plan, lista[int(_azar(clave, "suceso") * len(lista))], t0))
    acciones.planear(plan, guion, _azar)
    A["gestos"] = _gestos(plan, A)
    plan["sfx"] = sorted(plan["sfx"] + [(s["ini"] + dt, son, vol) for s in A["sucesos"] for dt, son, vol in SUCESOS[s["que"]][4] if s["ini"] + dt < plan["total"]] + acciones.efectos(plan), key=lambda x: x[0])
    return A


def _suceso(plan, que, ini):
    return {"que": que, "ini": round(ini, 3), "dur": SUCESOS[que][1], "lado": -1 if _azar(que, ini) < 0.5 else 1}


def _hueco(plan):
    """Cuándo pasa el suceso: en una toma donde se ve a los dos, a media historia y sin estorbarle a un chiste ni a una cuenta."""
    mejor = None
    for tk in plan["tomas"]:
        e = plan["escenas"][tk["escena"]]
        lejos = tk["plano"] in ("medio", "general", "al_ras", "desde_arriba")
        if not lejos or tk.get("realista") or e.get("gag") or any(tk.get(k) for k in ("teles", "cae", "entra")) or tk["fin"] - tk["ini"] < 1.3:
            continue
        u = tk["ini"] / plan["total"]
        if not 0.10 < u < 0.72:
            continue
        carga = any(e.get(k) for k in ("cuenta", "cifra", "contador", "calendario"))
        nota = abs(u - 0.42) + 0.5 * carga - 0.1 * min(2.5, tk["fin"] - tk["ini"])
        if mejor is None or nota < mejor[0]:
            mejor = (nota, tk["ini"] + 0.40)
    return mejor and mejor[1]


def _calla(plan, quien):
    """Los ratos en que alguien no está hablando."""
    dice = sorted((a, b) for e in plan["escenas"] if (e.get("habla") or "tepalcate") == quien for a, b in e.get("palabras") or [])
    t, sale = 0.0, []
    for a, b in dice + [(plan["total"], plan["total"])]:
        if a - t > 0.9:
            sale.append((t + 0.15, a - 0.15))
        t = max(t, b)
    return sale


def _gestos(plan, A):
    """Lo que cada quien hace por el clima mientras escucha: abanicarse, secarse la frente, taparse de la lluvia."""
    sale, ocupado = [], [(s["ini"] - 0.2, s["ini"] + s["dur"] + 1.4) for s in A["sucesos"]]
    ocupado += [(e["ini"] + e.get("t_gag", 0) - 0.2, e["fin"]) for e in plan["escenas"] if e.get("gag")] + [(a["ini"] - 0.2, a["ini"] + a["dur"]) for a in plan["acciones"]]
    for quien in ("tepalcate", "terco"):
        listo, k, opciones = 0.6, 0, DEL_CLIMA[A["clima"]]
        if quien != "tepalcate":                         # la corbata y los lentes son de Pugberto
            opciones = [g for g in opciones if g not in ("corbata", "lentes")] or ["techo"]
        for a, b in _calla(plan, quien):
            a = max(a, listo)
            fin = min(b, a + 1.7)
            if fin - a < 1.0 or any(a < y and fin > x for x, y in ocupado):
                continue
            sale.append([quien, round(a, 3), round(fin, 3), opciones[(k + (quien == "terco")) % len(opciones)]])
            listo, k = fin + 2.2, k + 1
    return sale


def tapa(plan, desde, hasta):
    """¿En ese rato pasa algo que la IA de video no sabe hacer? (ver motor_ia.py)"""
    A = plan.get("ambiente") or {}
    if acciones.tapa(plan, desde, hasta):
        return True
    return any(s["ini"] - 0.1 < hasta and s["ini"] + s["dur"] + 1.2 > desde for s in A.get("sucesos", ()))


# ------------------------------------------------------------------ dónde está lo que pasa
def lugar(s, t, plan=None):
    """Punto del mundo donde está el suceso en el segundo `t`: ahí van la cosa y las miradas. La mosca regresa además en quién está parada."""
    que, u, lado = s["que"], t - s["ini"], s["lado"]
    if que == "mosca":
        p = {q: acciones.sitio(plan, q, t) for q in ("tepalcate", "terco")}
        pug, cli = ((p[q][0], p[q][1] - 0.82, 1.74 + puestas.altura(plan, q)) for q in ("tepalcate", "terco"))
        x = 1 if cli[0] > pug[0] else -1                 # entra por el lado de Pugberto y se va por el del cliente
        medio = tuple((a + b) / 2 for a, b in zip(pug, cli))
        puntos = ((0.0, (-2.6 * x, -1.4, 2.7)), (0.45, (0.0, pug[1] - 0.15, 2.3)), (0.95, pug), (2.05, pug), (2.5, (medio[0], medio[1], medio[2] + 0.35)), (2.8, cli),
                  (3.05, (cli[0] + 0.35 * x, cli[1], cli[2] + 0.3)), (3.6, (3.2 * x, -0.4, 4.0)))
        u = min(puntos[-1][0], max(0.0, u))
        k = max(i for i, (a, _) in enumerate(puntos) if a <= u or not i)
        (a, p), (b, q) = puntos[k], puntos[min(k + 1, len(puntos) - 1)]
        f = _s((u - a) / (b - a)) if b > a else 0.0
        parada = 0.95 <= u <= 2.05
        x, y, z = (i + (j - i) * f for i, j in zip(p, q))
        if not parada:
            r = 0.16 * min(1, abs(u - 0.95) / 0.3, abs(u - 2.05) / 0.3)
            x, z = x + r * math.sin(u * 19), z + r * math.cos(u * 23)
        return (x, y, z), parada
    if que == "olla":
        x, y = (-1.75 if lado < 0 else 2.05, 1.5) if puestas.de(plan).get("banco") else (0.95 * lado, -2.75)      # con los dos en el piso, atrás no se vería
        return (x, y, max(0.3, 6 * (1 - (u / 0.30) ** 2)) if u > 0 else 6.0), False
    if que == "pelota":
        v = (u - 0.25) / 0.53
        return (-lado * (3.4 - 3.9 * u), -2.75, 0.30 + 1.05 * abs(math.sin(math.pi * v))), False
    if que == "trueno":
        return (lado * 5.0, 9.0, 9.0), False
    if que == "apagon":
        return (0.0, 0.5, 6.0), False
    if que == "humo":
        return (1.6 - 1.2 * u, -1.0 - 0.3 * u, 1.9), False
    return (-6.0 if que == "rafaga" else 6.0, -2.0, 1.5), False


def fuerza_viento(plan, t):
    """Cuánto sopla (0 a 1.8): el del clima, que va y viene, más la ráfaga."""
    A = plan.get("ambiente") or {}
    f = (0.45 + 0.25 * math.sin(t * 0.9) + 0.15 * math.sin(t * 2.3 + 1)) if A.get("clima") == "viento" else 0.0
    for s in A.get("sucesos", ()):
        if s["que"] == "rafaga":
            f += 1.3 * _tramo(t, s["ini"], s["ini"] + 1.5, 0.35, 0.6)
    return f


def luz(plan, t):
    """Por cuánto se multiplica la luz del lugar en este instante."""
    f = 1.0
    for s in (plan.get("ambiente") or {}).get("sucesos", ()):
        u = t - s["ini"]
        if s["que"] == "apagon" and 0 <= u < s["dur"]:
            f *= 0.45 if u < 0.06 or 0.12 < u < 0.20 else 1.0 if u < 0.12 else 0.13 if u < 1.35 else 0.7 if u < 1.41 else 0.25 if u < 1.48 else 1.0
        if s["que"] == "trueno" and 0 <= u < 0.45:
            f *= 1 + 2.2 * max(math.exp(-u / 0.05), 0.7 * math.exp(-abs(u - 0.16) / 0.05))
    return f


# ------------------------------------------------------------------ la reacción
def _hacia(de, a, giro):
    """Hacia dónde queda un punto, visto desde una cabeza que mira al frente (-y): (de lado, hacia abajo), en radianes."""
    dx, dy, dz = (j - i for i, j in zip(de, a))
    lado = math.atan2(dx, max(0.25 + 0.3 * abs(dx), -dy)) - giro      # lo que está atrás se ve de reojo, sin girar el cuello como búho
    return lado, -math.atan2(dz, max(0.3, math.hypot(dx, dy)))


def _cara_en(cambios, t):
    """De una lista de (segundo, cara), la que toca ahora, la de antes y hace cuánto cambió."""
    ahora = antes = None
    hace = 99.0
    for a, c in cambios:
        if t >= a:
            antes, ahora, hace = ahora, c, t - a
    return ahora, antes, hace


def reaccion(plan, quien, t, cabeza, giro, mira, habla, pose):
    """Cómo se le nota el ambiente a alguien en este instante. Todo se suma a su actuación de siempre:
    mira (los ojos), bizco, cab y tronco (giros: cabecear, ladear, voltear), brinco, cara (ahora, antes, hace cuánto) y manos {lado: (lugar, palma, dedos, muñeca, peso)}."""
    A = plan["ambiente"]
    estilo, tarda, grande = A["temple"][quien]
    fase, clima = 0.0 if quien == "tepalcate" else 2.4, A["clima"]
    cab, tronco, corre, brinco, bizco = [0.0] * 3, [0.0] * 3, 0.0, 0.0, 0.0
    ojo_x, ojo_y = mira
    manos, cambios = {}, []

    # la vida de siempre: los ojos nunca se quedan clavados, y quien empieza a hablar voltea primero con el otro
    k = t / 1.31 + fase
    n, f = int(k), _s((k % 1) * 1.31 / 0.07)
    for eje, tam in ((0, 7.0), (1, 4.0)):
        d = tam * ((_azar(quien, n - 1, eje) - 0.5) * (1 - f) + (_azar(quien, n, eje) - 0.5) * f)
        ojo_x, ojo_y = (ojo_x + d, ojo_y) if eje == 0 else (ojo_x, ojo_y + d)
    p = {q: acciones.sitio(plan, q, t) for q in ("tepalcate", "terco")}
    otro = "terco" if quien == "tepalcate" else "tepalcate"
    socio = 1 if p[otro][0] > p[quien][0] else -1
    e = next((e for e in plan["escenas"] if t < e["fin"]), plan["escenas"][-1])
    if habla and e.get("palabras"):
        w = _tramo(t, e["palabras"][0][0] - 0.25, e["palabras"][0][0] + 0.35, 0.15, 0.25)
        ojo_x += 24 * socio * w
        cab[2] += 0.16 * socio * w
    elif e.get("palabras"):                              # el que escucha asiente tantito cuando el otro acaba
        u = (t - e["palabras"][-1][1]) / 0.55
        if 0 < u < 1:
            cab[0] += 0.09 * grande * math.sin(math.pi * u) ** 2

    def pon(gesto, w, lados=None):
        L, P, dedos, va, veces = GESTOS[gesto]
        if pose not in LIBRE or w <= 0.001:
            return
        for sx in lados or ((-1, 1) if gesto in DOS_MANOS else (1 if quien == "tepalcate" and gesto in ("frente", "corbata", "lentes") else -1 if quien == "tepalcate" else 1,)):
            f = 2 * math.pi * veces * t + 0.6 * sx
            x = tuple(c + v * math.sin(f + 0.5 * i) for i, (c, v) in enumerate(zip(L, va)))
            suma, mas = manos.get(sx, ([0.0] * 9, 0.0))      # si se juntan dos gestos se mezclan: la mano nunca brinca de uno a otro
            for i, q in enumerate((*x, *P, dedos, 0.35 * math.sin(f - 0.9) if veces > 1.5 else 0.1, 1.0)):
                suma[i] += w * q
            manos[sx] = (suma, max(mas, w))

    # el clima, todo el tiempo
    if clima == "frio":
        r = 0.5 + 0.5 * math.sin(t * 0.8 + fase)         # tiembla por ratos
        cab[2] += 0.012 * r * math.sin(t * 53)
        corre += 0.010 * r * math.sin(t * 47 + fase)
        tronco[0] += 0.05
    elif clima == "calor":
        cab[0] += 0.03 + 0.02 * math.sin(t * 1.1 + fase)
    elif clima == "lluvia":
        tronco[0] += 0.05
        cab[0] += 0.10
    elif clima == "traqueteo":
        for r, w in ((2.3, 0.030), (5.1, 0.012)):
            tronco[1] += w * math.sin(t * r + 0.25 * fase)
            cab[1] -= 0.8 * w * math.sin(t * r + 0.25 * fase - 0.6)      # la cabeza llega después que el cuerpo
        brinco += 0.016 * abs(math.sin(t * 7.3 + 0.2 * fase)) ** 3
    v = fuerza_viento(plan, t)
    if v:
        tronco[1] -= 0.045 * v                           # se recarga contra el viento, que viene de la izquierda
        cab[1] += 0.02 * v + 0.012 * v * math.sin(t * 11 + fase)
        cab[0] += 0.05 * v
    for q, a, b, g in A["gestos"]:
        if q == quien and a - 0.1 < t < b + 0.5:
            w = _tramo(t, a, b - 0.35, 0.42, 0.42)
            pon(g, w)
            if g == "frente":
                cab[0] -= 0.10 * w
            elif g == "corbata":                         # se afloja el nudo estirando el cuello
                cab[0] -= 0.10 * w
                cab[1] += 0.09 * w * math.sin(t * 8)
            elif g == "abanica":
                cab[1] += 0.07 * w

    # lo que pasa de repente
    for s in A["sucesos"]:
        u, dur, susto = t - s["ini"] - tarda * (s["que"] != "frenon"), s["dur"], SUCESOS[s["que"]][2]
        if s["que"] in ("olla",):
            u -= 0.28                                    # reaccionan al ruido, no antes
        if not 0 < u < dur + 2.2:
            continue
        rastro = [lugar(s, max(s["ini"], t - k), plan) for k in (0.05, 0.10, 0.15, 0.20)]      # la mirada va tantito atrás y no sigue cada temblorcito
        punto = [sum(q[0][i] for q in rastro) / 4 for i in range(3)]
        lado, abajo = _hacia(cabeza, punto, giro)
        hasta = dur if s["que"] not in ("olla", "trueno", "frenon") else 1.0
        if estilo == "digno" and s["que"] != "mosca":
            hasta *= 0.7                                 # voltea poquito y hace como que no vio
        ve, gira, tuerce = (_tramo(u, r, hasta, x, 0.30) for r, x in ((0.0, 0.10), (0.12, 0.28), (0.24, 0.40)))
        gx, gy = min(0.75, max(-0.75, 0.62 * lado)) * min(1, 0.35 + grande), min(0.35, max(-0.40, 0.6 * abajo)) * min(1, 0.35 + grande)
        if s["que"] == "mosca" and quien == "tepalcate":      # mientras la trae en la nariz no mueve la cabeza
            quieto = _tramo(u, 0.62, 2.0, 0.25, 0.3)
            gx, gy = gx * (1 - quieto), gy * (1 - quieto)
        if estilo == "digno" and susto:                 # casi todo lo hacen los ojos: que no se le note
            gx, gy = 0.35 * gx, 0.35 * gy
        cab[2] += gx * gira
        cab[0] += gy * gira
        tronco[2] += 0.25 * gx * tuerce
        ex, ey = min(34, max(-34, 62 * (lado - gx * gira))), min(26, max(-24, 62 * (abajo - gy * gira)))
        ojo_x, ojo_y = ojo_x + (ex - ojo_x) * ve, ojo_y + (ey - ojo_y) * ve
        if susto:                                        # el brinco: rápido para arriba, lento de regreso
            golpe = susto * grande * (_s(u / 0.07) * math.exp(-max(0.0, u - 0.07) / 0.16))
            brinco += 0.24 * golpe
            tronco[0] -= 0.17 * golpe
            cab[0] -= 0.12 * golpe
            queda = _tramo(u, 0.02, 0.55 * susto + 0.35, 0.18, 0.45)
            if estilo in ("nervioso", "bravo"):
                pon("guardia", queda)
                cambios += [(s["ini"] + (t - s["ini"] - u) + 0.02, "susto")]
                cambios += [(cambios[-1][0] + 1.0, "enojo"), (cambios[-1][0] + 1.9, None)] if estilo == "bravo" else [(cambios[-1][0] + 1.5, None)]
            elif estilo == "tranquilo":
                cambios += [(t - u + 0.1, "sorpresa"), (t - u + 1.0, None)]
        if estilo == "digno":                            # no pasó nada: barbilla arriba y se acomoda la corbata
            w = _tramo(u, hasta + 0.05, hasta + 0.95, 0.25, 0.35)
            pon("corbata", w)
            cab[0] -= 0.09 * w
        # lo propio de cada suceso
        if s["que"] == "mosca":
            if quien == "tepalcate":
                w = _tramo(u, 0.80, 1.75, 0.10, 0.12)
                bizco += w                               # se le para en la nariz: bizco y sin moverse
                ojo_x, ojo_y = ojo_x * (1 - w), ojo_y * (1 - w) + 17 * w
                if u > 1.80:                             # y al fin estornuda la dignidad
                    cab[2] += 0.22 * math.sin((u - 1.80) * 30) * math.exp(-(u - 1.80) / 0.16)
            else:
                w = _tramo(u, 2.30, 3.1, 0.22, 0.3)
                pon("espanta", w)
                tronco[0] -= 0.09 * w
                cab[1] += 0.10 * w * math.sin(u * 17)
        elif s["que"] == "humo":
            w = _tramo(u, 0.55, 2.0, 0.2, 0.4)
            pon("espanta", w if estilo != "digno" else 0.0)
            pon("lentes", 0.8 * w if estilo == "digno" else 0.0)
            tos = max(0.0, math.sin(u * 9.5)) ** 3 * w * (0.5 + 0.5 * grande)
            cab[0] += 0.20 * tos
            tronco[0] += 0.09 * tos
        elif s["que"] == "frenon":                       # todos se van hacia el frente del camión y se regresan de más
            u0 = t - s["ini"]
            va = _s(u0 / 0.20) * math.exp(-max(0, u0 - 0.35) / 0.28) - 0.35 * _tramo(u0, 0.62, 0.72, 0.15, 0.3)
            tronco[1] += 0.30 * va
            corre += 0.13 * va
            cab[1] += 0.20 * (_s((u0 - 0.08) / 0.2) * math.exp(-max(0, u0 - 0.43) / 0.28) - 0.35 * _tramo(u0, 0.70, 0.80, 0.15, 0.3))
            pon("agarra", _tramo(u0, 0.05, 0.8, 0.20, 0.4))
        elif s["que"] == "rafaga":
            w = _tramo(u, 0.1, 1.5, 0.3, 0.5)
            pon("lentes" if quien == "tepalcate" else "guardia", w)
            tronco[1] -= 0.10 * w * grande
    cara = _cara_en(sorted(cambios, key=lambda x: x[0]), t)
    manos = {sx: (tuple(q / m[8] for q in m[:3]), tuple(q / m[8] for q in m[3:6]), m[6] / m[8], m[7] / m[8], w) for sx, (m, w) in manos.items()}
    return {"mira": (ojo_x, ojo_y), "bizco": bizco, "cab": cab, "tronco": tronco, "corre": corre, "brinco": brinco, "cara": cara, "manos": manos}


# ------------------------------------------------------------------ sonidos hechos por código
def _filtra(x, bajo, alto):
    """Deja solo las frecuencias entre `bajo` y `alto`."""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(np.fft.rfft(x) / (1 + (np.maximum(f, 1) / alto) ** 2) * (f / bajo) / (1 + (f / bajo) ** 2) ** 0.5, len(x))


def _parejo(x, cuanto=1.0):
    return x / max(1e-9, np.abs(x).max()) * cuanto


def sonido(nombre):
    rng = np.random.default_rng(11)
    T = lambda d: np.arange(int(SR * d)) / SR
    R = lambda t: rng.standard_normal(len(t))
    if (suyo := acciones.sonido(nombre)) is not None:
        return suyo
    if nombre == "mosca":                                # zumba, se calla mientras está parada y se va
        t = T(3.6)
        f = 205 + 22 * np.sin(2 * np.pi * 2.1 * t) + 9 * np.sin(2 * np.pi * 7.3 * t)
        fase = 2 * np.pi * np.cumsum(f) / SR
        x = sum(np.sin(m * fase) / m for m in range(1, 9))
        vol = np.interp(t, (0, 0.5, 0.92, 0.95, 2.05, 2.08, 2.8, 3.6), (0.1, 0.7, 1, 0, 0, 1, 0.6, 0.0)) * (1 + 0.25 * np.sin(2 * np.pi * 5 * t))
        return _parejo(x * vol, 0.42)
    if nombre == "olla":                                 # metal que pega, rebota y se queda bailando
        x = np.zeros(int(SR * 1.5))
        for ini, v in ((0, 1), (0.24, 0.5), (0.42, 0.34), (0.54, 0.25), (0.63, 0.19), (0.70, 0.15), (0.76, 0.12), (0.81, 0.09)):
            t = T(0.6)
            c = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, a, d in ((523, 1, 9), (1187, 0.8, 12), (1931, 0.6, 15), (2874, 0.45, 20), (4210, 0.3, 28))) + R(t) * np.exp(-t * 90)
            i = int(ini * SR)
            c = c[:len(x) - i]
            x[i:i + len(c)] += v * c
        return _parejo(x, 0.95)
    if nombre == "bote":
        t = T(0.28)
        return _parejo(np.sin(2 * np.pi * np.cumsum(95 + 130 * np.exp(-t * 30)) / SR) * np.exp(-t * 17) + 0.15 * R(t) * np.exp(-t * 120), 0.8)
    if nombre == "trueno":
        t = T(2.4)
        x = _filtra(R(t), 30, 160) * np.exp(-t * 1.5) * (1 + 0.6 * np.sin(2 * np.pi * 3.1 * t) * np.exp(-t)) * 6 + _filtra(R(t), 200, 2500) * np.exp(-t * 9)
        return _parejo(x * np.clip(t / 0.01, 0, 1) * np.clip((2.4 - t) / 0.5, 0, 1), 0.95)
    if nombre == "frenon":
        t = T(1.0)
        f = 1350 - 420 * t + 30 * np.sin(2 * np.pi * 31 * t)
        chilla = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.5 * np.sin(2 * np.pi * np.cumsum(f * 1.51) / SR)
        return _parejo((chilla * 0.6 + _filtra(R(t), 600, 4000)) * np.clip(t / 0.05, 0, 1) * np.clip((0.75 - t) / 0.25, 0, 1) + 0.8 * np.sin(2 * np.pi * 70 * t) * np.exp(-np.maximum(0, t - 0.6) * 14) * (t > 0.6), 0.7)
    if nombre == "chispa":
        t = T(0.35)
        return _parejo(np.sign(np.sin(2 * np.pi * 120 * t)) * R(t) * (np.sin(2 * np.pi * 23 * t) > -0.2) * np.exp(-t * 9) + np.sin(2 * np.pi * 70 * t) * np.exp(-t * 25), 0.6)
    if nombre == "plancha":
        t = T(2.4)
        return _parejo(_filtra(R(t), 2500, 9000) * (1 + 0.5 * _filtra(R(t), 5, 30)) * np.clip(t / 0.15, 0, 1) * np.exp(-t * 1.2) * np.clip((2.4 - t) / 0.5, 0, 1), 0.5)
    if nombre == "rafaga":
        t = T(2.4)
        return _parejo(_viento(len(t), rng) * np.sin(np.pi * t / 2.4) ** 1.5, 0.8)
    return None


def _viento(n, rng):
    t = np.arange(n) / SR
    x = rng.standard_normal(n)
    sube = 0.5 + 0.5 * np.sin(2 * np.pi * t / 4.3)
    return _parejo(_filtra(x, 120, 420) * (0.5 + 0.5 * sube) + 0.35 * _filtra(x, 500, 900) * sube ** 2)


def cama(plan, n, rng):
    """El sonido del clima, para poner debajo de la música. None si no lleva."""
    A = plan.get("ambiente")
    if not A:
        return None
    t, clima = np.arange(n) / SR, A["clima"]
    if clima == "viento":
        return _viento(n, rng) * 0.55
    if clima == "lluvia":
        gotas = np.zeros(n)
        gotas[rng.integers(0, n, n // 1500)] = rng.random(n // 1500)
        return _parejo(_filtra(rng.standard_normal(n), 900, 7000) + 9 * _filtra(gotas, 1200, 5000), 0.5)
    if clima == "traqueteo":
        motor = sum(np.sin(2 * np.pi * f * t + 0.4 * np.sin(2 * np.pi * 0.7 * t)) * a for f, a in ((46, 1), (92, 0.6), (138, 0.35)))
        return _parejo(motor * (1 + 0.15 * np.sin(2 * np.pi * 11 * t)) + 1.2 * _filtra(rng.standard_normal(n), 60, 250), 0.40)
    if clima == "frio":                                  # el aire acondicionado
        return _parejo(_filtra(rng.standard_normal(n), 150, 700) + 0.12 * np.sin(2 * np.pi * 120 * t), 0.20)
    ventila = _filtra(rng.standard_normal(n), 100, 500) * (1 + 0.35 * np.sin(2 * np.pi * 9 * t))      # calor: un ventilador viejo
    return _parejo(ventila, 0.20)
