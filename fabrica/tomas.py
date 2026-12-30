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
    "estufa":         ("estufa con horno", "estufa horno parrilla quemador quemadores cocinar", "golpe"),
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
    "abuela":         ("la abuela de Tepalcate", "abuela abuelita", "pasos"),
    "terco":          ("don Terco, el cliente", "terco cliente", "pasos"),
    # cosas de la mamá
    "panza":          ("cuarto en renta adentro de la panza", "panza vientre embarazo", "pop"),
    "chancla":        ("chancla voladora", "chancla chanclazo chanclazos", "golpe"),
    "cuentota":       ("la cuenta larguísima que se desenrolla", "cuentota lista", "papel"),
    "vecino":         ("el vecino", "vecino vecina compadre", "pasos"),
    # especiales
    "hormigas":       ("hormigas (marchan, conquistan, planeta, monton, cargan, bascula o suben)", "hormiga hormigas", "pasos"),
    "ticket":         ("el ticket La cuenta del Tepalcate que se imprime", "ticket cuenta final total", "caja"),
    "cochi":          ("Tepalcate hablando (no cuenta como toma literal)", "cochi tepalcate yo", ""),
}
INVITADOS = ("vendedor", "cobrador", "tia", "mama", "abuela", "vecino", "terco")
PARTES_COCHI = ("pezuna", "ojos", "ranura", "lagrima")
GRANDES = ("television", "refrigerador", "lavadora", "estufa", "colchon", "moto", "puerta", "monton_recibos", "monton_monedas", "monton_cajas")
# De qué trata el video: palabras del ticket o del título → la cosa que se tiene que ver
TEMAS = (("television", "tele teles television televisor pantalla pantallas"), ("refrigerador", "refri refrigerador nevera"), ("lavadora", "lavadora lavadoras"), ("estufa", "estufa estufas"),
         ("colchon", "colchon colchones cama"), ("moto", "moto motos motocicleta"), ("laptop", "laptop computadora compu"),
         ("celular", "celular celulares telefono iphone"), ("tarjeta", "tarjeta tarjetas"),
         ("billetes", "prestamo prestamos aguinaldo dinero efectivo tanda empeno deuda deudas"))
# Productos que se venden en abonos y que el motor todavía no sabe dibujar: enseñar otra cosa en su lugar confunde (regla 59)
SIN_DIBUJO = ("microondas licuadora sala sillon comedor ropero closet bici bicicleta consola videojuego videojuegos audifonos bocina tenis zapatos "
              "carro coche auto camioneta clima minisplit ventilador plancha aspiradora boiler calentador tinaco freidora cafetera anillo joya").split()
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


def producto_sin_dibujo(guion):
    """El producto del ticket, si es de los que el motor no sabe dibujar; si no, None."""
    if objeto_del_tema(guion):
        return None
    return next((w for w in normal((guion.get("ticket") or {}).get("concepto") or "").split() if w in SIN_DIBUJO), None)


def productos():
    return ", ".join(c for c, _ in TEMAS if c not in ("tarjeta", "billetes"))


def _nombra(texto, tema):
    claves = dict(TEMAS)[tema].split()
    return any(w in claves for w in normal(texto).split())


def habla_de(texto, tema):
    """¿La frase nombra la cosa, o habla de llevársela o cargarla?"""
    return _nombra(texto, tema) or any(w.startswith(("llev", "carg", "compr")) for w in normal(texto).split())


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
    while veces() < (3 if guion.get("corta") else TEMA_MINIMO):              # lo más lejos posible de donde ya salió
        con = [i for i, e in enumerate(esc) if any(t["cosa"] == tema for t in e["tomas"])]
        ops = [i for i, e in enumerate(esc) if i not in con and libre(e)]
        if not ops:
            break
        i = max(ops, key=lambda j: min((abs(j - c) for c in con), default=0))
        poner(esc[i], libre(esc[i]))
    return notas


def _pide_otra_cosa(cosa, muestra, tema):
    """La muestra manda: "lavadora con moño" no es una etiqueta suelta y "presionando las teclas" no es pagar."""
    m = normal(muestra)
    if cosa == "etiqueta" and tema and _nombra(m, tema) and not any(w in m for w in ("precio", "cartel", "etiqueta", "letrero")):
        return tema
    if cosa == "pezuna" and any(w in m for w in ("tecla", "calcul", "boton", "sumando")):
        return "calculadora"
    return cosa


