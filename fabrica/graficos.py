"""Gráficos animados encima del video, dibujados con HyperFrames (HeyGen, código abierto): la cifra grande del gancho,
la cuenta de lo que se va pagando y, en 2D, los carteles de cifras con números que ruedan.

Es un adorno: si falta Node o HyperFrames falla, el video sale con los carteles de siempre."""
import json, os, re, shutil, subprocess
from pathlib import Path
from . import encuadre, tomas as tomas_mod

RAIZ = Path(__file__).resolve().parent.parent
TALLER = RAIZ / "graficos"
AN, AL = 1080, 1920
CAJA_GANCHO = (130, 170, 950, 440)
CAJA_CUENTA = (120, 150, 960, 336)


def disponible(ajustes):
    return bool(ajustes.get("graficos", {}).get("activos", True)) and bool(shutil.which("node")) \
        and (TALLER / "node_modules" / "hyperframes").exists()


def _pesos(n):
    return f"${n:,.0f}"


def _dice(e, n):
    """¿La escena ya enseña esta cantidad?"""
    junto = " ".join(str(e.get(k) or "") for k in ("cifra", "cuenta")) + " " + str((e.get("contador") or {}).get("hasta", ""))
    return str(int(n)) in {x.replace(",", "") for x in re.findall(r"\d[\d,]*", junto)}


def _gancho(plan):
    t, e = plan.get("ticket"), plan["escenas"][0]
    c = plan.get("cartel") or {}
    if plan.get("formato") == "comedia" and c.get("grande"):       # la premisa del chiste, no la cifra
        texto = str(c["grande"])[:20]
        return {"tipo": "gancho", "ini": 0.12, "fin": round(min(e["fin"], 3.4), 3), "caja": CAJA_GANCHO,
                "texto": texto, "tamano": min(120, int(720 / (0.66 * len(texto)))), "chico": str(c.get("chico", ""))[:24]}
    texto = _pesos(t["abonos"] - t["contado"])
    return {"tipo": "gancho", "ini": 0.12, "fin": round(min(e["fin"], 3.0), 3), "caja": CAJA_GANCHO,
            "texto": texto, "tamano": min(150, int(720 / (0.62 * len(texto)))), "chico": "PAGADOS DE MÁS"}


def _cuenta(plan):
    """La cuenta corre desde que se dice el precio de contado hasta que se dice el total en abonos."""
    esc, t = plan["escenas"], plan["ticket"]
    ticket = next((k for k, e in enumerate(esc) if e["bloque"] == "ticket"), len(esc))
    a = next((k for k in range(1, ticket) if _dice(esc[k], t["contado"])), None)
    if a is None:
        return None
    b = next((k for k in range(a + 1, ticket) if _dice(esc[k], t["abonos"])), None)
    if b is None:
        return None
    ini, llega = esc[a]["ini"] + 0.3, esc[b]["ini"] + (esc[b].get("t_cuenta") or (0, 1.2))[1]
    if llega - ini < 3:
        return None
    n = max(4, min(14, int((llega - ini) / 1.1)))
    total, ancho = float(t["abonos"]), len(_pesos(t["abonos"]))
    pasos, rojo = [], False
    for k in range(1, n + 1):
        v = round(total * k / n)
        cambia = v > t["contado"] and not rojo
        rojo = rojo or cambia
        texto = _pesos(v)
        if len(texto) < ancho:                       # mismas ruedas siempre: se rellena con ceros
            texto = "$" + f"{v:0{ancho - 1},.0f}"
        pasos.append({"t": round(ini + (llega - 0.4 - ini) * (k - 1) / (n - 1), 3), "texto": texto, "parte": round(k / n, 4), "rojo": cambia})
    fin = min(esc[b]["fin"] + 1.5, esc[ticket]["ini"] if ticket < len(esc) else plan["total"])
    return {"tipo": "cuenta", "ini": round(ini, 3), "fin": round(fin, 3), "caja": CAJA_CUENTA, "rotulo": "Ya pagaste", "pasos": pasos,
            "meta": round(t["contado"] / total, 4), "nota": f"de contado {_pesos(t['contado'])}"}


