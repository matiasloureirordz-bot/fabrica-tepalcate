"""Formato "comedia": un sketch con dos voces donde Tepalcate platica con un invitado.

Aquí vive lo que hace gracioso al video:
- los GAGS (qué se ve, qué suena y cuánto silencio deja después para que caiga el chiste),
- la voz de cada personaje,
- la música y los sonidos cómicos que se hacen por código, de repuesto si falta la grabación (ver sonidos.py)."""
import numpy as np

from . import acciones, sonidos

SR = 44100
QUIENES = ("tepalcate", "vendedor", "cobrador", "tia", "mama", "abuela", "vecino", "terco")
FAMILIA = ("mama", "abuela", "terco")          # actúan igual que el protagonista: están en la sala con él y la cámara viaja de uno a otro

# gag: (qué se ve, sonido, silencio después de la frase, ¿empieza en el silencio?)
GAGS = {
    "grillos":       ("silencio incómodo: se quedan callados, cantan los grillos y pasa rodando una bola de paja", "grillos", 1.5, True),
    "telenovela":    ("tres acercamientos de golpe a la cara, con música de telenovela", "telenovela", 1.3, True),
    "desmayo":       ("Tepalcate se cae de lado, tieso, con trompeta triste", "trombon", 1.6, True),
    "ojos_saltones": ("los ojos se le salen de los lentes", "boing", 0.0, False),
    "vapor":         ("le sale vapor de las orejas y tiembla", "silbato", 0.0, False),
    "toquido":       ("tocan la puerta y todos se quedan helados; se corta la música", "toquido", 1.5, True),
    "polilla":       ("a Tepalcate le sale una polilla por la ranura, porque está vacío", "polilla", 2.1, True),
    **{k: (v[0], "whoosh", v[1], True) for k, v in acciones.FUERTES.items()},      # solo en los videos a los que les toca (ver acciones.py)
    "cuernos":       ("al invitado le salen cuernitos de diablo y la luz se pone roja", "diablito", 0.0, False),
}

# voz de Google y manera de hablar de cada quien
VOCES = {      # el estilo va corto y en inglés; a cada frase se le suma su "actua"
    "tepalcate": ("Algenib", "raspy grumpy sitcom character, quick comic timing"),
    "vendedor":  ("Puck", "over-the-top cheerful radio commercial salesman, fast"),
    "cobrador":  ("Charon", "dead serious, gloomy, like a horror movie narrator"),
    "tia":       ("Sulafat", "gossipy affectionate aunt, sing-song"),
    "mama":      ("Vindemiatrix", "sweet, tender, smiling Mexican mom, very affectionate voice"),
    "abuela":    ("Gacrux", "very old Mexican grandmother, raspy, dry, unimpressed, slow"),
    "vecino":    ("Zubenelgenubi", "show-off, extremely laid-back"),
    "terco":     ("es-419-training-10", ""),      # voces mexicanas de Google: sin descripción suenan más naturales; solo llevan su "actua"
    "pugberto":  ("es-419-concierge-8", ""),
}
COLOR_VOZ = {"vendedor": "#8FE3FF", "cobrador": "#D9C2FF", "tia": "#FFC2E2", "mama": "#FFC4DA", "abuela": "#D9C2FF", "vecino": "#FFE0A8", "terco": "#FFC08A"}      # letras de quien no es Tepalcate


def es(guion):
    return guion.get("formato") == "comedia"


def quien(e):
    q = str(e.get("habla") or "tepalcate").lower()
    return q if q in QUIENES else "tepalcate"


