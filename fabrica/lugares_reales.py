"""Los lugares de verdad donde salen el gancho y el final, para que los videos no se parezcan entre sí.

Cada lugar es una foto de 360 grados (Poly Haven, dominio público): la foto rodea a los personajes, hace de piso y da su
propia luz. "jacarandas" es la calle armada pieza por pieza en realista.py. Los de LUGARES tienen sus fotos en
texturas/lugares/; los de lugares.yaml se bajan el día que les toca (`traer`) y su luz se mide sola (`preparar`)."""
import hashlib
import json
import math
import subprocess
import sys
import urllib.request
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
FOTOS = "https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/{t}/{foto}_{t}.hdr"
LEJOS = 60.0                              # a qué distancia queda el fondo
# mira = qué parte de la foto queda de frente (0 a 1, de izquierda a derecha); sol = (de dónde viene en la foto, qué tan alto, fuerza, color)
# frente = luz suave a la cara; ambiente = cuánto alumbra la foto; luz = qué tan claro sale todo; alto = altura desde donde se tomó la foto
# foto = cuánto más clara se ve la foto, si salió oscura; color = qué tan vivos salen sus colores
LUGARES = {
    "jacarandas": None,
    "plaza":     {"mira": 0.15, "sol": (0.55, 38, 3.0, (1, .90, .76)), "frente": 420, "ambiente": 1.0, "luz": 0.7, "alto": 3.4},
    "paraguas":  {"mira": 0.47, "sol": (0.05, 45, 2.0, (1, .93, .84)), "frente": 420, "ambiente": 1.0, "luz": 0.7, "alto": 3.4},
    "noche":     {"mira": 0.28, "sol": (0.05, 40, 1.4, (1, .74, .45)), "frente": 420, "ambiente": 0.9, "luz": 0.75, "alto": 3.4, "color": 1.4},
    "playa":     {"mira": 0.36, "sol": (0.60, 36, 4.0, (1, .92, .78)), "frente": 420, "ambiente": 1.0, "luz": 0.95, "alto": 3.4, "color": 1.35},
    "desierto":  {"mira": 0.20, "sol": (0.61, 47, 4.0, (1, .92, .78)), "frente": 380, "ambiente": 1.0, "luz": 0.7, "alto": 3.4},
    "callejon":  {"mira": 0.85, "sol": (0.50, 40, 3.0, (1, .90, .76)), "frente": 420, "ambiente": 1.0, "luz": 0.7, "alto": 5.0},
    "casona":    {"mira": 0.91, "sol": (0.62, 26, 5.0, (1, .80, .56)), "frente": 480, "ambiente": 1.0, "luz": 0.8, "alto": 3.4, "foto": 2.6, "color": 1.5},
    "parque":    {"mira": 0.50, "sol": (0.35, 35, 1.6, (1, .76, .46)), "frente": 420, "ambiente": 0.9, "luz": 0.7, "alto": 3.4},
}

TIPO = {"jacarandas": "calle", "plaza": "plaza", "paraguas": "plaza", "noche": "plaza", "playa": "playa", "desierto": "campo", "callejon": "calle",
        "casona": "calle", "parque": "parque"}
NOCHE = {"noche", "parque"}
# para que combine con la sala del guion (variedad.py): si están en la playa, afuera también es la playa. "noche" = lugares de noche.
# Las salas que no están aquí van con cualquier lugar de ciudad.
COMBINA = {"playa": ("playa",), "azotea": ("noche", "azotea"), "parque": ("parque",), "hogar": ("casa",), "gimnasio": ("gimnasio", "calle", "parque"),
           "taqueria": ("negocio", "calle", "plaza"), "tienda": ("negocio", "calle"), "mercado": ("negocio", "calle", "plaza"),
           "banco": ("oficina", "calle", "plaza"), "juzgado": ("oficina", "plaza", "calle"), "camion": ("calle", "plaza")}