def _cifras(plan):
    """Los carteles del motor 2D, en el mismo lugar y del mismo tamaño."""
    from . import animacion
    out = []
    for e, c in zip(plan["escenas"], animacion.carteles_2d(plan)):
        if not c or e["bloque"] == "ticket":
            continue
        cfg = e.get("contador")
        base = {"tipo": "cifra", "ini": round(e["ini"] + (0.0 if cfg or e.get("cuenta") else e.get("t_cartel", 0.3)), 3), "fin": round(e["fin"], 3), "caja": c,
                "color": tomas_mod.color_cifra(e)}
        if cfg:
            texto, modo = f"{cfg.get('prefijo', '$')}{float(cfg.get('hasta', 0)):,.0f}{cfg.get('sufijo', '')}", "rueda"
        elif e.get("cuenta"):
            texto, modo = e["cuenta"], "escribir"
        else:
            texto, modo = animacion.cifra_2d(e), ""
        tam = min((c[3] - c[1]) * 0.66, (c[2] - c[0] - 70) / max(1.0, encuadre.ancho_letras(texto, 1.0)))
        base.update(texto=texto, modo=modo, tamano=round(tam, 1))
        if modo:
            base["a"], base["b"] = (round(e["ini"] + x, 3) for x in e["t_cuenta"])
        out.append(base)
        e["cartel_aparte"] = True
    return out


def planear(plan, dos_d):
    """Decide qué gráficos lleva el video. Van arriba (gancho y cuenta) o en el lugar de los carteles (2D)."""
    piezas = []
    if plan.get("tomas") and plan.get("formato") == "comedia" and not plan.get("ticket") and (plan.get("cartel") or {}).get("grande"):
        piezas.append(_gancho(plan))
    elif plan.get("tomas") and plan.get("ticket") and plan["ticket"]["abonos"] > plan["ticket"]["contado"]:
        piezas += [x for x in (_gancho(plan), None if plan.get("formato") == "comedia" else _cuenta(plan)) if x]
    if dos_d and plan.get("tomas"):
        piezas += _cifras(plan)
    plan["graficos"] = piezas
    # donde hay un gráfico arriba, el letrero del escenario descansa
    for tk in plan.get("tomas") or []:
        tk["tapa_letrero"] = any(p["tipo"] != "cifra" and p["ini"] < tk["fin"] and p["fin"] > tk["ini"] for p in piezas)
    return piezas


def quitar(plan):
    plan["graficos"] = []
    for e in plan["escenas"]:
        e.pop("cartel_aparte", None)
    for tk in plan.get("tomas") or []:
        tk.pop("tapa_letrero", None)


def dibujar(plan, carpeta, fps):
    """Video transparente con los gráficos, o None si no se pudo."""
    taller = Path(carpeta) / "graficos"
    taller.mkdir(parents=True, exist_ok=True)
    shutil.copy(TALLER / "node_modules" / "gsap" / "dist" / "gsap.min.js", taller)
    shutil.copy(encuadre.FUENTE, taller)
    fin = max(p["fin"] for p in plan["graficos"]) + 0.1
    datos = json.dumps(plan["graficos"], ensure_ascii=False).replace("<", "\\u003c")
    html = (TALLER / "plantilla.html").read_text(encoding="utf-8").replace("__DURACION__", f"{fin:.3f}").replace("__DATOS__", datos)
    (taller / "index.html").write_text(html, encoding="utf-8")
    destino = taller / "graficos.mov"
    entorno = dict(os.environ, HYPERFRAMES_NO_TELEMETRY="1", DO_NOT_TRACK="1")      # no manda datos de uso a nadie
    entorno.pop("GEMINI_API_KEY", None)
    r = subprocess.run(["node", str(TALLER / "node_modules" / "hyperframes" / "bin" / "hyperframes.mjs"), "render", str(taller), "-o", str(destino),
                        "--format", "mov", "-f", str(fps), "--quiet"], cwd=taller, env=entorno, capture_output=True, text=True, timeout=900)
    if r.returncode != 0 or not destino.exists():
        raise RuntimeError((r.stdout + r.stderr)[-1200:])
    return destino
