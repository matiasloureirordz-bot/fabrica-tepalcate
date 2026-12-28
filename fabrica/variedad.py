"""Para que un video no se parezca al de ayer: cambian el cliente y el lugar. El único fijo es el Lic. Pugberto.

En los guiones el cliente siempre se escribe "terco" (es el nombre de su papel) y el lugar, "casa". Quién es y dónde están lo
dicen "cliente" y "sala" del guion; si no vienen, `elegir` toma los que llevan más tiempo sin salir."""
import json

from . import acciones, puestas

CLIENTES = {   # nombre, cómo es (para el guionista), voz mexicana de Google, y cómo se ve (en inglés, para la IA de video)
    "terco": dict(nombre="don Terco", mujer=False, voz="es-419-training-10",
                  es="un chango cincuentón de camisa hawaiana y cadena de oro. Directo y confianzudo; dice \"licenciado\" o \"mijo\"",
                  ve="the cute cartoon chimpanzee client with a tan heart-shaped face, big round ears, a red Hawaiian shirt with yellow flowers, a gold chain and beige shorts"),
    "michi": dict(nombre="doña Michi", mujer=True, voz="es-419-tutor-3",
                  es="una gata anaranjada de cincuenta y tantos, de blusa de flores, falda y collar de perlas. Chismosa, dulce y peligrosa; dice \"licenciado\" o \"mijo\"",
                  ve="the cute cartoon orange tabby cat lady with big green eyes, a turquoise flowered blouse, a purple skirt and a pearl necklace"),
    "chuy": dict(nombre="Chuy", mujer=False, voz="es-419-commercial-4",
                 es="un conejo de veintiún años, de playera de rayas y tenis. Acelerado, inocente y siempre metido en una bronca; dice \"lic\" o \"jefe\"",
                 ve="the cute cartoon grey rabbit with long ears, two front teeth, a striped yellow t-shirt, jeans and sneakers"),
    "toro": dict(nombre="don Toribio", mujer=False, voz="es-419-csagent-9",
                 es="un toro grandote de camisa a cuadros, pantalón de mezclilla y botas. Se ve bravo y es un sentimental que llora por todo; dice \"licenciado\"",
                 ve="the cute cartoon brown bull with cream horns, a big pink muzzle, a plaid shirt, blue jeans and boots"),
    "panda": dict(nombre="Pancho", mujer=False, voz="es-419-tutor-5",
                  es="un panda de treinta años con la playera de su equipo llanero. Flojo, tranquilo y con lógica absurda que siempre gana; dice \"lic\" o \"compadre\"",
                  ve="the cute cartoon panda with black eye patches, a green soccer jersey with the number 10 and white shorts"),
}
SALAS = {      # cómo se llama el lugar, para el guionista, y cómo se ve, para la IA de video
    "despacho": ("su despacho, con libreros y diploma patito", "inside a cozy law office with bookshelves"),
    "juzgado": ("un juzgado, con el estrado del juez, la bandera y las bancas", "inside a wood-paneled courtroom with a judge bench"),
    "taqueria": ("una taquería donde puso su mesa de consultas, con trompo de pastor y papel picado", "inside a colorful Mexican taqueria with papel picado"),
    "playa": ("la playa: está de vacaciones y hasta ahí le llegan los clientes", "on a sunny beach with palm trees and the sea"),
    "azotea": ("la azotea de su edificio de noche, entre tinacos, ropa tendida y las luces de la ciudad", "on a rooftop at night with water tanks, hanging laundry and city lights"),
    "gimnasio": ("un gimnasio de barrio, con pesas, costal y espejos", "inside a neighborhood gym with weights and a punching bag"),
    "tienda": ("una tienda de aparatos a crédito, con teles, lavadoras y un letrero que dice \"Enganche: $0, susto: $15,000\"", "inside a bright appliance store with TVs and washing machines"),
    "banco": ("un banco con todas las ventanillas cerradas menos una y la fila eterna", "inside a bank with teller windows and rope barriers"),
    "mercado": ("el mercado, entre puestos de fruta, costales y piñatas", "inside a colorful Mexican market with fruit stands and piñatas"),
    "hogar": ("la sala de la casa del cliente, con su sillón, su tele y un cuadro que dice \"Hogar dulce hipoteca\"", "inside a cozy living room with a sofa and a TV"),
    "camion": ("el camión de pasajeros, donde Pugberto da consulta entre parada y parada", "inside a city bus with yellow handrails"),
    "parque": ("el parque, junto al quiosco y el globero", "in a sunny town park with a bandstand and balloons"),
}
# Qué tan seguido sale cada lugar: los de todos los días más, los raros menos.
PESO = {"despacho": 3, "tienda": 3, "banco": 3, "mercado": 3, "hogar": 3, "taqueria": 2, "camion": 2, "parque": 2, "juzgado": 2, "gimnasio": 1, "azotea": 1, "playa": 1}



