"""Obrero de voz: convierte cada escena en audio y anota cuándo suena cada palabra."""
import asyncio, base64, difflib, json, os, re, subprocess, unicodedata, urllib.error, urllib.request
from pathlib import Path
from . import comedia, variedad


def _duracion(archivo):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(archivo)],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


async def _edge(texto, voz, velocidad, tono, destino):
    import edge_tts
    try:
        com = edge_tts.Communicate(texto, voz, rate=velocidad, pitch=tono, boundary="WordBoundary")
    except TypeError:
        com = edge_tts.Communicate(texto, voz, rate=velocidad, pitch=tono)
    marcas = []
    with open(destino, "wb") as f:
        async for c in com.stream():
            if c["type"] == "audio":
                f.write(c["data"])
            elif c["type"] == "WordBoundary":
                marcas.append((c["offset"] / 1e7, c["duration"] / 1e7))
    return marcas


def _repartir(palabras, inicio, fin):
    """Reparte el tiempo entre palabras según su largo (cuando no hay marcas exactas)."""
    total = sum(len(p) + 2 for p in palabras)
    t, out = inicio, []
    for p in palabras:
        d = (fin - inicio) * (len(p) + 2) / total
        out.append((t, t + d))
        t += d
    return out


def _normal(t):
    t = unicodedata.normalize("NFD", t.lower())
    return re.sub(r"[^a-z0-9ñ]", "", "".join(c for c in t if unicodedata.category(c) != "Mn"))


def _buscar_audio(j):
    """Encuentra el audio en la respuesta de Google sin depender de la forma exacta del JSON. Si viene en varios pedazos, los une."""
    pedazos = []

    def buscar(x):
        for k, y in x.items() if isinstance(x, dict) else enumerate(x) if isinstance(x, list) else ():
            if isinstance(y, str) and len(y) > 2000 and k == "data":
                pedazos.append(base64.b64decode(y))
            else:
                buscar(y)
    buscar(j)
    if not pedazos:
        raise RuntimeError("Google no devolvió audio: " + json.dumps(j)[:400])
    if len(pedazos) == 1:
        return pedazos[0]
    return b"".join(p[44:] if p[:4] == b"RIFF" else p for p in pedazos)


def _pedir_google(url, cuerpo):
    req = urllib.request.Request(url, data=json.dumps(cuerpo).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return _buscar_audio(json.load(r))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{e.code}: {e.read().decode(errors='replace')[:220]}")


def _google(frases, v, destino):
    """Una sola petición por personaje: la cuota gratuita de voz de Google es de pocas peticiones al día.
    frases = [(texto, cómo se dice)]. El texto se lee tal cual; la actuación va aparte, en "speech_metadata", para que no la lea en voz alta.
    Prueba el modelo de ajustes.yaml y, si no está, los modelos de voz que la llave sí tenga."""
    from . import modelo
    base = "https://generativelanguage.googleapis.com/v1beta"
    juntas = "\n\n".join(t for t, _ in frases)
    otros = modelo.modelos(lambda n, m: "tts" in n)
    datos, errores = None, []
    for nombre in [v["google_modelo"]] + [n for n in otros if n != v["google_modelo"]][:4]:
        def pedir(partes):
            return {"contents": [{"role": "user", "parts": partes}],
                    "generationConfig": {"responseModalities": ["AUDIO"],
                                         "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": v["google_voz"]}}}}}
        intentos = [
            (f"{base}/models/{nombre}:generateContent", pedir([{"text": t, "speech_metadata": {"style": e}} for t, e in frases])),
            (f"{base}/interactions",
             {"model": nombre, "response_format": {"type": "audio"}, "generation_config": {"speech_config": [{"voice": v["google_voz"]}]},
              "input": [{"type": "user_input", "content": [{"type": "text", "text": t, "annotations": [{"type": "speech_metadata", "style": e}]}
                                                           for t, e in frases]}]}),
            (f"{base}/models/{nombre}:generateContent", pedir([{"text": juntas}])),      # modelos anteriores: sin actuación, pero sin leer de más
        ]
        for url, cuerpo in intentos:
            try:
                datos = _pedir_google(url, cuerpo)
                dichas = (len(datos) - 44) / 48000            # segundos (24 kHz, 16 bits)
                if dichas < len(juntas.split()) / 6.5:
                    datos = None
                    raise RuntimeError(f"solo dijo {dichas:.1f} s; faltan frases")
                print(f"  [voz] voz de Google hecha con {nombre} (forma {1 + [c for _, c in intentos].index(cuerpo)})")
                break
            except Exception as e:
                errores.append(f"{nombre}: {e}")
                print(f"  [voz] {nombre} no pudo ({str(e)[:160]})")
        if datos:
            break
    if not datos:
        raise RuntimeError("ningún modelo de voz respondió; " + " | ".join(errores)[:300])
    crudo = Path(str(destino) + ".crudo")
    crudo.write_bytes(datos)
    entrada = ["-i", str(crudo)] if datos[:4] == b"RIFF" else ["-f", "s16le", "-ar", "24000", "-ac", "1", "-i", str(crudo)]
    # quita el silencio del principio y del final
    filtro = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
              "silenceremove=stop_periods=-1:stop_duration=0.4:stop_threshold=-35dB,areverse,"   # pausas de máximo 0.4 s
              "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.15,areverse")
    subprocess.run(["ffmpeg", "-y", "-v", "error", *entrada, "-af", filtro, "-ar", "44100", "-ac", "1", str(destino)], check=True)