def ordenar(guion):
    """Arregla lo que el guion deje a medias: gags que no existen, quién habla y con quién platica Tepalcate."""
    otros = [quien(e) for e in guion["escenas"] if quien(e) != "tepalcate"]
    pareja = max(set(otros), key=otros.count) if otros else "vendedor"
    for e in guion["escenas"]:
        e["habla"] = quien(e)
        if e.get("gag") not in GAGS:
            e.pop("gag", None)
        if e.get("bloque") not in ("ticket", "firma"):
            e["invitado"] = e["habla"] if e["habla"] != "tepalcate" else (e.get("invitado") if e.get("invitado") in QUIENES[1:] else pareja)
    letrero, callada = "La cuenta", False
    for e in guion["escenas"]:                  # lo que al guionista se le olvida seguido
        if e.get("bloque") not in ("ticket", "firma"):
            letrero = e["letrero"] = e.get("letrero") or letrero
        if callada and silencio(e):
            e.pop("gag")                        # dos silencios seguidos matan el ritmo
        callada = bool(silencio(e))
    return acciones.colocar(guion) if guion.get("corta") else guion


def protagonista(guion, ajustes):
    """Quién hace el papel principal, que en los guiones siempre se escribe "tepalcate": Pugberto o el mismo Tepalcate."""
    return str(guion.get("protagonista") or ajustes["personaje"].get("protagonista") or "tepalcate")


def seco(guion):
    """¿Termina en el chiste, sin ticket ni despedida?"""
    return es(guion) and guion.get("final") == "seco"


def corta(guion):
    """¿Es de los cortos? Unos 30 segundos, un solo chiste que crece y se corta en el remate."""
    return es(guion) and bool(guion.get("corta"))


def reglas_cortas(ajustes, estandares):
    """Los videos cortos tienen otras medidas (ajustes.yaml, "corta"): cambia aquí mismo los ajustes y las reglas de esta corrida."""
    c = ajustes.get("corta") or {}
    ajustes["voz"]["duracion_minima"] = 0
    ajustes["tomas"].update(minimas_comedia=int(c.get("tomas", [14, 40])[0]), duracion_min=1.0)
    ajustes["guion"].update(zip(("palabras_min", "palabras_max"), c.get("palabras", [55, 95])))
    ajustes["guion"].update(zip(("escenas_min", "escenas_max"), c.get("escenas", [10, 15])))
    valor = {"guion_palabras": c.get("palabras", [55, 95]), "duracion": c.get("segundos", [18, 38]), "tomas_cantidad": c.get("tomas", [14, 40]),
             "planos_variados": 5, "poses_distintas": 3, "objeto_del_tema": 3, "sketch": {"frases_invitado": 4, "gags": 2, "gags_max": 5}}
    texto = {"guion_palabras": "{0} a {1} palabras", "duracion": "{0} a {1} segundos", "tomas_cantidad": "Entre {0} y {1} tomas por video",
             "planos_variados": "{0} planos distintos o más, nunca dos iguales seguidos", "poses_distintas": "Tepalcate usa al menos {0} poses de brazos",
             "objeto_del_tema": "El objeto del tema sale en el gancho y en {0} tomas o más", "sketch": "Sketch de dos voces con 2 gags distintos o más"}
    estandares[:] = [e for e in estandares if e["clave"] not in ("guion_bloques", "dato_por_bloque")]
    for e in estandares:
        if e["clave"] in valor:
            v = valor[e["clave"]]
            e.update(valor=v, regla=texto[e["clave"]].format(*(v if isinstance(v, list) else [v])))


def silencio(e):
    return GAGS[e["gag"]][2] if e.get("gag") in GAGS else 0.0


def cuando(e, fin_voz):
    """Segundo (dentro de la escena) en que empieza el gag."""
    _, _, _, al_final = GAGS[e["gag"]]
    if al_final:
        return max(0.0, fin_voz - e["ini"] + 0.1)
    return al_decir(e, e.get("gag_palabra", ""), 0.3)


def al_decir(e, palabra, si_no):
    """Segundo (dentro de la escena) en que se dice la palabra, o "si_no" cuando no está en el texto."""
    from .tomas import normal
    ws, meta = e["texto"].split(), normal(palabra or "")
    k = next((i for i, w in enumerate(ws) if meta and normal(w) == meta), None)
    return si_no if k is None or k >= len(e["palabras"]) else max(0.0, e["palabras"][k][0] - e["ini"])


def lista_para_guionista():
    return "\n".join(f'  - "{k}": {v[0]}' for k, v in GAGS.items() if k not in acciones.FUERTES)


