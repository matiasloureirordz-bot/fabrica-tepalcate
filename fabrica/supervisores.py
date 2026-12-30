"""Supervisores por código: revisan cada etapa contra estandares.yaml.
Lo que se puede medir se revisa aquí, sin gastar modelo."""
import json, re, subprocess, unicodedata
from . import acciones, comedia, numeros, tomas as tomas_mod


def _norm(t):
    t = unicodedata.normalize("NFD", t.lower())
    return re.sub(r"[^a-z0-9ñ ]", "", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


def _reglas(estandares):
    return {e["clave"]: e for e in estandares if e.get("activo", True)}


def _res(e, ok, detalle):
    return {"id": e["id"], "area": e["area"], "regla": e["regla"], "ok": bool(ok), "detalle": detalle}


def guion(g, ajustes, estandares):
    r, out = _reglas(estandares), []
    esc = g["escenas"]
    texto = " ".join(e["texto"] for e in esc)
    n = len(texto.split())
    if "gancho_palabras_max" in r:
        k = len(esc[0]["texto"].split())
        out.append(_res(r["gancho_palabras_max"], esc[0]["bloque"] == "gancho" and k <= r["gancho_palabras_max"]["valor"], f"{k} palabras"))
    if "guion_palabras" in r:
        a, b = r["guion_palabras"]["valor"]
        a, b = (130 if comedia.seco(g) else 150, b) if comedia.es(g) and not comedia.corta(g) else (a, b)         # los silencios cómicos también ocupan tiempo
        out.append(_res(r["guion_palabras"], a <= n <= b, f"{n} palabras"))
    bloques = [e["bloque"] for e in esc]
    if "guion_bloques" in r:
        tiene = [b for b in ("1", "2", "3") if b in bloques]
        out.append(_res(r["guion_bloques"], len(tiene) >= r["guion_bloques"]["valor"], f"bloques presentes: {', '.join(tiene)}"))
    if "dato_por_bloque" in r:
        dato = lambda e: any(e.get(x) for x in ("cifra", "contador", "cuenta", "calendario"))
        falta = [b for b in ("1", "2", "3") if not any(dato(e) for e in esc if e["bloque"] == b)]
        out.append(_res(r["dato_por_bloque"], not falta, "todos tienen cifra" if not falta else f"sin cifra: bloque {', '.join(falta)}"))
    if "cifras_con_fuente" in r:
        hay = any(e.get("cifra") for e in esc)
        nf = len(g.get("fuentes", []))
        out.append(_res(r["cifras_con_fuente"], (not hay) or nf > 0, f"{nf} fuentes anotadas"))
    if "letrero" in r:
        sin = [i + 1 for i, e in enumerate(esc) if e["bloque"] not in ("ticket", "firma") and not e.get("letrero")]
        out.append(_res(r["letrero"], not sin, "todas con letrero" if not sin else f"escenas sin letrero: {sin}"))
    if "cifra_caracteres_max" in r:
        tope = r["cifra_caracteres_max"]["valor"]
        largas = [f"{i + 1} ({len(str(e.get(k)))})" for i, e in enumerate(esc) for k in ("cifra", "cuenta") if e.get(k) and len(str(e[k])) > tope]
        out.append(_res(r["cifra_caracteres_max"], not largas, "todas cortas" if not largas else "cifras largas en escenas: " + ", ".join(largas)))
    if "cifra_igual_a_voz" in r:
        mal = numeros.fallas(g)
        out.append(_res(r["cifra_igual_a_voz"], not mal, "todas coinciden" if not mal else "; ".join(mal)))
    if "firma_final" in r and not comedia.seco(g):
        ok = _norm(esc[-1]["texto"]) == _norm(ajustes["personaje"]["firma"])
        out.append(_res(r["firma_final"], ok, esc[-1]["texto"]))
    if "producto_con_dibujo" in r:
        falta = tomas_mod.producto_sin_dibujo(g)
        out.append(_res(r["producto_con_dibujo"], not falta, "sí" if not falta else f'"{falta}" no se sabe dibujar; cambia el producto por uno de estos: {tomas_mod.productos()}'))
    if "sketch" in r and comedia.es(g):
        v = r["sketch"]["valor"]
        otras = sum(comedia.quien(e) != "tepalcate" for e in esc)
        gags = [e["gag"] for e in esc if e.get("gag") in comedia.GAGS]
        mal = []
        if not v["frases_invitado"] <= otras <= len(esc) - v["frases_invitado"]:
            mal.append(f"el invitado habla en {otras} de {len(esc)} escenas")
        if not 2 <= len({comedia.quien(e) for e in esc}) <= 3:
            mal.append("tienen que hablar dos o tres: Tepalcate y sus invitados")
        if len(set(gags)) < v["gags"] or len(gags) > v["gags_max"]:
            mal.append(f"{len(gags)} gags, {len(set(gags))} distintos")
        if any(a.get("gag") and b.get("gag") for a, b in zip(esc, esc[1:]) if comedia.silencio(a) and comedia.silencio(b)):
            mal.append("dos silencios cómicos seguidos")
        if comedia.protagonista(g, ajustes) == "pugberto":      # el despacho no es la casa de Tepalcate
            sobran = {comedia.quien(e) for e in esc} & {"mama", "abuela"} | {t.get("cosa") for e in esc for t in e.get("tomas") or []} & {"mama", "abuela", "chancla", "panza", "cuentota", "ranura"}
            if sobran or any("tepalcate" in _norm(e["texto"]) for e in esc):
                mal.append("es un video del Lic. Pugberto: quita " + (", ".join(sorted(sobran)) or "el nombre Tepalcate"))
        if not (g.get("cartel") or {}).get("grande"):
            mal.append("falta el cartel con la premisa")
        out.append(_res(r["sketch"], not mal, f"{otras} frases del invitado; gags: {', '.join(gags)}" if not mal else "; ".join(mal)))
    if "ticket" in r and g.get("formato") != "curiosidad" and not comedia.seco(g):       # las curiosidades no llevan ticket
        t = g.get("ticket") or {}
        ok = "ticket" in bloques and t.get("abonos", 0) > t.get("contado", 0) > 0
        out.append(_res(r["ticket"], ok, f"contado {t.get('contado')} / abonos {t.get('abonos')}"))
    return out


def animacion(plan, estandares, ajustes=None):
    """Revisa que el video no salga estático, que sea 3D y que las cifras se puedan leer."""
    r, out = _reglas(estandares), []
    esc = plan["escenas"]
    ajustes = ajustes or {}
    if "estilo_3d" in r:
        est = str(ajustes.get("imagen", {}).get("estilo", "3d")).lower()
        out.append(_res(r["estilo_3d"], est == "3d", f"estilo {est}"))
    if "cifras_flotantes" in r:
        pos = ajustes.get("cifras", {}).get("posicion", "flotando")
        out.append(_res(r["cifras_flotantes"], pos == "flotando", f"posición: {pos}"))
    if "cifra_quieta_min" in r:
        quietas = [(i + 1, e["dur"] - e["t_cuenta"][1]) for i, e in enumerate(esc) if e.get("t_cuenta")]
        mal = [f"{i} ({q:.1f} s)" for i, q in quietas if q < r["cifra_quieta_min"]["valor"] - 0.05]
        menor = min((q for _, q in quietas), default=0)
        out.append(_res(r["cifra_quieta_min"], not mal, f"mínimo {menor:.1f} s" if not mal else "muy poco tiempo en escenas: " + ", ".join(mal)))
    if "cochi_se_mueve" in r and plan.get("formato") != "comedia":      # en el sketch platican parados; se mueven con los gags
        rep = [i + 1 for i in range(1, len(esc)) if esc[i]["posicion"] == esc[i - 1]["posicion"]]
        out.append(_res(r["cochi_se_mueve"], not rep, "cambia en todas" if not rep else f"repite lugar en escenas: {rep}"))
    if "escenas_con_accion" in r:
        accion = lambda e: any(e.get(x) for x in ("objeto", "invitado", "contador", "cuenta", "calendario", "cifra", "hormigas")) or e["bloque"] == "ticket"
        n = sum(1 for e in esc if accion(e))
        pct = round(100 * n / len(esc))
        out.append(_res(r["escenas_con_accion"], pct >= r["escenas_con_accion"]["valor"], f"{n} de {len(esc)} escenas ({pct}%)"))
    if "poses_distintas" in r:
        n = len({e["brazos"] for e in esc})
        out.append(_res(r["poses_distintas"], n >= r["poses_distintas"]["valor"], f"{n} poses de brazos"))
    return out


def voz(linea, estandares):
    r, out = _reglas(estandares), []
    total = linea[-1]["fin"]
    if "duracion" in r:
        a, b = r["duracion"]["valor"]
        out.append(_res(r["duracion"], a <= total <= b, f"{total:.1f} s"))
    if "escena_segundos" in r:
        a, b = r["escena_segundos"]["valor"]
        mal = [f"{e['indice'] + 1} ({e['fin'] - e['inicio']:.1f} s)" for e in linea if not (a - 0.25 <= e["fin"] - e["inicio"] <= b + 0.6)]
        out.append(_res(r["escena_segundos"], not mal, "todas en rango" if not mal else "fuera de rango: " + ", ".join(mal)))
    if "silencio_max" in r:
        ws = [w for e in linea for w in e["palabras"]]
        permitidas = {id(e["palabras"][0]) for e in linea if e.get("pausa_antes") and e["palabras"]}   # la pausa dramática
        hueco = max((b["inicio"] - a["fin"] for a, b in zip(ws, ws[1:]) if id(b) not in permitidas), default=0)
        out.append(_res(r["silencio_max"], hueco <= r["silencio_max"]["valor"], f"silencio más largo: {max(hueco, 0):.2f} s"))
    return out


def subtitulos(cards, g, ajustes, estandares):
    r, out = _reglas(estandares), []
    if "subtitulos_fieles" in r:
        a = _norm(" ".join(c["texto"] for c in cards))
        b = _norm(" ".join(e["texto"] for e in g["escenas"]))
        out.append(_res(r["subtitulos_fieles"], a == b, f"{len(cards)} tarjetas"))
    if "subtitulos_altura" in r:
        a, b = r["subtitulos_altura"]["valor"]
        h = float(ajustes["subtitulos"]["altura"])
        out.append(_res(r["subtitulos_altura"], a <= h <= b, f"altura {h:.2f}"))
    return out


def montaje(video, ajustes, estandares, cuadros=None):
    r, out = _reglas(estandares), []
    if "cuadros_3d_completos" in r and cuadros:
        out.append(_res(r["cuadros_3d_completos"], cuadros[0] >= cuadros[1], f"{cuadros[0]} de {cuadros[1]} cuadros"))
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:format=duration", "-of", "json", str(video)], capture_output=True, text=True)
    j = json.loads(p.stdout)
    w, h = j["streams"][0]["width"], j["streams"][0]["height"]
    if "formato" in r:
        out.append(_res(r["formato"], [w, h] == list(r["formato"]["valor"]), f"{w} x {h}"))
    if "musica_volumen_max" in r:
        v = float(ajustes.get("musica", {}).get("volumen", 0))
        out.append(_res(r["musica_volumen_max"], v <= r["musica_volumen_max"]["valor"], f"volumen {v}"))
    return out, float(j["format"]["duration"])


PARTES_ORDEN = ["gancho", "regla", "amenaza", "misterio", "detonante", "escalada", "revelacion", "regreso", "final", "firma"]


def tomas(plan, g, linea, cards, estandares):
    """Estándares 40 a 50: ritmo de tomas, planos, imagen literal, partes de la historia, subtítulos y color."""
    r, out = _reglas(estandares), []
    tk = plan.get("tomas") or []
    if not tk:
        return out
    dur = [t["fin"] - t["ini"] for t in tk]
    if "tomas_cantidad" in r:
        a, b = r["tomas_cantidad"]["valor"]
        a = 36 if plan.get("formato") == "comedia" and not comedia.corta(g) else a
        out.append(_res(r["tomas_cantidad"], a <= len(tk) <= b, f"{len(tk)} tomas"))
    if "toma_segundos" in r:
        a, b = r["toma_segundos"]["valor"]
        pausas = [p for p in plan.get("pausas") or [] if p]
        mal = [f"{t['n'] + 1} ({d:.1f} s)" for t, d in zip(tk, dur)
               if t.get("gag") not in acciones.FUERTES and not (a - 0.05 <= d <= b + 0.05) and not (d <= b + 1.3 and any(t["ini"] <= p[1] and t["fin"] >= p[0] for p in pausas))]
        out.append(_res(r["toma_segundos"], not mal, f"de {min(dur):.1f} a {max(dur):.1f} s" if not mal else "fuera de rango: " + ", ".join(mal[:6])))
    if "toma_en_su_frase" in r:
        esc = plan["escenas"]
        fuera = [t["n"] + 1 for t in tk if t["ini"] < esc[t["escena"]]["ini"] - 0.05 or t["fin"] > esc[t["escena"]]["fin"] + 0.05]
        out.append(_res(r["toma_en_su_frase"], not fuera, "cada toma cambia con su frase" if not fuera else f"se pasan a otra frase: {fuera[:6]}"))
    if "planos_variados" in r:
        n = len({t["plano"] for t in tk})
        rep = [t["n"] + 1 for a, t in zip(tk, tk[1:]) if a["plano"] == t["plano"]]
        out.append(_res(r["planos_variados"], n >= r["planos_variados"]["valor"] and not rep,
                        f"{n} planos distintos" + (f"; repetidos seguidos en tomas {rep[:6]}" if rep else ", sin repetir seguidos")))
    tema = plan.get("tema")
    if "objeto_del_tema" in r and tema:
        ve = [t for t in tk if t["cosa"] == tema and not (t.get("partida") and t["plano"] == "primer_plano")]
        gancho = any(t["escena"] == 0 for t in ve)
        out.append(_res(r["objeto_del_tema"], gancho and len(ve) >= r["objeto_del_tema"]["valor"],
                        f"{tema} en {len(ve)} tomas" + ("" if gancho else ", pero no en el gancho")))
    if "tomas_literales" in r:
        lit = sum(1 for t in tk if not t.get("sustituida"))
        pct = round(100 * lit / len(tk))
        out.append(_res(r["tomas_literales"], pct >= r["tomas_literales"]["valor"], f"{lit} de {len(tk)} tomas enseñan lo que se dice ({pct}%)"))
    if "emocion_primer_plano" in r and plan.get("formato") != "comedia":
        mal, n = [], 0
        for e in linea:
            for w in e["palabras"]:
                if tomas_mod.es_emocion(w["texto"]):
                    n += 1
                    t = next((t for t in tk if t["ini"] - 0.15 <= w["inicio"] < t["fin"]), None)
                    if not t or t["plano"] != "primer_plano":
                        mal.append(w["texto"])
        out.append(_res(r["emocion_primer_plano"], not mal, f"{n} palabras de emoción" if not mal else "sin primer plano: " + ", ".join(mal)))
    hist = g.get("formato") == "historia"
    partes = [e.get("parte") for e in g["escenas"]]
    if "partes_historia" in r and hist:
        vistas = [p for k, p in enumerate(partes) if k == 0 or partes[k - 1] != p]
        orden = [PARTES_ORDEN.index(p) for p in vistas if p in PARTES_ORDEN]
        faltan = [p for p in PARTES_ORDEN if p not in partes]
        ok = not faltan and orden == sorted(orden) and len(vistas) == len(set(vistas))
        out.append(_res(r["partes_historia"], ok, "las 9 partes en orden" if ok else (f"faltan: {', '.join(faltan)}" if faltan else "partes fuera de orden")))
    if "regreso_al_gancho" in r and hist:
        a = tk[0]
        antes = [t for t in tk if plan["escenas"][t["escena"]].get("parte") != "firma"]
        cola = [t for t in tk if plan["escenas"][t["escena"]].get("parte") in ("regreso", "final")] + antes[-1:]
        z = next((t for t in cola if t["cosa"] == a["cosa"] and t["plano"] == a["plano"]), None)
        out.append(_res(r["regreso_al_gancho"], bool(z), f"gancho y regreso: {a['plano']} de {a['cosa']}" if z
                        else f"no se repite el encuadre del gancho ({a['plano']} de {a['cosa']})"))
    if "gancho_visual" in r:
        t = tk[0]
        ok = t["cosa"] != "cochi" or t["plano"] in ("primer_plano", "detalle", "al_ras", "desde_arriba")
        out.append(_res(r["gancho_visual"], ok, f"primera toma: {t['plano']} de {t['cosa']}"))
    if "subtitulos_cortos" in r and cards:
        largas = sum(1 for c in cards if len(c["palabras"]) > 3)
        sin = sum(1 for a, b in zip(cards[::2], cards[1::2]) if a.get("clave") is None and b.get("clave") is None)
        out.append(_res(r["subtitulos_cortos"], not largas and not sin, f"{len(cards)} líneas; {largas} largas; {sin} pares sin palabra clave"))
    if "cifras_con_color" in r:
        esc = plan["escenas"]
        con = [e for e in esc if e.get("cifra") or e.get("contador")]
        colores = [tomas_mod.color_cifra(e) for e in con]
        mal = [i + 1 for i, e in enumerate(esc) if (e.get("cifra") or e.get("contador")) and tomas_mod.color_cifra(e) not in tomas_mod.COLOR_CIFRA]
        out.append(_res(r["cifras_con_color"], not mal, ", ".join(f"{c}" for c in colores) or "sin cifras"))
    return out


def encuadres(medida, estandares):
    """Estándares 51 a 53 y 56: lo que se lee y los ojos del personaje se ven completos."""
    r, out = _reglas(estandares), []
    for clave, llave, bien, mal in (("subtitulos_libres", "encimados", "ninguno encima de otras letras", "encimados"),
                                    ("letreros_completos", "cortados", "todos completos", "cortados en tomas"),
                                    ("ojos_visibles", "ojos", "siempre a la vista", "tapados en tomas"),
                                    ("personajes_completos", "a_la_mitad", "nadie cortado por la orilla", "cortados en tomas")):
        if clave in r:
            x = medida[llave]
            out.append(_res(r[clave], len(x) <= r[clave]["valor"], f"{mal}: " + ", ".join(map(str, x[:6])) if x else bien))
    return out


def sin_silencio(video, estandares):
    """Estándar 49: nunca silencio total (cama de música y ambiente siempre suena)."""
    r = _reglas(estandares)
    if "sin_silencio_total" not in r:
        return []
    db, seg = r["sin_silencio_total"]["valor"]
    p = subprocess.run(["ffmpeg", "-v", "info", "-i", str(video), "-af", f"silencedetect=noise={db}dB:d={seg}", "-f", "null", "-"],
                       capture_output=True, text=True)
    n = len(re.findall(r"silence_start", p.stderr))
    return [_res(r["sin_silencio_total"], n == 0, "sin huecos de silencio" if n == 0 else f"{n} huecos de silencio total")]


def ojos_y_oidos(notas, estandares):
    """Estándares 66 a 93: lo que midieron los revisores en el video terminado (ver revisores.py). Lo que no se pudo medir no cuenta."""
    r = _reglas(estandares)
    return [_res(r[q["clave"]], q["pasa"], q["detalle"]) for q in notas if q["escena"] is None and q["clave"] in r and q["pasa"] is not None]


def clips_ia(ia, estandares):
    """Estándares 60 a 65: las tomas que hizo la IA. Los clips se miden y se miran en motor_ia.py; el que no pasó ya no está en el video."""
    r, out = _reglas(estandares), []
    n = len(ia["tomas"])
    fuera = [str(x["n"] + 1) for x in ia["rechazadas"]]
    nota = f"{n} tomas de IA en el video" + (f"; regresaron a Blender: {', '.join(fuera)}" if fuera else "")
    peor = lambda k, f: f(v) if (v := [t["medidas"][k] for t in ia["tomas"] if t["medidas"].get(k) is not None]) else None
    detalle = {"ia_identidad": f"parecido de color mínimo {peor('color', min)}", "ia_movimiento": f"lo más quieto: {peor('quieto', max)} s", "ia_boca": f"movimiento mínimo de boca {peor('boca', min)}",
               "ia_sin_letras": "revisadas por Gemini" if ia.get("gemini") else "SIN revisar: Gemini no contestó", "ia_medidas": nota}
    for clave, texto in detalle.items():
        if clave in r:
            out.append(_res(r[clave], True, texto if n else "ninguna toma de IA quedó en el video"))
    if "ia_gasto" in r:
        out.append(_res(r["ia_gasto"], ia["gasto"] <= ia["tope"] * 1.25 + 0.05, f"{ia['gasto']:.2f} de {ia['tope']:.2f} dólares de crédito"))
    return out
