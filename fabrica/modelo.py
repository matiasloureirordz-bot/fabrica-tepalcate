"""Obreros que usan modelo (guionista). Solo trabajan si existe la llave GEMINI_API_KEY."""
import datetime, json, os, time, urllib.error, urllib.request
from . import ambiente, comedia, tomas as tomas_mod, variedad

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
    return _pedir_partes([{"text": prompt}], ajustes, que, 0.9)


def ver(partes, ajustes):
    """Una pregunta con imágenes (motor_ia.py). `partes` son los textos e imágenes como los recibe Google."""
    return _pedir_partes(partes, ajustes, "supervisor de clips", 0.1)


def _pedir_partes(partes, ajustes, que, temperatura):
    cuerpo = {"contents": [{"parts": partes}],
              "generationConfig": {"responseMimeType": "application/json", "temperature": temperatura}}
    candidatos = [_BUENO[0] or ajustes["modelo"]["nombre"]]
    for vuelta in range(2):
        for nombre in candidatos:
            try:
                j = _llamar(f"{BASE}/models/{nombre}:generateContent", cuerpo)
                print(f"  [modelo] {que}: contestó {nombre}")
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


def lecciones(raiz, dia=None):
    """Lo que ya aprendió la fábrica (lecciones.json). Si falta o está mal, se escribe como siempre."""
    try:
        d = json.loads((raiz / "lecciones.json").read_text(encoding="utf-8"))
        tipos = "; ".join(f"{k} = {v}" for k, v in d["humores"].items())
        dia = dia or datetime.date.today().toordinal()
        vuelta, toca = divmod(dia, d["probar_cada"])          # casi siempre lo que más gusta; uno de cada tantos días, algo de lo que se sabe poco
        lista = d["probar"] if toca == 0 and d["probar"] else d["favoritos"] or d["probar"]
        hoy = lista[(vuelta if lista is d["probar"] else dia) % len(lista)] if lista else None
        pide = f"\n- El humor de hoy: {hoy} ({d['humores'][hoy]}). Es el tipo de humor; la situación la inventas tú." if hoy else ""
        return f"\n{d['texto']}{pide}\n- Agrega al JSON \"humor\": una lista con 1 o 2 de estos tipos, los que de verdad tiene el guion: {tipos}.\n"
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ZeroDivisionError):
        return ""


def _accion(hoy):
    """Lo que se le pide al guionista el día que toca pleito, persecución o golpe contra la cámara."""
    from . import acciones
    if hoy.get("accion") not in acciones.FUERTES:
        return ""
    return f"""
  ACCIÓN DE HOY: en UNA escena, pasada la mitad, donde alguien explota de coraje, pon "gag": "{hoy['accion']}" ({acciones.FUERTES[hoy['accion']][0]}). Dura unos {acciones.FUERTES[hoy['accion']][1]:.0f} segundos sin palabras DESPUÉS de esa frase, así que las escenas de junto no llevan gags en silencio, y la frase que sigue debe dar risa por lo que acaba de pasar, sin explicarlo."""