def _oir_palabras(audio):
    """Escucha el audio y devuelve cada palabra con su tiempo (transcripción automática gratuita)."""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return []
    try:
        import numpy as np
        # se decodifica con ffmpeg para no depender del lector de audio de la librería
        crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", str(audio), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                               capture_output=True, check=True).stdout
        onda = np.frombuffer(crudo, dtype=np.float32)
        modelo = WhisperModel("small", device="cpu", compute_type="int8")
        segmentos, _ = modelo.transcribe(onda, language="es", word_timestamps=True, vad_filter=False)
        oidas = [(_normal(w.word), w.start, w.end) for s in segmentos for w in s.words if _normal(w.word)]
        print(f"  [voz] escuché {len(oidas)} palabras para sincronizar los subtítulos")
        return oidas
    except Exception as e:
        print(f"  [voz] no pude escuchar la voz para sincronizar ({type(e).__name__}: {str(e)[:120]}); reparto el tiempo por largo de palabra")
        return []


def alinear(palabras, oidas, dur):
    """Asigna un tiempo a cada palabra del guion usando lo que se oyó; lo que no coincide se reparte."""
    n = len(palabras)
    tiempos = [None] * n
    if oidas:
        sm = difflib.SequenceMatcher(None, [_normal(p) for p in palabras], [o[0] for o in oidas], autojunk=False)
        for a, b, k in sm.get_matching_blocks():
            for d in range(k):
                tiempos[a + d] = (oidas[b + d][1], oidas[b + d][2])
    i = 0
    while i < n:
        if tiempos[i] is not None:
            i += 1
            continue
        j = i
        while j < n and tiempos[j] is None:
            j += 1
        ini = tiempos[i - 1][1] if i > 0 else 0.02
        fin = tiempos[j][0] if j < n else dur - 0.05
        pesos = [len(p) + (6 if p[-1] in ".:!?" else 3 if p[-1] in ",;" else 1) for p in palabras[i:j]]
        t = ini
        for k, w in enumerate(pesos):
            d = max(0.0, fin - ini) * w / sum(pesos)
            tiempos[i + k] = (t, t + d)
            t += d
        i = j
    return tiempos


