"""Obrero de texto: arma los subtítulos sincronizados con la voz (formato ASS).

Estilo de cuento viral: de 1 a 3 palabras por línea, blancas con contorno negro grueso, y en cada
línea a lo más una palabra clave en color según el código de la fábrica:
rojo = dinero que se va, verde = dinero que se queda, amarillo = la cifra clave, azul = precio normal,
naranja = susto, morado = misterio. Puntos suspensivos cuando la voz hace pausa."""
import re, unicodedata
from . import comedia, encuadre

COLORES = {"rojo": "#FF3B30", "verde": "#34C759", "amarillo": "#FFD21E", "azul": "#3FA9FF", "naranja": "#FF9500", "morado": "#B36BFF"}
AUTO = [("rojo", ("interes", "abono", "deuda", "debe", "debia", "pag", "cobr", "vencid", "recargo", "multa", "intereses", "doble", "perd")),
        ("verde", ("ahorr", "contado", "guard", "gan", "libre")),
        ("azul", ("precio", "cuesta", "costaba", "etiqueta")),
        ("naranja", ("miedo", "terror", "susto", "asust", "espant", "panico")),
        ("morado", ("secreto", "nunca", "misterio", "raro", "nadie", "siempre", "callada"))]
NUMEROS = ("uno dos tres cuatro cinco seis siete ocho nueve diez once doce veinte treinta cuarenta cincuenta sesenta setenta "
           "ochenta noventa cien ciento doscientos trescientos cuatrocientos quinientos mil millon millones").split()


def _n(t):
    t = unicodedata.normalize("NFD", t.lower())
    return re.sub(r"[^a-z0-9ñ]", "", "".join(c for c in t if unicodedata.category(c) != "Mn"))


def color_auto(palabra):
    w = _n(palabra)
    if not w:
        return None
    if w[0].isdigit() or w in NUMEROS:
        return "amarillo"
    for color, raices in AUTO:
        if any(w.startswith(r) for r in raices):
            return color
    return None


PAUSA_LARGA, SE_QUEDA = 1.2, 0.35      # segundos


def lineas(linea, escenas=None, max_palabras=3, pausa=0.3):
    """Parte la narración en líneas de 1 a 3 palabras y elige la palabra clave de cada una."""
    out = []
    for i, esc in enumerate(linea):
        ws = esc["palabras"]
        claves = {_n(k): v for k, v in ((escenas[i].get("claves") or {}).items() if escenas else [])}
        grupo = []
        for k, w in enumerate(ws):
            grupo.append(w)
            fin_frase = w["texto"][-1] in ".,:;?!…"
            sig = ws[k + 1]["inicio"] if k + 1 < len(ws) else None
            hueco = (sig - w["fin"]) if sig is not None else 0
            faltan = next((j for j, x in enumerate(ws[k:]) if x["texto"][-1] in ".,:;?!…"), len(ws) - 1 - k)      # palabras para acabar la frase
            parejo = max_palabras == 3 and len(grupo) == 2 and faltan == 2      # cuatro palabras van de dos en dos: la última sola casi no se ve
            if len(grupo) >= max_palabras or parejo or fin_frase or hueco > pausa or k + 1 == len(ws) or (len(grupo) == 2 and len(w["texto"]) > 7):
                txts = [g["texto"] for g in grupo]
                if hueco > pausa and not fin_frase:
                    txts[-1] = txts[-1] + "..."
                clave, color = None, None
                for j, g in enumerate(grupo):
                    c = claves.get(_n(g["texto"]))
                    if c in COLORES:
                        clave, color = j, c
                        break
                if clave is None:
                    for j, g in enumerate(grupo):
                        c = color_auto(g["texto"])
                        if c:
                            clave, color = j, c
                            break
                fin = sig if sig is not None else esc["fin"] - 0.06      # se quita antes de que hable el otro
                if fin - w["fin"] > PAUSA_LARGA and not (i + 1 == len(linea) and sig is None):      # hay un pleito o un chiste mudo: no se queda encima
                    fin = max(w["fin"], grupo[0]["inicio"] + 0.6) + SE_QUEDA
                out.append({"inicio": grupo[0]["inicio"], "fin": max(fin, grupo[0]["inicio"] + 0.08), "palabras": txts,
                            "clave": clave, "color": color, "escena": i})
                grupo = []
    # al menos una palabra clave cada 2 líneas: si faltan, se marca la palabra más larga en amarillo
    for a, b in zip(out[::2], out[1::2]):
        if a["clave"] is None and b["clave"] is None:
            j = max(range(len(b["palabras"])), key=lambda x: len(b["palabras"][x]))
            b["clave"], b["color"] = j, "amarillo"
    if len(out) % 2 and out and out[-1]["clave"] is None and (len(out) < 2 or out[-2]["clave"] is None):
        out[-1]["clave"], out[-1]["color"] = 0, "amarillo"
    return out



