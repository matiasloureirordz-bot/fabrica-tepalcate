"""Obreros que usan modelo (guionista). Solo trabajan si existe la llave GEMINI_API_KEY."""
import json, os, time, urllib.error, urllib.request
from . import tomas as tomas_mod

BASE = "https://generativelanguage.googleapis.com/v1beta"


def disponible():
    return bool(os.environ.get("GEMINI_API_KEY"))


def _llamar(url, cuerpo=None):
    req = urllib.request.Request(url, data=json.dumps(cuerpo).encode() if cuerpo else None,
                                 method="POST" if cuerpo else "GET",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    with urllib.request.urlopen(req, timeout=240) as r:
        return json.load(r)


def modelos(filtro):
    """Nombres de los modelos que la llave puede usar, del más nuevo al más viejo."""
    try:
        j = _llamar(f"{BASE}/models?pageSize=200")
    except Exception as e:
        print(f"  [modelo] no pude leer la lista de modelos: {e}")
        return []
    nombres = [m["name"].split("/")[-1] for m in j.get("models", []) if filtro(m["name"].split("/")[-1], m)]
    estables = sorted((n for n in nombres if "preview" not in n and "exp" not in n), reverse=True)
    return estables + sorted((n for n in nombres if n not in estables), reverse=True)


_BUENO = [None]          # el modelo que ya funcionó en esta corrida


def _es_texto(n, m):
    return ("generateContent" in m.get("supportedGenerationMethods", []) and "flash" in n
            and not any(x in n for x in ("tts", "image", "live", "audio", "embedding", "robotics", "computer")))


def _pedir(prompt, ajustes, que="guion"):
    """Pide el guion. Si el modelo de ajustes.yaml ya no existe o no tiene cuota gratis, prueba con los demás."""
    cuerpo = {"contents": [{"parts": [{"text": prompt}]}],
              "generationConfig": {"responseMimeType": "application/json", "temperature": 0.9}}
    candidatos = [_BUENO[0] or ajustes["modelo"]["nombre"]]
    for vuelta in range(2):
        for nombre in candidatos:
            try:
                j = _llamar(f"{BASE}/models/{nombre}:generateContent", cuerpo)
                print(f"  [modelo] {que} escrito con {nombre}")
                _BUENO[0] = nombre
                return json.loads(j["candidates"][0]["content"]["parts"][0]["text"])
            except urllib.error.HTTPError as e:
                print(f"  [modelo] {nombre} respondió {e.code}: {e.read().decode(errors='replace')[:220]}")
            except (KeyError, ValueError) as e:
                print(f"  [modelo] {nombre} devolvió algo que no es un guion ({type(e).__name__})")
            except Exception as e:                           # tardó demasiado o se cortó la conexión
                print(f"  [modelo] {nombre} no contestó a tiempo ({type(e).__name__})")
        if vuelta == 0:
            todos = [n for n in modelos(_es_texto) if n != candidatos[0]]
            fuertes = [n for n in todos if "lite" not in n and "omni" not in n]      # primero los más capaces
            candidatos = (fuertes + [n for n in todos if n not in fuertes])[:8]
            print(f"  [modelo] pruebo con: {', '.join(candidatos)}")
            time.sleep(20)
    raise RuntimeError("Ningún modelo de Google aceptó escribir el guion (revisa la cuota de la llave)")


def escribir_guion(tema, ajustes, raiz, correcciones=None, anterior=None, formato="abonos", notas_jefe=None):
    p, t, g = ajustes["personaje"], ajustes["tono"], ajustes["guion"]
    ejemplo = open(raiz / "guiones" / ("ejemplo-historia.json" if formato == "historia" else "ejemplo.json"), encoding="utf-8").read()
    usados = sorted(f.stem for f in (raiz / "historial").glob("*.json"))[-30:]
    prompt = f"""Eres el guionista de una fábrica de videos verticales para TikTok en México.
Personaje narrador: {p['nombre']}. Personalidad: {p['personalidad']}.
Nicho (no salgas de aquí): {p['nicho']}. Temas permitidos: {p['temas_permitidos']}.
Tono: humor {t['humor']} de 5, groserías {t['groserias']}. Prohibido: {t['temas_prohibidos']}.
Tema pedido: {tema or 'elige tú uno nuevo dentro del nicho'}.
Videos ya hechos (no repitas): {', '.join(usados) or 'ninguno'}.

Reglas obligatorias:
- Entre {g['palabras_min']} y {g['palabras_max']} palabras en total, en {g['escenas_min']} a {g['escenas_max']} escenas de 7 a 12 palabras.
- Primera escena: bloque "gancho", máximo 10 palabras, promesa o acusación directa al espectador.
- Bloques "1", "2" y "3" que empiezan con "Paso uno:", "Paso dos:", "Paso tres:". Cada bloque lleva al menos una escena con "cifra".
- Luego bloque "remate", una escena bloque "ticket" y la última escena bloque "firma" con el texto exacto: {p['firma']}
- Háblale de tú al espectador, español mexicano cotidiano. Los números van escritos con letra en "texto" y con dígitos en "cifra".
- Toda cifra debe ser una operación aritmética comprobable o un dato con fuente oficial; anótalas en "fuentes". No prometas resultados garantizados.
- "ticket": concepto, contado y abonos (números), coherentes con el guion.
- "escenario" es uno de: tienda, banco, casa, calle, oficina, mercado, noche, empeno. "expresion" es una de: desconfiado, sorpresa, enojo, risa, satisfecho, susto. "letrero": 1 a 3 palabras.
- Animación (opcional, úsala para que el video no sea estático; lo que no pongas lo decide el director):
  "invitado": vendedor, cobrador o tia (aparece junto a Tepalcate). "objeto": pantalla, billetes_salen, monedas_entran o monedas_caen.
  "contador": {{"desde": 10000, "hasta": 17108, "prefijo": "$"}} (cifra que sube sola). "cuenta": "329 x 52 = 17,108" (operación que se escribe sola).
  "calendario": 52 (semanas que pasan). "brazos": abajo, senalar_arriba, senalar_abajo, arriba, cadera, tapar_ojos, calculadora, pensar o cargar.
  "posicion": centro, izquierda, derecha, cerca, lejos_izq, lejos_der o asomado; nunca la misma en dos escenas seguidas.
  LO QUE SE VE ES LO QUE SE OYE: el "hasta" del contador, el resultado de la cuenta, el calendario y la cifra son el mismo número que dice
  esa frase. Si la frase dice "costaba cuatro mil", el contador termina en 4000, nunca en el precio en abonos.
  Usa contador, cuenta o calendario en al menos 3 escenas y un invitado en al menos 3.
  OBLIGATORIO: al menos 13 escenas deben llevar algo animado (cifra, contador, cuenta, calendario, invitado u objeto). Los brazos y la posición no cuentan.
- Cifras fáciles de leer: "cifra" y "cuenta" de máximo 18 letras o números, una sola idea por cifra, y la escena que lleva cifra dura al menos 2.5 segundos (9 palabras o más).
- "descripcion": una pregunta fácil de contestar. "hashtags": 3 a 5.

Devuelve solo JSON con la misma forma que este ejemplo:
{ejemplo}
"""
    if formato == "curiosidad":
        prompt += f"""
FORMATO ESPECIAL "CURIOSIDAD" (manda sobre lo anterior donde choque):
- Si el tema es de hormigas, pon en casi todas las escenas "hormigas": marchan, conquistan, planeta, monton, cargan, bascula o suben (lo que mejor ilustre la frase). No uses invitados ni pantalla: lo que se ve debe ser del tema.
- Este video NO es del nicho de abonos. Es una curiosidad sorprendente y verdadera sobre: {tema or 'animales'}.
- Tepalcate la cuenta como compa curioso que no se la cree hasta que saca la cuenta. Mismo tono y misma frase de firma.
- Los bloques "1", "2" y "3" empiezan con "Dato uno:", "Dato dos:", "Dato tres:". Cada uno con una cifra real y comprobable.
- NO incluyas escena de bloque "ticket" ni el campo "ticket". Después del remate va directo la firma.
- Solo hechos ampliamente documentados; en "fuentes" anota de dónde sale cada cifra (institución, libro o estudio). Si dudas de un dato, no lo uses.
- Agrega al JSON el campo "formato": "curiosidad".
- Usa contador o calendario para las cifras cuando se pueda. Escenarios disponibles son los mismos; elige los que menos estorben (calle, casa, mercado, noche, oficina).
"""
    if formato == "historia":
        prompt += f"""
FORMATO "HISTORIA" (manda sobre lo anterior donde choque). Tepalcate cuenta algo que le pasó, en primera persona y en pasado.
Cada escena lleva "parte", y las partes van en este orden, todas presentes:
 1 "gancho": una frase que abre una pregunta (máx. 10 palabras).
 2 "regla": cómo funciona normalmente la cosa (1-2 frases).
 3 "amenaza": lo que nadie te dice (1-2 frases).
 4 "misterio": un detalle raro sembrado que se explica al final (1-2 frases).
 5 "detonante": el momento en que Tepalcate descubre algo (1 frase).
 6 "escalada": tres pasos ("Paso uno:", "Paso dos:", "Paso tres:"), cada uno más grave y con una cifra.
 7 "revelacion": la escena "ticket" y la cifra que lo explica todo; antes de ella la voz hace una pausa.
 8 "regreso": vuelve a la imagen del gancho, ahora entendida de otra forma.
 9 "final": una pregunta abierta al espectador; luego la "firma".
Los "bloque" siguen igual (gancho, 1, 2, 3, remate, ticket, firma) para que el supervisor los cuente.
La historia puede ser inventada como ejemplo, pero las cifras deben ser verdaderas o aritmética comprobable; anota "aviso" si los precios son ilustrativos.
Agrega al JSON el campo "formato": "historia".
"""
    prompt += f"""
TOMAS (obligatorio en todos los formatos): cada escena lleva "tomas", una lista de 2 a 4 tomas que ENSEÑAN LITERAL lo que se dice.
Entre todas, de 45 a 70 tomas. Cada toma dura de 1.2 a 2.2 s (unas 3 a 6 palabras de voz).
Campos de cada toma:
 "palabra": la palabra de la frase donde empieza la toma (escrita igual que en "texto"; la primera toma empieza en la primera palabra).
 "cosa": una de esta biblioteca (si no existe, usa la más parecida):
{tomas_mod.lista_para_guionista()}
 "muestra": qué se ve, en 3 a 8 palabras.
 "plano": {', '.join(tomas_mod.PLANOS)}. Nunca el mismo plano dos veces seguidas y usa al menos 6 distintos.
 "camara": {', '.join(tomas_mod.CAMARAS)} ("quieta" solo en un silencio dramático).
 "emocion": {', '.join(tomas_mod.EMOCIONES)}. Las palabras de emoción (miedo, coraje, no lo podía creer...) van en "primer_plano" de Tepalcate.
 "luz": {', '.join(tomas_mod.LUCES)}.
Reglas de imagen: el objeto del que trata el video (el colchón, la moto, la tele) se ve en el gancho y en 4 tomas o más; toda cifra se compara con algo físico (un montón, una báscula, un calendario); lo importante se ve en 3 a 6 tomas seguidas;
la última toma antes de la firma repite el encuadre del gancho.
CÓDIGO DE COLOR: cada escena con "cifra" o "contador" lleva "color": verde (ahorro o pago de contado), rojo (dinero que se va),
amarillo (la cifra clave de la revelación), azul (precio normal). Cada escena lleva "claves": {{"palabra": "color"}} con 1 palabra de la frase
para resaltar en los subtítulos (rojo, verde, amarillo, azul, naranja para susto, morado para misterio).
"""
    if correcciones:
        prompt += f"\nTu versión anterior fue rechazada por el supervisor. Corrige esto: {correcciones}\nVersión anterior: {json.dumps(anterior, ensure_ascii=False)}\n"
    if notas_jefe:
        prompt += f"""
Tu versión anterior cumple las reglas, pero el jefe de calidad quiere una mejor. Reescríbela aplicando TODAS sus notas y conserva lo que ya le gustó.
No bajes la calidad de nada ni rompas las reglas obligatorias (palabras, bloques, cifras, tomas).
Cambia: {json.dumps(notas_jefe.get('mejorar', []), ensure_ascii=False)}
Cifras dudosas (corrígelas o quítalas): {json.dumps(notas_jefe.get('cifras_dudosas', []), ensure_ascii=False)}
Conserva: {json.dumps(notas_jefe.get('bien', []), ensure_ascii=False)}
Versión anterior: {json.dumps(anterior, ensure_ascii=False)}
"""
    return _pedir(prompt, ajustes)


def jefe(g, resumen, ajustes):
    """El jefe califica el guion, antes de grabar la voz, en lo que no se puede medir con código."""
    prompt = f"""Eres el jefe de calidad de una fábrica de videos de TikTok en México. Revisa el guion y la lista de tomas.
Califica de 1 a 10 lo que el código no puede medir:
- ¿El gancho abre una pregunta que obliga a quedarse?
- ¿El misterio sembrado se resuelve en la revelación?
- ¿Cada toma enseña literal lo que dice la frase?
- ¿El regreso cambia el sentido del gancho?
- ¿Las cifras son creíbles y no exageran? (marca cualquier cifra dudosa)
- ¿El tono es de compa que regaña con cariño, sin humillar?
- ¿La última frase antes de la firma conecta con el gancho, para que den ganas de verlo otra vez?
En "mejorar" di qué frase cambiar y escribe cómo quedaría. Un 9 es un guion que publicarías hoy sin tocarlo; no regales puntos.
En "cifras_dudosas" pon solo números equivocados o exagerados, no los que ya están bien calculados.
Devuelve solo JSON: {{"calificacion": 1-10, "bien": ["..."], "mejorar": ["..."], "cifras_dudosas": ["..."]}}
Guion: {json.dumps({k: v for k, v in g.items() if k != "escenas"}, ensure_ascii=False)}
Frases: {json.dumps([e["texto"] for e in g["escenas"]], ensure_ascii=False)}
Tomas: {json.dumps(resumen, ensure_ascii=False)}
"""
    return _pedir(prompt, ajustes, "revisión del jefe")