def _recortar_sobrante(audio, palabras, oidas, dur):
    """Si la voz dijo algo antes o después del guion (por ejemplo, leyó las
    instrucciones de estilo), se corta del audio y se recorren los tiempos."""
    if not oidas:
        return oidas, dur
    sm = difflib.SequenceMatcher(None, [_normal(p) for p in palabras], [o[0] for o in oidas], autojunk=False)
    bloques = [m for m in sm.get_matching_blocks() if m.size >= 2]
    if not bloques:
        return oidas, dur
    pri, ult = bloques[0], bloques[-1]
    ini, fin = 0.0, dur
    if pri.a <= 3 and pri.b > pri.a + 2:             # se oyeron palabras de más al principio
        ini = max(0.0, oidas[pri.b][1] - 0.35 * pri.a - 0.08)
    fa, fb = ult.a + ult.size, ult.b + ult.size
    if len(palabras) - fa <= 3 and len(oidas) - fb > len(palabras) - fa + 2:   # y al final
        fin = min(dur, oidas[fb - 1][2] + 0.35 * (len(palabras) - fa) + 0.25)
    if ini < 0.3 and dur - fin < 0.3:
        return oidas, dur
    tmp = Path(str(audio) + ".corte.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(audio), "-ss", f"{ini:.3f}", "-to", f"{fin:.3f}", str(tmp)], check=True)
    tmp.replace(audio)
    print(f"  [voz] la voz dijo cosas fuera del guion; corté {ini:.1f} s al inicio y {dur - fin:.1f} s al final: {' '.join(w for w, a, b in oidas if a < ini or b > fin)[:160]}")
    oidas = [(w, a - ini, b - ini) for w, a, b in oidas if a >= ini - 0.02 and b <= fin + 0.02]
    return oidas, _duracion(audio)


def _narrar_google(escenas, v, carpeta):
    final = carpeta / "voz.wav"
    _google([("\n".join(e["texto"] for e in escenas), v["estilo"])], v, final)
    dur = _duracion(final)
    todas = [p for e in escenas for p in e["texto"].split()]
    oidas = _oir_palabras(final)
    oidas, dur = _recortar_sobrante(final, todas, oidas, dur)
    minimo = float(v.get("duracion_minima", 0))
    if 0 < dur < minimo:                       # voz demasiado rápida: se frena un poco (máximo 12%)
        k = max(0.88, dur / (minimo + 1.0))
        tmp = carpeta / "voz.lenta.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(final), "-af", f"atempo={k:.4f}", str(tmp)], check=True)
        tmp.replace(final)
        oidas = [(w, a / k, b / k) for w, a, b in oidas]
        print(f"  [voz] la voz salió rápida ({dur:.1f} s); la frené {round((1 - k) * 100)}%")
        dur = _duracion(final)
    tiempos = alinear(todas, oidas, dur)
    for i in range(len(tiempos) - 1):          # la palabra se queda en pantalla durante la pausa
        if tiempos[i + 1][0] - tiempos[i][1] > 0.3:
            tiempos[i] = (tiempos[i][0], tiempos[i + 1][0] - 0.3)
    linea, k = [], 0
    for i, esc in enumerate(escenas):
        ps = esc["texto"].split()
        ts = tiempos[k:k + len(ps)]
        k += len(ps)
        linea.append({"indice": i, "palabras": [{"texto": p, "inicio": round(a, 3), "fin": round(b, 3)} for p, (a, b) in zip(ps, ts)]})
    for i, e in enumerate(linea):      # cada escena dura hasta que empieza la siguiente
        e["inicio"] = 0.0 if i == 0 else linea[i]["palabras"][0]["inicio"]
    for i, e in enumerate(linea):
        e["fin"] = linea[i + 1]["inicio"] if i + 1 < len(linea) else round(dur, 3)
    return final, linea, ("google" if oidas else "google (tiempos estimados)")


def _cortes(audio, trozos):
    """Dónde empieza y termina cada frase dentro del audio: a media pausa, en el punto más callado."""
    import numpy as np
    crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", str(audio), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"], capture_output=True, check=True).stdout
    onda = np.frombuffer(crudo, dtype=np.float32)
    fuerza = np.sqrt(np.convolve(onda ** 2, np.ones(480) / 480, mode="same"))
    out = [0.0]
    for a, b in zip(trozos, trozos[1:]):
        i, f = int(max(0, a[-1][1] - 0.12) * 16000), int((b[0][0] + 0.06) * 16000)
        out.append((i + int(np.argmin(fuerza[i:f]))) / 16000 if f - i > 200 else (a[-1][1] + b[0][0]) / 2)
    return out + [len(onda) / 16000]


