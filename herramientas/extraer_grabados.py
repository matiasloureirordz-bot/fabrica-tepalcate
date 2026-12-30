"""Convierte movimientos grabados de personas reales en fabrica/grabados.npz (ver fabrica/grabados.py). Solo se corre para agregar uno.

Los datos son de mocap.cs.cmu.edu, que los deja usar gratis para todo menos revenderlos sueltos ("free for all uses"). La base se
hizo con apoyo de NSF EIA-0196217. Se bajan ya convertidos de huggingface.co/datasets/codepawl/cmu-mocap-glb.

    python3 herramientas/extraer_grabados.py carpeta-temporal"""
import json
import struct
import sys
import urllib.request
from pathlib import Path

import numpy as np

FPS = 30
BASE = "https://huggingface.co/datasets/codepawl/cmu-mocap-glb/resolve/main/"
CLIPS = {                                  # nombre: (grabación de cada quien, desde, hasta); si cada quien empieza en otro segundo: (.., (uno, otro), duración)
    "jalon": (("18_03", "19_03"), 0.0, 4.9),            # uno jala al otro de la mano y el otro se resiste
    "forcejeo": (("18_06", "19_06"), 0.0, 3.4),         # lo jala del codo, y se jalan de ida y vuelta
    "discusion": (("18_11", "19_11"), 5.6, 13.2),       # pleito de palabras con manotazos al aire
    "reclamo": (("18_10", "19_10"), 8.5, 13.6),
    "platica": (("18_08", "19_08"), 0.5, 16.8),         # dos personas platicando: la vida de todos los días
    "tropiezo": (("105_59",), 0.0, 2.6),                # da la vuelta entera tropezándose
    "resbalon": (("90_17",), 1.8, 5.0),                 # pisa una cáscara de plátano
    "tapete": (("90_18",), 0.4, 2.4),                   # le jalan el tapete
    # boxeadores que entrenaban solos: se juntaron los ratos en que los golpes de uno caen entre los del otro (ver GOLPES en grabados.py)
    "golpes1": (("14_01", "141_14"), (22.6, 0.2), 3.7),
    "golpes2": (("14_01", "13_18"), (5.0, 13.4), 3.7),
}


def _gira(q):
    x, y, z, w = np.moveaxis(q / np.linalg.norm(q, axis=-1, keepdims=True), -1, 0)
    return np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
                     2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1).reshape(q.shape[:-1] + (3, 3))


def lee(archivo):
    """Lugar y giro de cada hueso, 30 veces por segundo, en metros y con z hacia arriba."""
    b = Path(archivo).read_bytes()
    largo = struct.unpack("<I", b[12:16])[0]
    j, B = json.loads(b[20:20 + largo]), b[28 + largo:]
    def dato(i):
        a, n = j["accessors"][i], {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[j["accessors"][i]["type"]]
        v = j["bufferViews"][a["bufferView"]]
        return np.frombuffer(B, np.float32, a["count"] * n, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, n).astype(float)
    A, N, mueve, dura = j["animations"][0], j["nodes"], {}, 0
    for c in A["channels"]:
        s = A["samplers"][c["sampler"]]
        t = dato(s["input"])[:, 0]
        dura = max(dura, t[-1])
        mueve[c["target"]["node"], c["target"]["path"]] = (t, dato(s["output"]))
    ts = np.arange(0, dura, 1 / FPS)
    P, R, nombre = np.zeros((len(ts), len(N), 3)), np.zeros((len(ts), len(N), 3, 3)), {}
    entre = lambda m: np.stack([np.interp(ts, m[0], m[1][:, k]) for k in range(m[1].shape[1])], 1)
    def baja(i, p, r):
        nombre[N[i]["name"]] = i
        t, q = np.tile(N[i].get("translation", [0, 0, 0]), (len(ts), 1)), np.tile(N[i].get("rotation", [0, 0, 0, 1]), (len(ts), 1))
        if (i, "translation") in mueve:
            t = entre(mueve[i, "translation"])
        if (i, "rotation") in mueve:
            tt, o = mueve[i, "rotation"]
            for k in range(1, len(o)):
                if o[k] @ o[k - 1] < 0:
                    o[k] *= -1
            q = entre((tt, o))
        P[:, i], R[:, i] = p + np.einsum("tij,tj->ti", r, t), r @ _gira(q)
        for c in N[i].get("children") or ():
            baja(c, P[:, i], R[:, i])
    hijos = {c for x in N for c in x.get("children") or ()}
    for i in range(len(N)):
        if i not in hijos:
            baja(i, np.zeros((len(ts), 3)), np.tile(np.eye(3), (len(ts), 1, 1)))
    G = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.0]])
    return nombre, P @ G.T, G @ R @ G.T


