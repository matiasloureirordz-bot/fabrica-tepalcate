"""Movimientos de personas reales: la caricatura hace lo que hizo un actor con sensores (ver herramientas/extraer_grabados.py).

De ahí salen los pasos, el peso, cómo se recargan y cómo reacciona uno a lo que hace el otro. Aquí se pasan a un cuerpo chaparro y
panzón: los pies siguen plantados, la mano que agarra de veras toca al otro y ningún brazo se mete en la panza.
Los datos vienen de mocap.cs.cmu.edu (base creada con apoyo de NSF EIA-0196217)."""
import functools
import math
from pathlib import Path

import numpy as np

ESCALA, E, PIERNA = 0.72, 0.82, 0.80        # cuánto caminan contra la persona real, tamaño del personaje y largo de la pierna del actor
HOMBRO, BRAZO, CADERA = np.array((0.58, -0.05, 1.08)), 0.95, 0.12
PIE = 0.295
JUNTOS = 1.12                               # lo más cerca que caben sus dos panzas
PANZA = ((0.30, 0.64, 0.50), (0.60, 0.72, 0.60), (0.95, 0.71, 0.54), (1.22, 0.53, 0.40), (1.38, 0.38, 0.35))


@functools.lru_cache(None)
def _todo():
    with np.load(Path(__file__).with_name("grabados.npz")) as z:
        return {k: z[k].astype(float) for k in z.files}


def clip(nombre, k):
    return {c: _todo()[f"{nombre}.{k}.{c}"] for c in ("raiz", "tronco", "cab", "cadera", "manod", "manoi", "pied", "piei")}


def _lee(tabla, t):
    x = min(len(tabla) - 1.001, max(0.0, t * 30))
    i = int(x)
    return tabla[i] + (tabla[i + 1] - tabla[i]) * (x - i)


