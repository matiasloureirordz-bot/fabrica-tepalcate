"""El catálogo de movimientos: caminar mientras platican, perseguirse, pelear a manotazos y estrellarse con la cámara.

No van en todos los videos: variedad.py los va turnando, y en muchos toca "ninguna". Las DE_PASO ocurren mientras platican; las
FUERTES son un gag con su propio rato sin palabras, y cada vez salen distintas: quién sale volando, hacia dónde gira y se cae la cámara.
Un guion pide la suya con "accion". Los pleitos, jaloneos, discusiones y caídas son movimientos de personas reales (grabados.py). Para agregar una: un renglón aquí y su recorrido en `_ruta`.

Aquí se decide cuándo pasa, por dónde caminan (`sitio`) y cómo se mueven (`cuerpo`). Lo que toca a la cámara está en acciones3d.py."""
import math

import numpy as np

from . import grabados, puestas

DE_PASO = {    # qué se ve | cuánto dura | cada cuánto toca
    "paseo": ("Pugberto camina de un lado a otro mientras piensa", 3.2, 2),
    "cruce": ("se rodean y cambian de lugar", 2.4, 2),
    "acecha": ("el cliente se le va encima y Pugberto se hace para atrás", 2.6, 2),
    "vuelta": ("el cliente camina alrededor de Pugberto", 4.6, 1),
    "discusion": ("se reclaman con todo el cuerpo: se acercan, se hacen para atrás y manotean", 5.6, 3),
    "jaloneo": ("uno jala al otro de la mano para llevárselo, y el otro se planta y no se deja", 4.0, 2),
}
FUERTES = {
    "pleito": ("se agarran, se sueltan y se dan de trancazos de ida y vuelta; el último manda a uno contra la cámara, que se cae", 7.0, 1),
    "persecucion": ("uno persigue al otro en círculos, la cámara gira con ellos y al final se tropieza contra ella", 4.8, 1),
    "camarazo": ("el cliente corre furioso, se tropieza y se estampa de cara contra la cámara, que se cae", 3.2, 1),
    "resbalon": ("uno se va muy digno, pisa una cáscara de plátano y cae de espaldas con las patas para arriba", 3.4, 1),
}
NINGUNA = 5                                # contra 2 o 1 de cada acción: buena parte de los videos sale sin ninguna
PESO = {"ninguna": NINGUNA, **{k: v[2] for k, v in (DE_PASO | FUERTES).items()}}
PLANAS = ("lado", "espejo", "atras", "frente")      # puestas en las que los dos pueden caminar: sin escritorio ni banquito
CHOCA = {"pleito": 4.95, "persecucion": 2.75, "camarazo": 1.15}      # segundo en que alguien le pega a la cámara
VUELA, PEGADO, CAE = 0.30, 0.70, 0.42                 # cuánto tarda en llegar, en despegarse y la cámara en caer
SUELTAN = 1.12                              # en el pleito: cuándo se sueltan y empiezan los golpes
PISA, AZOTA = 0.78, 1.30                    # en el resbalón: cuándo pisa la cáscara y cuándo pega en el piso
CENTRO = (0.0, -0.55)
PASO = 0.42                                # lo que avanza cada paso
_GUARDA = {}