def _monto(e):
    """La cantidad de dinero que enseña la escena, con su signo, o ""."""
    if e.get("contador"):
        return f"${float(e['contador'].get('hasta', 0)):,.0f}"
    m = re.search(r"\$[\d,]+", str(e.get("cifra") or ""))
    return m.group(0) if m else ""


def _rotular(guion):
    """Las cosas que llevan algo escrito dicen algo: el precio de la escena, el resultado de la cuenta, el mes."""
    esc, ticket = guion["escenas"], guion.get("ticket") or {}
    total = f"${ticket['abonos']:,.0f}" if ticket.get("abonos") else ""
    dicho = False                                    # el total no se adelanta antes de que lo diga la voz
    for i, e in enumerate(esc):
        monto, cuenta = _monto(e), str(e.get("cuenta") or "")
        dicho = dicho or bool(total) and (monto == total or total.strip("$") in cuenta or e.get("bloque") == "ticket")
        for t in e["tomas"]:
            pide = normal(f"{t.get('muestra', '')} {e['texto']}")
            if t["cosa"] == "recibo" and any(w in pide for w in ("cancelad", "liquidad", "saldad", "pagado")):
                t["sello"] = "PAGADO"
            if t.get("texto"):
                continue
            if t["cosa"] == "etiqueta":
                t["texto"] = monto or "OFERTA"
            elif t["cosa"] == "recibo" and (monto or dicho):
                t["texto"] = monto or total
            elif t["cosa"] == "calculadora":
                cerca = next((str(x["cuenta"]) for x in esc[i:i + 3] if x.get("cuenta")), "")
                t["texto"] = (cuenta.split("=")[-1] if cuenta else cerca.split("=")[0]).strip() or monto
            elif t["cosa"] == "calendario":          # "20 semanas"; si la frase no dice cuántas, sale el mes con días tachados
                m = re.search(r"(\d+) (semanas?|quincenas?|mes(?:es)?)\b", str(e.get("cifra") or "").lower())
                if m:
                    t["texto"] = m.group(0)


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
    tema = objeto_del_tema(guion)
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
            tk["cosa"] = cosa = _pide_otra_cosa(cosa, tk.get("muestra", ""), tema)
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
        for j, w in enumerate([] if guion.get("formato") == "comedia" else ws):      # en la comedia la cara la decide el guion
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
    if tema:
        notas += _ensenar_tema(guion, tema)
    if tema == "television" and any(e.get("invitado") in ("mama", "abuela", "terco") for e in guion["escenas"]):      # en la sala de la familia, la tele es la suya
        for t in (t for e in guion["escenas"] for t in e["tomas"] if t["cosa"] == "television"):
            t.setdefault("teles", 1)
    # regreso: la historia vuelve a la imagen del gancho, con el mismo encuadre
    esc = guion["escenas"]
    reg = next((e for e in esc if e.get("parte") == "regreso"), None)
    if reg and esc[0].get("tomas"):
        g0 = esc[0]["tomas"][0]
        igual = next((t for t in reg["tomas"] if t["cosa"] == g0["cosa"] and t["plano"] == g0["plano"]), None)
        if igual:
            igual["regreso"] = True              # esta toma no se quita ni cambia de plano
        else:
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
    _rotular(guion)
    return notas