def _ass_color(hexa):
    h = hexa.lstrip("#")
    return f"&H00{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def _t(s):
    s = max(0, s)
    return f"{int(s // 3600)}:{int(s % 3600 // 60):02d}:{s % 60:05.2f}"


def tarjetas(linea, por_tarjeta=1, mayusculas=False):
    out = []
    for esc in linea:
        ws = esc["palabras"]
        for k in range(0, len(ws), por_tarjeta):
            grupo = ws[k:k + por_tarjeta]
            sig = ws[k + por_tarjeta]["inicio"] if k + por_tarjeta < len(ws) else esc["fin"]
            txt = " ".join(w["texto"] for w in grupo)
            out.append({"inicio": grupo[0]["inicio"], "fin": max(sig, grupo[0]["inicio"] + 0.08),
                        "texto": txt.upper() if mayusculas else txt})
    return out


def escribir_ass(linea, ajustes, destino, escenas=None, cards=None):
    """Con "cards" vuelve a escribir las mismas tarjetas, ya con la altura que eligió el encuadre."""
    s = ajustes["subtitulos"]
    colores = {**COLORES, **{k: v for k, v in (ajustes.get("colores") or {}).items() if str(v).startswith("#")}}
    cab = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Tepalcate,Fredoka Fabrica,{s['tamano']},{_ass_color(s.get('color', '#FFFFFF'))},&H000000FF,{_ass_color(s['color_contorno'])},&H96000000,-1,0,0,0,100,100,0,0,1,{s.get('grosor_contorno', 10)},4,5,40,40,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    cards = cards or lineas(linea, escenas, int(s.get("palabras_por_tarjeta", 3)))
    filas = []
    base = _ass_color(s.get("color", "#FFFFFF"))
    normal = base
    for c in cards:
        habla = comedia.quien(escenas[c["escena"]]) if escenas else "tepalcate"
        base = _ass_color(comedia.COLOR_VOZ[habla]) if habla in comedia.COLOR_VOZ else normal      # se sabe quién habla por el color
        partes = [f"{{\\c{base}&}}"] if base != normal else []
        for j, w in enumerate(c["palabras"]):
            w = w.upper() if s.get("mayusculas") else w
            if j == c["clave"]:
                partes.append(f"{{\\c{_ass_color(colores[c['color']])}&}}{w}{{\\c{base}&}}")
            else:
                partes.append(w)
        c["texto"] = " ".join(c["palabras"]).replace("...", "")
        y = int(1920 * c.get("altura", float(s["altura"])))
        k = encuadre.escala_sub(" ".join(c["palabras"]), ajustes)       # si no cabe a lo ancho, se hace más chico
        a, b, z = int(70 * k), int(108 * k), int(100 * k)
        filas.append(f"Dialogue: 0,{_t(c['inicio'])},{_t(c['fin'])},Tepalcate,,0,0,0,,"
                     f"{{\\pos(540,{y})\\fscx{a}\\fscy{a}\\t(0,70,\\fscx{b}\\fscy{b})\\t(70,130,\\fscx{z}\\fscy{z})}}" + (partes.pop(0) if partes and base != normal else "") + " ".join(partes))
    open(destino, "w", encoding="utf-8").write(cab + "\n".join(filas) + "\n")
    return cards
