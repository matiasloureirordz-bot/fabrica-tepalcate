"""Línea de producción. Uso:  python -m fabrica.fabricar [--guion archivo.json] [--tema "..."]"""
import argparse, datetime, json, os, re, shutil, subprocess, sys, tempfile, time, unicodedata
from pathlib import Path
import yaml
from . import ambiente, comedia, voz, subtitulos, animacion, supervisores, modelo, encuadre, graficos, lugares_reales, motor_ia, numeros, realista, revisores, variedad

RAIZ = Path(__file__).resolve().parent.parent


def _slug(t):
    t = unicodedata.normalize("NFD", t.lower())
    return re.sub(r"[^a-z0-9]+", "-", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip("-")[:50]


def _tabla(resultados):
    f = ["| # | Área | Regla | Resultado | Detalle |", "| --- | --- | --- | --- | --- |"]
    f += [f"| {r['id']} | {r['area']} | {r['regla']} | {'Pasa' if r['ok'] else 'FALLA'} | {r['detalle']} |" for r in resultados]
    return "\n".join(f)


def siguiente_pendiente():
    """El primer guion de guiones/pendientes que todavía no tiene video en el historial."""
    hechos = [f.stem[11:] for f in (RAIZ / "historial").glob("*.json")]
    try:                                           # el que más conviene según lo aprendido; los que no estén en la lista van después, por nombre
        orden = {n: i for i, n in enumerate(json.loads((RAIZ / "lecciones.json").read_text(encoding="utf-8"))["orden"])}
    except (OSError, ValueError, KeyError, TypeError):
        orden = {}
    for f in sorted((RAIZ / "guiones" / "pendientes").glob("*.json"), key=lambda f: (orden.get(f.name, len(orden)), f.name)):
        if _slug(json.loads(f.read_text(encoding="utf-8"))["titulo"]) not in hechos:
            return f
    return None


def preparar(g, textos=True):
    """Arregla lo que no necesita al modelo: cifras que contradicen a la voz y "ocho cientos" separado."""
    if textos:                                     # con la voz ya grabada las palabras no se tocan
        for e in g["escenas"]:
            e["texto"] = numeros.juntar_cientos(e["texto"])
    if comedia.es(g):
        comedia.ordenar(g)
    return numeros.cuadrar(g)


def calificar(g, ajustes):
    """Pide la revisión del jefe. Si el modelo no contesta, la fábrica sigue sin ella."""
    if not modelo.disponible() or not ajustes.get("control", {}).get("jefe_con_modelo", True):
        return None
    try:
        resumen = [f"{t.get('plano', '')} {t.get('cosa', '')}: {t.get('muestra', '')}" for e in g["escenas"] for t in e.get("tomas") or []]
        j = modelo.jefe(g, resumen, ajustes)
        j["calificacion"] = float(j.get("calificacion") or 0)
        print(f"  [jefe] calificación {j['calificacion']:g}")
        return j
    except Exception as ex:
        print(f"  [jefe] no pude revisar con el modelo: {ex}")
        return None


def guion_con_jefe(tema, formato, ajustes, estandares, etapa, resultados, bitacora, corta=False):
    """Escribe el guion y lo regresa al guionista hasta que cumpla las reglas y el jefe quede conforme (o se acaben las vueltas).
    Se queda con la versión mejor calificada de las que cumplen todas las reglas."""
    con = ajustes.get("control", {})
    intentos, regresos = int(con["reintentos_por_etapa"]), int(con.get("reescrituras_del_jefe", 2))
    minimo = float(con.get("calificacion_minima_jefe", 8))
    mejor, vueltas, pedido, n = None, [], {}, 0
    empezo, minutos = time.time(), float(con.get("minutos_para_guion", 15))
    while True:
        n += 1
        try:
            g = modelo.escribir_guion(tema, ajustes, RAIZ, formato=formato, **pedido)
            if formato in ("curiosidad", "historia", "comedia"):
                g["formato"] = formato
            if corta:
                g.update(corta=True, final="seco")
            if ajustes["personaje"].get("protagonista") == "pugberto" and corta:      # el cliente y el lugar que tocaban, aunque el modelo ponga otros
                g.update(variedad.elegir({}, RAIZ))
            notas = preparar(g)
            res = supervisores.guion(g, ajustes, estandares)
        except Exception as ex:                    # sin una versión buena no hay video; con una, seguimos con esa
            if not mejor:
                raise
            print(f"  [guion] la reescritura falló, uso la versión anterior: {ex}")
            break
        resultados.clear()                         # solo cuenta la revisión de la versión que se usa
        if not etapa("Guion" if n == 1 else f"Guion (versión {n})", "Supervisor de guion", res):
            if intentos <= 0:
                break
            intentos -= 1
            pedido = {"correcciones": bitacora[-1]["fallas"], "anterior": g}
            continue
        j = calificar(g, ajustes)
        if j:
            vueltas.append(j)
        nota = (j["calificacion"], -len(j.get("cifras_dudosas") or [])) if j else (0, 0)
        if not mejor or nota >= mejor["nota"]:       # si empatan, la que ya trae las notas del jefe
            mejor = {"g": g, "jefe": j, "notas": notas, "res": res, "nota": nota}
        # las notas se aplican por lo menos una vez, aunque la primera versión ya pase
        conforme = not j or (j["calificacion"] >= minimo and not j.get("cifras_dudosas") and (len(vueltas) > 1 or not j.get("mejorar")))
        if conforme or regresos <= 0 or time.time() - empezo > minutos * 60:      # Google saturado: nos quedamos con la mejor que haya
            break
        regresos -= 1
        pedido = {"notas_jefe": j, "anterior": g}
    if not mejor:
        return g, None, vueltas, notas, False
    resultados[:] = mejor["res"]
    return mejor["g"], mejor["jefe"], vueltas, mejor["notas"], True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--guion", help="archivo de guion ya escrito")
    ap.add_argument("--tema", default="", help="tema para que el guionista escriba")
    ap.add_argument("--formato", default=os.environ.get("FABRICA_FORMATO") or "", help="comedia, abonos, curiosidad o historia (vacío = el de ajustes.yaml)")
    ap.add_argument("--simular-voz", action="store_true")
    ap.add_argument("--voz", help="carpeta con voz.flac y tiempos.json de una corrida anterior (no vuelve a pedir la voz)")
    ap.add_argument("--cuadros", help="carpeta donde guardar los cuadros 3D (permite retomar un video a medias)")
    ap.add_argument("--preparar", help="escribe el guion, graba la voz y deja el plan en esta carpeta, sin dibujar (para repartir el 3D)")
    ap.add_argument("--continuar", help="arma el video con lo que dejó --preparar en esta carpeta")
    ap.add_argument("--ia", help="carpeta con ia.json y los clips que hizo la IA (motor_ia.py); lo que no esté ahí lo dibuja Blender")
    a = ap.parse_args()
    previo = None
    if a.continuar:
        previo = json.loads((Path(a.continuar) / "estado.json").read_text(encoding="utf-8"))
        a.guion, a.voz = str(Path(a.continuar) / "guion.json"), a.continuar

    ajustes = yaml.safe_load(open(RAIZ / "ajustes.yaml", encoding="utf-8"))
    estandares = yaml.safe_load(open(RAIZ / "estandares.yaml", encoding="utf-8"))
    a.formato = a.formato or ajustes["guion"].get("formato", "abonos")
    if os.environ.get("FABRICA_ESTILO"):                # prueba rápida pedida desde la nube
        ajustes["imagen"]["estilo"] = os.environ["FABRICA_ESTILO"]
        estandares = [e for e in estandares if e["clave"] != "estilo_3d"]
    if str(ajustes["imagen"].get("estilo", "3d")).lower() != "3d":
        ajustes["subtitulos"]["altura"] = ajustes["subtitulos"].get("altura_2d", ajustes["subtitulos"]["altura"])
    bitacora, resultados = [], []

    def etapa(nombre, quien, res):
        resultados.extend(res)
        fallas = [r for r in res if not r["ok"]]
        bitacora.append({"etapa": nombre, "supervisor": quien, "aprobado": not fallas,
                         "fallas": [f"{r['regla']}: {r['detalle']}" for r in fallas]})
        print(f"[{nombre}] {'aprobado' if not fallas else 'RECHAZADO'} por {quien}")
        for r in fallas:
            print(f"    - {r['regla']}: {r['detalle']}")
        return not fallas

    # 1 y 2. Tema y guion
    if a.guion:
        g, origen = json.load(open(a.guion, encoding="utf-8")), "archivo"
    elif not a.tema and siguiente_pendiente():      # guiones ya revisados que esperan su turno
        f = siguiente_pendiente()
        print(f"[Guion] uso el que estaba pendiente: {f.name}")
        g, origen = json.load(open(f, encoding="utf-8")), "archivo"
    elif modelo.disponible():
        g, origen = None, "modelo"
    else:
        print("Sin llave de modelo: uso el guion de ejemplo.")
        g, origen = json.load(open(RAIZ / "guiones" / "ejemplo.json", encoding="utf-8")), "ejemplo"
    corta = comedia.corta(g) if g else a.formato == "comedia" and bool(ajustes["guion"].get("corta"))
    if corta:
        comedia.reglas_cortas(ajustes, estandares)
    if previo:                                     # ya lo revisaron el supervisor y el jefe
        origen, jefe, vueltas_jefe, notas_numeros, aprobado = (previo[k] for k in ("origen", "jefe", "vueltas_jefe", "notas_numeros", "aprobado"))
        resultados += previo["resultados"]
        bitacora += previo["bitacora"]
    elif origen == "modelo":
        g, jefe, vueltas_jefe, notas_numeros, aprobado = guion_con_jefe(a.tema, a.formato, ajustes, estandares, etapa, resultados, bitacora, corta)
    else:
        if comedia.protagonista(g, ajustes) == "pugberto" and not a.voz:
            variedad.elegir(g, RAIZ)
        notas_numeros = preparar(g, textos=not a.voz)
        aprobado = etapa("Guion", "Supervisor de guion", supervisores.guion(g, ajustes, estandares))
        jefe = calificar(g, ajustes) if aprobado and not a.voz else None      # con la voz ya grabada no hay nada que reescribir
        vueltas_jefe = [jefe] if jefe else []

    hoy = datetime.datetime.now().strftime("%Y-%m-%d")
    carpeta = RAIZ / "salida" / (previo["carpeta"] if previo else f"{hoy}-{_slug(g['titulo'])}")
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "guion.json").write_text(json.dumps(g, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.voz and a.continuar:                      # la voz se entrega junto con el video, para poder rehacer la imagen
        for n in ("voz.flac", "tiempos.json"):
            shutil.copy(Path(a.voz) / n, carpeta / n)
    video, modo_voz, duracion = None, "", 0
    notas_tomas, minutos_render, ia, revision = [], 0, None, None

    estado_guion = {"origen": origen, "jefe": jefe, "vueltas_jefe": vueltas_jefe, "notas_numeros": notas_numeros, "aprobado": aprobado,
                    "resultados": list(resultados), "bitacora": list(bitacora), "carpeta": carpeta.name}
    if aprobado:
        with tempfile.TemporaryDirectory() as tmp:
            # 4. Voz
            if a.voz and (Path(a.voz) / "tiempos.json").exists():
                audio = Path(tmp) / "voz.wav"
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(Path(a.voz) / "voz.flac"), str(audio)], check=True)
                linea, modo_voz = json.loads((Path(a.voz) / "tiempos.json").read_text(encoding="utf-8")), previo["voz"] if previo else "google"
                print("  [voz] uso la voz ya grabada")
            else:
                audio, linea, modo_voz = voz.narrar(g["escenas"], {**ajustes, "voz": {**ajustes["voz"], "protagonista": comedia.protagonista(g, ajustes), "cliente": variedad.cliente(g)}}, tmp, simulada=a.simular_voz, dialogo=comedia.es(g))
                if modo_voz.startswith("google") or a.preparar:      # se guarda para poder rehacer la imagen sin volver a pedir la voz
                    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(audio), str(carpeta / "voz.flac")], check=True)
                    (carpeta / "tiempos.json").write_text(json.dumps(linea, ensure_ascii=False), encoding="utf-8")
            # pausa dramática antes de la revelación (el único silencio largo)
            pausa, pausas = None, []
            seg = float(ajustes.get("tomas", {}).get("pausa_dramatica", 0) or 0)
            irev = next((i for i, e in enumerate(g["escenas"]) if e.get("parte") == "revelacion"), None)
            if comedia.es(g):                       # silencios cómicos: el chiste necesita aire para caer
                for i, e in enumerate(g["escenas"][:-1]):
                    if comedia.silencio(e):
                        linea, p = voz.insertar_pausa(audio, linea, i + 1, comedia.silencio(e))
                        pausas.append(p)
                if comedia.silencio(g["escenas"][-1]):      # el último chiste también pasa en silencio
                    linea, p = voz.alargar_final(audio, linea, comedia.silencio(g["escenas"][-1]))
                    pausas.append(p)
            elif seg > 0 and irev:
                linea, pausa = voz.insertar_pausa(audio, linea, irev, seg)
                pausas = [pausa]
            aprobado &= etapa("Voz", "Supervisor de audio", supervisores.voz(linea, estandares))
            # 6. Subtítulos
            ass = Path(tmp) / "subs.ass"
            cards = subtitulos.escribir_ass(linea, ajustes, ass, g["escenas"])
            aprobado &= etapa("Subtítulos", "Supervisor de texto", supervisores.subtitulos(cards, g, ajustes, estandares))
            # 5 y 7. Escenas y montaje
            plan = animacion.planear(g, linea, ajustes)     # el director decide posiciones, brazos, cámara y efectos
            plan["pausas"] = pausas
            notas_tomas = plan.get("notas_tomas", [])
            aprobado &= etapa("Animación", "Supervisor de imagen", supervisores.animacion(plan, estandares, ajustes))
            aprobado &= etapa("Tomas", "Supervisor de tomas", supervisores.tomas(plan, g, linea, cards, estandares))
            t_render = datetime.datetime.now()
            cuadros, conteo3d = None, None
            en3d = str(ajustes["imagen"].get("estilo", "3d")).lower() == "3d"
            fps = animacion.ritmo_3d(int((g.get("tresd") or {}).get("fps") or ajustes["imagen"].get("tres_d", {}).get("cuadros_por_segundo", 12))) if en3d else animacion.FPS
            encima = None
            if graficos.disponible(ajustes) and graficos.planear(plan, not en3d):
                try:
                    t_g = datetime.datetime.now()
                    encima = None if a.preparar else graficos.dibujar(plan, tmp, fps)
                    print(f"  [gráficos] {len(plan['graficos'])} piezas en {(datetime.datetime.now() - t_g).total_seconds():.0f} s")
                except Exception as ex:               # son un adorno: sin ellos el video sale con los carteles de siempre
                    print(f"  [gráficos] no se pudieron dibujar, sigo sin ellos: {ex}")
                    graficos.quitar(plan)
            if en3d:      # Blender dibuja; tarda, pero se puede retomar
                t3 = ajustes["imagen"].get("tres_d", {})
                plan["tresd"] = {"fps": int(t3.get("cuadros_por_segundo", 12)), "muestras": int(t3.get("calidad", 8)),
                                 "ancho": int(t3.get("ancho", 540)), "gpu": bool(t3.get("usar_tarjeta_grafica", True)),
                                 **{k: int(v) for k, v in (g.get("tresd") or {}).items() if k in ("fps", "muestras")}}      # un video especial puede pedir más
                fotos_lugar = Path(a.preparar or a.continuar or tmp) / "lugares"      # viajan con el plan a las máquinas que dibujan
                pide = {"titulo": g["titulo"], "lugar": g.get("lugar"), "sala": variedad.sala(g), "version": g.get("version")}
                if a.continuar and (Path(a.continuar) / "plan.json").exists():      # el mismo que ya se dibujó
                    lugar = json.loads((Path(a.continuar) / "plan.json").read_text(encoding="utf-8")).get("lugar")
                else:
                    lugar = lugares_reales.del_dia(pide, ajustes, RAIZ / "historial", fotos_lugar)
                afuera = realista.marcar(plan, ajustes) if lugar else 0
                if afuera:
                    plan["lugar"], plan["fotos_lugar"] = lugar, str(fotos_lugar)
                    print(f"  [calle] {afuera} tomas salen en la calle realista: {plan['lugar']}")
                techo = bool((lugares_reales.lista().get(plan.get("lugar")) or {}).get("techo"))
                if ambiente.planear(plan, g, ajustes, techo):
                    print(f"  [ambiente] {plan['ambiente']['clima']}; " + (", ".join(f"{s['que']} en el segundo {s['ini']:.1f}" for s in plan["ambiente"]["sucesos"]) or "sin suceso"))
                plan["boca"] = voz.volumen(audio)               # la boca se abre con el volumen de la voz
                dir3 = Path(a.cuadros) if a.cuadros else Path(tmp) / "cuadros3d"
                dir3.mkdir(parents=True, exist_ok=True)
                (dir3 / "plan.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
                if a.preparar:
                    sale = Path(a.preparar)
                    sale.mkdir(parents=True, exist_ok=True)
                    shutil.copy(dir3 / "plan.json", sale / "plan.json")
                    for n in ("guion.json", "voz.flac", "tiempos.json"):
                        shutil.copy((Path(a.voz) if a.voz and n != "guion.json" else carpeta) / n, sale / n)
                    # la voz como queda en el video, ya con sus silencios: es la que oye la IA para mover la boca
                    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(audio), str(sale / "voz-montada.flac")], check=True)
                    (sale / "estado.json").write_text(json.dumps({**estado_guion, "voz": modo_voz}, ensure_ascii=False), encoding="utf-8")
                    print(f"[preparar] listo para dibujar {round(plan['total'] * plan['tresd']['fps'])} cuadros: {sale}")
                    return
                if a.ia:
                    ia = motor_ia.leer(a.ia, plan)
                    if ia:
                        motor_ia.poner(a.ia, dir3, ia)
                prueba = int(os.environ.get("FABRICA_3D_PRUEBA") or 0)      # solo medir: dibuja unos cuadros y termina
                orden = [sys.executable, "-W", "ignore", "-m", "fabrica.tresd", str(dir3 / "plan.json"), str(dir3)]
                if prueba:
                    orden += ["0", "1", ",".join(str(n * 40) for n in range(prueba))]
                print(f"[3D] {os.cpu_count()} núcleos, {round(plan['total'] * plan['tresd']['fps'])} cuadros por dibujar", flush=True)
                t3d = datetime.datetime.now()
                pr = subprocess.Popen(orden, cwd=RAIZ, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                cola = []
                for l in pr.stdout:                       # el avance se ve en vivo en GitHub
                    cola = (cola + [l])[-40:]
                    if l.startswith("[3D]"):
                        print(l.rstrip(), flush=True)
                if pr.wait() != 0:
                    raise RuntimeError("El motor 3D falló:\n" + "".join(cola))
                print(f"[3D] terminó en {(datetime.datetime.now() - t3d).total_seconds() / 60:.1f} minutos", flush=True)
                if prueba:
                    print("[3D] prueba de velocidad terminada; no se arma el video")
                    return 0
                conteo3d = (len(list(dir3.glob("[0-9]*.png"))), round(plan["total"] * plan["tresd"]["fps"]))
                cuadros = animacion.cuadros_3d(plan, dir3, plan["tresd"]["fps"])
            # cada subtítulo busca la altura donde no tape letras ni ojos
            cajas = json.loads((dir3 / "cajas.json").read_text(encoding="utf-8")) if cuadros else animacion.cajas_2d(plan)
            encuadre.elegir_alturas(cards, cajas, ajustes)
            subtitulos.escribir_ass(linea, ajustes, ass, g["escenas"], cards)
            aprobado &= etapa("Encuadre", "Supervisor de encuadre", supervisores.encuadres(encuadre.medir(cards, cajas, ajustes), estandares))
            video = animacion.filmar(plan, audio, ass, ajustes, carpeta / "video.mp4", tmp, cuadros, encima, fps)
            if modo_voz != "simulada":                      # los ojos y los oídos miden el video terminado y corrigen solos el sonido
                revision = revisores.todo(video, g, linea, plan, audio, ajustes, tmp, letras=revisores.letras_de(cards, ajustes),
                                          filmar=en3d and (lambda a: animacion.filmar(plan, audio, ass, ajustes, a, tmp, animacion.cuadros_3d(plan, dir3, plan["tresd"]["fps"]), encima, fps)))
            minutos_render = (datetime.datetime.now() - t_render).total_seconds() / 60
            res, duracion = supervisores.montaje(video, ajustes, estandares, conteo3d)
            res += supervisores.sin_silencio(video, estandares)
            if ia:
                res += supervisores.clips_ia(ia, estandares)
            aprobado &= etapa("Montaje", "Supervisor de montaje", res)
            if revision:
                aprobado &= etapa("Ojos y oídos", "Revisores del video terminado", supervisores.ojos_y_oidos(revision["notas"], estandares))
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "1.2", "-i", str(video), "-frames:v", "1",
                            str(carpeta / "portada.jpg")])
        # 8. Paquete de publicación
        (carpeta / "publicacion.txt").write_text(g.get("descripcion", "") + "\n\n" + " ".join(g.get("hashtags", [])) + "\n",
                                                 encoding="utf-8")

    pasan = sum(r["ok"] for r in resultados)
    estado = "APROBADO por los supervisores" if aprobado else "RECHAZADO"
    avisos = []
    if g.get("aviso"):
        avisos.append(g["aviso"])
    if g.get("formato") in ("curiosidad", "historia") and origen == "modelo":
        avisos.append(f"Formato {g.get('formato')}: los datos los escribió el modelo y nadie los ha verificado. Revisa las fuentes antes de publicar.")
    if modo_voz == "simulada":
        avisos.append("Voz simulada (sin sonido): este video solo sirve para revisar imagen y subtítulos.")
    avisos += (ia or {}).get("avisos", [])
    informe = [f"# {g['titulo']}", "", f"**Estado:** {estado}. {pasan} de {len(resultados)} estándares pasan.",
               f"**Duración:** {duracion:.1f} s. **Voz:** {modo_voz or 'no generada'}. **Guion:** {origen}.", ""]
    informe.append(f"**Tiempo de dibujo y montaje:** {minutos_render:.1f} min.")
    informe += [f"> {x}" for x in avisos] + ["", _tabla(resultados), ""]
    if jefe:
        minimo = ajustes.get("control", {}).get("calificacion_minima_jefe", 8)
        informe += ["## Revisión del jefe", "", f"**Calificación:** {jefe.get('calificacion')} de 10 (mínimo {minimo}).", ""]
        if len(vueltas_jefe) > 1:
            informe += ["El guion se reescribió con sus notas. Calificación de cada versión: "
                        + ", ".join(str(v.get("calificacion")) for v in vueltas_jefe) + ". Se usó la mejor.", ""]
        informe += [f"- Bien: {x}" for x in jefe.get("bien", [])] + [f"- Mejorar: {x}" for x in jefe.get("mejorar", [])]
        informe += [f"- Cifra dudosa: {x}" for x in jefe.get("cifras_dudosas", [])] + [""]
    if notas_numeros:
        informe += ["## Cifras que no coincidían con la voz (ya corregidas)", ""] + [f"- {x}" for x in notas_numeros] + [""]
    if notas_tomas:
        informe += ["## Cambios del director de tomas", ""] + [f"- {x}" for x in notas_tomas] + [""]
    if revision:
        informe += revisores.informe(revision)
    if ia:
        informe += motor_ia.informe(ia, plan)
    informe += ["## Bitácora", ""]
    informe += [f"- {b['etapa']}: {'aprobado' if b['aprobado'] else 'rechazado'} por {b['supervisor']}" for b in bitacora]
    (carpeta / "informe.md").write_text("\n".join(informe) + "\n", encoding="utf-8")
    registro = {"fecha": hoy, "titulo": g["titulo"], "protagonista": comedia.protagonista(g, ajustes), "cliente": g.get("cliente"), "sala": g.get("sala"), "version": g.get("version"), "puesta": g.get("puesta"), "accion": g.get("accion"), "lugar": plan.get("lugar"), "estado": estado, "duracion": round(duracion, 1), "voz": modo_voz,
                "origen_guion": origen, "estandares": resultados, "jefe": jefe, "vueltas_jefe": vueltas_jefe, "notas_numeros": notas_numeros, "notas_tomas": notas_tomas,
                "motor_ia": motor_ia.resumen(ia), "minutos_render": round(minutos_render, 1), "bitacora": bitacora, "avisos": avisos,
                "calificaciones": (revision or {}).get("notas", []), "corregido": (revision or {}).get("corregido", []), "ajustes": ajustes, "carpeta": carpeta.name}
    (carpeta / "informe.json").write_text(json.dumps(registro, ensure_ascii=False, indent=1), encoding="utf-8")
    hist = RAIZ / "historial"; hist.mkdir(exist_ok=True)
    shutil.copy(carpeta / "informe.json", hist / f"{carpeta.name}.json")
    print(f"\n{estado}: {pasan}/{len(resultados)} estándares. Carpeta: {carpeta}")
    sys.exit(0 if aprobado else 2)


if __name__ == "__main__":
    main()
