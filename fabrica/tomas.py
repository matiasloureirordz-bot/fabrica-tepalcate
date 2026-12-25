"""Tomas: cada frase del guion se parte en tomas cortas, y cada toma enseña literalmente
lo que se dice (un objeto, un invitado, una parte de Tepalcate o una acción).

Aquí vive:
- la BIBLIOTECA de cosas que el motor sabe dibujar (la misma lista se le pasa al guionista),
- el director de tomas: completa lo que el guion no diga, cambia lo que no existe por lo más
  parecido (y lo anota), evita repetir plano y pone primer plano en las palabras de emoción,
- el cronómetro: con los tiempos de la voz decide cuándo empieza y acaba cada toma.
"""
import difflib, re, unicodedata

PLANOS = ["general", "medio", "primer_plano", "detalle", "desde_arriba", "al_ras", "hombro", "desde_atras"]
CAMARAS = ["acercar", "alejar", "paneo_izq", "paneo_der", "seguir", "quieta", "temblor", "ladeada"]
EMOCIONES = ["desconfiado", "sorpresa", "enojo", "risa", "satisfecho", "susto", "shock"]
LUCES = ["dia", "calida_recuerdo", "noche", "tension", "revelacion"]
PARTES = ["gancho", "regla", "amenaza", "misterio", "detonante", "escalada", "revelacion", "regreso", "final", "firma"]

# cosa: (qué es, palabras con las que se reconoce, efecto de sonido)
BIBLIOTECA = {
    # objetos de detalle
    "reloj":          ("reloj de pared con la hora que digas", "reloj hora horas tic tac lunes siete doce minutos", "tictac"),
    "calendario":     ("calendario que pasa hojas", "calendario semana semanas mes meses quincena fecha dias", "hoja"),
    "recibo":         ("recibo o pagaré con el total en rojo", "recibo pagare contrato papel nota factura estado cuenta firma", "papel"),
    "tarjeta":        ("tarjeta de crédito", "tarjeta credito plastico banco", "pop"),
    "billetes":       ("fajo de billetes", "billete billetes efectivo dinero lana varo pesos sueldo", "papel"),
    "monedas":        ("monedas que caen", "moneda monedas cambio morralla centavos", "moneda"),
    "laptop":         ("laptop o computadora con una tienda en línea", "laptop computadora compu lap portatil tienda linea pagina internet", "tic"),
    "celular":        ("celular con una notificación", "celular telefono notificacion mensaje app aplicacion whatsapp", "notificacion"),
    "sobre":          ("sobre cerrado", "sobre carta correo", "papel"),
    "llave":          ("llave dorada", "llave llaves abrir", "llaves"),
    "candado":        ("candado cerrado", "candado cerrado atrapado amarrado bloqueado", "candado"),
    "etiqueta":       ("etiqueta de precio", "etiqueta precio oferta descuento cuesta costo", "pop"),
    "calculadora":    ("calculadora", "calculadora cuenta calcular sumar multiplicar", "tic"),
    "television":     ("televisión", "tele television pantalla", "golpe"),
    "refrigerador":   ("refrigerador", "refri refrigerador nevera", "golpe"),
    "lavadora":       ("lavadora", "lavadora lavar ropa", "golpe"),
    "colchon":        ("colchón", "colchon cama dormir", "golpe"),
    "moto":           ("moto", "moto motocicleta", "golpe"),
    "puerta":         ("puerta que se abre", "puerta entrar salir tocar", "puerta"),
    # montones que crecen (para comparar tamaños)
    "monton_recibos": ("montón de recibos que crece", "monton pila recibos papeles montana", "papel"),
    "monton_monedas": ("torres de monedas que crecen", "torre torres monton pila monedas", "moneda"),
    "monton_cajas":   ("montón de cajas que crece", "cajas caja monton pila paquetes", "golpe"),
    # partes de Tepalcate para tomas de detalle
    "pezuna":         ("pezuña de Tepalcate pagando con un billete", "pezuna mano pagar pago pagaba pague", "papel"),
    "ojos":           ("ojos de Tepalcate detrás de los lentes", "ojos lentes mirada mire vi", "pop"),
    "ranura":         ("ranura de la alcancía con una moneda entrando", "ranura alcancia ahorro ahorrar guardar", "moneda"),
    "lagrima":        ("lágrima de Tepalcate", "lagrima llorar llore triste alma", "gota"),
    # invitados
    "vendedor":       ("vendedor sonriente", "vendedor tienda vendio vende", "pop"),
    "cobrador":       ("cobrador con su libreta", "cobrador cobrar cobro cobraba deuda", "pasos"),
    "tia":            ("la tía de Tepalcate", "tia", "pasos"),
    "mama":           ("la mamá de Tepalcate", "mama madre jefa", "pasos"),
    "vecino":         ("el vecino", "vecino vecina compadre", "pasos"),
    # especiales
    "hormigas":       ("hormigas (marchan, conquistan, planeta, monton, cargan, bascula o suben)", "hormiga hormigas", "pasos"),
    "ticket":         ("el ticket La cuenta del Tepalcate que se imprime", "ticket cuenta final total", "caja"),
    "cochi":          ("Tepalcate hablando (no cuenta como toma literal)", "cochi tepalcate yo", ""),
}
INVITADOS = ("vendedor", "cobrador", "tia", "mama", "vecino")
PARTES_COCHI = ("pezuna", "ojos", "ranura", "lagrima")
GRANDES = ("television", "refrigerador", "lavadora", "colchon", "moto", "puerta", "monton_recibos", "monton_monedas", "monton_cajas")
# De qué trata el video: palabras del ticket o del título → la cosa que se tiene que ver
TEMAS = (("television", "tele teles television televisor pantalla pantallas"), ("refrigerador", "refri refrigerador nevera"), ("lavadora", "lavadora lavadoras"),
         ("colchon", "colchon colchones cama"), ("moto", "moto motos motocicleta"), ("laptop", "laptop computadora compu"),
         ("celular", "celular celulares telefono iphone"), ("tarjeta", "tarjeta tarjetas"),
         ("billetes", "prestamo prestamos aguinaldo dinero efectivo tanda empeno deuda deudas"))