def _liso(v, n):
    h = np.hanning(n + 2)[1:-1]
    f = lambda q: np.convolve(np.pad(q, n // 2, mode="edge"), h / h.sum(), mode="valid")
    return f(v) if v.ndim == 1 else np.stack([f(v[:, k]) for k in range(v.shape[1])], 1)


def _vuelta(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


@functools.lru_cache(64)
def prepara(nombre, desde, hasta, eje, centro, lejos=0.0, agarra=None, de_frente=0.25):
    """El clip acomodado en el escenario: por cada persona, sus tablas (30 por segundo) ya en medidas del personaje.

    `eje` = hacia dónde queda la segunda persona vista desde la primera; `lejos` = qué tan separados (0 = lo que pida el agarre);
    `agarra` = (mano de la primera, mano de la segunda, desde, hasta): en ese rato van tomadas."""
    a, b = int(desde * 30), int(hasta * 30)
    dos = f"{nombre}.1.raiz" in _todo()
    X = [{c: v[a:b] for c, v in clip(nombre, k).items()} for k in range(2 if dos else 1)]
    P = [x["raiz"][:, :2] for x in X]
    medio = np.mean([p.mean(0) for p in P], 0)
    if dos:
        d = P[1].mean(0) - P[0].mean(0)
        psi = eje - math.atan2(d[1], d[0])
    else:
        psi = eje
    c, s = math.cos(psi), math.sin(psi)
    G, rumbo = np.array([[c, -s], [s, c]]), np.array((math.cos(eje), math.sin(eje)))
    sale, volteo = [], []
    for k, x in enumerate(X):
        yaw, lugar = x["raiz"][:, 3] + psi, (P[k] - medio) @ G.T
        # si le tocó dar la espalda a la cámara, hace lo mismo pero con el otro lado del cuerpo, como en un espejo
        volteo.append(dos and float(np.mean(np.cos(yaw + 0.6 * x["cab"][:, 2]))) < 0.15)
        if volteo[-1]:
            yaw, atras = 2 * eje - yaw + math.pi, np.array((-rumbo[1], rumbo[0]))
            lugar = lugar - 2 * np.outer(lugar @ atras, atras)
            x = _espejo(x)
        # la cabezota casi no gira sobre el cuerpo: parte del volteo lo hace el cuerpo, y todos se abren tantito a la cámara
        extra = _liso(0.55 * np.clip(x["cab"][:, 2], -1.2, 1.2), 13)
        if dos:                                          # y nunca le dan la espalda a la cámara: se queda la mitad de lo que se aleja de ver al otro
            base = math.atan2(rumbo[0], -rumbo[1]) + (math.pi if k else 0)
            va = _liso(np.unwrap(_vuelta(yaw + extra - base)), 9)
            va -= 2 * math.pi * round(float(np.median(va)) / (2 * math.pi))
            extra += _vuelta(base) * (1 - de_frente) + 0.75 * np.tanh(0.6 * va / 0.75) - (yaw + extra)
        q = dict(xy=np.array(centro) + ESCALA * lugar, giro=yaw + extra)
        # hacia dónde se recarga no cambia aunque se haya abierto a la cámara: quien jala, se echa para atrás
        a, l = x["tronco"][:, 0] - 0.04, x["tronco"][:, 1]
        f = 0.50 * np.tanh(np.hypot(a, l) / 0.50) / np.maximum(1e-6, np.hypot(a, l))      # con patas tan cortas, más ladeado ya parece acostado
        a, l = a * f, l * f
        q["tronco"] = np.column_stack([a * np.cos(extra) + l * np.sin(extra), l * np.cos(extra) - a * np.sin(extra), 0.5 * np.tanh(_vuelta(x["tronco"][:, 2] + yaw - (yaw + extra)) if not dos else 0.8 * _vuelta(x["tronco"][:, 2] - _liso(x["tronco"][:, 2], 31)))])
        q["cab"] = np.column_stack([np.clip(x["cab"][:, 0] - 0.30, -0.35, 0.35), np.clip(x["cab"][:, 1], -0.3, 0.3), np.clip(0.45 * x["cab"][:, 2], -0.45, 0.45)])
        if dos:                                          # aunque el cuerpo se ladee, la cara va levantada y se ve
            t, c = q["tronco"], q["cab"]
            mira = q["giro"] + t[:, 2]
            q["cab"] = np.column_stack([np.clip(0.6 * c[:, 0] - 0.65 * t[:, 0], -0.4, 0.3), np.clip(c[:, 1] - 0.45 * t[:, 1], -0.35, 0.35),
                                        np.clip(_liso(0.80 * np.tanh((mira + c[:, 2]) / 0.80) - mira, 5), -0.75, 0.75)])
        alto = np.percentile(x["raiz"][:, 2], 95) if dos else max(1.0, np.percentile(x["raiz"][:, 2], 60))
        q["baja"] = np.clip(0.55 * (x["raiz"][:, 2] - alto), -0.13, 0.08)
        cs, sn = np.cos(-extra), np.sin(-extra)
        for lado, sx in (("i", -1), ("d", 1)):
            f = x["pie" + lado] * PIERNA
            f = np.column_stack([cs * f[:, 0] - sn * f[:, 1], sn * f[:, 0] + cs * f[:, 1], f[:, 2]]) * ESCALA / E
            piso = np.percentile(x["pie" + lado][:, 2] * PIERNA + x["raiz"][:, 2], 8)
            sube = np.clip((x["pie" + lado][:, 2] * PIERNA + x["raiz"][:, 2] - piso) * 0.9, 0, 0.55)
            q["pie" + lado] = np.column_stack([np.clip(f[:, 0] - 0.7 * sx * PIE, -0.42, 0.42), np.clip(f[:, 1], -0.5, 0.5), sube])
            q["mano" + lado] = _fuera(HOMBRO * (sx, 1, 1) + BRAZO * x["mano" + lado])
        sale.append(q)
    if dos:
        if agarra:                                       # tan cerca como haga falta para que las manos se alcancen
            m1, m2, u0, u1 = agarra
            m1, m2 = ({"i": "d", "d": "i"}[m] if v else m for m, v in zip((m1, m2), volteo))
            i0, i1 = int(u0 * 30), int(u1 * 30)
            A, B = _mundo(sale[0], m1), _mundo(sale[1], m2)
            hueco = float(np.median(((B - A)[i0:i1, :2] @ rumbo))) + 0.10
        else:
            hueco = float((np.mean(sale[1]["xy"] - sale[0]["xy"], 0)) @ rumbo) - lejos
        hueco = min(hueco, float(((sale[1]["xy"] - sale[0]["xy"]) @ rumbo).min()) - JUNTOS)      # las panzas no se atraviesan
        sale[0]["xy"] = sale[0]["xy"] + rumbo * hueco / 2
        sale[1]["xy"] = sale[1]["xy"] - rumbo * hueco / 2
        if agarra:
            A, B = _mundo(sale[0], m1), _mundo(sale[1], m2)
            medio = _liso((A + B) / 2, 5)
            w = np.zeros(len(A))
            w[i0:i1] = 1.0
            w = _liso(w, 7)
            for q, m, H, lado in ((sale[0], m1, A, -1), (sale[1], m2, B, 1)):
                meta = medio + np.append(rumbo * 0.07 * lado, 0.03 * lado)
                q["mano" + m] = _local(q, H + (meta - H) * w[:, None])
                q["agarra" + m] = w
    return sale


# ------------------------------------------------------------------ a golpes
GOLPES = {   # cada golpe de la grabación: (segundo en que se estira el brazo, quién: 0 gana y 1 pierde, mano, en qué acaba)
    "golpes1": ((0.73, 1, "i", "cara"), (1.10, 1, "d", "falla"), (1.27, 0, "i", "cara"), (1.70, 0, "d", "panza"), (1.97, 1, "d", "cara"), (2.77, 0, "i", "cara"), (2.93, 0, "d", "cara")),
    "golpes2": ((0.43, 0, "i", "cara"), (1.00, 1, "i", "panza"), (1.17, 1, "d", "cara"), (1.73, 0, "i", "cara"), (2.20, 1, "i", "panza"), (2.33, 1, "d", "cara"), (2.63, 1, "d", "falla"), (3.03, 0, "i", "cara")),
}
LEJOS, CERCA = 1.86, 1.42                   # qué tan separados pelean, y lo más que se arrima el que pega
CABEZOTA = np.array((0.0, 0.08, 1.82)), np.array((0.90, 0.80, 0.74))      # centro y tamaño, medidos en los personajes


def _pico(t, t0, sube, baja, queda=0.0):
    """0, y en `t0` llega a 1: sube en `sube` segundos, se queda `queda` y baja en `baja`."""
    f = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
    return f((t - t0 + sube) / sube) * (1 - f((t - t0 - queda) / baja))


def _sacude(t, t0, dura):
    """La sacudida de un golpe: arranca de inmediato y regresa pasándose tantito, como un cuello de verdad."""
    v = np.maximum(0.0, t - t0)
    return np.where(t > t0, np.minimum(1, v / 0.05) * np.exp(-v / dura) * np.cos(np.minimum(v / dura, 6) * 1.1), 0.0)


@functools.lru_cache(16)
def pelea(nombre, eje, centro, lado=1):
    """Dos boxeadores grabados, puestos frente a frente: cada golpe llega a donde debe y el otro lo resiente.

    La guardia, los pasos y los golpes son de la grabación. Aquí se acercan lo justo para alcanzarse, el puño toca la cara (o pasa de
    largo si el otro se hizo para atrás) y a quien le pegan se le va la cabeza, se dobla y retrocede. `eje`: hacia dónde queda el que pierde."""
    X = [clip(nombre, k) for k in (0, 1)]
    n = min(len(x["raiz"]) for x in X)
    t, T = np.arange(n) / 30, n / 30
    ejes = eje + lado * 0.26 * np.sin(np.pi * np.clip(t / T, 0, 1)) ** 2 * np.sin(2.4 * t)      # se van rodeando
    rumbo = np.column_stack([np.cos(ejes), np.sin(ejes)])
    G, sale = list(GOLPES[nombre]), []
    for k, x in enumerate(X):
        x = {c: v[:n] for c, v in x.items()}
        # el brazo que queda atrás no se ve: si pega más con ese, todo va como en un espejo
        cerca = "i" if math.cos(eje) * (-1 if k else 1) > 0 else "d"
        suyos = [m for _, q, m, _ in G if q == k]
        if suyos.count(cerca) * 2 < len(suyos):
            G = [(a, q, {"i": "d", "d": "i"}[m] if q == k else m, en) for a, q, m, en in G]
            x = _espejo(x)
            x["raiz"] = x["raiz"] * (-1, 1, 1, -1)
        yaw = x["raiz"][:, 3]
        ve = np.arctan2(rumbo[:, 0], -rumbo[:, 1]) + (math.pi if k else 0)
        ve = _vuelta(ve) * 0.60                           # abiertos a la cámara: si no, uno de los dos sale de espaldas
        gira = 0.6 * np.tanh(0.85 * (yaw - _liso(yaw, 45)) / 0.6)
        P = x["raiz"][:, :2] - np.stack([_liso(x["raiz"][:, j], 61) for j in (0, 1)], 1)
        c, s = np.cos(ve - yaw), np.sin(ve - yaw)
        P = ESCALA * 0.7 * np.column_stack([c * P[:, 0] - s * P[:, 1], s * P[:, 0] + c * P[:, 1]])
        tr = x["tronco"]
        q = dict(giro=ve + gira, xy=np.array(centro) + rumbo * (LEJOS / 2) * (1 if k else -1) + np.clip(P, -0.16, 0.16))
        libre = lambda v, m, tope: tope * np.tanh((v - v.mean()) * m / tope)
        q["tronco"] = np.column_stack([0.13 + libre(tr[:, 0], 0.9, 0.30), libre(tr[:, 1], 0.9, 0.22), libre(np.unwrap(tr[:, 2]) - _liso(np.unwrap(tr[:, 2]), 61), 1.0, 0.55)])
        q["cab"] = np.column_stack([-0.10 + libre(x["cab"][:, 0], 0.6, 0.2), libre(x["cab"][:, 1], 0.6, 0.2), -0.75 * q["tronco"][:, 2] - 0.5 * gira - 0.14 * np.sign(ve)])      # no le quita los ojos de encima
        q["baja"] = np.clip(0.55 * (x["raiz"][:, 2] - np.percentile(x["raiz"][:, 2], 90)), -0.13, 0.06)
        for l, sx in (("i", -1), ("d", 1)):
            f = x["pie" + l] * PIERNA * ESCALA / E
            piso = np.percentile(x["pie" + l][:, 2] * PIERNA + x["raiz"][:, 2], 8)
            q["pie" + l] = np.column_stack([np.clip(f[:, 0] - 0.7 * sx * PIE, -0.30, 0.30), np.clip(f[:, 1] - f[:, 1].mean() * 0.4, -0.42, 0.42), np.clip((x["pie" + l][:, 2] * PIERNA + x["raiz"][:, 2] - piso) * 0.9, 0, 0.4)])
            m = HOMBRO * (sx, 1, 1) + BRAZO * x["mano" + l]
            m[:, 2] += 0.10
            q["mano" + l] = _fuera(m)
            q["puno" + l] = np.ones(n)
        sale.append(q)
    # quién se arrima y a quién le duele
    for t0, k, mano, en in G:
        a, b, sg = sale[k], sale[1 - k], 1 if mano == "d" else -1
        va = rumbo * (-1 if k else 1)                     # hacia dónde pega
        a["xy"] = a["xy"] + va * (0.13 * _pico(t, t0, 0.22, 0.34, 0.03))[:, None]
        a["tronco"][:, 0] += 0.16 * _pico(t, t0, 0.14, 0.30, 0.03)
        a["tronco"][:, 2] -= sg * 0.20 * _pico(t, t0, 0.13, 0.28, 0.02) - sg * 0.26 * _pico(t, t0 - 0.16, 0.14, 0.14)      # carga el hombro y lo suelta
        if en == "falla":                                # lo ve venir y se hace para atrás
            w = _pico(t, t0 - 0.02, 0.17, 0.30, 0.06)
            b["tronco"][:, 0] -= 0.42 * w
            b["cab"][:, 0] -= 0.12 * w
            b["xy"] = b["xy"] + va * (0.16 * w)[:, None]
            b["baja"] -= 0.05 * w
            continue
        s, lento = _sacude(t, t0, 0.19), _pico(t, t0 + 0.12, 0.13, 0.55)
        ultimo = 1.5 if t0 == G[-1][0] else 1.0
        if any(0 < t1 - t0 < 0.3 and q == k for t1, q, _, _ in G):      # uno-dos: el segundo llega antes de que se vaya para atrás
            lento = 0.25 * lento
        if en == "cara":
            b["cab"] += np.outer(s * ultimo, (-0.30, 0.26 * sg, 0.72 * sg))
            b["tronco"] += np.outer(lento * ultimo, (-0.32, 0.14 * sg, 0.30 * sg))
        else:                                            # en la panza: se dobla
            b["tronco"][:, 0] += 0.34 * lento
            b["cab"][:, 0] -= 0.22 * s - 0.10 * lento
            b["baja"] -= 0.06 * lento
        b["xy"] = b["xy"] + va * (0.15 * ultimo * lento)[:, None]
    for q in sale:
        mira = q["giro"] + q["tronco"][:, 2]             # al estirarse no acaba dando la espalda
        q["tronco"][:, 2] += np.sign(mira) * np.minimum(0.0, 0.95 + 0.25 * np.tanh((np.abs(mira) - 0.95) / 0.25) - np.abs(mira)) * (np.abs(mira) > 0.95)
        q["tronco"][:, 0] = 0.55 * np.tanh(q["tronco"][:, 0] / 0.55)
        q["cab"] = np.column_stack([np.clip(q["cab"][:, 0], -0.55, 0.45), np.clip(q["cab"][:, 1], -0.4, 0.4), 0.95 * np.tanh(q["cab"][:, 2] / 0.95)])
        q["baja"] = np.clip(q["baja"], -0.15, 0.08)
    for vuelta in range(4):                              # tan cerca como haga falta para que alcance, y nunca encimados
        for t0, k, mano, en in G:
            a, b, i = sale[k], sale[1 - k], int(round(t0 * 30))
            va, H = np.append(rumbo[i] * (-1 if k else 1), 0), _hombro(a, mano)[i]
            falta = np.linalg.norm(_blanco(a, b, mano, en, i) - H) - 0.96 * E
            hueco = float((b["xy"][i] - a["xy"][i]) @ va[:2]) - CERCA
            a["xy"] = a["xy"] + va[:2] * (float(np.clip(min(falta, hueco), -0.10, 0.5)) * _pico(t, t0, 0.24, 0.36, 0.05))[:, None]
    for t0, k, mano, en in G:
        a, b, i = sale[k], sale[1 - k], int(round(t0 * 30))
        H = _mundo(a, mano)
        w = _pico(t, t0, 0.13, 0.20, 0.05)
        a["mano" + mano] = _local(a, H + (_blanco(a, b, mano, en, i) - H) * w[:, None])
    return sale


def _hombro(q, m):
    return _pie(q) + E * np.einsum("tij,j->ti", _marcos(q), HOMBRO * (-1 if m == "i" else 1, 1, 1))


def _blanco(a, b, mano, en, i):
    """A dónde va el puño en el cuadro `i`: el cachete, la panza o el aire por donde estaba la cara."""
    M, p, de = _marcos(b)[i], _pie(b)[i], _hombro(a, mano)[i]
    if en == "panza":
        c, r = np.array((0.0, 0.0, 0.72)), np.array((0.72, 0.60, 0.60))
    else:
        c, r = CABEZOTA
    va = de - p
    if en != "panza":                                    # al cachete que ve la cámara: ahí se nota el golpe
        va = va / np.linalg.norm(va[:2]) + np.array((0.0, -0.62, 0.0))
    d = M.T @ va / E - (c if en == "panza" else 0)
    d[2] = -0.24 if en == "cara" else 0.0 if en == "panza" else 0.1      # al cachete, no a la frente
    d = d / np.linalg.norm(d / r)
    return p + E * M @ (c + d * (1.10 if en != "falla" else 1.02))


def _espejo(x):
    x = dict(x, tronco=x["tronco"] * (1, -1, -1), cab=x["cab"] * (1, -1, -1))
    for c in ("mano", "pie"):
        x[c + "i"], x[c + "d"] = x[c + "d"] * (-1, 1, 1), x[c + "i"] * (-1, 1, 1)
    return x


def _fuera(p):
    """Saca de la panza una mano que se haya metido."""
    p = p.copy()
    zs = [q[0] for q in PANZA]
    rx, ry = (np.interp(p[:, 2], zs, [q[k] for q in PANZA]) + 0.13 for k in (1, 2))
    r = np.sqrt((p[:, 0] / rx) ** 2 + (p[:, 1] / ry) ** 2)
    f = np.where((r < 1) & (p[:, 2] < 1.4), 1 / np.maximum(r, 0.35), 1.0)
    p[:, 0] *= f
    p[:, 1] *= f
    atras = (p[:, 1] > 0.25) & (r < 1.05)                # nadie lleva las manos en la espalda
    p[atras, 1] = 0.25
    return p


def _marcos(q):
    """Los giros del tronco en el mundo, cuadro por cuadro (Rz(giro) · Rz · Ry · Rx)."""
    def r(a, eje):
        c, s, o, u = np.cos(a), np.sin(a), np.zeros_like(a), np.ones_like(a)
        m = {0: (u, o, o, o, c, -s, o, s, c), 1: (c, o, s, o, u, o, -s, o, c), 2: (c, -s, o, s, c, o, o, o, u)}[eje]
        return np.stack(m, -1).reshape(-1, 3, 3)
    t = q["tronco"]
    return r(q["giro"] + t[:, 2], 2) @ r(t[:, 1], 1) @ r(t[:, 0], 0)


def _pie(q):
    n = len(q["giro"])
    return np.column_stack([q["xy"], np.zeros(n)]) + E * np.column_stack([np.zeros((n, 2)), CADERA + q["baja"]])


def _mundo(q, m):
    return _pie(q) + E * np.einsum("tij,tj->ti", _marcos(q), q["mano" + m])


def _local(q, p):
    return np.einsum("tji,tj->ti", _marcos(q), (p - _pie(q)) / E)


def cuerpo(r, q, u, w, manos=1.0):
    """Mezcla en la reacción `r` (ver ambiente.reaccion) lo que hacía el actor en el segundo `u`, con peso `w`."""
    if w <= 0.001:
        return r
    ya = lambda c: _lee(q[c], u)
    for k in range(3):
        r["tronco"][k] = r["tronco"][k] * (1 - w) + float(ya("tronco")[k]) * w
        r["cab"][k] = r["cab"][k] * (1 - 0.6 * w) + float(ya("cab")[k]) * w
    r["brinco"] *= 1 - w
    r["corre"] *= 1 - w
    r["baja"] = r.get("baja", 0.0) * (1 - w) + float(ya("baja")) * w
    r["quieto"] = 1 - (1 - r.get("quieto", 0.0)) * (1 - w)                                # apaga el vaivén de siempre
    fase, anda = r.get("pasos", (0.0, 0.0))
    r["pasos"] = (fase, anda * (1 - w))
    antes = r.get("pies", {})
    r["pies"] = {sx: tuple(a * (1 - w) + float(x) * w for a, x in zip(antes.get(sx, (0.0,) * 3), ya("pie" + l))) for l, sx in (("i", -1), ("d", 1))}
    for l, sx in (("i", -1), ("d", 1)):
        p = ya("mano" + l)
        firme = float(ya("agarra" + l)) if "agarra" + l in q else 0.0
        v = w * max(manos, firme)
        # la palma ve hacia adentro cuando la mano está abajo, y hacia el otro cuando la levanta
        arriba = max(0.0, min(1.0, (float(p[2]) - 0.6) / 0.6))
        palma = (-1.0 + 0.6 * arriba, -0.5 * arriba, 0.35 * arriba - 0.5 * firme)
        cierra = 0.25 + 0.7 * firme
        if "puno" + l in q:
            palma, cierra = (-0.75, 0.1, -0.65), 1.35
        meta = ((float(p[0]) * sx, float(p[1]), float(p[2])), palma, cierra, 0.0, v)
        suya = r["manos"].get(sx)
        if suya and suya[4] > 0.01 and v < 1:
            mez = lambda a, b: tuple(i + (j - i) * v for i, j in zip(a, b))
            meta = (mez(suya[0], meta[0]), mez(suya[1], meta[1]), suya[2] + (meta[2] - suya[2]) * v, suya[3] * (1 - v), max(v, suya[4]))
        r["manos"][sx] = meta
    return r


@functools.lru_cache(4)
def _vida(k):
    """Cómo se mece alguien que platica: sin su postura, solo los cambios. Va y regresa para no brincar al repetirse."""
    x = clip("platica", k)
    t, c = (v - _liso(v, 121) for v in (np.clip(x["tronco"], -0.5, 0.5), np.clip(x["cab"], -0.8, 0.8)))
    z = x["raiz"][:, :2] - _liso(x["raiz"][:, :2], 121)
    v = _liso(np.column_stack([t, c, z]), 5)
    return np.concatenate([v, v[::-1]])


def vida(quien, t):
    """(tronco, cabeza, carga del peso) de alguien que solo está platicando."""
    v = _vida(0 if quien == "tepalcate" else 1)
    x = _lee(v, (t + (0 if quien == "tepalcate" else 5.3)) % (len(v) / 30 - 0.1))
    return x[:3], x[3:6], x[6:]


# ------------------------------------------------------------------ caídas: aquí el cuerpo entero da la vuelta
ALTO_CADERA = 0.62


@functools.lru_cache(16)
def cae(nombre, desde, hasta, gira, punto, cuando):
    """Quien se cae: el giro completo de su cadera en el mundo, dónde va y sus brazos y pies. En `cuando` pasa por `punto`."""
    a, b = int(desde * 30), int(hasta * 30)
    x = {c: v[a:b] for c, v in clip(nombre, 0).items()}
    n = len(x["raiz"])                                   # pasado el final se queda como acabó
    falso = dict(giro=np.zeros(n), tronco=x["tronco"])
    yaw = _marcos(dict(giro=x["raiz"][:, 3] + gira, tronco=np.zeros((n, 3))))
    pecho, cad = _marcos(falso), x["cadera"].reshape(-1, 3, 3)
    c, s = math.cos(gira), math.sin(gira)
    P = ESCALA * x["raiz"][:, :2] @ np.array([[c, -s], [s, c]]).T
    k = int(cuando * 30)
    q = dict(R=yaw @ cad, xy=P - P[k] + np.array(punto), giro=np.full(n, float(gira)), baja=np.zeros(n))
    M = np.swapaxes(cad, 1, 2) @ pecho
    q["tronco"] = 0.8 * np.stack([np.arctan2(M[:, 2, 1], M[:, 2, 2]), np.arctan2(-M[:, 2, 0], np.hypot(M[:, 2, 1], M[:, 2, 2])), np.arctan2(M[:, 1, 0], M[:, 0, 0])], 1)
    q["cab"] = np.clip(x["cab"], -0.35, 0.35)
    z = x["raiz"][:, 2]
    en_aire = _liso(np.where((z < 1.0) & (z > 0.45), 1.0, 0.0), 9)
    q["z"] = E * (0.60 + 0.02 * np.clip((z - 0.35) / 0.7, 0, 1) + 0.42 * en_aire)
    for lado, sx in (("i", -1), ("d", 1)):
        f = np.einsum("tji,tj->ti", cad, x["pie" + lado]) * PIERNA * ESCALA / E
        q["pie" + lado] = np.column_stack([np.clip(f[:, 0] - 0.7 * sx * PIE, -0.35, 0.35), np.clip(f[:, 1], -0.55, 0.55), np.clip(f[:, 2] + PIERNA * ESCALA / E * 1.08, 0, 0.5)])
        q["mano" + lado] = _fuera(HOMBRO * (sx, 1, 1) + BRAZO * x["mano" + lado])
    return q
