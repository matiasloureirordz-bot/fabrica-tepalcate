"""Obrero de voz: convierte cada escena en audio y anota cuándo suena cada palabra."""
import asyncio, base64, difflib, json, os, re, subprocess, unicodedata, urllib.error, urllib.request
from pathlib import Path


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
    """Encuentra el audio en la respuesta de Google sin depender de la forma exacta del JSON."""
    mejor = ""
    pila = [j]
    while pila:
        x = pila.pop()
        if isinstance(x, dict):
            pila.extend(x.values())
        elif isinstance(x, list):
            pila.extend(x)
        elif isinstance(x, str) and len(x) > len(mejor) and len(x) > 2000:
            mejor = x
    if not mejor:
        raise RuntimeError("Google no devolvió audio: " + json.dumps(j)[:400])
    return base64.b64decode(mejor)


def _pedir_google(url, cuerpo):
    req = urllib.request.Request(url, data=json.dumps(cuerpo).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return _buscar_audio(json.load(r))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{e.code}: {e.read().decode(errors='replace')[:220]}")


def _google(texto, v, destino):
    """Una sola petición por video: la cuota gratuita de voz de Google es de pocas peticiones al día.
    Prueba el modelo de ajustes.yaml y, si no está, los modelos de voz que la llave sí tenga."""
    from . import modelo
    base = "https://generativelanguage.googleapis.com/v1beta"
    entrada = f"Lee en voz alta únicamente el guion (no leas estas instrucciones). Estilo: {v['estilo']}.\n\nGuion:\n{texto}"
    otros = modelo.modelos(lambda n, m: "tts" in n)
    datos, errores = None, []
    for nombre in [v["google_modelo"]] + [n for n in otros if n != v["google_modelo"]][:4]:
        intentos = [
            (f"{base}/models/{nombre}:generateContent",
             {"contents": [{"parts": [{"text": entrada}]}],
              "generationConfig": {"responseModalities": ["AUDIO"],
                                   "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": v["google_voz"]}}}}}),
            (f"{base}/interactions",
             {"model": nombre, "input": entrada, "response_format": {"type": "audio"},
              "generation_config": {"speech_config": [{"voice": v["google_voz"]}]}}),
        ]
        for url, cuerpo in intentos:
            try:
                datos = _pedir_google(url, cuerpo)
                print(f"  [voz] voz de Google hecha con {nombre}")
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
    print(f"  [voz] la voz dijo cosas fuera del guion; corté {ini:.1f} s al inicio y {dur - fin:.1f} s al final")
    oidas = [(w, a - ini, b - ini) for w, a, b in oidas if a >= ini - 0.02 and b <= fin + 0.02]
    return oidas, _duracion(audio)


def _narrar_google(escenas, v, carpeta):
    final = carpeta / "voz.wav"
    _google("\n".join(e["texto"] for e in escenas), v, final)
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


def narrar(escenas, ajustes, carpeta, simulada=False):
    """Devuelve (audio_final, lista de escenas con inicio, fin y palabras con tiempos, modo)."""
    carpeta = Path(carpeta); carpeta.mkdir(parents=True, exist_ok=True)
    v = ajustes["voz"]
    if not simulada and v.get("proveedor") == "google":
        if os.environ.get("GEMINI_API_KEY"):
            try:
                final, linea, modo = _narrar_google(escenas, v, carpeta)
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