def _arranque(audio, desde, palabra):
    """Dónde empieza a sonar la frase: a veces la primera palabra se detecta tarde y se perdería su inicio."""
    import numpy as np
    ini = max(0.0, desde)
    crudo = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{ini:.3f}", "-t", f"{max(0.05, palabra - ini + 0.1):.3f}", "-i", str(audio),
                            "-f", "f32le", "-ac", "1", "-ar", "16000", "-"], capture_output=True, check=True).stdout
    onda = np.frombuffer(crudo, dtype=np.float32)
    n = len(onda) // 160
    fuerza = np.sqrt((onda[:n * 160].reshape(n, 160) ** 2).mean(axis=1)) if n else np.zeros(1)
    k = min(n - 1, int((palabra - ini) * 100))
    while k > 0 and (fuerza[k] > 0.008 or fuerza[max(0, k - 12):k].max() > 0.008):      # hacia atrás hasta encontrar silencio de verdad
        k -= 1
    return min(palabra, ini + max(0, k) / 100)


def _narrar_dialogo(escenas, v, carpeta):
    """Una petición de voz por personaje (así nunca se confunden las voces); luego se intercalan las frases como plática."""
    piezas, aprox = [None] * len(escenas), False
    for quien in dict.fromkeys(comedia.quien(e) for e in escenas):
        suyas = [i for i, e in enumerate(escenas) if comedia.quien(e) == quien]
        nombre, estilo = comedia.VOCES[v.get("protagonista", quien) if quien == "tepalcate" else quien]
        if quien == "terco":                                 # el cliente de hoy trae su propia voz
            nombre = variedad.CLIENTES[variedad.cliente(v)]["voz"]
        nombre, estilo = (v.get("voces") or {}).get(quien, nombre), estilo
        audio = carpeta / f"voz_{quien}.wav"
        _google([(escenas[i]["texto"], ", ".join(x for x in (estilo, str(escenas[i].get("actua") or "").strip("[] ")) if x)) for i in suyas],
                {**v, "google_voz": nombre}, audio)
        dur, todas = _duracion(audio), [p for i in suyas for p in escenas[i]["texto"].split()]
        oidas = _oir_palabras(audio)
        aprox = aprox or not oidas
        oidas, dur = _recortar_sobrante(audio, todas, oidas, dur)
        tiempos, trozos, k = alinear(todas, oidas, dur), [], 0
        for i in suyas:
            n = len(escenas[i]["texto"].split())
            trozos.append(tiempos[k:k + n])
            k += n
        cortes = _cortes(audio, trozos)
        for i, ts, a, b in zip(suyas, trozos, cortes, cortes[1:]):
            a, b = max(a, _arranque(audio, a, ts[0][0]) - 0.06), min(b, ts[-1][1] + 0.35)      # la risa o el suspiro del final cabe
            wav = carpeta / f"frase_{i:02d}.wav"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(audio), "-af",
                            f"atrim={a:.3f}:{b:.3f},asetpts=N/SR/TB,afade=t=in:d=0.01,afade=t=out:st={max(0, b - a - 0.03):.3f}:d=0.03",
                            "-ar", "44100", "-ac", "1", str(wav)], check=True)
            r = subprocess.run(["ffmpeg", "-v", "info", "-i", str(wav), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
            m = re.search(r"mean_volume: (-?[\d.]+)", r)
            piezas[i] = {"wav": wav, "dur": _duracion(wav), "ts": [(max(0, x - a), max(0, y - a)) for x, y in ts], "db": float(m.group(1)) if m else -20.0}
        print(f"  [voz] {quien}: {len(suyas)} frases con la voz {nombre}")
    habla = sum(p["dur"] for p in piezas)
    callado = sum(comedia.silencio(e) for e in escenas)
    aire = min(0.32, max(0.05, (float(v.get("duracion_minima", 56)) - habla - callado) / max(1, len(piezas) - 1)))
    ritmo = max(1.0, min(1.18, (habla + aire * (len(piezas) - 1)) / max(1.0, 72.0 - callado)))      # más de 75 s ya no cumple: se apura un poco
    if ritmo > 1.0:
        print(f"  [voz] la plática salió larga; la apuré {round((ritmo - 1) * 100)}%")
    linea, t, partes, filtros = [], 0.0, [], []
    for i, (e, p) in enumerate(zip(escenas, piezas)):
        ws = [{"texto": w, "inicio": round(t + a / ritmo, 3), "fin": round(t + max(b, a + 0.05) / ritmo, 3)} for w, (a, b) in zip(e["texto"].split(), p["ts"])]
        for x, y in zip(ws, ws[1:]):                     # la palabra se queda en pantalla durante la pausa
            if y["inicio"] - x["fin"] > 0.3:
                x["fin"] = round(y["inicio"] - 0.3, 3)
        d = max(1.05, p["dur"] / ritmo + (aire if i + 1 < len(piezas) else 0.95))      # al final cabe el redoble
        linea.append({"indice": i, "palabras": ws, "inicio": round(t, 3), "fin": round(t + d, 3)})
        sube = max(-8.0, min(10.0, -19.0 - p["db"]))     # todos se oyen igual de fuerte
        filtros.append(f"[{i}:a]atempo={ritmo:.4f},volume={sube:.1f}dB,alimiter=limit=0.9,aresample=44100,apad=whole_dur={d:.3f},atrim=0:{d:.3f}[p{i}]")
        partes += ["-i", str(p["wav"])]
        t += d
    for a, b in zip(linea, linea[1:]):
        if a["palabras"][-1]["fin"] < b["palabras"][0]["inicio"] - 0.55:
            a["palabras"][-1]["fin"] = round(b["palabras"][0]["inicio"] - 0.5, 3)
    final = carpeta / "voz.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", *partes, "-filter_complex",
                    ";".join(filtros) + ";" + "".join(f"[p{i}]" for i in range(len(piezas))) + f"concat=n={len(piezas)}:v=0:a=1[o]",
                    "-map", "[o]", "-ar", "44100", "-ac", "1", str(final)], check=True)
    return final, linea, "google (tiempos estimados)" if aprox else "google"