def _las_que_caben(planas, escenas, tope):
    """Si el guion pide más tomas de las que caben (en todo el video o en una sola frase), quita primero las que menos enseñan
    (Tepalcate solo hablando, algo que se repite en la misma frase). Así las que quedan se ven completas."""
    planas = list(planas)
    tema = escenas[0].get("tema")

    def valor(j):
        t = planas[j]
        hermanas = [x for x in planas if x["escena"] == t["escena"]]
        if len(hermanas) < 2 or t.get("auto_emocion") or t.get("regreso") or j in (0, len(planas) - 1):
            return None                              # cada frase conserva al menos una; la primera y la despedida no se tocan
        v = 0 if t["cosa"] == "cochi" else 4 if t["cosa"] == tema else 2
        if sum(x["cosa"] == t["cosa"] for x in hermanas) > 1:
            v -= 1
        if t["cosa"] != "cochi" and any(w in BIBLIOTECA[t["cosa"]][1].split() for w in normal(escenas[t["escena"]]["texto"]).split()):
            v += 1                                   # la frase la nombra
        return v - 0.5 * (len(hermanas) - 2)
    while True:
        cuantas = {}
        for t in planas:
            cuantas[t["escena"]] = cuantas.get(t["escena"], 0) + 1
        llenas = {i for i, n in cuantas.items() if n > max(1, int(escenas[i]["fin"] - escenas[i]["ini"] + 0.02))}
        if not llenas and len(planas) <= tope:
            break
        vals = [(valor(j), j) for j in range(len(planas)) if not llenas or planas[j]["escena"] in llenas]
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
    sketch = any(e.get("habla") for e in escenas)
    if sketch:                                    # un chiste necesita tomas más largas
        tmin = int(c.get("minimas_comedia", 36))
    planas = _las_que_caben(planas, escenas, max(tmin + 1, min(tmax, int(escenas[-1]["fin"] / 1.18))))
    # repartir: cada toma empieza lo más cerca posible de su palabra, dura al menos lo mínimo y nunca se sale de su frase
    for i, e in enumerate(escenas):
        suyas = sorted((t for t in planas if t["escena"] == i), key=lambda t: t["ini"])
        n = len(suyas)
        gap = min(1.0, dmin, (e["fin"] - e["ini"]) / n)      # 1 s mínimo: la toma no se aleja de su palabra
        bloques = []                                  # regresión isotónica (PAVA): sin empalmes y con el mínimo movimiento
        for y in (t["ini"] - k * gap for k, t in enumerate(suyas)):
            bloques.append([y, 1])
            while len(bloques) > 1 and bloques[-2][0] > bloques[-1][0]:
                b = bloques.pop()
                a = bloques[-1]
                a[0] = (a[0] * a[1] + b[0] * b[1]) / (a[1] + b[1])
                a[1] += b[1]
        xs = [m for m, k in bloques for _ in range(k)]
        for k, t in enumerate(suyas):
            t["ini"] = e["ini"] if k == 0 else max(suyas[k - 1]["ini"] + gap, min(xs[k] + k * gap, e["fin"] - (n - k) * gap))
        for k, t in enumerate(suyas):
            t["fin"] = suyas[k + 1]["ini"] if k + 1 < n else e["fin"]
    dur = lambda t: t["fin"] - t["ini"]
    # partir las largas: la segunda mitad es otra toma del mismo momento con otro plano
    reaccion = {"detalle": "primer_plano", "medio": "detalle", "primer_plano": "medio", "general": "medio",
                "desde_arriba": "al_ras", "al_ras": "medio", "hombro": "primer_plano", "desde_atras": "medio"}
    def partir(k):
        t = planas[k]
        mitad = t["ini"] + dur(t) / 2
        otro = {**t, "ini": mitad, "plano": reaccion[t["plano"]], "camara": "acercar" if t["camara"] != "acercar" else "alejar",
                "partida": True}
        otro.pop("entra", None), otro.pop("cae", None)      # quien ya llegó no vuelve a entrar, y lo que ya cayó no vuelve a caer
        if otro["plano"] == "primer_plano":
            otro["cosa_fondo"] = t["cosa"]
        t["fin"] = mitad
        planas.insert(k + 1, otro)
    for i, e in enumerate(escenas):               # el silencio del gag tiene su propia toma
        ult = max((t for t in planas if t["escena"] == i), key=lambda t: t["ini"])
        corte = e["ini"] + e["t_gag"] if e.get("gag") in TOMA_DEL_GAG else 0
        if corte and e["fin"] - corte > 0.9:
            plano, camara, emo = TOMA_DEL_GAG[e["gag"]]
            nueva = {**ult, "cosa": "cochi", "plano": plano, "camara": camara, "emocion": emo, "ini": corte, "gag": e["gag"],
                     "muestra": f"gag: {e['gag']}"}
            nueva.pop("texto", None)
            nueva.update(e.get("gag_toma") or {})
            suyas = [t for t in planas if t["escena"] == i and (t["ini"] <= e["ini"] + 0.01 or t["ini"] < corte - 1.0)]      # la anterior alcanza a verse
            planas = [t for t in planas if t["escena"] != i or t in suyas]
            suyas[-1]["fin"] = corte
            if len(suyas) == 1 and dur(suyas[0]) < min(1.0, dmin):      # frase cortísima ("¿Mamá?"): se dice ya dentro de la toma del gag
                nueva.update(ini=suyas[0]["ini"], gag_desde=corte - suyas[0]["ini"])
                planas.remove(suyas[0])
            planas.append(nueva)
            planas.sort(key=lambda t: t["ini"])
    k = 0
    while k < len(planas):
        if not planas[k].get("gag") and dur(planas[k]) > dmax + (0.7 if sketch else 0.4) and dur(planas[k]) / 2 >= dmin - 0.1:
            partir(k)
            continue
        k += 1
    while len(planas) < tmin:
        larga = max(range(len(planas)), key=lambda j: 0 if planas[j].get("gag") else dur(planas[j]))
        if dur(planas[larga]) / 2 < 1.0:
            break
        partir(larga)
    while len(planas) > tmax:
        juntas = [j for j in range(1, len(planas)) if planas[j]["escena"] == planas[j - 1]["escena"]]
        if not juntas:
            break
        corta = min(juntas, key=lambda j: dur(planas[j]) + dur(planas[j - 1]))
        planas[corta - 1]["fin"] = planas[corta]["fin"]
        planas.pop(corta)
    for j in range(1, len(planas)):          # al quitar o partir pudo quedar un plano repetido
        a, b = planas[j - 1], planas[j]
        if a["plano"] != b["plano"]:
            continue
        k = j - 1 if b.get("gag") or b["cosa"] == "ojos" or b.get("regreso") or (b.get("auto_emocion") and not a.get("auto_emocion")) else j
        t = planas[k]
        vecinos = {planas[x]["plano"] for x in (k - 1, k + 1) if 0 <= x < len(planas)}
        cara = t["cosa"] in ("cochi", "ojos", "lagrima") + INVITADOS or t.get("partida")      # de una cosa no se hace primer plano: saldría la cara
        t["plano"] = next(p for p in (reaccion[t["plano"]], "medio", "detalle", "general", "al_ras") if p not in vecinos and (cara or p != "primer_plano"))
    for k, t in enumerate(planas):
        t["n"] = k
    return planas