CON_LETRAS = ("recibo", "etiqueta", "laptop", "celular", "reloj")         # en 2D, las cosas que llevan algo que leer
TEMA_MINIMO = 4                   # en cuántas tomas sale, por lo menos, el objeto del tema
PALABRAS_EMOCION = ("miedo", "terror", "susto", "asust", "espant", "coraje", "enoj", "rabia", "nocreia", "podiacreer",
                    "creerlo", "alma", "helad", "llor", "triste", "panico", "nervio", "tembl", "horror", "sorpre", "shock",
                    "corazon", "angustia", "verguenza")
LUZ_DE_PARTE = {"gancho": "dia", "regla": "dia", "amenaza": "tension", "misterio": "calida_recuerdo", "detonante": "noche",
                "escalada": "tension", "revelacion": "revelacion", "regreso": "calida_recuerdo", "final": "noche", "firma": "dia"}


def normal(t):
    t = unicodedata.normalize("NFD", str(t).lower())
    return re.sub(r"[^a-z0-9ñ ]", "", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


def lista_para_guionista():
    return "\n".join(f'  - "{k}": {v[0]}' for k, v in BIBLIOTECA.items())


def reconocer(cosa, muestra):
    """Devuelve (cosa de la biblioteca, nota) para lo que pidió el guion. Nunca deja la toma vacía."""
    c = normal(str(cosa).replace("_", " ")).replace(" ", "_")
    if c in BIBLIOTECA:
        return c, ""
    texto = normal(f"{cosa} {muestra}")
    palabras = texto.split()
    mejor, puntos = None, 0
    for k, (_, claves, _) in BIBLIOTECA.items():
        if k == "cochi":
            continue
        p = sum(2 if w in claves.split() else 0 for w in palabras)
        p += sum(1 for w in palabras for cl in claves.split() if len(w) > 4 and (w.startswith(cl[:5]) or cl.startswith(w[:5])))
        if "monton" in texto or "pila" in texto or "torre" in texto:
            p += 3 if k.startswith("monton") else 0
        if p > puntos:
            mejor, puntos = k, p
    if mejor:
        return mejor, (f'"{cosa or muestra}" no existe en la biblioteca: usé "{mejor}"' if cosa else "")
    cerca = difflib.get_close_matches(c, list(BIBLIOTECA), n=1, cutoff=0.3)
    if cerca:
        return cerca[0], f'"{cosa or muestra}" no existe: usé "{cerca[0]}"'
    return "recibo", f'"{cosa or muestra}" no existe: usé "recibo"'


def objeto_del_tema(guion):
    """La cosa de la que trata el video (un colchón, una moto...), o None si no es una cosa de la biblioteca."""
    if guion.get("formato") == "curiosidad":
        return None
    for t in ((guion.get("ticket") or {}).get("concepto"), guion.get("titulo"), guion.get("tema")):
        ws = normal(t or "").split()
        for w in ws:
            for cosa, claves in TEMAS:
                if w in claves.split():
                    return cosa
    return None


def _nombra(texto, tema):
    claves = dict(TEMAS)[tema].split()
    return any(w in claves for w in normal(texto).split())


def _ensenar_tema(guion, tema):
    """El objeto del tema sale en el gancho, cuando se nombra y en al menos TEMA_MINIMO tomas:
    ocupa el lugar de tomas donde solo se veía a Tepalcate hablando."""
    notas = []
    esc = [e for e in guion["escenas"] if e.get("bloque") not in ("ticket", "firma")]
    veces = lambda: sum(1 for e in esc for t in e["tomas"] if t["cosa"] == tema)

    def poner(e, t):
        t.update(cosa=tema, muestra=f"{BIBLIOTECA[tema][0]}, de lo que trata el video", plano="detalle" if t["plano"] == "primer_plano" else t["plano"])
        t.pop("texto", None)
        notas.append(f'"{e["texto"][:40]}...": puse {tema} en la toma, porque es de lo que trata el video')

    def libre(e):
        return next((t for t in reversed(e["tomas"]) if t["cosa"] == "cochi" and not t.get("auto_emocion")), None)

    if esc and not any(t["cosa"] == tema for t in esc[0]["tomas"]):
        poner(esc[0], libre(esc[0]) or esc[0]["tomas"][0])
    for e in esc[1:]:
        if _nombra(e["texto"], tema) and not any(t["cosa"] == tema for t in e["tomas"]) and libre(e):
            poner(e, libre(e))
    while veces() < TEMA_MINIMO:              # lo más lejos posible de donde ya salió
        con = [i for i, e in enumerate(esc) if any(t["cosa"] == tema for t in e["tomas"])]
        ops = [i for i, e in enumerate(esc) if i not in con and libre(e)]
        if not ops:
            break
        i = max(ops, key=lambda j: min((abs(j - c) for c in con), default=0))
        poner(esc[i], libre(esc[i]))
    return notas


def _palabra_inicio(texto, palabra, minimo):
    ws = [normal(w) for w in texto.split()]
    objetivo = normal(palabra)
    for i in range(minimo, len(ws)):
        if objetivo and (ws[i] == objetivo or (len(objetivo) > 3 and ws[i].startswith(objetivo[:4]))):
            return i
    return None


def dirigir_tomas(guion):
    """Completa la lista de tomas de cada frase. Devuelve las notas de lo que cambió."""
    notas = []
    ultimo_plano = None
    for i, e in enumerate(guion["escenas"]):
        parte = e.get("parte") or {"gancho": "gancho", "ticket": "revelacion", "firma": "firma", "remate": "final"}.get(e.get("bloque"), "escalada")
        e["parte"] = parte
        tomas = e.get("tomas") or []
        if not tomas:          # guion viejo: una toma con lo que la escena ya traía
            cosa = e.get("invitado") or ("ticket" if e.get("bloque") == "ticket" else "") or (
                "hormigas" if e.get("hormigas") else "") or ("television" if e.get("objeto") == "pantalla" else "") or (
                "monedas" if "monedas" in str(e.get("objeto")) else "") or ("billetes" if e.get("objeto") == "billetes_salen" else "")
            tomas = [{"palabra": e["texto"].split()[0], "cosa": cosa or "cochi", "muestra": e.get("letrero", "")}]
        nuevas, minimo = [], 0
        for k, tk in enumerate(tomas):
            tk = dict(tk)
            idx = 0 if k == 0 else _palabra_inicio(e["texto"], tk.get("palabra", ""), minimo + 1)
            if idx is None:
                notas.append(f'frase {i + 1}: no encontré la palabra "{tk.get("palabra")}"; la toma empieza repartida')
                idx = min(len(e["texto"].split()) - 1, minimo + max(1, len(e["texto"].split()) // (len(tomas) + 1)))
            minimo = idx
            tk["i_palabra"] = idx
            cosa, nota = reconocer(tk.get("cosa", ""), tk.get("muestra", ""))
            if nota:
                notas.append(f"frase {i + 1}: {nota}")
                tk["sustituida"] = True
            tk["cosa"] = cosa
            if cosa == "hormigas" and not tk.get("hormigas"):
                m = normal(tk.get("muestra", ""))
                tk["hormigas"] = next((x for x in ("conquistan", "planeta", "monton", "cargan", "bascula", "suben") if x[:5] in m), e.get("hormigas") or "marchan")
            if tk.get("plano") == "primer_plano" and cosa not in ("cochi", "ojos", "lagrima") + INVITADOS:
                tk["plano"] = "detalle"          # de cerca se ve la cosa, no la cara
            if tk.get("plano") not in PLANOS:
                tk["plano"] = ("detalle" if cosa not in ("cochi",) + INVITADOS + GRANDES else "medio")
            if tk.get("camara") not in CAMARAS:
                tk["camara"] = CAMARAS[(i + k) % 5]
            if tk.get("emocion") not in EMOCIONES:
                tk["emocion"] = e.get("expresion", "desconfiado")
            if tk.get("luz") not in LUCES:
                tk["luz"] = LUZ_DE_PARTE.get(parte, "dia")
            if i == 0 and k == 0 and cosa == "cochi" and tk["plano"] not in ("primer_plano", "detalle", "al_ras", "desde_arriba"):
                tk["plano"] = "primer_plano"     # el video abre con algo que llame la atención
            nuevas.append(tk)
        # palabras de emoción: primer plano de la cara justo en esa palabra
        ws = [normal(w) for w in e["texto"].split()]
        pegado = normal(e["texto"]).replace(" ", "")
        for j, w in enumerate(ws):
            frase2 = "".join(ws[j:j + 3])
            if any(w.startswith(p) or frase2.startswith(p) for p in PALABRAS_EMOCION) or ("nolopodia" in pegado and w == "no" and "".join(ws[j:j+4]).startswith("nolopodia")):
                dentro = [t for t in nuevas if t["i_palabra"] <= j]
                t = dentro[-1] if dentro else nuevas[0]
                if t["plano"] != "primer_plano":
                    emo = "susto" if any(w.startswith(p) for p in ("miedo", "terror", "susto", "asust", "espant", "panico", "horror", "tembl")) \
                        else "enojo" if any(w.startswith(p) for p in ("coraje", "enoj", "rabia")) else "shock"
                    nueva = {"palabra": e["texto"].split()[j], "i_palabra": j, "cosa": "cochi", "plano": "primer_plano",
                             "muestra": f"cara de Tepalcate ({emo})", "camara": "temblor" if emo == "susto" else "acercar",
                             "emocion": emo, "luz": t["luz"], "auto_emocion": True}
                    if t["i_palabra"] == j:
                        nuevas[nuevas.index(t)] = {**t, **{x: nueva[x] for x in ("plano", "camara", "emocion")}, "auto_emocion": True}
                    else:
                        nuevas.append(nueva)
                        nuevas.sort(key=lambda x: x["i_palabra"])
        if e.get("bloque") == "ticket" and guion.get("ticket"):          # la revelación es el ticket: se ve completo hasta el final
            for k, t in enumerate(nuevas):
                if not t.get("auto_emocion"):
                    t.update(cosa="ticket", plano="medio" if k % 2 == 0 else "detalle", camara="quieta" if k % 2 else "acercar")
                    t.pop("texto", None)
        e["tomas"] = nuevas
    tema = objeto_del_tema(guion)
    if tema:
        notas += _ensenar_tema(guion, tema)
    # regreso: la historia vuelve a la imagen del gancho, con el mismo encuadre
    esc = guion["escenas"]
    reg = next((e for e in esc if e.get("parte") == "regreso"), None)
    if reg and esc[0].get("tomas"):
        g0 = esc[0]["tomas"][0]
        if not any(t["cosa"] == g0["cosa"] and t["plano"] == g0["plano"] for t in reg["tomas"]):
            reg["tomas"][0] = {**reg["tomas"][0], "cosa": g0["cosa"], "plano": g0["plano"], "regreso": True}
            notas.append("regreso: la primera toma del regreso repite el encuadre del gancho")
    # nunca el mismo plano dos veces seguidas
    todas = [t for e in guion["escenas"] for t in e["tomas"]]
    for a, b in zip(todas, todas[1:]):
        if b["plano"] == a["plano"]:
            if (b.get("auto_emocion") and a["plano"] == "primer_plano") or b.get("regreso"):
                a["plano"] = "medio" if a["cosa"] in ("cochi",) + INVITADOS and a["plano"] != "medio" else "detalle" if a["plano"] != "detalle" else "general"
            else:
                alterna = {"primer_plano": "medio", "medio": "detalle", "detalle": "medio", "general": "medio",
                           "desde_arriba": "medio", "al_ras": "medio", "hombro": "detalle", "desde_atras": "medio"}
                b["plano"] = alterna[b["plano"]]
    return notas


def _las_que_caben(planas, escenas, tope):
    """Si el guion pide más tomas de las que caben con holgura, quita primero las que menos enseñan
    (Tepalcate solo hablando, algo que se repite en la misma frase). Así las que quedan se ven completas."""
    planas = list(planas)
    tema = escenas[0].get("tema")

    def valor(j):
        t = planas[j]
        hermanas = [x for x in planas if x["escena"] == t["escena"]]
        if len(hermanas) < 2 or t.get("auto_emocion") or t.get("regreso") or j == 0:
            return None                              # cada frase conserva al menos una
        v = 0 if t["cosa"] == "cochi" else 4 if t["cosa"] == tema else 2
        if sum(x["cosa"] == t["cosa"] for x in hermanas) > 1:
            v -= 1
        if t["cosa"] != "cochi" and any(w in BIBLIOTECA[t["cosa"]][1].split() for w in normal(escenas[t["escena"]]["texto"]).split()):
            v += 1                                   # la frase la nombra
        return v - 0.5 * (len(hermanas) - 2)
    while len(planas) > tope:
        vals = [(valor(j), j) for j in range(len(planas))]
        vals = [x for x in vals if x[0] is not None]
        if not vals:
            break
        minimo = min(v for v, _ in vals)
        iguales = [j for v, j in vals if v == minimo]
        j = iguales[len(iguales) // 2]
        if j + 1 < len(planas) and (planas[j - 1]["escena"] != planas[j]["escena"]):
            planas[j + 1]["ini"] = planas[j]["ini"]  # era la primera de su frase
        planas.pop(j)
    return planas


def cronometrar(escenas, linea, ajustes):
    """Pone inicio y fin a cada toma con los tiempos de la voz y ajusta su duración:
    junta las muy cortas, parte las muy largas y cuida el número de tomas."""
    c = ajustes.get("tomas", {})
    dmin, dmax = float(c.get("duracion_min", 1.2)), float(c.get("duracion_max", 2.2))
    tope = float(c.get("duracion_tope", 3.0))
    tmin, tmax = int(c.get("minimas", 45)), int(c.get("maximas", 70))
    planas = []
    for i, e in enumerate(escenas):
        ws = linea[i]["palabras"]
        for k, tk in enumerate(e["tomas"]):
            ini = e["ini"] if k == 0 else ws[min(tk["i_palabra"], len(ws) - 1)]["inicio"]
            planas.append({**tk, "escena": i, "ini": ini})
    planas = _las_que_caben(planas, escenas, max(tmin + 1, min(tmax, int(escenas[-1]["fin"] / 1.18))))
    # repartir: cada toma empieza lo más cerca posible de su palabra, pero dura al menos lo mínimo
    total = escenas[-1]["fin"]
    if len(planas) > 1:
        gap = min(1.0, dmin, 0.97 * total / len(planas))      # 1 s mínimo: la toma no se aleja de su palabra
        planas.sort(key=lambda t: t["ini"])
        ys = [t["ini"] - k * gap for k, t in enumerate(planas)]
        bloques = []                                  # regresión isotónica (PAVA): sin empalmes y con el mínimo movimiento
        for y in ys:
            bloques.append([y, 1])
            while len(bloques) > 1 and bloques[-2][0] > bloques[-1][0]:
                b = bloques.pop()
                a = bloques[-1]
                a[0] = (a[0] * a[1] + b[0] * b[1]) / (a[1] + b[1])
                a[1] += b[1]
        xs = [m for m, n in bloques for _ in range(n)]
        for k, t in enumerate(planas):
            t["ini"] = max(0.0, min(xs[k] + k * gap, total - (len(planas) - k) * gap))
        planas[0]["ini"] = 0.0
        for k in range(1, len(planas)):
            planas[k]["ini"] = max(planas[k]["ini"], planas[k - 1]["ini"] + gap)
    for k, t in enumerate(planas):
        t["fin"] = planas[k + 1]["ini"] if k + 1 < len(planas) else total
    dur = lambda t: t["fin"] - t["ini"]
    # juntar las muy cortas con su vecina de la misma frase (o la anterior)
    k = 0
    while k < len(planas):
        t = planas[k]
        if dur(t) < 1.0 - 1e-6 and len(planas) > 1:
            if k > 0 and (planas[k - 1]["escena"] == t["escena"] or k + 1 >= len(planas) or planas[k + 1]["escena"] != t["escena"]):
                if t.get("auto_emocion"):       # la cara de emoción se queda; se come el final de la anterior
                    planas[k - 1]["fin"] = t["ini"] = max(planas[k - 1]["ini"] + 1.0, t["fin"] - 1.0)
                    if dur(planas[k - 1]) >= 1.0:
                        k += 1
                        continue
                planas[k - 1]["fin"] = t["fin"]
                planas.pop(k)
                continue
            elif k + 1 < len(planas):
                planas[k + 1]["ini"] = t["ini"]
                planas.pop(k)
                continue
        k += 1
    # partir las largas: la segunda mitad es otra toma del mismo momento con otro plano
    reaccion = {"detalle": "primer_plano", "medio": "detalle", "primer_plano": "medio", "general": "medio",
                "desde_arriba": "al_ras", "al_ras": "medio", "hombro": "primer_plano", "desde_atras": "medio"}
    def partir(k):
        t = planas[k]
        mitad = t["ini"] + dur(t) / 2
        otro = {**t, "ini": mitad, "plano": reaccion[t["plano"]], "camara": "acercar" if t["camara"] != "acercar" else "alejar",
                "partida": True}
        if otro["plano"] == "primer_plano":
            otro["cosa_fondo"] = t["cosa"]
        t["fin"] = mitad
        planas.insert(k + 1, otro)
    k = 0
    while k < len(planas):
        if dur(planas[k]) > dmax + 0.4 and dur(planas[k]) / 2 >= dmin - 0.1:
            partir(k)
            continue
        k += 1
    while len(planas) < tmin:
        larga = max(range(len(planas)), key=lambda j: dur(planas[j]))
        if dur(planas[larga]) / 2 < 1.0:
            break
        partir(larga)
    while len(planas) > tmax:
        corta = min(range(1, len(planas)), key=lambda j: dur(planas[j]) + dur(planas[j - 1]))
        planas[corta - 1]["fin"] = planas[corta]["fin"]
        planas.pop(corta)
    for a, b in zip(planas, planas[1:]):     # al partir pudo quedar un plano repetido
        if a["plano"] == b["plano"]:
            if b.get("regreso") or False:
                a["plano"] = reaccion[a["plano"]] if reaccion[a["plano"]] != b["plano"] else "general"
            else:
                b["plano"] = reaccion[b["plano"]] if reaccion[b["plano"]] != a["plano"] else "general"
    for k, t in enumerate(planas):
        t["n"] = k
    return planas


# Código de color de las cifras: (color del número, color del cartel)
COLOR_CIFRA = {
    "rojo": ((200, 40, 40), (255, 250, 235)),      # dinero que se va
    "verde": ((25, 140, 60), (255, 250, 235)),     # ahorro, pago de contado
    "azul": ((30, 100, 200), (255, 250, 235)),     # precio normal
    "amarillo": ((40, 30, 25), (255, 214, 40)),    # cifra clave
}


def brazos_en_toma(tk, brazos):
    """De cerca, las manos no se ponen delante de los ojos: ahí la cara es lo que cuenta la emoción."""
    if brazos in ("tapar_ojos", "pensar") and (tk["plano"] not in ("general", "al_ras", "desde_atras") or tk["cosa"] in ("ojos", "lagrima")):
        return "arriba" if brazos == "tapar_ojos" and tk["plano"] not in ("primer_plano", "detalle") else "abajo"
    return brazos


def color_cifra(e, final=True):
    """Color de una cifra: el que pidió el guion, o por regla según la parte de la historia."""
    if not final:
        return "negro"
    c = (e.get("color") or "").lower()
    if c in COLOR_CIFRA:
        return c
    return {"revelacion": "amarillo"}.get(e.get("parte"), "rojo")


def es_emocion(palabra):
    w = normal(palabra)
    return any(w.startswith(p) for p in PALABRAS_EMOCION)
