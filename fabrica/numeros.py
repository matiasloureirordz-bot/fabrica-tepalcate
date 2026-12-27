"""Números: lo que se ve en pantalla tiene que ser lo que dice la voz.

Lee los números escritos con letra ("cuatro mil pesos" → 4000) y los compara con la cifra,
el contador, la cuenta y el calendario de cada escena. Lo que se puede arreglar sin duda se
arregla solo; lo demás lo reporta el supervisor (estándar 54) para que el guion se reescriba.
"""
import re, unicodedata

UNIDADES = {"cero": 0, "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9,
            "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15, "dieciseis": 16, "diecisiete": 17,
            "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiun": 21, "veintiuno": 21, "veintiuna": 21, "veintidos": 22, "veintitres": 23,
            "veinticuatro": 24, "veinticinco": 25, "veintiseis": 26, "veintisiete": 27, "veintiocho": 28, "veintinueve": 29}
DECENAS = {"treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90}
CIENTOS = {"cien": 100, "ciento": 100, "quinientos": 500, "setecientos": 700, "novecientos": 900}
CIENTOS.update({f"{u}cientos": 100 * n for u, n in UNIDADES.items() if 2 <= n <= 9})
CIENTOS.update({k[:-2] + "as": v for k, v in list(CIENTOS.items()) if k.endswith("os")})
GRANDES = {"millon": 10 ** 6, "millones": 10 ** 6, "billon": 10 ** 12, "billones": 10 ** 12}
SUFIJOS = {"k": 10 ** 3, "m": 10 ** 6, "b": 10 ** 9, "q": 10 ** 15, "mil": 10 ** 3, **GRANDES}
TOLERANCIA = 0.02                 # "ocho mil novecientos" vale para $8,999


def en_letra(n):
    """4000 → "cuatro mil". Para comparar lo que oye un transcriptor, que escribe "4,000", con lo que dice el guion."""
    n = int(n)
    chicos = {v: k for k, v in reversed(UNIDADES.items())}
    if n < 30:
        return "uno" if n == 1 else chicos[n]
    if n < 100:
        d = next(k for k, v in DECENAS.items() if v == n - n % 10)
        return d + (f" y {en_letra(n % 10)}" if n % 10 else "")
    if n < 1000:
        c = "cien" if n == 100 else next(k for k, v in CIENTOS.items() if v == n - n % 100 and k != "cien")
        return c + (f" {en_letra(n % 100)}" if n % 100 else "")
    if n < 10 ** 6:
        return ("" if n < 2000 else en_letra(n // 1000) + " ") + "mil" + (f" {en_letra(n % 1000)}" if n % 1000 else "")
    return ("un millon" if n < 2 * 10 ** 6 else en_letra(n // 10 ** 6) + " millones") + (f" {en_letra(n % 10 ** 6)}" if n % 10 ** 6 else "")


def con_letra(texto):
    """Cambia los números escritos con dígitos por sus palabras."""
    return re.sub(r"\d{1,3}(?:,\d{3})+|\d{1,9}", lambda m: f" {en_letra(m.group(0).replace(',', ''))} ", str(texto))


def _palabras(t):
    t = unicodedata.normalize("NFD", str(t).lower())
    return re.findall(r"[a-zñ]+|\d[\d,]*(?:\.\d+)?", "".join(c for c in t if unicodedata.category(c) != "Mn"))


def dichos(texto):
    """Los números que dice una frase, en orden. No cuentan "Paso uno" ni un artículo suelto ("un", "una")."""
    partes = re.split(r"[;:.!?¿¡…]+(?!\d)|,(?!\d)", str(texto))         # "Paso uno: mil pesos" son dos números, no uno
    return [n for p in partes for n in _dichos(p)]


def _dichos(texto):
    ws, out, k = _palabras(texto), [], 0
    while k < len(ws):
        ini, total, grupo, hay, tipo = k, 0, 0, False, 9          # tipo: tamaño de lo último leído (los números van de mayor a menor)
        while k < len(ws):
            w = ws[k]
            if w[0].isdigit():
                if hay:
                    break
                grupo, hay, tipo = float(w.replace(",", "")), True, 0
            elif w == "cientos" and hay and 1 < grupo % 10 <= 9:            # "ocho cientos", separado por error
                grupo = grupo - grupo % 10 + (grupo % 10) * 100
                tipo = 3
            elif w in CIENTOS and tipo > 3:
                grupo, hay, tipo = grupo + CIENTOS[w], True, 3
            elif w in DECENAS and tipo > 2:
                grupo, hay, tipo = grupo + DECENAS[w], True, 2
            elif w in UNIDADES and tipo > 1:
                grupo, hay, tipo = grupo + UNIDADES[w], True, 1
            elif w == "mil" and not (hay and tipo == 9):
                total, grupo, hay, tipo = total + (grupo or 1) * 1000, 0, True, 9
                k += 1
                if k < len(ws) and ws[k] in GRANDES:                         # "veinte mil billones"
                    continue
                tipo = 8
                continue
            elif w in GRANDES and hay:
                total, grupo, tipo = (total + grupo) * GRANDES[w], 0, 9
                if ws[k + 1:k + 3] == ["y", "medio"]:
                    total += GRANDES[w] / 2
                    k += 2
            elif w == "y" and hay and tipo == 2 and k + 1 < len(ws) and UNIDADES.get(ws[k + 1], 99) < 10:
                pass
            else:
                break
            k += 1
        if not hay:
            k += 1
            continue
        articulo = ws[ini:k] in (["un"], ["una"], ["uno"])
        if not articulo and not (ini and ws[ini - 1] in ("paso", "dato", "numero")):
            out.append(total + grupo)
    return out


def escritos(t):
    """Los números con dígitos de un cartel: "$4,000 contado" → [4000], "2.5M" → [2500000]."""
    out = []
    t = unicodedata.normalize("NFD", str(t or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    for n, suf in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*([a-z]+)?", t):
        out.append(float(n.replace(",", "")) * SUFIJOS.get(suf, 1))
    return out


def igual(a, b):
    return abs(a - b) <= TOLERANCIA * max(abs(a), abs(b))


def _esta(n, lista):
    """¿El número está en la lista? Si se habla de millones o billones, el cartel puede llevar solo la parte de adelante."""
    return any(igual(n, x) or (x >= 10 ** 6 and any(igual(n * f, x) for f in (10 ** 3, 10 ** 6, 10 ** 9, 10 ** 12))) for x in lista)


def cuenta_correcta(cuenta):
    """True si la operación escrita da lo que dice; None si no se puede revisar."""
    if "=" not in str(cuenta):
        return None
    izq, der = str(cuenta).rsplit("=", 1)
    ns, res = escritos(izq), escritos(der)
    ops = re.findall(r"[x×*/÷+\-−]", re.sub(r"[\d,.$]+[a-zA-Z]?", "0", izq).lower())
    if len(res) != 1 or len(ops) != len(ns) - 1 or not ns:
        return None
    v = ns[0]
    pila = []
    for op, n in zip(ops, ns[1:]):                      # primero multiplicar y dividir
        if op in "x×*":
            v *= n
        elif op in "/÷":
            v = v / n if n else 0
        else:
            pila.append(v)
            v = n if op == "+" else -n
    return abs(sum(pila) + v - res[0]) <= max(0.5, 0.005 * abs(res[0]))


def conocidos(g):
    """Números que el video sí explica: los que dice la voz en cualquier escena y los del ticket."""
    out = [n for e in g["escenas"] for n in dichos(e["texto"])]
    t = g.get("ticket") or {}
    if t.get("contado") and t.get("abonos"):
        out += [t["contado"], t["abonos"], t["abonos"] - t["contado"]]
    return out


def en_pantalla(e):
    """Lo que se queda escrito al final de la escena (en el orden en que el motor lo elige) y sus números."""
    if e.get("calendario"):
        return "calendario", [float(e["calendario"])]
    if e.get("contador"):
        return "contador", [float(e["contador"].get("hasta", 0))]
    if e.get("cuenta"):
        return "cuenta", escritos(str(e["cuenta"]).rsplit("=", 1)[-1])
    if e.get("cifra"):
        return "cifra", escritos(e["cifra"])
    return None, []


def _falla(e, sabidos):
    """Por qué lo que se ve no coincide con lo que se oye ("" si coincide)."""
    que, ns = en_pantalla(e)
    aqui = dichos(e["texto"])
    if not que:
        return ""
    if que == "cuenta" and cuenta_correcta(e["cuenta"]) is False:
        return f"la cuenta {e['cuenta']} está mal hecha"
    if not ns or all(_esta(n, aqui) for n in ns):
        return ""
    visto = e["cifra"] if que == "cifra" else e["cuenta"] if que == "cuenta" else f"{ns[0]:,.0f}"
    if que == "contador" and e.get("cifra") and not all(_esta(n, ns) for n in escritos(e["cifra"])):
        return f"el contador termina en {visto} y la frase habla de {e['cifra']}"
    if que == "cuenta" and cuenta_correcta(e["cuenta"]) and all(_esta(n, aqui) for n in escritos(str(e["cuenta"]).rsplit("=", 1)[0])):
        return ""                                        # la voz dice los números de la operación y el cartel pone el resultado
    if all(_esta(n, sabidos) for n in ns):
        return ""                                        # no se repite aquí, pero el video sí la explica
    return f"se ve {visto} y la voz nunca lo dice"


def cuadrar(g):
    """Quita de cada escena lo que contradice a la voz y deja lo que sí coincide. Devuelve notas de lo que cambió."""
    notas, sabidos = [], conocidos(g)
    for i, e in enumerate(g["escenas"], 1):
        while True:
            falla = _falla(e, sabidos)
            que = en_pantalla(e)[0]
            if not falla or "mal hecha" in falla:        # una operación equivocada no se tapa: se reescribe
                break
            e.pop(que)
            queda = en_pantalla(e)[0]
            notas.append(f"escena {i}: {falla}; quité {'la' if que in ('cifra', 'cuenta') else 'el'} {que}" + (f" y quedó {e[queda]}" if queda else ""))
    return notas


def fallas(g):
    sabidos = conocidos(g)
    return [f"escena {i}: {x}" for i, e in enumerate(g["escenas"], 1) for x in [_falla(e, sabidos)] if x]


def juntar_cientos(texto):
    """ "ocho cientos" → "ochocientos" (así sale bien escrito en los subtítulos)."""
    return re.sub(r"\b(dos|tres|cuatro|seis|ocho) (cient[oa]s)\b", r"\1\2", texto, flags=re.I)