def _elenco(ajustes, raiz):
    """Quiénes salen en los videos cortos. Lo que se repite en todos cansa: la chancla y la abuela son la excepción, no la regla."""
    minimo = ajustes['corta']['tomas'][0] + 2
    if ajustes["personaje"].get("protagonista") != "pugberto":
        return f"""- El invitado principal de preferencia es "mama" (dulce y cruel con el dinero) o "abuela" (seca); en el remate puede entrar un tercero de la familia. "vendedor" y "cobrador" solo si la situación lo pide. Con la familia, "escenario" es "casa" en todas las escenas.
- De 2 a 4 gags distintos, y como máximo 2 de los que pasan en silencio.
- De {minimo} a 24 tomas. En las tomas donde se ven varios de la familia agrega "reparto": ["tepalcate", "mama"] y, si ayuda, "caras": {{"mama": "satisfecho"}} y "poses": {{"mama": "cadera", "tepalcate": "arriba"}} (poses: abajo, arriba, cadera, mostrar, pensar). "entra": "abuela" la hace llegar caminando.
  "cosa": "chancla" es el chanclazo de la mamá a Tepalcate. Con "television": "teles": 1 es la tele nueva y "teles": 3 una torre de tres.
- VARIEDAD: la chancla y la abuela cansan si salen en todos los videos. Úsalas solo si son el chiste, y nunca si salieron en alguno de los videos ya hechos más recientes."""
    hoy = variedad.elegir({}, raiz)
    c = variedad.CLIENTES[hoy["cliente"]]
    return f"""- EL PROTAGONISTA CAMBIÓ: ya no es el cochinito Tepalcate. Es el LIC. PUGBERTO, un pug abogado de traje azul, corbata dorada y lentes, muy fino, que habla de usted y presume su título de la Universidad Patito. En el JSON su papel se sigue llamando "tepalcate" y su cara "cochi", pero en "texto" NUNCA se dice Tepalcate.
  Pierde la compostura cuando va perdiendo: ahí se le sale una grosería leve o se le quiebra la voz. Lo más chistoso es ver caer su dignidad (es un perro, y a veces se le nota).
- CLIENTE DE HOY: {c['nombre']}, {c['es']}. Es más {"lista" if c['mujer'] else "listo"} de lo que parece: remata al licenciado. En el JSON su papel siempre se escribe "terco" ("habla", "invitado", "cosa", "reparto"), pero en "texto" se llama {c['nombre']}: nunca escribas "Terco" en "texto" si no es su nombre. Agrega al JSON "cliente": "{hoy['cliente']}".
  LUGAR DE HOY: {variedad.SALAS[hoy['sala']][0]}. Aprovéchalo: que el asunto o un chiste salga del lugar. En el JSON "escenario" es "casa" en todas las escenas, "letrero" es "Lic. Pugberto" y agrega "sala": "{hoy['sala']}".
  AMBIENTE: agrega "clima", uno de: {', '.join(ambiente.DE_LA_SALA[hoy['sala']])}. Y en UNA sola escena de en medio, si ayuda al chiste, "suceso" con uno de: {'; '.join(f'"{k}" ({v[0]})' for k, v in ambiente.SUCESOS.items() if v[3] is None or hoy['sala'] in v[3])}. Nadie habla de lo que pasa: solo reaccionan con el cuerpo.{_accion(hoy)}
  Cada video es OTRO asunto y otra forma de chiste: no copies la situación, las frases ni el remate del ejemplo ni de los videos ya hechos. La idea de dinero sale del asunto y Pugberto termina igual de endeudado o de humillado.
- PROHIBIDO en estos videos: "mama", "abuela", "tia", la "chancla", la "ranura", las monedas de alcancía, el barro y los "cuernos". No repitas los remates ya usados: hacerse pasar por perro, viudo de una lavadora, la letra chiquita que él escribió, perder un concurso contra un gato.
- De 2 a 4 gags distintos, y como máximo 2 de los que pasan en silencio. "polilla" sale del saco de Pugberto, porque no trae ni un peso.
- De {minimo} a 24 tomas. En las tomas donde se ven los dos agrega "reparto": ["tepalcate", "terco"] y, si ayuda, "caras": {{"terco": "enojo"}} y "poses": {{"terco": "arriba", "tepalcate": "cadera"}} (poses: abajo, arriba, cadera, mostrar, pensar)."""