# ------------------------------------------------------------------ sonidos
def _t(d):
    return np.arange(int(SR * d)) / SR


def _metal(f, d, vib=0.0, baja=0.0):
    """Nota de trompeta con sordina."""
    t = _t(d)
    fr = f * (1 + vib * np.sin(2 * np.pi * 6 * t) * np.clip(t / 0.2, 0, 1)) * (1 - baja * np.clip((t - d * 0.4) / (d * 0.6), 0, 1))
    fase = 2 * np.pi * np.cumsum(fr) / SR
    v = sum(np.sin(m * fase) * a for m, a in ((1, 1), (2, 0.7), (3, 0.5), (4, 0.28), (5, 0.14)))
    return v * np.clip(t / 0.03, 0, 1) * np.clip((d - t) / 0.06, 0, 1) * 0.35


def sonido(nombre):
    rng = np.random.default_rng(3)
    if nombre == "boing":
        t = _t(0.75)
        f = 170 + 130 * np.exp(-t * 3) * np.sin(2 * np.pi * 13 * t) + 160 * t
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3.6) * 1.1
    if nombre == "grillos":
        t = _t(1.5)
        canto = (np.sin(2 * np.pi * 4200 * t) + 0.5 * np.sin(2 * np.pi * 4550 * t)) * (np.sin(2 * np.pi * 32 * t) > 0)
        return canto * (((t * 1.9) % 1) < 0.5) * 0.42
    if nombre == "telenovela":                         # tan, tan, TAAAN
        a = np.zeros(int(SR * 1.9))
        for ini, fs, d, v in ((0.0, (196, 233, 277), 0.32, 0.8), (0.38, (208, 247, 294), 0.32, 0.9), (0.76, (185, 220, 262, 370), 1.1, 1.15)):
            c = sum(_metal(f, d, 0.012) for f in fs) + sum(np.sin(2 * np.pi * f / 2 * _t(d)) for f in fs) * 0.25 * np.exp(-_t(d) * 2)
            i = int(ini * SR)
            a[i:i + len(c)] += c * v * 0.8
        return a
    if nombre == "trombon":                            # guá, guá, guá, guaaaa
        return np.concatenate([_metal(f, d, v, b) for f, d, v, b in ((311, 0.27, 0, 0.02), (294, 0.27, 0, 0.02), (277, 0.27, 0, 0.02), (262, 0.85, 0.03, 0.12))]) * 1.25
    if nombre == "silbato":                            # olla a presión
        t = _t(1.1)
        f = 900 + 1500 * np.clip(t / 0.5, 0, 1)
        aire = rng.standard_normal(len(t))
        aire = aire - np.convolve(aire, np.ones(5) / 5, mode="same")
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.4 + aire * 0.35) * np.clip(t / 0.12, 0, 1) * np.clip((1.1 - t) / 0.25, 0, 1)
    if nombre == "diablito":                           # risita grave que baja
        a = np.zeros(int(SR * 0.95))
        for k in range(5):
            t = _t(0.14)
            c = np.sin(2 * np.pi * np.cumsum(230 - 22 * k - 300 * t) / SR)
            c = (c + 0.5 * np.sign(c)) * np.hanning(len(t)) * 0.7
            i = int(k * 0.17 * SR)
            a[i:i + len(c)] += c
        return a
    if nombre == "toquido":                            # toc, toc, toc en madera
        a = np.zeros(int(SR * 1.0))
        for ini, v in ((0.0, 1.0), (0.2, 0.9), (0.4, 1.25)):
            t = _t(0.14)
            c = (np.sin(2 * np.pi * 190 * t) + 0.6 * np.sin(2 * np.pi * 410 * t) + 0.3 * rng.standard_normal(len(t)) * np.exp(-t * 120)) * np.exp(-t * 38) * v
            i = int(ini * SR)
            a[i:i + len(c)] += c * 1.3
        return a
    if nombre == "polilla":                            # rechinido de la ranura y aleteo
        t = _t(0.3)
        rechina = np.sin(2 * np.pi * np.cumsum(620 + 260 * t / 0.3 + 40 * np.sin(2 * np.pi * 27 * t)) / SR) * np.hanning(len(t)) * 0.35
        t = _t(1.1)
        r = rng.standard_normal(len(t))
        aleteo = np.convolve(r, np.ones(18) / 18, mode="same") * (np.sin(2 * np.pi * 17 * t) > 0.1) * np.clip(t / 0.1, 0, 1) * np.clip((1.1 - t) / 0.5, 0, 1) * 1.5
        return np.concatenate([rechina, aleteo])
    if nombre == "redoble":                            # pa-ra-pam, tssss
        a = np.zeros(int(SR * 1.0))
        for ini, f, v in ((0.0, 210, 0.8), (0.13, 210, 0.8), (0.3, 95, 1.2)):
            t = _t(0.16)
            c = (np.sin(2 * np.pi * np.cumsum(f * (1 - t)) / SR) + 0.35 * rng.standard_normal(len(t))) * np.exp(-t * 22) * v
            i = int(ini * SR)
            a[i:i + len(c)] += c
        t = _t(0.6)
        r = rng.standard_normal(len(t))
        a[int(0.36 * SR):int(0.36 * SR) + len(t)] += (r - np.convolve(r, np.ones(4) / 4, mode="same")) * np.exp(-t * 7) * 0.5
        return a
    return None


