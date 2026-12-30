"""El reparto entre los dos motores de imagen: Blender y la IA (LTX-2.5, en ltx_modal.py).

- Blender hace todo lo que lleva letras o cuentas (cifras, etiquetas, gags) y la primera y la última foto de cada toma de la IA.
- La IA hace las tomas donde alguien habla o actúa: mueve cuerpo, cara y boca entre esas dos fotos, oyendo la voz ya grabada.
- El supervisor revisa cada clip (reglas 60 a 65). El que no pasa se intenta otra vez con otra semilla; si tampoco pasa, esa toma la dibuja Blender.
Nada de esto puede detener el video: si algo falla, los cuadros que falten se dibujan en Blender, como siempre.

Pasos en la nube:
  python -m fabrica.motor_ia claves trabajo ia     # escoge las tomas, dibuja sus fotos y escribe ia/pedido.json
  modal run -q fabrica/ltx_modal.py --pedido ia/pedido.json      # hace los clips, los revisa y escribe ia/ia.json
  python -m fabrica.fabricar --continuar trabajo --cuadros cuadros --ia ia      # pone los clips aprobados y arma el video

Para rehacer un video sin volver a pagar: `usar` acepta los clips de una Entrega si son del mismo plan."""
import base64, datetime, hashlib, json, re, subprocess, sys, time
from pathlib import Path

from . import ambiente, variedad

RAIZ = Path(__file__).resolve().parent.parent
PRECIO = 0.000942                         # dólares por segundo de la tarjeta gráfica (modal.com/pricing, diciembre 2026)
COLA = 25                                 # segundos que se cobran y no se ven: prender y apagar la máquina
SEMILLAS = (7, 21, 42, 63)
CH, AL = 216, 384                         # tamaño en que el supervisor mira los clips

QUIEN = {                                 # cómo es cada quien, para que la IA no lo cambie
    "tepalcate": "the orange clay piggy bank with thin black round glasses, a crack on his forehead and painted flowers on his sides",
    "mama": "the pink clay piggy bank mother with red cat-eye glasses, pink hair rollers, gold earrings and a yellow apron",
    "abuela": "the pale clay piggy bank grandmother with gold glasses, a white hair bun and a shawl",
    "pugberto": "the pug lawyer with a fawn head, black muzzle, folded black ears, deep forehead wrinkles, thin gold rectangular glasses, navy suit and gold tie",
    "terco": "the chimpanzee client with a tan face, big round ears, a red Hawaiian shirt with yellow flowers, a thin gold chain and beige shorts",
    "vendedor": "the smiling salesman", "cobrador": "the debt collector", "tia": "the aunt", "vecino": "the neighbor",
}
ANIMO = {"desconfiado": "suspicious, half-closed eyelids, one eyebrow slowly rising", "sorpresa": "surprised, eyes wide open, eyebrows jumping up", "enojo": "annoyed, frowning, leaning toward the camera",
         "risa": "laughing, shoulders bouncing", "satisfecho": "smug and pleased, a small satisfied smile", "susto": "scared, eyes wide, flinching back", "shock": "in shock, frozen for an instant and then blinking hard"}
MOVIMIENTO = {"acercar": "slow push-in", "alejar": "slow pull-back", "paneo_izq": "slow pan to the left", "paneo_der": "slow pan to the right", "seguir": "gentle tracking move",
              "quieta": "locked-off camera", "temblor": "slight handheld shake", "ladeada": "slightly tilted locked-off camera", "telenovela": "fast dramatic push-in"}
PERSONAS = {"cochi": "tepalcate", "ojos": "tepalcate"}      # las demás personas se llaman igual como cosa y como personaje


def opciones(ajustes):
    m = ajustes.get("motor_ia") or {}
    return {"activo": bool(m.get("activo")), "tomas_max": int(m.get("tomas_max", 12)), "gasto_max_video": float(m.get("gasto_max_video", 0.6)),
            "gasto_max_mes": float(m.get("gasto_max_mes", 18)), "reintentos": max(0, min(len(SEMILLAS) - 1, int(m.get("reintentos", 1)))), "segundos": [float(x) for x in m.get("segundos", (0.9, 4.0))]}