def _s(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def _tramo(t, a, b, entra=0.18, sale=0.3):
    return _s((t - a) / entra) * (1 - _s((t - b) / sale))


# ------------------------------------------------------------------ el plan
def colocar(guion):
    """Le pone la acción fuerte a la escena donde mejor cae: con alguien enojado, pasada la mitad y sin otro silencio pegado."""
    que, esc = guion.get("accion"), guion.get("escenas") or []
    if que in FUERTES and not any(e.get("gag") in FUERTES for e in esc) and len(esc) > 4:
        from . import comedia
        def nota(i):
            e = esc[i]
            pegados = sum(bool(comedia.silencio(esc[j])) for j in (i - 1, i + 1) if 0 <= j < len(esc))
            return abs(i / (len(esc) - 1) - 0.72) + 0.4 * (e.get("expresion") != "enojo") + 0.15 * (e.get("habla") != "terco") + 0.3 * bool(e.get("gag")) + 0.25 * pegados
        i = min(range(2, len(esc) - 1), key=nota)
        for j in (i - 1, i + 1):
            if comedia.silencio(esc[j]):                 # dos silencios seguidos matan el ritmo
                esc[j].pop("gag"), esc[j].pop("gag_toma", None)
        esc[i]["gag"] = que
    for e in esc:
        if e.get("gag") in FUERTES:
            guion["accion"] = e["gag"]
            e["gag_toma"] = {"cosa": "terco", "reparto": ["tepalcate", "terco"], "caras": {"tepalcate": "enojo", "terco": "enojo"}, "poses": {"tepalcate": "abajo", "terco": "abajo"}}
    return guion


def planear(plan, guion, azar):
    """Las acciones de este video, con su recorrido punto por punto. `azar(...)` da un número de 0 a 1 que siempre es el mismo."""
    sale, clave = [], guion.get("titulo", "")
    for e in plan["escenas"]:
        if e.get("gag") in FUERTES:
            lado = 1 if azar(clave, "lado") < 0.5 else -1
            quien = "terco" if e["gag"] == "camarazo" or azar(clave, "vuela") < 0.65 else "tepalcate"
            sale.append(_arma(plan, e["gag"], e["ini"] + e["t_gag"], FUERTES[e["gag"]][1], lado, quien))
    que = guion.get("accion")
    if que in DE_PASO and not sale:
        A = plan["ambiente"]
        ocupado = [(s["ini"] - 0.3, s["ini"] + s["dur"] + 1.2) for s in A["sucesos"]] + [(e["ini"] + e.get("t_gag", 0) - 0.2, e["fin"]) for e in plan["escenas"] if e.get("gag")]
        ocupado += [(tk["ini"] - 0.4, tk["fin"] + 0.4) for tk in plan["tomas"] if tk.get("realista")]
        if que in ("discusion", "jaloneo"):              # con la mesita en medio no se alcanzan
            ocupado += [(tk["ini"] - 0.1, tk["fin"] + 0.1) for tk in plan["tomas"] if tk["cosa"] not in ("cochi", "terco")]
        dur, quien = DE_PASO[que][1], "tepalcate" if que == "paseo" else "terco"
        libres = [t for t in np.arange(1.0, plan["total"] - dur - 1.0, 0.1) if not any(t < b and t + dur > a for a, b in ocupado)]
        if libres:
            def habla(t):                                # mejor mientras habla quien camina y con los dos a la vista
                en = [e for e in plan["escenas"] if e["ini"] < t + dur and e["fin"] > t]
                suyo = sum(min(t + dur, e["fin"]) - max(t, e["ini"]) for e in en if (e.get("habla") or "tepalcate") == quien)
                lejos = sum(min(t + dur, x["fin"]) - max(t, x["ini"]) for x in plan["tomas"] if x["plano"] in ("medio", "general", "al_ras") and x["ini"] < t + dur and x["fin"] > t)
                return suyo + 1.5 * lejos
            sale.append(_arma(plan, que, float(max(libres, key=habla)), dur, 1, quien))
    plan["acciones"] = sale
    return sale


def _arma(plan, que, ini, dur, lado, quien):
    a = {"que": que, "ini": round(ini, 3), "dur": dur, "lado": lado, "quien": quien, "ruta": _ruta(plan, que, lado, quien)}
    a["graba"] = _graba(plan, a)
    return a


def _graba(plan, a):
    """Qué movimiento de personas reales usa cada quien (ver grabados.py): cuál, de dónde a dónde, desde qué segundo de la acción."""
    que, quien = a["que"], a["quien"]
    otro = "tepalcate" if quien == "terco" else "terco"
    p = puestas.de(plan)
    q, o = p[quien], p[otro]
    w = 1 if q[0] > 0 else -1
    if que in ("discusion", "jaloneo") and plan.get("puesta") not in PLANAS:
        return []
    eje, medio, lejos = math.atan2(o[1] - q[1], o[0] - q[0]), ((q[0] + o[0]) / 2, (q[1] + o[1]) / 2), math.hypot(o[0] - q[0], o[1] - q[1])
    if que == "discusion":
        return [dict(clip="discusion", de=0.6, a=6.2, eje=eje, centro=medio, lejos=lejos, agarra=None, quien=[quien, otro], u0=0.0, entra=0.5, sale=0.6, manos=0.85)]
    if que == "jaloneo":
        return [dict(clip="jalon", de=0.35, a=4.35, eje=eje, centro=medio, lejos=0.0, agarra=("i", "i", 0.78, 3.3), quien=[quien, otro], u0=0.0, entra=0.45, sale=0.6, manos=1.0)]
    if que == "pleito":
        de = dict(clip="jalon", de=0.35, a=1.95, agarra=("i", "i", 0.55, 1.12)) if a["lado"] > 0 else dict(clip="forcejeo", de=0.45, a=2.05, agarra=("i", "i", 0.55, 1.12))
        eje, centro, fin = 0.0 if w < 0 else math.pi, (0.12 * w, CENTRO[1]), golpes(a)[-1][0] - SUELTAN
        return [dict(de, eje=eje, centro=centro, lejos=0.0, quien=[quien, otro], u0=0.0, entra=0.35, sale=0.42, manos=1.0),
                dict(clip="golpes1" if a["lado"] > 0 else "golpes2", de=0.0, a=fin + 0.42, pelea=True, eje=math.pi - eje, centro=(0.0, CENTRO[1]), lado=a["lado"], quien=[otro, quien], u0=SUELTAN, entra=0.40, sale=0.30, manos=1.0),
                dict(clip="tropiezo", de=0.45, a=1.55, eje=-9.64, centro=(0, 0), lejos=0.0, agarra=None, quien=[quien], u0=SUELTAN + fin + 0.10, entra=0.20, sale=0.12, manos=1.0, solo_cuerpo=True)]
    if que == "resbalon":
        return [dict(clip="resbalon", de=0.42, a=4.2, cae=True, eje=-0.75 * w, centro=(0.42 * w, -1.05), quien=[quien], u0=0.0, entra=0.55, sale=0.3, manos=1.0)]
    return []


def golpes(a):
    """[(segundo de la acción, quién pega, a quién, mano, en qué acaba)] del pleito."""
    if a["que"] != "pleito":
        return []
    otro = "tepalcate" if a["quien"] == "terco" else "terco"
    par = (otro, a["quien"])                             # el que pierde es el que sale volando
    return [(SUELTAN + t, par[k], par[1 - k], m, en) for t, k, m, en in grabados.GOLPES["golpes1" if a["lado"] > 0 else "golpes2"]]


def grabado(A, quien, u):
    """[(tablas, segundo dentro de ellas, peso, renglón)] de lo que le toca a alguien en el segundo `u` de la acción."""
    sale = []
    for g in A.get("graba") or ():
        if quien not in g["quien"] or not g["u0"] <= u <= g["u0"] + g["a"] - g["de"]:
            continue
        if g.get("cae"):
            q = grabados.cae(g["clip"], g["de"], g["a"], g["eje"], tuple(g["centro"]), PISA)
        elif g.get("pelea"):
            q = grabados.pelea(g["clip"], g["eje"], tuple(g["centro"]), g["lado"])[g["quien"].index(quien)]
        else:
            q = grabados.prepara(g["clip"], g["de"], g["a"], g["eje"], tuple(g["centro"]), g["lejos"], g["agarra"] and tuple(g["agarra"]))[g["quien"].index(quien)]
        v = u - g["u0"]
        w = _s(v / g["entra"]) * _s((g["a"] - g["de"] - v) / g["sale"])
        if w > 0:
            sale.append((q, v, w, g))
    return sale


def tirado(plan, quien, t):
    """(giro de la cadera, lugar, altura, peso) de quien se está cayendo o ya está en el piso, o None."""
    A = fuerte(plan, t)
    for q, v, w, g in grabado(A, quien, t - A["ini"]) if A else ():
        if g.get("cae"):
            return grabados._lee(q["R"], v), grabados._lee(q["xy"], v), float(grabados._lee(q["z"], v)), w
    return None


def _ruta(plan, que, lado, quien):
    """Por dónde camina cada quien: {quién: [(segundo, x, y)]}. Entre un punto y otro la curva es suave."""
    p = puestas.de(plan)
    a, b = p["tepalcate"], p["terco"]
    rumbo = 1 if b[0] > a[0] else -1                     # de qué lado está el cliente
    if que == "paseo":
        y = min(a[1], -0.7) if not p.get("mueble") else a[1]
        if p.get("mueble") or p.get("banco") == "tepalcate":      # detrás de su escritorio no hay a dónde: camina el cliente
            return {"terco": [(0, *b[:2]), (0.9, b[0] - 0.35, b[1] + 0.25), (1.9, b[0] + 0.45, b[1] - 0.3), (3.2, *b[:2])]}
        return {"tepalcate": [(0, *a[:2]), (0.9, a[0] - 0.25 * rumbo, y + 0.55), (1.9, a[0] + 0.45 * rumbo, y + 0.75), (3.2, *a[:2])]}
    plana = plan.get("puesta") in PLANAS
    if que == "cruce" and plana:
        ya, yb = (-1.2, 0.5) if a[1] < b[1] else (0.5, -1.2)      # el de adelante pasa por adelante
        return {"tepalcate": [(0, *a[:2]), (1.2, 0.1 * rumbo, ya), (2.4, *b[:2])], "terco": [(0, *b[:2]), (1.2, -0.1 * rumbo, yb), (2.4, *a[:2])]}
    if que == "vuelta" and plana:
        cx, cy = a[:2]
        return {"terco": [(0, *b[:2]), (1.2, cx + 1.1 * rumbo, cy + 1.0), (2.0, cx, cy + 1.45), (2.7, cx - 1.0 * rumbo, cy + 0.7), (3.4, cx + 0.6 * rumbo, cy + 1.25), (4.6, *b[:2])]}
    if que in ("cruce", "vuelta", "acecha") and not plana:      # con muebles, el cliente solo se acerca y regresa
        k = "terco" if p.get("banco") != "terco" else "tepalcate"
        q = p[k]
        return {k: [(0, *q[:2]), (1.1, q[0] * 0.75, q[1] - 0.45), (2.4, *q[:2])]}
    if que == "acecha":
        return {"tepalcate": [(0, *a[:2]), (0.35, *a[:2]), (1.2, a[0] - 0.35 * rumbo, a[1] + 0.45), (1.8, a[0] - 0.35 * rumbo, a[1] + 0.45), (2.6, *a[:2])],
                "terco": [(0, *b[:2]), (0.9, b[0] - 0.75 * rumbo, b[1] + 0.05), (1.7, b[0] - 0.85 * rumbo, b[1] + 0.1), (2.6, *b[:2])]}
    otro = "tepalcate" if quien == "terco" else "terco"
    q, o = p[quien], p[otro]
    w = 1 if q[0] > 0 else -1
    cx, cy = CENTRO
    if que == "camarazo":
        return {quien: [(0, *q[:2]), (0.36, q[0] * 1.05, min(q[1] + 0.5, 0.0)), (0.9, 0.3 * w, -1.5), (3.2, 0.3 * w, -1.5)], otro: [(0, *o[:2]), (0.8, *o[:2]), (1.4, -0.75 * w, 0.0), (3.2, -0.75 * w, 0.0)]}
    if que == "persecucion":                             # vuelta y media, el de atrás casi alcanzando al de adelante
        def corre(desde, atras):
            pts = []
            for k in range(9):
                g = desde + lado * 2 * math.pi * 1.35 * k / 8
                pts.append((0.3 + 0.27 * k, cx + 0.95 * math.cos(g), cy + 0.2 + 0.85 * math.sin(g)))
            return pts
        g0 = math.atan2(q[1] - cy - 0.2, q[0] - cx)
        return {quien: [(0, *q[:2])] + corre(g0, True), otro: [(0, *o[:2])] + corre(g0 + math.pi * 0.95, False) + [(3.1, -0.6 * w, 0.1), (4.8, -0.6 * w, 0.1)]}
    if que == "resbalon":
        return {quien: [(0, *q[:2]), (3.4, *q[:2])], otro: [(0, *o[:2]), (1.5, *o[:2]), (2.3, o[0] * 0.92, o[1] - 0.15), (3.4, o[0] * 0.92, o[1] - 0.15)]}
    if que in ("discusion", "jaloneo"):                  # el recorrido lo trae la grabación
        return {k: [(0, *p[k][:2]), (DE_PASO[que][1], *p[k][:2])] for k in ("tepalcate", "terco")}
    f = CHOCA["pleito"]                                  # pleito: el recorrido lo traen las grabaciones; aquí, cómo entran y cómo sale volando el que pierde
    return {quien: [(0, *q[:2]), (0.6, cx + 0.75 * w, cy), (f - 0.9, cx + 1.0 * w, cy), (f - 0.45, cx + 0.85 * w, cy - 0.35), (f - 0.05, cx + 0.25 * w, cy - 0.95)],
            otro: [(0, *o[:2]), (0.6, cx - 0.7 * w, cy), (f - 0.4, cx - 0.85 * w, cy + 0.05), (f + 0.2, cx - 0.85 * w, cy + 0.1), (f + 2.05, cx - 0.85 * w, cy + 0.1)]}


# ------------------------------------------------------------------ dónde está cada quien
def _curva(ruta, u):
    """Punto de la ruta en el segundo `u`: pasa por todos los puntos sin picos (y sin pasarse donde se queda quieto)."""
    ts = [q[0] for q in ruta]
    if u <= 0 or len(ruta) < 2:
        return ruta[0][1:]
    if u >= ts[-1]:
        return ruta[-1][1:]
    k = max(i for i, a in enumerate(ts) if a <= u)
    a, b = ruta[k], ruta[k + 1]
    h = b[0] - a[0]
    f = (u - a[0]) / h
    def vel(i, eje):
        if not 0 < i < len(ruta) - 1:
            return 0.0
        v1, v2 = ((ruta[j + 1][eje] - ruta[j][eje]) / (ruta[j + 1][0] - ruta[j][0]) for j in (i - 1, i))
        return 0.0 if v1 * v2 <= 0 and abs(v1 * v2) < 1e-9 else (v1 + v2) / 2
    f2, f3 = f * f, f * f * f
    return tuple((2 * f3 - 3 * f2 + 1) * a[e] + (f3 - 2 * f2 + f) * h * vel(k, e) + (3 * f2 - 2 * f3) * b[e] + (f3 - f2) * h * vel(k + 1, e) for e in (1, 2))


def _xy(plan, quien, t):
    x, y, giro = puestas.de(plan)[quien]
    for A in plan.get("acciones") or ():
        if quien in A["ruta"] and t > A["ini"]:
            fin = A["ruta"][quien]
            if t <= A["ini"] + A["dur"] or A["que"] == "cruce":
                x, y = _curva(fin, t - A["ini"])
        for q, v, w, g in grabado(A, quien, t - A["ini"]):
            if not g.get("solo_cuerpo"):
                x, y = (a + (b - a) * w for a, b in zip((x, y), grabados._lee(q["xy"], v)))
    return x, y


def _camino(plan, quien):
    """Todo el recorrido del video, 30 puntos por segundo: dónde está, cuánto ha andado y qué tan rápido va."""
    firma = (quien, plan.get("puesta"), plan["total"], tuple((a["que"], a["ini"], a["quien"]) for a in plan.get("acciones") or ()), tuple(e["ini"] for e in plan["escenas"]))
    if firma in _GUARDA:
        return _GUARDA[firma]
    n = int(plan["total"] * 30) + 60
    p = np.array([_xy(plan, quien, k / 30) for k in range(n)])
    if puestas.de(plan).get("banco") != quien and not puestas.de(plan).get("mueble"):      # quien habla da un pasito hacia el otro, y luego se lo regresa
        otro = puestas.de(plan)["terco" if quien == "tepalcate" else "tepalcate"]
        mio = puestas.de(plan)[quien]
        d = np.array(otro[:2]) - np.array(mio[:2])
        w = np.zeros(n)
        for e in plan["escenas"]:
            if (e.get("habla") or "tepalcate") == quien:
                w[int(e["ini"] * 30):int(e["fin"] * 30)] = 1.0
        for A in plan.get("acciones") or ():
            w[max(0, int(A["ini"] * 30) - 6):(int((A["ini"] + A["dur"]) * 30) if A["que"] != "cruce" else n)] = 0.0
        v = np.hanning(27)
        w = np.convolve(np.pad(w, 13, mode="edge"), v / v.sum(), mode="valid")
        p = p + np.outer(w, d / max(0.1, np.linalg.norm(d)) * 0.15)
    paso = np.linalg.norm(np.diff(p, axis=0, prepend=p[:1]), axis=1)
    paso[paso > 0.6] = 0.0                               # el regreso a su lugar después de un golpe no se camina
    v = np.gradient(p, axis=0) * 30
    v[np.linalg.norm(v, axis=1) > 9] = 0.0
    h = np.hanning(9) / np.hanning(9).sum()
    v = np.stack([np.convolve(np.pad(v[:, k], 4, mode="edge"), h, mode="valid") for k in (0, 1)], 1)
    _GUARDA.clear() if len(_GUARDA) > 40 else None
    giro, g = np.zeros(n), puestas.de(plan)[quien][2]
    for k in range(n):                                   # el cuerpo gira parejo y por el lado corto, nunca de golpe
        d = (_quiere_ver(plan, quien, k / 30, p[k][0], v[k]) - g + math.pi) % (2 * math.pi) - math.pi
        g += max(-0.36, min(0.36, 0.45 * d))
        for a in plan.get("acciones") or ():             # con el movimiento grabado los pies van plantados: gira justo lo que giró el actor
            for q, u, w, _ in grabado(a, quien, k / 30 - a["ini"]):
                g = _angulo(g, float(grabados._lee(q["giro"], u)), w)
        giro[k] = g
    _GUARDA[firma] = (p, np.cumsum(paso), v, giro)
    return _GUARDA[firma]


def _lee(tabla, t):
    x = min(len(tabla) - 1.001, max(0.0, t * 30))
    k = int(x)
    return tabla[k] + (tabla[k + 1] - tabla[k]) * (x - k)


def _angulo(a, b, w):
    """De un giro a otro por el lado corto."""
    return a + ((b - a + math.pi) % (2 * math.pi) - math.pi) * w


def fuerte(plan, t, despues=0.0):
    """La acción fuerte que está pasando en el segundo `t`, o None."""
    return next((a for a in plan.get("acciones") or () if a["que"] in FUERTES and a["ini"] <= t < a["ini"] + a["dur"] + despues), None)


def _quiere_ver(plan, quien, t, x, v):
    """Hacia dónde debería estar volteado: a donde camina o, si está parado, hacia el otro."""
    giro = puestas.de(plan)[quien][2]
    cruce = next((a for a in plan.get("acciones") or () if a["que"] == "cruce" and t > a["ini"] and plan.get("puesta") in PLANAS), None)
    if cruce:                                            # ya del otro lado, voltea para acá
        giro = _angulo(giro, puestas.de(plan)["terco" if quien == "tepalcate" else "tepalcate"][2], _s((t - cruce["ini"]) / cruce["dur"]))
    rapido, A = math.hypot(*v), fuerte(plan, t)
    if rapido > 0.35:
        w, va = _s((rapido - 0.35) / 0.9), math.atan2(v[0], -v[1])
        if A and A["que"] == "persecucion":
            giro = _angulo(giro, va, w)
        else:                                            # platicando no se dan toda la vuelta: siguen de cara a la gente
            giro += 1.1 * w * math.sin(va - giro)
    return giro


def sitio(plan, quien, t):
    """(x, y, giro) de alguien en este instante."""
    if not plan.get("acciones") and not plan.get("ambiente"):
        return puestas.de(plan)[quien]
    p, _, _, giro = _camino(plan, quien)
    (x, y), giro = _lee(p, t), _lee(giro, t)
    return float(x), float(y), float(giro)


def inercia(plan, quien, t):
    """Cuánto se le quedan atrás las orejas y la corbata: un resorte jalado por los arranques, frenones y giros del cuerpo."""
    _, _, v, giro = _camino(plan, quien)
    firma = ("inercia", quien, id(giro))
    if firma not in _GUARDA:
        lado = np.stack([np.cos(giro), np.sin(giro)], 1)      # hacia su costado
        empuje = np.gradient(np.sum(v * lado, 1)) * 30 + 0.55 * np.gradient(np.gradient(np.unwrap(giro)) * 30) * 30
        empuje, x, w = np.clip(empuje, -40, 40), np.zeros(len(giro)), 0.0
        for k in range(1, len(x)):
            y = x[k - 1]
            for _ in range(4):
                w += (-(17.0 ** 2) * y - 2 * 0.22 * 17.0 * w - 1.6 * empuje[k]) / 120
                y += w / 120
            x[k] = y
        _GUARDA[firma] = 0.22 * np.tanh(x / 0.22)
    return float(_lee(_GUARDA[firma], t))


# ------------------------------------------------------------------ cómo se mueve el cuerpo
def cuerpo(plan, quien, t, r, pose):
    """Le suma a la reacción `r` (ver ambiente.reaccion) los pasos y lo que pide la acción."""
    _, anduvo, v, _ = _camino(plan, quien)
    rapido, fase = float(math.hypot(*_lee(v, t))), math.pi * float(_lee(anduvo, t)) / PASO
    anda = _s(rapido / 0.8)
    r["pasos"] = (fase, anda)
    if anda > 0.01:
        corre = _s((rapido - 1.8) / 2.0)
        r["brinco"] += (0.035 + 0.07 * corre) * anda * abs(math.sin(fase))
        r["tronco"][1] += 0.055 * anda * math.sin(fase)
        r["tronco"][0] += (0.05 + 0.20 * corre) * anda
        r["cab"][1] -= 0.03 * anda * math.sin(fase)
        r["cab"][0] -= 0.12 * corre * anda
        if pose == "abajo" or corre > 0.05:              # los brazos van al revés que los pies
            for sx in (-1, 1):
                if sx not in r["manos"]:
                    b = sx * math.sin(fase)
                    r["manos"][sx] = ((0.80, -0.22 - 0.30 * b - 0.25 * corre, 0.72 + 0.10 * abs(b) + 0.35 * corre), (-1, 0, 0), 0.6, 0.0, 0.85 * anda)
    for a in plan.get("acciones") or ():
        for q, v, w, g in grabado(a, quien, t - a["ini"]):
            grabados.cuerpo(r, q, v, w, g["manos"])
    A = fuerte(plan, t, 0.0)
    if not A:
        return r
    u = t - A["ini"]
    if A["que"] == "resbalon":
        cayo, suya = quien == A["quien"], None
        for desde, cara in ((0.0, "satisfecho" if cayo else "enojo"), (PISA, "susto"), (AZOTA + (1.0 if cayo else 0.7), "enojo" if cayo else "risa")):
            if u >= desde:
                suya = (cara, suya and suya[0], u - desde)
        r["cara"] = suya
        if not cayo:                                     # lo sigue con la mirada hasta el piso
            r["cab"][0] += 0.22 * _tramo(u, AZOTA, A["dur"], 0.25, 0.1)
        return r
    choca, vuela = CHOCA[A["que"]], quien == A["quien"]
    cambios = [(A["ini"], "enojo")]
    if vuela:
        cambios += [(A["ini"] + choca - VUELA, "susto")]
        w = _tramo(u, choca - VUELA - 0.05, choca + 1.6, 0.14, 0.3)
        for sx in (-1, 1):                               # las palmas contra el vidrio
            suya = r["manos"].get(sx)
            meta = ((0.66, -1.02, 1.12), (0, -1, 0.1), 0.0, 0.0, 1.0)
            if suya and suya[4] > 0.01 and w < 1:
                meta = tuple(tuple(i + (j - i) * w for i, j in zip(a, b)) if isinstance(a, tuple) else a + (b - a) * w for a, b in zip(suya, meta))
            r["manos"][sx] = (*meta[:4], max(w, (suya or (0,) * 5)[4]))
    else:
        cambios += [(A["ini"] + choca + 0.05, "susto"), (A["ini"] + choca + 0.95, "satisfecho")]
        w = _tramo(u, choca + 1.0, A["dur"] - 0.35, 0.3, 0.3)      # aquí no pasó nada
        if quien == "tepalcate":
            r["manos"][1] = ((0.07, -0.80, 1.16 + 0.015 * math.sin(16 * t)), (-0.2, 1, 0.2), 0.95, 0.1, w)
        r["cab"][0] -= 0.09 * w
    for g, _, a_quien, _, en in golpes(A):               # el gesto de dolor dura un instante
        if a_quien == quien and en != "falla":
            cambios += [(A["ini"] + g, "dolor"), (A["ini"] + g + 0.30, "enojo")]
        elif a_quien == quien:
            cambios += [(A["ini"] + g - 0.12, "susto"), (A["ini"] + g + 0.25, "enojo")]
    cambios.sort()
    ahora = [(k, c) for k, c in cambios if t >= k]
    if ahora:
        r["cara"] = (ahora[-1][1], ahora[-2][1] if len(ahora) > 1 else None, t - ahora[-1][0])
    return r


def tapa(plan, desde, hasta):
    """¿En ese rato caminan o pelean? La IA de video no sabe seguir el recorrido (ver motor_ia.py)."""
    return any(a["ini"] - 0.2 < hasta and a["ini"] + a["dur"] + 0.4 > desde for a in plan.get("acciones") or ())


def estorba(plan, tk):
    """¿En esa toma se jalan o se reclaman de cerca? Entonces la mesita con el producto no va en medio."""
    return any(a["que"] in ("discusion", "jaloneo") and a.get("graba") and a["ini"] < tk["fin"] and a["ini"] + a["dur"] > tk["ini"] for a in plan.get("acciones") or ())


# ------------------------------------------------------------------ sonidos
def efectos(plan):
    """(segundo, sonido, volumen) de todo lo que hacen: pasos, manotazos, el golpe en el vidrio y la cámara al caer."""
    sale = []
    for a in plan.get("acciones") or ():
        for quien in a["ruta"]:
            _, anduvo, _, _ = _camino(plan, quien)
            i, f = int(a["ini"] * 30), min(len(anduvo) - 1, int((a["ini"] + a["dur"]) * 30))
            cuenta = np.floor(anduvo[i:f] / PASO)
            sale += [((i + k) / 30, "paso", 0.30 if a["que"] in DE_PASO else 0.55) for k in range(1, len(cuenta)) if cuenta[k] > cuenta[k - 1]]
        if a["que"] in ("pleito", "jaloneo"):            # la tela que se estira con cada jalón
            sale += [(a["ini"] + 0.6 + x, "tela", v) for x, v in ((0.0, 0.5), (0.45, 0.4), (1.05, 0.5), (1.6, 0.6)) if a["que"] == "jaloneo" or x < 0.6]
        for g, _, _, _, en in golpes(a):                 # el aire que corta el puño y el trancazo
            sale.append((a["ini"] + g - 0.10, "finta", 0.55))
            if en != "falla":
                sale.append((a["ini"] + g, "trancazo" if en == "cara" else "panzazo", 0.95))
        if a["que"] == "resbalon":
            sale += [(a["ini"] + PISA, "rechina", 0.8), (a["ini"] + PISA + 0.08, "vuela", 0.6), (a["ini"] + AZOTA, "estampa", 1.1)]
        elif a["que"] in FUERTES:
            c = a["ini"] + CHOCA[a["que"]]
            sale += [(c - VUELA, "vuela", 0.7), (c, "estampa", 1.2), (c + 0.02, "cristal", 0.9), (c + PEGADO, "rechina", 0.6), (c + PEGADO + 0.35 + CAE, "camara_cae", 1.0)]
    return sale


def sonido(nombre):
    from .ambiente import SR, _filtra, _parejo
    rng = np.random.default_rng(5)
    T = lambda d: np.arange(int(SR * d)) / SR
    R = lambda t: rng.standard_normal(len(t))
    if nombre == "paso":
        t = T(0.10)
        return _parejo(_filtra(R(t), 90, 700) * np.exp(-t * 55), 0.5)
    if nombre == "manazo":
        t = T(0.14)
        return _parejo(_filtra(R(t), 700, 5000) * np.exp(-t * 60) + 0.4 * np.sin(2 * np.pi * 190 * t) * np.exp(-t * 40), 0.7)
    if nombre == "trancazo":                             # guante contra cachete: seco y con cuerpo
        t = T(0.22)
        return _parejo(_filtra(R(t), 500, 4200) * np.exp(-t * 75) + 0.9 * np.sin(2 * np.pi * np.cumsum(75 + 130 * np.exp(-t * 40)) / SR) * np.exp(-t * 24), 0.85)
    if nombre == "panzazo":
        t = T(0.26)
        return _parejo(0.5 * _filtra(R(t), 120, 900) * np.exp(-t * 40) + np.sin(2 * np.pi * np.cumsum(60 + 70 * np.exp(-t * 30)) / SR) * np.exp(-t * 17), 0.8)
    if nombre == "finta":
        t = T(0.16)
        return _parejo(_filtra(R(t), 900, 5200) * np.sin(np.pi * t / 0.16) ** 2, 0.4)
    if nombre == "tela":
        t = T(0.32)
        return _parejo(_filtra(R(t), 500, 3800) * np.sin(np.pi * t / 0.32) ** 1.5 * (0.6 + 0.4 * np.sin(2 * np.pi * (26 + 40 * t) * t)), 0.4)
    if nombre == "vuela":
        t = T(0.42)
        f = 380 + 900 * (t / 0.42) ** 2
        return _parejo(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.clip(t / 0.05, 0, 1) * np.clip((0.42 - t) / 0.05, 0, 1), 0.35)
    if nombre == "estampa":
        t = T(0.45)
        return _parejo(np.sin(2 * np.pi * np.cumsum(60 + 120 * np.exp(-t * 25)) / SR) * np.exp(-t * 11) + 0.6 * _filtra(R(t), 200, 2500) * np.exp(-t * 35), 0.95)
    if nombre == "cristal":
        t = T(0.8)
        x = R(t) * np.exp(-t * 70) * 0.8
        for k in range(16):
            i, f = int(SR * 0.30 * rng.random() ** 2), 2600 + 5200 * rng.random()
            q = t[:len(t) - i]
            x[i:] += 0.35 * np.sin(2 * np.pi * f * q) * np.exp(-q * (18 + 30 * rng.random()))
        return _parejo(x, 0.6)
    if nombre == "rechina":                              # la cara resbalando por el vidrio
        t = T(0.5)
        f = 900 - 500 * t / 0.5 + 60 * np.sin(2 * np.pi * 17 * t)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR)
        return _parejo((x + 0.4 * np.sign(x)) * np.sin(np.pi * t / 0.5) ** 0.7, 0.35)
    if nombre == "camara_cae":
        x = np.zeros(int(SR * 0.8))
        for ini, v in ((0, 1.0), (0.21, 0.45), (0.33, 0.2)):
            t = T(0.3)
            c = _filtra(R(t), 150, 3000) * np.exp(-t * 45) + np.sin(2 * np.pi * 85 * t) * np.exp(-t * 26)
            i = int(ini * SR)
            x[i:i + len(c)] += v * c
        return _parejo(x, 0.9)
    return None