def narrar(escenas, ajustes, carpeta, simulada=False, dialogo=False):
    """Devuelve (audio_final, lista de escenas con inicio, fin y palabras con tiempos, modo)."""
    carpeta = Path(carpeta); carpeta.mkdir(parents=True, exist_ok=True)
    v = ajustes["voz"]
    if not simulada and v.get("proveedor") == "google":
        if os.environ.get("GEMINI_API_KEY"):
            try:
                final, linea, modo = (_narrar_dialogo if dialogo else _narrar_google)(escenas, v, carpeta)
                (carpeta / "tiempos.json").write_text(json.dumps(linea, ensure_ascii=False, indent=1))
                return final, linea, modo
            except Exception as e:
                print(f"  [voz] Google no respondió ({e}); uso la voz de respaldo")
        else:
            print("  [voz] Falta la llave GEMINI_API_KEY; uso la voz de respaldo")
    modo = "simulada" if simulada else "edge-tts"
    partes, linea, t0 = [], [], 0.0
    for i, esc in enumerate(escenas):
        palabras = esc["texto"].split()
        wav = carpeta / f"voz_{i:02d}.wav"
        marcas = []
        if modo == "edge-tts":
            mp3 = carpeta / f"voz_{i:02d}.mp3"
            try:
                marcas = asyncio.run(_edge(esc["texto"], v["nombre"], v["velocidad"], v["tono"], mp3))
                fin_voz = (marcas[-1][0] + marcas[-1][1] + 0.10) if marcas else None
                cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(mp3)]
                if fin_voz:
                    cmd += ["-t", f"{fin_voz:.3f}"]
                subprocess.run(cmd + ["-ar", "44100", "-ac", "1", str(wav)], check=True)
            except Exception as e:
                if i > 0:
                    raise
                print(f"  [voz] edge-tts no respondió ({type(e).__name__}); uso voz simulada")
                modo = "simulada"
        if modo == "simulada":
            dur = max(1.2, len(palabras) / 3.2)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                            "-t", f"{dur:.3f}", str(wav)], check=True)
        dur = _duracion(wav)
        if len(marcas) == len(palabras):
            tiempos = [(a, a + b) for a, b in marcas]
        else:
            tiempos = _repartir(palabras, 0.03, dur - 0.05)
        linea.append({"indice": i, "inicio": round(t0, 3), "fin": round(t0 + dur, 3),
                      "palabras": [{"texto": p, "inicio": round(t0 + a, 3), "fin": round(t0 + b, 3)}
                                   for p, (a, b) in zip(palabras, tiempos)]})
        partes.append(wav)
        t0 += dur
    lista = carpeta / "voz.txt"
    lista.write_text("".join(f"file '{p.name}'\n" for p in partes))
    final = carpeta / "voz.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy", str(final)],
                   check=True)
    (carpeta / "tiempos.json").write_text(json.dumps(linea, ensure_ascii=False, indent=1))
    return final, linea, modo