def escribir_guion(tema, ajustes, raiz, correcciones=None, anterior=None, formato="abonos", notas_jefe=None):
    p, t, g = ajustes["personaje"], ajustes["tono"], ajustes["guion"]
    corta = formato == "comedia" and bool(g.get("corta"))
    ejemplo = open(raiz / "guiones" / {"historia": "ejemplo-historia.json", "comedia": ("pugberto-ejemplo.json" if p.get("protagonista") == "pugberto" else "tres-teles.json") if corta else "ejemplo-comedia.json"}.get(formato, "ejemplo.json"), encoding="utf-8").read()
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
    if formato == "comedia":
        prompt += f"""
FORMATO "COMEDIA" (manda sobre lo anterior donde choque). Es un SKETCH: Tepalcate platica con UN invitado que le contesta. Nadie da clase; la cuenta sale de la discusión.
LA PREMISA es lo más importante. Una sola idea absurda, que se entienda en 3 segundos, y todo el sketch la exprime hasta el final.
 Piensa primero cinco premisas, descarta las que ya hayas visto en otro lado y quédate con la más rara que siga siendo clara. Sirven las que:
 ponen a alguien a decir la verdad que nunca se dice, tratan una deuda como si fuera otra cosa (un noviazgo, una mascota, un fantasma, un parto, una boda, un examen),
 ponen a un objeto o a un trámite a portarse como persona, o llevan una costumbre mexicana al extremo.
 El ejemplo de abajo (un vendedor que no puede mentir) YA SE USÓ: copia su ritmo y su forma, nunca su premisa, sus chistes ni su remate.
CÓMO SE HACE REÍR:
- El chiste está en la RESPUESTA: uno pregunta algo normal y el otro contesta algo horrible con toda naturalidad. Frases cortas; la palabra chistosa va al final.
- Detalles concretos, no generalidades: "los veo llorando en el estacionamiento" y no "luego se arrepienten".
- Escala: cada vuelta es peor que la anterior. Siembra un detalle al principio y hazlo regresar en el remate.
- El remate voltea la situación (el que se burlaba también debe, el cobrador pide fiado). Nada de moraleja: la lección va escondida en el chiste.
- Prohibido: explicar el chiste, frases de motivación, chistes de suegras, burlarse de quien no tiene dinero, memes ya vistos.
CÓMO SE ESCRIBE:
- Entre 160 y 195 palabras, en 18 a 23 escenas. Cada escena es UNA réplica de 3 a 13 palabras. Es diálogo hablado: nada de "Paso uno:".
- "bloque" es solo una etiqueta: la primera escena "gancho" (Tepalcate le cuenta la premisa al espectador, máximo 10 palabras); luego "1" (la oferta), "2" (la cuenta que duele) y "3" (la salida), cada uno con una "cifra";
  después "remate", una escena "ticket", otra "remate" con el último chiste, y la "firma" con su texto exacto, dicha por Tepalcate.
- "habla" en cada escena: "tepalcate" o el invitado: {', '.join(comedia.QUIENES[1:])}. Uno solo en todo el video; el invitado dice de 8 a 13 escenas. "invitado" va igual en todas, menos en la firma.
- "actua" en cada escena: cómo se dice, en inglés y entre corchetes, por ejemplo [whispers, conspiratorial], [shouting with joy, like a game show host], [deadpan], [voice breaking]. Cambia mucho de una frase a otra.
- "gag": de 5 a 7 escenas, por lo menos 4 distintos, nunca en dos escenas seguidas. Los que existen:
{comedia.lista_para_guionista()}
  "grillos", "telenovela" y "desmayo" ocurren en silencio DESPUÉS de la frase: ponlos tras el chiste más fuerte. En los otros, "gag_palabra" es la palabra donde empiezan. "cuernos" solo cuando habla el invitado, y nunca con la mamá ni la abuela; "ojos_saltones" y "vapor" solo cuando habla Tepalcate.
- "premisa": la idea en una frase. "cartel": {{"grande": "2 a 4 palabras", "chico": "2 a 4 palabras"}}, el letrero del primer segundo.
- Las cuentas son un ejemplo: anota "aviso". Mismos precios en todo el sketch, operación exacta (abono por semanas = total) y el "ticket" con esos números.
- De 36 a 48 tomas (1 o 2 por escena). Quien habla se ve; la reacción del otro también es chiste: enséñala. Usa "medio" y "general" para verlos juntos y "primer_plano" para la cara.
- Agrega al JSON "formato": "comedia".
"""
    if corta:
        prompt += f"""
VERSIÓN CORTA (manda sobre TODO lo anterior donde choque). El video dura unos 30 segundos: quien se aburre 2 segundos ya se fue.
- Entre {g['palabras_min']} y {g['palabras_max']} palabras en total, en {g['escenas_min']} a {g['escenas_max']} escenas. Réplicas de 2 a 9 palabras. Si una frase se puede quitar y el chiste se entiende igual, quítala.
- Empieza a media pelea: la primera frase ya trae el problema. Nada de saludar, presentar la premisa ni explicarla.
- UNA sola situación reconocible y UNA sola idea de dinero, dicha como chiste. Ejemplo: "pagaste tres teles, ¿dónde están las otras dos?" enseña lo que cuestan los abonos sin dar clase. Encuentra una igual de clara y distinta.
- Cada réplica empeora el problema. La penúltima parece el final; la última lo voltea contra quien iba ganando, en 7 palabras o menos, y ahí SE CORTA.
- Sin "ticket", sin firma, sin moraleja y sin despedida. Los "bloque" son "gancho", "1", "2", "3" y "remate"; no pongas la clave "ticket" ni una escena "ticket" o "firma".
- Máximo dos cifras en todo el video, con operación exacta. Una escena lleva "cuenta" ("100 x 120 = 12,000") y la voz dice el resultado.
{_elenco(ajustes, raiz)}
- Agrega al JSON "corta": true y "final": "seco".
El ejemplo de abajo YA SE USÓ: copia su ritmo y su forma, nunca su situación, su comparación ni su remate. PROHIBIDO: "pagaste tres en uno", preguntar "¿cuántas semanas?" para llegar a la cuenta, y que la abuela cierre con algo que la mamá sigue pagando.
"""
    prompt += f"""
TOMAS (obligatorio en todos los formatos): cada escena lleva "tomas", una lista de {"1 o 2" if formato == "comedia" else "2 a 4"} tomas que ENSEÑAN LITERAL lo que se dice.
Entre todas, de {f"{ajustes['corta']['tomas'][0] + 2} a 24" if corta else "36 a 48" if formato == "comedia" else "45 a 70"} tomas. Cada toma dura de 1.2 a 2.2 s (unas 3 a 6 palabras de voz).
Campos de cada toma:
 "palabra": la palabra de la frase donde empieza la toma (escrita igual que en "texto"; la primera toma empieza en la primera palabra).
 "cosa": una de esta biblioteca (si no existe, usa la más parecida):
{tomas_mod.lista_para_guionista()}
 "muestra": qué se ve, en 3 a 8 palabras.
 "plano": {', '.join(tomas_mod.PLANOS)}. Nunca el mismo plano dos veces seguidas y usa al menos 6 distintos.
 "camara": {', '.join(tomas_mod.CAMARAS)} ("quieta" solo en un silencio dramático).
 "emocion": {', '.join(tomas_mod.EMOCIONES)}. Las palabras de emoción (miedo, coraje, no lo podía creer...) van en "primer_plano" de Tepalcate.
 "luz": {', '.join(tomas_mod.LUCES)}.
PRODUCTO: si el video trata de algo que se compra, tiene que ser uno de estos, porque son los que se saben dibujar: {tomas_mod.productos()}. Ningún otro.
Reglas de imagen: el objeto del que trata el video (el colchón, la moto, la tele) se ve en el gancho y en 4 tomas o más; toda cifra se compara con algo físico (un montón, una báscula, un calendario); lo importante se ve en 3 a 6 tomas seguidas;
la última toma antes de la firma repite el encuadre del gancho.
CÓDIGO DE COLOR: cada escena con "cifra" o "contador" lleva "color": verde (ahorro o pago de contado), rojo (dinero que se va),
amarillo (la cifra clave de la revelación), azul (precio normal). Cada escena lleva "claves": {{"palabra": "color"}} con 1 palabra de la frase
para resaltar en los subtítulos (rojo, verde, amarillo, azul, naranja para susto, morado para misterio).
"""
    prompt += lecciones(raiz)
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