def gastado_en_el_mes(hoy=None):
    """Dólares de tarjeta gráfica que ya se usaron este mes, según el historial."""
    mes, suma = (hoy or datetime.date.today()).strftime("%Y-%m"), 0.0
    for f in (RAIZ / "historial").glob(f"{mes}-*.json"):
        try:
            suma += float((json.loads(f.read_text(encoding="utf-8")).get("motor_ia") or {}).get("gasto", 0))
        except (ValueError, AttributeError, OSError):
            pass
    return round(suma, 4)


# ------------------------------------------------------------------ reparto
def visibles(tk, e):
    """Quiénes salen en la toma, igual que los acomoda el motor 3D."""
    yo = PERSONAS.get(tk["cosa"], tk["cosa"])
    if tk["plano"] in ("primer_plano", "detalle") or tk["cosa"] == "ojos":
        return [yo]
    return list(tk.get("reparto") or (["tepalcate"] if yo == "tepalcate" else ["tepalcate", yo]))


def quieta(plan, tk):
    """(desde, hasta) en segundos de la parte que le toca a la IA: sin los viajes de la cámara, que siempre dibuja Blender."""
    from . import tresd
    a, b = tresd.cuadros_de(plan, tk)
    fps = int(plan.get("tresd", {}).get("fps", 12))
    return a / fps, (b + 1) / fps


def por_que_no(plan, tk, cajas, segundos):
    """Razón por la que la toma se queda en Blender, o None si la puede hacer la IA."""
    e = plan["escenas"][tk["escena"]]
    desde, hasta = quieta(plan, tk)
    dur = hasta - desde
    if tk.get("motor") == "3d":
        return "el guion la pide en Blender"
    if tk.get("realista"):
        return "sale en la calle realista"
    if ambiente.tapa(plan, desde, hasta):
        return "pasa algo alrededor y reaccionan (ambiente)"
    if PERSONAS.get(tk["cosa"], tk["cosa"]) not in QUIEN:
        return "enseña una cosa, no a alguien"
    if any(tk.get(k) for k in ("teles", "cae", "faltan", "entra")):
        return "lleva una acción armada en Blender"
    if e.get("gag") and e["ini"] + e.get("t_gag", 0) < tk["fin"] - 0.05:
        return "lleva un gag"
    if any(e.get(k) for k in ("cifra", "contador", "cuenta", "calendario", "hormigas")) or any(c["clase"] == "texto" for c in cajas):
        return "lleva cifras o letras"
    if not segundos[0] <= dur <= segundos[1]:
        return f"le quedan {dur:.1f} s sin los viajes de la cámara" if dur < tk["fin"] - tk["ini"] - 0.1 else f"dura {dur:.1f} s"
    return None


def repartir(plan, cajas, ops):
    """Las tomas de la IA, y por qué las demás se quedan en Blender."""
    por_n = {c["n"]: c["cajas"] for c in cajas}
    razones = {tk["n"]: por_que_no(plan, tk, por_n.get(tk["n"], []), ops["segundos"]) for tk in plan["tomas"]}

    def valor(tk):                                    # primero lo que más gana: caras que hablan, y tomas largas
        e = plan["escenas"][tk["escena"]]
        yo = visibles(tk, e)
        return (tk.get("motor") == "ia", len(yo) == 1 and e.get("habla", "tepalcate") == yo[0], tk["fin"] - tk["ini"])

    si = sorted((tk for tk in plan["tomas"] if razones[tk["n"]] is None), key=valor, reverse=True)
    for tk in si[ops["tomas_max"]:]:
        razones[tk["n"]] = f"ya eran {ops['tomas_max']} tomas de IA"
    return sorted(si[:ops["tomas_max"]], key=lambda tk: tk["n"]), {n: r for n, r in razones.items() if r}


def _dicho(plan, tk):
    """Las palabras de la frase que suenan mientras actúa la IA."""
    e, (desde, hasta) = plan["escenas"][tk["escena"]], quieta(plan, tk)
    palabras, tiempos = e.get("texto", "").split(), e.get("palabras") or []
    if len(palabras) != len(tiempos):
        return e.get("texto", "")
    return " ".join(p for p, (a, b) in zip(palabras, tiempos) if desde <= (a + b) / 2 < hasta)