# el gag que pasa en silencio: (plano, cámara, cara de Tepalcate)
TOMA_DEL_GAG = {"grillos": ("general", "quieta", "desconfiado"), "telenovela": ("primer_plano", "telenovela", "shock"),
                "desmayo": ("medio", "quieta", "shock"), "toquido": ("general", "quieta", "susto"), "polilla": ("medio", "quieta", "desconfiado"),
                "pleito": ("general", "quieta", "enojo"), "persecucion": ("general", "quieta", "enojo"), "camarazo": ("general", "quieta", "enojo"),
                "resbalon": ("general", "quieta", "satisfecho")}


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


def va_en(e, tl):
    """En qué número va el calendario de la escena: corre desde 1 hasta el que dice la frase."""
    a, b = e["t_cuenta"]
    k = max(0.0, min(1.0, (tl - a) / (b - a)))
    return max(1, round(1 + (int(e["calendario"]) - 1) * k * k * (3 - 2 * k)))


def de_que(e):
    """Lo que cuenta el calendario de la escena: semanas, quincenas o meses."""
    dice = (str(e.get("cifra") or "") + " " + e.get("texto", "")).lower()
    return "QUINCENA" if "quincena" in dice else "MES" if " mes" in dice and "semana" not in dice else "SEMANA"


def en_calculadora(e, tk, tl):
    """Lo que marca la calculadora: la operación, y el resultado cuando la cuenta de abajo termina de escribirse."""
    cuenta = str(e.get("cuenta") or "")
    if "=" in cuenta:
        return cuenta.split("=")[0 if tl < e["t_cuenta"][1] else -1].strip()
    return str(tk.get("texto") or "") if tk["cosa"] == "calculadora" else ""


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