_CRITERIOS = """- ¿El gancho abre una pregunta que obliga a quedarse?
- ¿El misterio sembrado se resuelve en la revelación?
- ¿Cada toma enseña literal lo que dice la frase?
- ¿El regreso cambia el sentido del gancho?
- ¿Las cifras son creíbles y no exageran? (marca cualquier cifra dudosa)
- ¿El tono es de compa que regaña con cariño, sin humillar?
- ¿La última frase antes de la firma conecta con el gancho, para que den ganas de verlo otra vez?"""
_HUMOR = """- ¿Da risa de verdad? Cuenta los chistes que harían reír en voz alta a alguien cansado en el camión: con menos de 4, no pasa de 7.
- ¿La premisa es original y se entiende en 3 segundos? Si se parece a un chiste que ya circula, no pasa de 7.
- ¿Las respuestas sorprenden, son concretas y terminan en la palabra chistosa?
- ¿Cada vuelta es peor que la anterior y el remate regresa algo sembrado al principio?
- ¿Suena a dos personas platicando en México y no a un comercial ni a una clase?
- ¿Los gags caen en el chiste correcto y la reacción del otro se ve?
- ¿Se entiende cuánto cuesta de verdad, con números correctos y sin sermón? (marca cualquier cifra dudosa)
- ¿Se ríe de los abonos y de sus trampas, nunca de quien no tiene dinero?"""


def jefe(g, resumen, ajustes):
    """El jefe califica el guion, antes de grabar la voz, en lo que no se puede medir con código."""
    criterios = _HUMOR if g.get("formato") == "comedia" else _CRITERIOS
    prompt = f"""Eres el jefe de calidad de una fábrica de videos de TikTok en México. Revisa el guion y la lista de tomas.
Califica de 1 a 10 lo que el código no puede medir:
{criterios}
En "mejorar" di qué frase cambiar y escribe cómo quedaría. Un 9 es un guion que publicarías hoy sin tocarlo; no regales puntos.
En "cifras_dudosas" pon solo números equivocados o exagerados, no los que ya están bien calculados.
Devuelve solo JSON: {{"calificacion": 1-10, "bien": ["..."], "mejorar": ["..."], "cifras_dudosas": ["..."]}}
Guion: {json.dumps({k: v for k, v in g.items() if k != "escenas"}, ensure_ascii=False)}
Frases: {json.dumps([(e["habla"] + ": " if e.get("habla") else "") + e["texto"] + (f" ({e['gag']})" if e.get("gag") else "") for e in g["escenas"]], ensure_ascii=False)}
Tomas: {json.dumps(resumen, ensure_ascii=False)}
"""
    return _pedir(prompt, ajustes, "revisión del jefe")