def _z(a):
    c, s, o, u = np.cos(a), np.sin(a), np.zeros_like(a), np.ones_like(a)
    return np.stack([c, -s, o, s, c, o, o, o, u], -1).reshape(-1, 3, 3)


def persona(archivo, desde, hasta):
    """Lo que necesita la caricatura, medido desde su propio frente (-y) y sin medidas de cuerpo humano."""
    n, P, R = lee(archivo)
    p = lambda q: P[:, n[q]]
    # los huesos en reposo ven hacia +z del archivo, que aquí es -y: igual que los personajes
    frente = -R[:, n["root"]][:, :, 1]
    mal = np.hypot(frente[:, 0], frente[:, 1]) < 0.5         # acostado no hay frente: se queda el último
    yaw = np.arctan2(frente[:, 0], -frente[:, 1])
    for k in range(1, len(yaw)):
        yaw[k] = yaw[k - 1] if mal[k] else yaw[k - 1] + (yaw[k] - yaw[k - 1] + np.pi) % (2 * np.pi) - np.pi
    D = _z(-yaw)
    local = lambda v: np.einsum("tij,tj->ti", D, v)
    pecho, cabeza = D @ R[:, n["thorax"]], np.swapaxes(R[:, n["thorax"]], 1, 2) @ R[:, n["head"]]
    ang = lambda M: np.stack([np.arctan2(M[:, 2, 1], M[:, 2, 2]), np.arctan2(-M[:, 2, 0], np.hypot(M[:, 2, 1], M[:, 2, 2])), np.arctan2(M[:, 1, 0], M[:, 0, 0])], 1)
    sale = dict(raiz=np.column_stack([p("root"), yaw]), tronco=ang(pecho), cab=ang(cabeza), cadera=(D @ R[:, n["root"]]).reshape(-1, 9))
    for lado, s in (("l", "d"), ("r", "i")):                 # su izquierda queda del lado +x
        brazo = sum(np.linalg.norm(P[0, n[lado + b]] - P[0, n[lado + a]]) for a, b in (("humerus", "radius"), ("radius", "wrist"), ("wrist", "hand")))
        mano = np.einsum("tji,tj->ti", R[:, n["thorax"]], p(lado + "hand") - p(lado + "humerus")) / brazo
        pierna = sum(np.linalg.norm(P[0, n[lado + b]] - P[0, n[lado + a]]) for a, b in (("femur", "tibia"), ("tibia", "foot")))
        sale["mano" + s], sale["pie" + s] = mano, local(p(lado + "foot") - p("root")) / pierna
    a, b = int(desde * FPS), int(hasta * FPS)
    return {k: v[a:b].astype(np.float32) for k, v in sale.items()}


def main(carpeta):
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    fichas, sale = None, {}
    for nombre, (quienes, desde, hasta) in CLIPS.items():
        for k, q in enumerate(quienes):
            f = carpeta / f"{q}.glb"
            if not f.exists():
                fichas = fichas or [json.loads(x) for x in urllib.request.urlopen(BASE + "metadata.jsonl").read().decode().splitlines()]
                f.write_bytes(urllib.request.urlopen(BASE + next(x["files"]["skeleton"] for x in fichas if x["id"].startswith(q + "-"))).read())
            a, b = (desde[k], desde[k] + hasta) if isinstance(desde, tuple) else (desde, hasta)
            for c, v in persona(f, a, b).items():
                sale[f"{nombre}.{k}.{c}"] = np.round(v, 4)
    np.savez_compressed(Path(__file__).parents[1] / "fabrica" / "grabados.npz", **sale)


if __name__ == "__main__":
    main(sys.argv[1])