DE_NOCHE = {("azotea", 1), ("playa", 3), ("parque", 3), ("camion", 3)}      # las salas al aire libre donde esa "version" del guion es de noche
CIUDAD = ("casa", "calle", "azotea", "negocio", "plaza", "parque", "oficina")      # el campo, el gimnasio y la playa solo si van con la sala o el guion los pide


def lista():
    """Todos los lugares: {nombre: {"tipo", "noche", "foto", "mira", "techo"}}. Los que no traen "foto" ya están en texturas/lugares/."""
    todos = {k: {"tipo": TIPO[k], "noche": k in NOCHE} for k in LUGARES}
    try:
        hojas = yaml.safe_load((RAIZ / "lugares.yaml").read_text(encoding="utf-8")) or {}
        for tipo, suyos in hojas.items():
            for k, d in (suyos or {}).items():
                if k not in LUGARES:
                    todos[k] = {"tipo": tipo, "noche": False, "techo": False, "mira": 0.5, **d}
    except (OSError, ValueError, AttributeError, TypeError, yaml.YAMLError) as ex:      # un renglón mal escrito no detiene el video
        print(f"  [lugares] no se pudo leer lugares.yaml: {ex}")
    return todos


def _usados(historial):
    """Los lugares de cada video, del más nuevo al más viejo."""
    sale = []
    for f in sorted(historial.glob("*.json"), key=lambda f: f.name, reverse=True):
        try:
            sale.append(json.loads(f.read_text(encoding="utf-8")).get("lugar"))
        except (OSError, ValueError):
            continue
    return [x for x in sale if x]