def describir(plan, tk):
    """Lo que se le pide a la IA: quién está, qué hace y qué se oye. En inglés, que es como mejor entiende."""
    e = plan["escenas"][tk["escena"]]
    gente, habla = visibles(tk, e), e.get("habla") or "tepalcate"
    lic = plan.get("protagonista") == "pugberto"
    como = {**QUIEN, "tepalcate": QUIEN["pugberto"], "terco": variedad.CLIENTES[variedad.cliente(plan)]["ve"]} if lic else QUIEN
    frase = _dicho(plan, tk)
    if not frase:                                     # en esta toma ya nadie habla
        habla = None
    otros = [q for q in gente if q != habla]
    animo = {q: ANIMO.get((tk.get("caras") or {}).get(q) or tk.get("emocion"), ANIMO["desconfiado"]) for q in gente}
    partes = [f"Stylized 3D animated comedy film, soft-fur animal characters in tailored clothes {variedad.SALAS[variedad.sala(plan)][1]}, warm studio light." if lic else "Stylized 3D animated comedy film, glossy hand-painted clay characters in a colorful Mexican living room, soft studio light."
              if e.get("escenario") == "casa" else "Stylized 3D animated comedy film, glossy hand-painted clay characters, soft studio light."]
    if habla in gente:
        partes.append(f"{como[habla][0].upper()}{como[habla][1:]} talks in Mexican Spanish, saying: \"{frase}\" The mouth opens and closes with every syllable and rests closed in the pauses. "
                      f"The character is {animo[habla]}, gestures naturally with the small arms and hands, tilts the body with the rhythm of the words and blinks.")
    for q in otros:
        partes.append(f"{como[q][0].upper()}{como[q][1:]} listens without talking, mouth closed, {animo[q]}, reacting with small natural movements and blinks.")
    if plan.get("ambiente"):
        partes.append(ambiente.CLIMAS[plan["ambiente"]["clima"]][1])
    partes.append(f"The camera makes a {MOVIMIENTO.get(tk.get('camara'), 'slow push-in')}. One continuous shot, smooth lively motion, the shape, colors, glasses and clothes of every character stay exactly the same, "
                  "the room and the pictures on the wall do not change, nothing new appears and there is no added text.")
    return " ".join(partes)