def insertar_pausa(audio, linea, idx, seg):
    """Silencio dramático antes de la frase idx (la revelación): es el único silencio largo permitido."""
    if idx <= 0 or seg <= 0:
        return linea, None
    corte = linea[idx]["palabras"][0]["inicio"] - 0.03
    tmp = Path(str(audio) + ".pausa.wav")
    filtro = (f"[0:a]atrim=0:{corte:.3f},asetpts=N/SR/TB[a];[0:a]atrim={corte:.3f},asetpts=N/SR/TB[b];"
              f"anullsrc=r=44100:cl=mono,atrim=0:{seg:.3f}[s];[a][s][b]concat=n=3:v=0:a=1[o]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(audio), "-filter_complex", filtro, "-map", "[o]",
                    "-ar", "44100", "-ac", "1", str(tmp)], check=True)
    tmp.replace(audio)
    for j, e in enumerate(linea):
        for w in e["palabras"]:
            if w["inicio"] >= corte:
                w["inicio"] = round(w["inicio"] + seg, 3)
                w["fin"] = round(w["fin"] + seg, 3)
        if j >= idx:
            e["inicio"] = round(e["inicio"] + seg, 3) if j > idx else e["inicio"]
            e["fin"] = round(e["fin"] + seg, 3)
    linea[idx - 1]["fin"] = linea[idx]["inicio"] = round(corte + seg, 3)
    linea[idx]["pausa_antes"] = seg
    return linea, (corte, corte + seg)


def alargar_final(audio, linea, seg):
    """Silencio al final, para el chiste que se ve después de la última frase."""
    ini, total = linea[-1]["palabras"][-1]["fin"], round(linea[-1]["fin"] + seg, 3)
    tmp = Path(str(audio) + ".final.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(audio), "-af", f"apad=whole_dur={total:.3f}", "-ar", "44100", "-ac", "1", str(tmp)], check=True)
    tmp.replace(audio)
    linea[-1]["fin"] = total
    return linea, (ini, total)


def volumen(audio, por_segundo=30):
    """Qué tan fuerte suena la voz en cada instante (0 a 1), para mover la boca con ella."""
    import numpy as np
    crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", str(audio), "-ac", "1", "-ar", "12000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(crudo, dtype=np.int16).astype(np.float32) / 32768
    paso = 12000 // por_segundo
    x = x[: len(x) // paso * paso].reshape(-1, paso)
    if not len(x):
        return []
    f = np.sqrt((x ** 2).mean(axis=1))
    f = f / max(1e-4, float(np.percentile(f, 92)))
    return [round(float(min(1.0, v)), 2) for v in f]