def escoger(plan, ajustes, historial, solo=None):
    """El lugar que pide el guion ("lugar") o, si no pide, uno que combine con su sala. No se repite ninguno hasta que salieron todos,
    y dos videos seguidos no salen en el mismo tipo de lugar. `solo` = escoger nada más entre estos."""
    todos = lista()
    quita = set(((ajustes.get("imagen") or {}).get("realista") or {}).get("sin_lugares") or ())
    todos = {k: d for k, d in todos.items() if k not in quita and (solo is None or k in solo)}
    if plan.get("lugar") in todos:
        return plan["lugar"]
    van = COMBINA.get(plan.get("sala"), CIUDAD)
    hay = [k for k, d in todos.items() if d["tipo"] in van or (d["noche"] and "noche" in van)]
    if not hay:                                          # nada combina: el video se queda en su sala
        return None
    hora = (plan.get("sala"), plan.get("version") or 1)
    if hora[0] in {s for s, _ in DE_NOCHE}:              # afuera es la misma hora que en la sala
        hay = [k for k in hay if bool(todos[k]["noche"]) == (hora in DE_NOCHE)] or hay
    usados = _usados(historial)
    fotos = lambda k: (todos.get(k) or {}).get("foto") or k      # dos vistas de la misma foto cuentan como el mismo lugar por un tiempo
    libres = [k for k in hay if k not in usados]
    if not libres:                                       # ya salieron todos: siguen los que llevan más tiempo sin salir
        libres = sorted(hay, key=usados.index, reverse=True)[:max(1, len(hay) // 3)]
    for evita in (lambda k: fotos(k) not in {fotos(u) for u in usados[:20]}, lambda k: not usados or todos[k]["tipo"] != (todos.get(usados[0]) or {}).get("tipo")):
        libres = [k for k in libres if evita(k)] or libres
    return libres[int(hashlib.sha256(str(plan.get("titulo", "")).encode()).hexdigest(), 16) % len(libres)]


def traer(nombre, carpeta, tam="4k"):
    """Baja la foto del lugar y la deja lista en `carpeta`. Falla si no se puede, para que se escoja otro."""
    d = lista()[nombre]
    if not d.get("foto") or (Path(carpeta) / f"{nombre}.json").exists():
        return
    Path(carpeta).mkdir(parents=True, exist_ok=True)
    cruda = Path(carpeta) / f"{nombre}-cruda.hdr"
    try:
        pide = urllib.request.Request(FOTOS.format(t=tam, foto=d["foto"]), headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(pide, timeout=120) as r:
            cruda.write_bytes(r.read())
        # aparte, para que Blender no se quede cargado en la fábrica
        subprocess.run([sys.executable, "-W", "ignore", "-m", "fabrica.lugares_reales", str(cruda), str(Path(carpeta) / nombre), json.dumps(d)], cwd=RAIZ, check=True, timeout=300)
    finally:
        cruda.unlink(missing_ok=True)


def del_dia(plan, ajustes, historial, carpeta):
    """El lugar de este video, con sus fotos ya en `carpeta`. Si no se pueden bajar, uno de los que siempre están."""
    lugar = escoger(plan, ajustes, historial)
    if not lugar or lugar in LUGARES:
        return lugar
    for _ in range(2):
        try:
            traer(lugar, carpeta)
            return lugar
        except Exception as ex:
            print(f"  [lugares] no se pudo traer {lugar}: {ex}")
    return escoger({**plan, "lugar": None}, ajustes, historial, solo=set(LUGARES))


def preparar(cruda, sale, d):
    """De la foto completa saca el fondo (jpg), la luz (hdr chica) y sus medidas (json): de dónde viene el sol, qué tan fuerte y qué tan claro sale."""
    import bpy
    import numpy as np
    from PIL import Image
    i = bpy.data.images.load(str(cruda))
    w, h = i.size
    f = np.empty(w * h * 4, np.float32)
    i.pixels.foreach_get(f)
    f = np.nan_to_num(f.reshape(h, w, 4)[::-1, :, :3])               # el primer renglón es el cielo
    cuadro = np.roll(f, int((0.5 - d["mira"]) * w), 1)[int(.30 * h):int(.72 * h), int(.33 * w):int(.67 * w)]      # lo que ve la cámara
    if d.get("techo") or d.get("noche"):                             # los focos pintan todo de amarillo: se corrige casi todo
        tinte = np.minimum(cuadro, np.percentile(cuadro, 90)).mean((0, 1))
        gana = (tinte.mean() / np.maximum(tinte, 1e-4)) ** 0.7
        f, cuadro = f * gana.astype(np.float32), cuadro * gana
    ve = cuadro.mean(2)
    f = f / max(1e-4, 2 * float(np.percentile(ve, 65)))              # el tono medio de lo que se ve queda en 0.5
    Image.fromarray((np.clip(f / 6, 0, 1) ** (1 / 2.6) * 255 + .5).astype(np.uint8)).save(f"{sale}.jpg", quality=88)
    k = w // 512
    chica = np.minimum(f, 10)[:h // k * k, :512 * k].reshape(h // k, k, 512, k, 3).mean((1, 3))
    # el ambiente también queda parejo: con todos los lugares, la misma cantidad de luz sobre los personajes
    alto = np.cos(np.linspace(math.pi / 2, -math.pi / 2, chica.shape[0]))[:, None]
    medio = float((chica.mean(2) * alto).sum() / (alto.sum() * chica.shape[1]))
    luz = bpy.data.images.new("luz", chica.shape[1], chica.shape[0], float_buffer=True)
    luz.pixels.foreach_set(np.dstack([chica, np.ones(chica.shape[:2])])[::-1].astype(np.float32).ravel())
    luz.filepath_raw, luz.file_format = f"{sale}.hdr", "HDR"
    luz.save()
    # el sol: lo más brillante del cielo. Bajo techo y de noche alumbra una luz suave
    g = f.mean(2)[:h // k * k, :512 * k].reshape(h // k, k, 512, k).mean((1, 3))
    cielo = g[:g.shape[0] // 2]
    y, x = np.unravel_index(int(cielo.argmax()), cielo.shape)
    fuerte = float(cielo.max() / max(1e-4, np.median(cielo)))
    if d.get("techo") or d.get("noche"):
        sol, energia, color, frente = (x / 512, 42), 1.3, (1, .86, .68), 420
    else:
        sol, energia, color, frente = (x / 512, min(55, max(28, 90 - y / g.shape[0] * 180))), 4.0 if fuerte > 40 else 2.2, (1, .90, .76), 420
    Path(f"{sale}.json").write_text(json.dumps({
        "mira": d["mira"], "sol": [round(sol[0], 3), round(sol[1], 1), energia, color], "frente": frente,
        "ambiente": round(min(1.6, max(0.35, 0.9 / max(.05, medio))), 3), "luz": 0.75, "medio": round(medio, 3), "contraste": round(fuerte, 1),
        **({"alto": 5.4, "pared": 11.0} if d.get("techo") or d.get("cerca") else {"alto": 3.4}), **({"color": 1.3} if d.get("techo") or d.get("noche") else {}),
        **{k: d[k] for k in ("frente", "ambiente", "luz", "alto", "pared", "foto_clara", "color") if k in d}}), encoding="utf-8")


def _datos(T, nombre, carpeta):
    """Dónde están las fotos de un lugar y sus medidas."""
    if LUGARES.get(nombre):
        return T.TEXTURAS / "lugares", LUGARES[nombre]
    d = json.loads((Path(carpeta) / f"{nombre}.json").read_text(encoding="utf-8"))
    return Path(carpeta), {**d, "foto": d.get("foto_clara", 1.0)}


def _hacia(u, alto=0.0, mira=0.0):
    """Hacia dónde queda en la escena un punto de la foto: la cámara ve hacia +Y y ahí va lo que pide `mira`."""
    a, h = math.pi / 2 - (u - mira) * 2 * math.pi, math.radians(alto)
    return math.cos(a) * math.cos(h), math.sin(a) * math.cos(h), math.sin(h)


def _foto(nt, archivo, vector, mira):
    """La foto de 360 grados, girada para que `mira` quede de frente."""
    n, L = nt.nodes, nt.links
    g, i = n.new("ShaderNodeMapping"), n.new("ShaderNodeTexEnvironment")
    g.vector_type = "POINT"
    g.inputs["Rotation"].default_value = (0, 0, (0.5 - mira) * 2 * math.pi - math.pi / 2)
    i.image = archivo
    L.new(vector, g.inputs["Vector"])
    L.new(g.outputs[0], i.inputs["Vector"])
    return i.outputs["Color"]


def construir(T, col, nombre, bajadas="trabajo/lugares"):
    """Arma el lugar dentro de la colección `col`. Regresa su mundo (la luz) y sus datos."""
    import bpy
    from mathutils import Vector
    carpeta, d = _datos(T, nombre, bajadas)
    foto = bpy.data.images.load(str(carpeta / f"{nombre}.jpg"), check_existing=True)
    foto.colorspace_settings.name = "Non-Color"
    luz = bpy.data.images.load(str(carpeta / f"{nombre}.hdr"), check_existing=True)
    # el fondo: una cúpula aplastada contra el piso, con la foto vista desde donde se tomó
    centro = Vector((0, -7.0, d["alto"]))
    malla = bpy.data.meshes.new("lugar")
    caras, vs, vueltas, pisos = [], [], 96, 64
    for j in range(pisos + 1):
        b = math.pi * (j / pisos - 0.5)
        for k in range(vueltas):
            a = 2 * math.pi * k / vueltas
            x = Vector((math.cos(a) * math.cos(b), math.sin(a) * math.cos(b), math.sin(b)))
            if d.get("pared"):                            # un cuarto o un callejón: el piso acaba en la pared, si no los muebles se derriten
                lejos = d["pared"] / max(0.35, math.hypot(x.x, x.y))
            else:
                lejos = LEJOS
            p = centro + x * (lejos if x.z >= 0 else min(lejos, centro.z / max(-x.z, 1e-6)))
            vs.append((p.x, p.y, max(0.0, p.z)))
            if j < pisos:
                caras.append((j * vueltas + k, j * vueltas + (k + 1) % vueltas, (j + 1) * vueltas + (k + 1) % vueltas, (j + 1) * vueltas + k))
    malla.from_pydata(vs, [], caras)
    o = bpy.data.objects.new("lugar", malla)
    col.objects.link(o)
    for que in ("visible_diffuse", "visible_glossy", "visible_transmission", "visible_shadow"):      # solo se ve; la luz la da el mundo
        setattr(o, que, False)
    m = bpy.data.materials.new("lugar")
    m.use_nodes = True
    nt = m.node_tree
    n, L = nt.nodes, nt.links
    n.clear()
    geo, resta, abre, veces, sombra, junta, emite, sale = (n.new(x) for x in (
        "ShaderNodeNewGeometry", "ShaderNodeVectorMath", "ShaderNodeGamma", "ShaderNodeVectorMath", "ShaderNodeAmbientOcclusion", "ShaderNodeVectorMath",
        "ShaderNodeEmission", "ShaderNodeOutputMaterial"))
    resta.operation, resta.inputs[1].default_value = "SUBTRACT", centro
    L.new(geo.outputs["Position"], resta.inputs[0])
    L.new(_foto(nt, foto, resta.outputs[0], d["mira"]), abre.inputs[0])
    abre.inputs[1].default_value = 2.6                   # la foto viene comprimida: así recupera sus luces fuertes
    veces.operation, veces.inputs[1].default_value = "SCALE", (0, 0, 0)
    veces.inputs["Scale"].default_value = 6.0 * d.get("foto", 1.0)
    viva = n.new("ShaderNodeHueSaturation")              # colores alegres, como los de la sala
    viva.inputs["Saturation"].default_value = d.get("color", 1.25)
    L.new(abre.outputs[0], viva.inputs["Color"])
    L.new(viva.outputs[0], veces.inputs[0])
    sombra.samples, sombra.inputs["Distance"].default_value = 8, 3.0      # la sombra donde pisan
    sombra.inputs["Normal"].default_value = (0, 0, 1)
    junta.operation = "MULTIPLY"
    L.new(veces.outputs[0], junta.inputs[0])
    fuerte = n.new("ShaderNodeMath")
    fuerte.operation, fuerte.inputs[1].default_value = "POWER", 2.4
    L.new(sombra.outputs["AO"], fuerte.inputs[0])
    L.new(fuerte.outputs[0], junta.inputs[1])
    L.new(junta.outputs[0], emite.inputs["Color"])
    L.new(emite.outputs[0], sale.inputs["Surface"])
    malla.materials.append(m)
    # la luz
    w = bpy.data.worlds.new("lugar")
    w.use_nodes = True
    wn, wl = w.node_tree.nodes, w.node_tree.links
    tc = wn.new("ShaderNodeTexCoord")
    wl.new(_foto(w.node_tree, luz, tc.outputs["Generated"], d["mira"]), wn["Background"].inputs["Color"])
    wn["Background"].inputs["Strength"].default_value = d["ambiente"]
    sol = bpy.data.lights.new("sol_lugar", "SUN")
    sol.energy, sol.angle, sol.color = d["sol"][2], 0.06, d["sol"][3]
    frente = bpy.data.lights.new("frente_lugar", "AREA")
    frente.energy, frente.size, frente.color = d["frente"], 6, (1, .94, .87)
    de = Vector((-5, -8.8, 5.2))
    for l, loc, viene in ((sol, (0, 0, 30), Vector(_hacia(d["sol"][0], d["sol"][1], d["mira"]))), (frente, de, de - Vector((0, 0, 1.4)))):
        o = bpy.data.objects.new(l.name, l)
        o.location, o.rotation_euler = loc, viene.to_track_quat("Z", "Y").to_euler()
        col.objects.link(o)
    return w, d


if __name__ == "__main__":
    preparar(sys.argv[1], sys.argv[2], json.loads(sys.argv[3]))