# ------------------------------------------------------------------ paso 1: fotos y pedido
def claves(trabajo, sale, ajustes, escoger=None):
    """Escoge las tomas, dibuja en Blender su primera y su última foto, corta su voz y escribe el pedido."""
    from . import tresd
    trabajo, sale = Path(trabajo), Path(sale)
    sale.mkdir(parents=True, exist_ok=True)
    plan, ops = json.loads((trabajo / "plan.json").read_text(encoding="utf-8")), opciones(ajustes)
    tope = min(ops["gasto_max_video"], ops["gasto_max_mes"] - gastado_en_el_mes())
    pedido = {"fps": int(plan["tresd"]["fps"]), "ancho": int(plan["tresd"]["ancho"]), "alto": round(int(plan["tresd"]["ancho"]) * 16 / 9),
              "huella": huella(plan), "tope": round(max(0.0, tope), 4), "reintentos": ops["reintentos"], "tomas": [], "blender": {}}
    if tope < 0.1:
        pedido["blender"] = {str(tk["n"]): "se acabó el presupuesto del mes" for tk in plan["tomas"]}
        _guardar(sale / "pedido.json", pedido)
        producir(pedido, sale, None)
        print("[IA] el presupuesto del mes ya se usó: todo lo dibuja Blender")
        return pedido
    razones = {}

    def elegidas(cajas):
        si, no = repartir(plan, cajas, ops)
        si = [tk for tk in si if escoger is None or tk["n"] in escoger]
        razones.update(no)
        return si
    fotos, cajas = tresd.dibujar_claves(plan, sale, elegidas)
    por_n = {c["n"]: c["cajas"] for c in cajas}
    voz = trabajo / "voz-montada.flac"
    for x in fotos:
        tk = plan["tomas"][x["n"]]
        a, b = x["cuadros"]
        e, n = plan["escenas"][tk["escena"]], b - a + 1
        gente = visibles(tk, e)
        callado = (e.get("habla") or "tepalcate") not in gente or not _dicho(plan, tk)      # la voz es de alguien que no sale: a quien se ve se le da silencio
        wav = f"toma-{tk['n']:02d}-voz.wav"
        filtro = "volume=0" if callado else "anull"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a / pedido['fps']:.4f}", "-t", f"{n / pedido['fps']:.4f}", "-i", str(voz), "-af", filtro, "-ar", "44100", "-ac", "1", str(sale / wav)], check=True)
        bocas = [c["caja"] for c in por_n[tk["n"]] if c["clase"] == "boca"] if len(gente) == 1 else []
        pedido["tomas"].append({**x, "voz": wav, "texto": describir(plan, tk), "callado": callado, "boca": _junta(bocas), "gente": gente, "frase": _dicho(plan, tk)})
    pedido["blender"] = {str(n): r for n, r in sorted(razones.items())}
    # hasta que haya clips, todas son de Blender: si Modal no contesta, el informe lo dice
    _guardar(sale / "ia.json", {"huella": pedido["huella"], "tomas": [], "rechazadas": [], "gasto": 0.0, "tope": pedido["tope"], "intentos": 0, "avisos": [],
                                "blender": {**pedido["blender"], **{str(x["n"]): "el motor de IA no respondió" for x in pedido["tomas"]}}})
    _guardar(sale / "pedido.json", pedido)
    print(f"[IA] {len(pedido['tomas'])} tomas para la IA, {len(plan['tomas']) - len(pedido['tomas'])} para Blender. Tope de gasto: {tope:.2f} dólares")
    return pedido


def _junta(cajas):
    return [min(c[0] for c in cajas), min(c[1] for c in cajas), max(c[2] for c in cajas), max(c[3] for c in cajas)] if cajas else None


def _guardar(ruta, cosa):
    Path(ruta).write_text(json.dumps(cosa, ensure_ascii=False, indent=1), encoding="utf-8")