def cliente(guion_o_plan):
    q = str((guion_o_plan or {}).get("cliente") or "terco")
    return q if q in CLIENTES else "terco"


def sala(guion_o_plan):
    q = str((guion_o_plan or {}).get("sala") or "despacho")
    return q if q in SALAS else "despacho"


def usados(raiz, campo, omision):
    """Lo que salió en cada video, del más nuevo al más viejo."""
    lista = []
    for f in sorted((raiz / "historial").glob("*.json"), key=lambda f: f.name, reverse=True):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if d.get(campo) or ((d.get("ajustes") or {}).get("personaje") or {}).get("protagonista") == "pugberto":
            lista.append(d.get(campo) or omision)
    return lista


def version(guion_o_plan):
    """1, 2 o 3: con qué luz y colores sale el lugar."""
    v = (guion_o_plan or {}).get("version")
    return v if v in (1, 2, 3) else 1


def _el_que_toca(opciones, lista, peso=None):
    """El que menos ha salido para lo que le toca según su peso; si empatan, el que lleva más sin salir. Nunca uno de los dos últimos."""
    libres = [q for q in opciones if q not in lista[:2]] or list(opciones)
    espera = lambda q: lista.index(q) if q in lista else len(lista) + 1
    return min(libres, key=lambda q: ((lista.count(q) + 0.5) / (peso or {}).get(q, 1), -espera(q), list(opciones).index(q)))


def _la_accion(lista):
    """La acción que toca. "ninguna" sí puede salir dos días seguidos; dos acciones fuertes seguidas, no."""
    pueden = [q for q in acciones.PESO if q == "ninguna" or q not in lista[:6] and not (q in acciones.FUERTES and lista and lista[0] in acciones.FUERTES)]
    return min(pueden, key=lambda q: ((lista.count(q) + 0.5) / acciones.PESO[q], list(acciones.PESO).index(q)))


def elegir(guion, raiz):
    """Le pone cliente, lugar y versión del lugar al guion que no los trae. Regresa el mismo guion."""
    if guion.get("cliente") not in CLIENTES and any("terco" in str(e.get("texto")).lower() for e in guion.get("escenas") or ()):
        guion["cliente"] = "terco"                    # lo llaman por su nombre
    for campo, opciones, omision, peso in (("cliente", CLIENTES, "terco", None), ("sala", SALAS, "despacho", PESO)):
        if guion.get(campo) not in opciones:
            guion[campo] = _el_que_toca(opciones, usados(raiz, campo, omision), peso)
    if guion.get("accion") not in acciones.PESO:      # si caminan, se persiguen o se pelean; muchas veces, nada
        pedida = next((e["gag"] for e in guion.get("escenas") or () if e.get("gag") in acciones.FUERTES), None)
        guion["accion"] = pedida or _la_accion(usados(raiz, "accion", "ninguna"))
    acciones.colocar(guion)
    if guion.get("puesta") not in puestas.PUESTAS or guion["accion"] in acciones.FUERTES and guion["puesta"] not in acciones.PLANAS:      # cómo se acomodan los dos
        pueden = {k: v for k, v in puestas.PUESTAS.items() if k in acciones.PLANAS or guion["accion"] not in acciones.FUERTES}
        guion["puesta"] = _el_que_toca(pueden, usados(raiz, "puesta", puestas.SIEMPRE), puestas.PESO)
    if guion.get("version") not in (1, 2, 3):         # cada vez que regresa un lugar, sale en su siguiente versión
        guion["version"] = usados(raiz, "sala", "despacho").count(guion["sala"]) % 3 + 1
    return guion