def _nota(f, d, caida, armonicos=((1, 1.0), (2, 0.4), (3, 0.15))):
    t = _t(d)
    return sum(np.sin(2 * np.pi * f * m * t) * a for m, a in armonicos) * np.exp(-t / caida) * np.clip(t / 0.004, 0, 1)


def musica(total, silencios):
    """Cumbia pícara: bajo saltarín, güiro y acordeón a contratiempo. Se calla de golpe en los silencios cómicos."""
    real = sonidos.musica("cumbia", total)
    if real is not None:
        return sonidos.callar(real, silencios)
    n = int(SR * total)
    m = np.zeros(n)
    rng = np.random.default_rng(5)
    paso = 60 / 94 / 2                                 # corcheas a 94 pulsos por minuto

    def pon(seg, c, v):
        i = int(seg * SR)
        if 0 <= i < n:
            c = c[:n - i]
            m[i:i + len(c)] += c * v
    guiro_l = rng.standard_normal(int(SR * 0.2)) * (np.sin(2 * np.pi * 70 * _t(0.2)) > 0.2) * np.hanning(int(SR * 0.2))
    guiro_l = guiro_l - np.convolve(guiro_l, np.ones(5) / 5, mode="same")
    guiro_c = guiro_l[: int(SR * 0.07)] * np.hanning(int(SR * 0.07)) * 1.6
    vuelta = [(110.0, (440.0, 523.25, 659.25)), (110.0, (440.0, 523.25, 659.25)), (82.41, (415.3, 493.88, 587.33)), (110.0, (440.0, 523.25, 659.25))]
    adorno = [659.25, 698.46, 659.25, 587.33, 523.25, 493.88, 523.25, 440.0]
    acordeon = ((1, 0.6), (2, 0.5), (3, 0.35), (4, 0.2), (5, 0.12))
    k = 0
    while k * paso < total:
        raiz, acorde = vuelta[(k // 8) % 4]
        j, s = k % 8, k * paso
        if j in (0, 3, 4, 7):
            pon(s, _nota(raiz * (1 if j in (0, 4) else 1.5), 0.4, 0.16), 0.34)
        pon(s, guiro_l if j % 4 == 0 else guiro_c, 0.16 if j % 4 == 0 else 0.1)
        if j % 2 == 1:
            for f in acorde:
                pon(s, _nota(f, 0.16, 0.08, acordeon), 0.06)
        if (k // 8) % 4 == 3:
            pon(s, _nota(adorno[j], 0.2, 0.1, acordeon), 0.13)
        k += 1
    for a, b in silencios:
        i, f = int(max(0, a) * SR), min(n, int(b * SR))
        m[i:f] *= 0.0
        r = int(0.03 * SR)
        if i > r:
            m[i - r:i] *= np.linspace(1, 0, r)
    return m