# ------------------------------------------------------------------ paso 2: clips, revisión y gasto
def producir(pedido, carpeta, animar):
    """Pide cada clip, lo revisa y, si no pasa, lo pide otra vez. `animar(toma, semilla, pedido)` regresa (clip, segundos, segundos de arranque).
    ia.json se guarda después de cada clip: si algo se corta a la mitad, lo ya aprobado sirve."""
    carpeta = Path(carpeta)
    out = {"huella": pedido["huella"], "tomas": [], "rechazadas": [], "gasto": 0.0, "tope": pedido["tope"], "intentos": 0, "avisos": [],
           "blender": {**pedido["blender"], **{str(x["n"]): "el motor de IA no respondió" for x in pedido["tomas"]}}}
    if not pedido["tomas"]:
        _guardar(carpeta / "ia.json", out)
        return out
    segundos, fallas, ritmo = COLA, 0, 0.6                    # ritmo: segundos de tarjeta por cuadro, hasta tener medidas propias
    cola = [(x, 0) for x in pedido["tomas"]]
    while cola:
        x, vuelta = cola.pop(0)
        n = x["cuadros"][1] - x["cuadros"][0] + 1
        cuesta = (n * ritmo + (60 if not out["intentos"] else 0)) * PRECIO
        if segundos * PRECIO + cuesta > pedido["tope"]:
            _rechazar(out, x, "se llegó al tope de gasto")
            continue
        t = time.time()
        try:
            clip, tardo, carga = animar(x, SEMILLAS[vuelta], pedido)
        except Exception as ex:                               # Modal caído, sin crédito, sin memoria...
            fallas += 1
            segundos += time.time() - t
            out["intentos"] += 1
            print(f"[IA] toma {x['n'] + 1}: el motor falló ({type(ex).__name__}: {_limpio(ex)})", flush=True)
            if fallas >= 2:                                   # dos seguidas: no es la toma, es el motor
                for y in [x] + [c[0] for c in cola]:
                    _rechazar(out, y, "el motor de IA no respondió")
                out["avisos"].append("El motor de IA dejó de responder; el resto lo dibujó Blender.")
                cola = []
            elif vuelta < pedido["reintentos"]:
                cola.append((x, vuelta + 1))
            else:
                _rechazar(out, x, "el motor de IA falló")
            out["gasto"] = round(segundos * PRECIO, 4)
            _guardar(carpeta / "ia.json", out)
            continue
        fallas = 0
        segundos += tardo + carga
        ritmo = max(0.1, tardo / n)
        out["intentos"] += 1
        out["gasto"] = round(segundos * PRECIO, 4)
        nombre = f"toma-{x['n']:02d}-s{SEMILLAS[vuelta]}.mp4"
        (carpeta / nombre).write_bytes(clip)
        try:
            medidas, malas = revisar(carpeta / nombre, x, pedido, carpeta)
        except Exception as ex:                               # si no se puede medir, no entra
            medidas, malas = {}, {64: f"no se pudo revisar ({type(ex).__name__})"}
        print(f"[IA] toma {x['n'] + 1}: {tardo:.0f} s de tarjeta, {'aprobada' if not malas else 'no pasó: ' + '; '.join(malas.values())} {medidas}", flush=True)
        if not malas:
            out["blender"].pop(str(x["n"]), None)
            out["tomas"].append({"n": x["n"], "cuadros": x["cuadros"], "clip": nombre, "medidas": medidas, "vuelta": vuelta + 1})
        elif vuelta < pedido["reintentos"]:
            cola.append((x, vuelta + 1))
        else:
            _rechazar(out, x, "; ".join(malas.values()), nombre, medidas)
        _guardar(carpeta / "ia.json", out)
    out["tomas"].sort(key=lambda t: t["n"])
    ojo_de_gemini(out, pedido, carpeta)
    _guardar(carpeta / "ia.json", out)
    print(f"[IA] {len(out['tomas'])} tomas aprobadas, {len(out['rechazadas'])} se quedan en Blender, {out['gasto']:.2f} dólares de crédito", flush=True)
    return out


def _limpio(ex):
    """El error sin direcciones de internet: ahí viene el nombre de la cuenta y estos registros son públicos."""
    return re.sub(r"https?://\S+", "(enlace)", str(ex)).replace("\n", " ")[:200]


def _rechazar(out, x, razon, clip=None, medidas=None):
    out["rechazadas"].append({"n": x["n"], "razon": razon, "clip": clip, "medidas": medidas})
    out["blender"][str(x["n"])] = razon


# ------------------------------------------------------------------ supervisor de clips (reglas 60 a 64)
LIMITES = {"extremos": 14.0, "color": 0.88, "quieto": 0.75, "salto": 7.0, "boca": 1.5}


def _leer(clip, w=CH, h=AL):
    import numpy as np
    crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", str(clip), "-vf", f"scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(crudo, np.uint8).reshape(-1, h, w, 3)


def _colores(im):
    import numpy as np
    q = (im.reshape(-1, 3) >> 5).astype(np.int32)
    h = np.bincount(q[:, 0] * 64 + q[:, 1] * 8 + q[:, 2], minlength=512).astype(np.float32)
    h = h.reshape(8, 8, 8)
    for eje in range(3):                                      # suavizado: un cambio mínimo de luz no cuenta como otro color
        h = (h + 0.5 * np.roll(h, 1, eje) * (np.arange(8) > 0).reshape([-1 if k == eje else 1 for k in range(3)])
             + 0.5 * np.roll(h, -1, eje) * (np.arange(8) < 7).reshape([-1 if k == eje else 1 for k in range(3)]))
    return h.ravel() / h.sum()


def revisar(clip, x, pedido, carpeta):
    """Mide un clip. Regresa (medidas, {regla: qué salió mal})."""
    import numpy as np
    malas = {}
    n = x["cuadros"][1] - x["cuadros"][0] + 1
    try:
        p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(clip)], capture_output=True, text=True, check=True)
        w, h = (int(v) for v in p.stdout.strip().split(",")[:2])
        v = _leer(clip)
    except (subprocess.CalledProcessError, ValueError):
        return {}, {64: "el clip llegó roto"}
    if len(v) != n or [w, h] != [pedido["ancho"], pedido["alto"]]:
        return {"cuadros": len(v)}, {64: f"mide {w}x{h} y {len(v)} cuadros; se pidieron {pedido['ancho']}x{pedido['alto']} y {n}"}
    f = v.astype(np.int16)
    a, b = (_leer(carpeta / k)[0].astype(np.int16) for k in x["fotos"])
    m = {}
    # 60: sigue siendo el mismo personaje. Empieza y acaba en las fotos de Blender, y a la mitad no aparecen otros colores
    m["extremos"] = round(float(max(np.abs(f[0] - a).mean(), np.abs(f[-1] - b).mean())), 1)
    ca, cb = _colores(a.astype(np.uint8)), _colores(b.astype(np.uint8))
    m["color"] = round(min(max(float(np.minimum(c, r).sum()) for r in (ca, cb, (ca + cb) / 2)) for c in map(_colores, v)), 3)
    if m["extremos"] > LIMITES["extremos"]:
        malas[60] = f"no empieza o no acaba en su foto (diferencia {m['extremos']})"
    elif m["color"] < LIMITES["color"]:
        malas[60] = f"cambian los colores a media toma ({m['color']:.2f})"
    # 61: se mueve, sin quedarse congelado ni dar brincos
    paso = np.abs(np.diff(f, axis=0)).mean(axis=(1, 2, 3))
    seguidos = peor = 0
    for q in paso:
        seguidos = seguidos + 1 if q < 0.12 else 0
        peor = max(peor, seguidos)
    m["quieto"] = round(peor / pedido["fps"], 2)
    m["movimiento"] = round(float(paso.mean()), 2)
    m["salto"] = round(float(paso.max() / max(0.6, np.median(paso))), 1)
    if m["quieto"] > LIMITES["quieto"]:
        malas[61] = f"se queda congelado {m['quieto']} s"
    elif m["salto"] > LIMITES["salto"] and paso.max() > 6:
        malas[61] = f"da un brinco ({m['salto']} veces lo normal)"
    # 62: en los acercamientos, la boca se mueve cuando hay voz
    if x.get("boca") and not x["callado"]:
        m["boca"] = _boca(clip, x, pedido, carpeta)
        if m["boca"] is not None and m["boca"] < LIMITES["boca"]:
            malas[62] = f"la boca casi no se mueve con la voz ({m['boca']:.2f})"
    return m, malas


def _boca(clip, x, pedido, carpeta):
    """Cuánto cambia la boca mientras hay voz, comparado con la nariz, que se usa para seguir la cara. Cerca de 1 = boca quieta. None si casi no hay voz."""
    import numpy as np
    from . import voz
    W, H = 270, 480
    f = _leer(clip, W, H).mean(axis=3).astype(np.float32)
    fuerte = np.array(voz.volumen(carpeta / x["voz"], 30) or [0.0])
    habla = np.array([fuerte[min(len(fuerte) - 1, int(k / pedido["fps"] * 30))] for k in range(1, len(f))]) > 0.15
    if habla.sum() < 0.2 * pedido["fps"]:
        return None
    x0, y0, x1, y1 = x["boca"]
    an, alto, brinco = 76, 90, 5                              # ventana de la cara: arriba la nariz, abajo la boca
    X = int(min(max((x0 + x1) / 2 * W - an / 2, 0), W - an))
    Y = int(min(max((y0 + y1) / 2 * H - 55, 0), H - alto))
    nariz, boca = [], []
    for a, b in zip(f, f[1:]):
        va = a[Y:Y + alto, X:X + an]
        _, y, xx = min((float(np.abs(va[:45] - b[q:q + 45, r:r + an]).mean()), q, r) for q in range(max(0, Y - brinco), min(H - alto, Y + brinco) + 1) for r in range(max(0, X - brinco), min(W - an, X + brinco) + 1))
        vb = b[y:y + alto, xx:xx + an]
        nariz.append(float(np.abs(va[:45] - vb[:45]).mean()))
        boca.append(float(np.abs(va[50:, 12:64] - vb[50:, 12:64]).mean()))
        Y, X = y, xx
    return round(float(np.array(boca)[habla].mean() / max(0.5, np.array(nariz)[habla].mean())), 2)


def hoja(clip, foto, fotos=6):
    """Una tira: la foto de Blender y varios cuadros del clip, para verlos de un vistazo."""
    import numpy as np
    from PIL import Image
    v = _leer(clip, 270, 480)
    im = Image.new("RGB", (270 * (fotos + 1) + 10, 480), (255, 255, 255))
    im.paste(Image.open(foto).convert("RGB").resize((270, 480)), (0, 0))
    for j, k in enumerate(np.linspace(1, len(v) - 2, fotos).astype(int)):
        im.paste(Image.fromarray(v[k]), (270 * (j + 1) + 10, 0))
    return im


def ojo_de_gemini(out, pedido, carpeta):
    """Reglas 60 y 63 con ojos: una sola pregunta a Gemini por video, con una tira por clip. Si no contesta, se avisa y siguen valiendo las medidas."""
    if not out["tomas"]:
        return
    import io
    from . import modelo
    aviso = "Nadie revisó con ojos los clips de IA (Gemini no contestó); solo se midieron. Míralos antes de publicar."
    if not modelo.disponible():
        out["avisos"].append(aviso)
        return
    por_n = {x["n"]: x for x in pedido["tomas"]}
    partes = [{"text": "Eres el supervisor de una animación. Cada tira es una toma: la PRIMERA imagen es la referencia correcta y las siguientes son cuadros del clip. "
                       "Es normal que cambien la postura, la boca, los ojos y el acercamiento de la cámara. Marca una toma como mala SOLO si en el clip el personaje se deforma o cambia de cara, color, lentes o ropa; "
                       "si le salen o le faltan ojos, bocas, brazos o patas; si aparece alguien u algo que no estaba; o si aparecen letras nuevas o las letras del fondo se vuelven ilegibles y llaman la atención. "
                       'Contesta solo JSON: {"tomas": [{"n": número, "bien": true o false, "razon": "máximo 12 palabras"}]}.'}]
    for t in out["tomas"]:
        b = io.BytesIO()
        hoja(carpeta / t["clip"], carpeta / por_n[t["n"]]["fotos"][0]).save(b, "JPEG", quality=88)
        partes += [{"text": f"Toma n={t['n']}:"}, {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b.getvalue()).decode()}}]
    try:
        import yaml
        r = modelo.ver(partes, yaml.safe_load((RAIZ / "ajustes.yaml").read_text(encoding="utf-8")))
        dice = {int(t["n"]): t for t in r["tomas"]}
    except Exception as ex:
        print(f"[IA] Gemini no pudo ver los clips: {_limpio(ex)}")
        out["avisos"].append(aviso)
        return
    out["gemini"] = list(dice.values())
    for t in list(out["tomas"]):
        if dice.get(t["n"], {}).get("bien") is False:
            out["tomas"].remove(t)
            _rechazar(out, por_n[t["n"]], f"Gemini vio: {dice[t['n']].get('razon', 'algo raro')}", t["clip"], t["medidas"])
    if any(t["n"] not in dice for t in out["tomas"]):
        out["avisos"].append("Gemini no opinó de todas las tomas de IA.")


# ------------------------------------------------------------------ paso 3: clips a cuadros
def huella(plan):
    """Marca de los tiempos del plan: los clips solo sirven para el video con el que se hicieron."""
    datos = [plan["tresd"]["fps"], plan["tresd"]["ancho"]] + [[tk["n"], tk["cosa"], tk["plano"], round(tk["ini"], 3), round(tk["fin"], 3)] for tk in plan["tomas"]]
    return hashlib.sha256(json.dumps(datos).encode()).hexdigest()[:16]


def leer(carpeta, plan):
    """ia.json, si existe y es de este mismo plan. None si la IA no participó."""
    ruta = Path(carpeta) / "ia.json"
    if not ruta.exists():
        return None
    try:
        ia = json.loads(ruta.read_text(encoding="utf-8"))
        if ia["huella"] != huella(plan):
            print("[IA] los clips son de otro video: no se usan")
            return None
        return ia
    except (ValueError, KeyError) as ex:
        print(f"[IA] ia.json no se entiende ({type(ex).__name__}): todo lo dibuja Blender")
        return None


def resumen(ia):
    """Lo que queda en el historial; de aquí sale la cuenta del mes."""
    if not ia:
        return None
    return {"gasto": ia["gasto"], "intentos": ia["intentos"], "tomas": [t["n"] + 1 for t in ia["tomas"]], "rechazadas": {str(x["n"] + 1): x["razon"] for x in ia["rechazadas"]}}


def informe(ia, plan):
    hechas = {t["n"]: t for t in ia["tomas"]}
    f = ["## Quién dibujó cada toma", "", f"Crédito de Modal usado: {ia['gasto']:.2f} dólares (tope {ia['tope']:.2f}), {ia['intentos']} intentos.", "", "| Toma | Qué se ve | Motor | Nota |", "| --- | --- | --- | --- |"]
    for tk in plan["tomas"]:
        t = hechas.get(tk["n"])
        nota = ("a la primera" if t["vuelta"] == 1 else f"en el intento {t['vuelta']}") if t else ia["blender"].get(str(tk["n"]), "")
        f.append(f"| {tk['n'] + 1} | {tk.get('muestra') or tk['cosa']} | {'IA' if t else 'Blender'} | {nota.replace('|', '/')} |")
    return f + [""]


def poner(carpeta, cuadros, ia):
    """Convierte cada clip aprobado en cuadros numerados, como si los hubiera dibujado Blender. El clip que falle sale de la lista."""
    carpeta, cuadros = Path(carpeta), Path(cuadros)
    cuadros.mkdir(parents=True, exist_ok=True)
    puestos, bien = 0, []
    for t in ia["tomas"]:
        a, b = t["cuadros"]
        tmp = cuadros / f"ia-{t['n']:02d}"
        tmp.mkdir(exist_ok=True)
        try:
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(carpeta / t["clip"]), "-start_number", str(a), str(tmp / "%05d.png")], check=True)
            hechos = sorted(tmp.glob("*.png"))
            if len(hechos) != b - a + 1:
                raise ValueError(f"salieron {len(hechos)} cuadros y se esperaban {b - a + 1}")
            for f in hechos:
                f.replace(cuadros / f.name)
            puestos += len(hechos)
            bien.append(t)
        except (subprocess.CalledProcessError, ValueError) as ex:
            print(f"[IA] toma {t['n'] + 1}: no se pudo usar el clip ({ex}); la dibuja Blender")
            _rechazar(ia, t, "el clip no se pudo abrir", t["clip"])
        for f in tmp.glob("*"):
            f.unlink()
        tmp.rmdir()
    ia["tomas"] = bien
    print(f"[IA] {puestos} cuadros de {len(bien)} tomas puestos")
    return puestos


def usar(trabajo, carpeta):
    """Clips que ya se habían hecho: solo valen si son de este mismo plan. Ya no cuestan."""
    ruta = Path(carpeta) / "ia.json"
    ia = leer(carpeta, json.loads((Path(trabajo) / "plan.json").read_text(encoding="utf-8")))
    if ia is None:
        ruta.unlink(missing_ok=True)
        return None
    ia["gasto"] = 0.0
    _guardar(ruta, ia)
    print(f"[IA] se usan {len(ia['tomas'])} clips ya hechos")
    return ia


def main():
    import yaml
    paso, trabajo, carpeta = sys.argv[1:4]
    if paso == "claves":
        claves(trabajo, carpeta, yaml.safe_load((RAIZ / "ajustes.yaml").read_text(encoding="utf-8")))
    elif paso == "usar":
        usar(trabajo, carpeta)
    else:
        raise SystemExit(f"No conozco el paso {paso}")


if __name__ == "__main__":
    main()
