# Criterios de la fábrica: la receta que sigue cada video

Esta guía dice, en palabras sencillas, cómo debe salir **cada** video para que todos tengan la misma base.
Lo que aquí dice "regla" lo revisa un supervisor automático (archivo `estandares.yaml`).
Lo que dice "ajuste" lo puedes cambiar tú sin tocar código (archivo `ajustes.yaml`).

## 1. La idea de cada video
- Personaje: **Tepalcate**, cochinito de barro desconfiado. Nicho: el costo real de vivir en abonos en México.
- Formato fijo "La cuenta del Tepalcate": gancho, tres pasos, remate, ticket (contado contra lo que pagaste) y la firma
  "Cuida el varo, que el varo no te cuida a ti."
- Cada video debe ser **guardable** (enseña una cuenta útil) y **compartible** (humor mexicano).

## 2. Guion (reglas 4 a 13, 28 y 31)
- Gancho de máximo 10 palabras. Entre 170 y 200 palabras en total. Tres bloques: "Paso uno", "Paso dos", "Paso tres".
- Un dato concreto por bloque y cada cifra con su fuente.
- Termina con el ticket y con la frase de firma.

## 3. Imagen: todo en 3D (reglas 35 y 36)
- El video se dibuja en **3D real con Blender**, gratis. Lo único de terceros son las texturas y el reflejo de Poly Haven (CC0, `texturas/`): Tepalcate, los 8 escenarios,
  el vendedor, el cobrador, la tía y los objetos se construyen con código.
- **Todo lleva textura**: barro pintado en Tepalcate, loseta y madera en pisos, tela en ropa y sillones, yeso en paredes,
  metal en monedas y bóveda, papel en ticket y billetes.
- Cámara real: se acerca, se aleja o hace paneo en cada escena, con el fondo desenfocado para dar profundidad.
- Movimiento fluido a 24 cuadros por segundo (ajuste `imagen.tres_d`). Con `imagen.estilo: 2d` sale la versión plana, rápida, para pruebas.

## 4. Animación: nada estático (reglas 32 a 34)
- Tepalcate **cambia de lugar en cada escena** y entra de forma distinta: cae, camina, brinca o se asoma.
- Tepalcate actúa: parpadea, mueve la boca al hablar, mira la cifra o al invitado, se le resbalan los lentes cuando se asusta
  y usa los brazos (señala, calculadora, carga la pantalla, se tapa los ojos).
- Al menos 60% de las escenas tienen algo más moviéndose: un invitado, un objeto o una cifra viva.
- Los escenarios tienen vida: focos del letrero, camión, nubes, reloj, gráfica del monitor.
- Al cambiar de escenario hay un barrido rápido con sonido.

## 5. Cifras: que siempre se puedan leer (reglas 37 a 39)
Esto salió de tu revisión del 17 de diciembre y ya es regla fija:
- Las cifras **flotan cerca de la pantalla**, justo debajo de los subtítulos. Nunca pegadas al suelo.
- Siempre están en el mismo lugar aunque la cámara se mueva, son grandes y tienen luz propia.
- El contador termina de subir en cerca de 1 segundo y **el número final se queda quieto al menos 1.2 segundos**.
- Cada cifra tiene máximo 18 letras o números, para que quepa grande en una línea.
- Tipos de cifra: fija, contador que sube, operación que se escribe sola y calendario de semanas.

## 6. Subtítulos, voz y sonido (reglas 15 a 27, 48 y 49)
- Subtítulos blancos con borde negro grueso, de 1 a 3 palabras, entre 55 y 75% de la altura, iguales al guion aprobado.
- En cada línea, como mucho una palabra de color, y al menos una cada 2 líneas. Si la voz hace pausa, la línea termina en "...".
- Video de 55 a 75 segundos, sin silencios de más de 0.6 segundos en la voz.
- Antes de la revelación hay una pausa de 1 segundo: es el único silencio largo, y aun ahí la música sigue (a la mitad).
- Debajo de la voz siempre suena una cama: música suave hecha por código y ambiente del lugar. Nunca hay silencio total.
- Voz de Google (natural), con respaldo automático. Cada toma de un objeto trae su sonido (reloj, papel, celular, llaves, puerta...) y la revelación un golpe grave.
- Música siempre más baja que la voz.

## 7. Formato "historia" y tomas (reglas 40 a 50)
Tepalcate cuenta algo que le pasó, en primera persona y en pasado, en 9 partes y en este orden:
1. **Gancho**: una frase que abre una pregunta.
2. **Regla**: cómo funciona normalmente.
3. **Amenaza**: lo que nadie te dice.
4. **Misterio**: un detalle raro que se explica al final.
5. **Detonante**: el momento en que Tepalcate descubre algo.
6. **Escalada**: Paso uno, dos y tres, cada uno peor y con su cifra.
7. **Revelación**: el ticket y la cifra que lo explica todo.
8. **Regreso**: vuelve a la imagen del gancho, ahora entendida de otra forma.
9. **Final**: una pregunta al que ve el video, y luego la firma.

Cada frase se parte en **tomas** cortas que enseñan literal lo que se dice (si dice "reloj", se ve un reloj):
- 45 a 70 tomas por video, de 1 a 3 segundos cada una (lo normal: 1.2 a 2.2).
- 8 planos: general, medio, primer plano, detalle, desde arriba, al ras del piso, por encima del hombro y desde atrás. Se usan al menos 6 y nunca el mismo dos veces seguidas.
- Las palabras de emoción (miedo, coraje, no lo podía creer) siempre en primer plano de la cara de Tepalcate.
- La cámara siempre se mueve: acercar, alejar, paneo, seguir, temblor (miedo) o ladeada (tensión).
- Luz según la parte: día, cálida para recuerdos, noche, roja de tensión (crece en la escalada) y blanca en la revelación.
- La biblioteca tiene reloj, calendario, recibo, tarjeta, billetes, monedas, celular, sobre, llave, candado, etiqueta, calculadora, tele, refri, lavadora, estufa, colchón, moto, puerta, montones de recibos, monedas y cajas, partes de Tepalcate (pezuña, ojos, ranura, lágrima) e invitados (vendedor, cobrador, tía, mamá, vecino). Si el guion pide algo que no existe, se usa lo más parecido y el informe lo anota; pero el producto del que trata el video tiene que ser uno que sí exista (regla 59).

**Encuadre** (reglas 51 a 53, 56 y 57): antes de dibujar, la fábrica ensaya cada toma y corrige lo que estorbe.
- En 2D cada toma se arma para que todo quepa: Tepalcate completo de un lado y la cosa del otro, los dos parados en el mismo piso;
  si se acerca a una cosa o a un invitado, sale solo, grande y al centro. Las etiquetas, recibos, calendarios y calculadoras dicen la cifra de la frase.
- Nadie sale cortado a la mitad en los planos abiertos (regla 56) y ninguna toma se pasa a la frase siguiente (regla 57).
- El subtítulo busca, entre 55 y 75% de la altura, el lugar donde no tape la libreta, la etiqueta, el ticket ni la cifra.
- El letrero del escenario sale completo o no sale.
- La cámara se aleja hasta que lo que enseña cabe entero, y en los acercamientos se ven los dos ojos de Tepalcate, sin manos enfrente.
- La etiqueta enseña el precio que dice la voz.

**Gráficos de arriba** (24 de diciembre): el video abre con la cifra de lo que se pagó de más. Mientras corre la historia, la cuenta
"Ya pagaste" sube y se pone roja al pasar el precio de contado. Solo sale si el guion dice las dos cantidades.

**Código de color** de las cifras: verde = ahorro o contado, rojo = dinero que se va (brilla), amarillo = la cifra clave, azul = precio normal.

**El jefe**: lo que no se puede medir (¿engancha?, ¿se resuelve el misterio?, ¿alguna cifra suena exagerada?) lo revisa el modelo con una sola llamada por video y lo escribe en el informe con calificación de 1 a 10.

## 8. Formato "comedia" (regla 58): el estilo de todos los días

Desde el 25 de diciembre el video diario es un **sketch**: Tepalcate platica con un invitado (vendedor, cobrador, tía, mamá o vecino) que le contesta.

- **Una premisa absurda y clara**, distinta cada vez. La primera: un vendedor que amaneció sin poder mentir.
- **Dos voces**: cada personaje se graba aparte y luego se arma la plática. Los subtítulos del invitado salen de otro color.
- **De 4 a 8 gags**: grillos, telenovela, desmayo, ojos saltones, vapor y cuernitos. Los tres primeros pasan en silencio, para que caiga el chiste.
- **Cumbia y sonidos cómicos** hechos por código. La música se calla en los silencios.
- La cuenta y el ticket siguen ahí, pero nadie da clase: la lección va dentro del chiste.

**Versión corta (desde el 26 de diciembre, la de todos los días):** unos 30 segundos, de 55 a 85 palabras. Empieza a media pelea, tiene una sola situación
y una sola idea de dinero dicha como chiste, y se corta en el remate: sin ticket, sin firma y sin moraleja. Las medidas están en `ajustes.yaml`, en `corta`.
Para volver a los largos: `guion.corta: false`.

**Cada video es distinto (desde el 28 de diciembre):** lo único fijo es Pugberto. Cambian el cliente (`"cliente"`: terco, michi, chuy, toro o panda) y el lugar
(`"sala"`: despacho, tienda, banco, mercado, hogar, juzgado, taqueria, camion, parque, gimnasio, azotea o playa). Cada lugar sale en tres versiones (`"version"`: 1, 2 o 3), con otra hora, luz y colores.
Si el guion no los trae, la fábrica los reparte según `historial/`: los lugares de todos los días salen más y los raros menos (`PESO` en `fabrica/variedad.py`), y nunca se repite uno de los dos últimos.
En el guion el papel del cliente se sigue escribiendo `terco` y el lugar `casa`; en lo que se dice va el nombre del cliente de hoy. La lista, con la voz de cada uno, está en
`fabrica/variedad.py`; los cuerpos y la ropa en `fabrica/clientes.py`, las caras en `fabrica/caras.py` y los lugares en `fabrica/lugares.py` y `fabrica/lugares_comunes.py`. La historia y el tipo de chiste también cambian.

**El Lic. Pugberto (desde el 27 de diciembre):** él es el protagonista. Ya no salen la mamá, la abuela ni la chancla: el supervisor de guion
regresa el que las traiga. En los guiones su papel se sigue llamando `tepalcate`. Los dos se arman en `fabrica/pugberto.py`. La cara de don Terco está en `fabrica/caras.py`: caricatura tierna
(ojos grandes y brillantes, sonrisa, piel lisa, manos gorditas). La de Pugberto está en `fabrica/cara_pug.py`: pug con antifaz negro, arrugas y lentes caídos. Así los eligió el dueño: no emparejarlos. Para que vuelva Tepalcate: `personaje.protagonista: tepalcate`
en `ajustes.yaml` y regresar sus guiones de `guiones/tepalcate/` a `guiones/pendientes/`. Un solo video puede llevar al otro con `"protagonista"` en su guion.

**Transiciones (desde el 26 de diciembre):** en los videos cortos nadie brinca de lugar. Si dos tomas comparten la sala, la cámara viaja de un personaje al otro en medio
segundo, con barrido de verdad. La cosa de la que hablan (la tarjeta, el celular, el colchón) se queda en la sala con ellos y la cámara se acerca a verla. Si una toma necesita otro lugar (la chancla, las teles), el corte cae a media carrera de la cámara. Quien llega, llega una sola vez. Los tiempos son
`ANTES` y `DESPUES`, en `fabrica/tresd.py`. El subtítulo de quien habló se quita antes de que hable el otro.

**Calle realista (desde el 27 de diciembre):** el gancho y el final salen en una calle de jacarandas con piso, árboles y cielo fotografiados, neblina, cámara a ras del piso y un giro rápido a media toma. Lo de en medio sigue en la sala, y se pasa de un lugar al otro volteando la cámara de golpe. No sale afuera ninguna toma con cuentas, calendario o acciones armadas (`_puede`, en `fabrica/realista.py`). Si la calle falla, esas tomas salen en la sala. Se apaga o se alarga en `ajustes.yaml`, `imagen: realista`.

**Lugares que se turnan (desde el 28 de diciembre):** para que los videos no se parezcan, el gancho y el final salen cada vez en otro de 138 lugares de foto. La lista está en `lugares.yaml`, un renglón por lugar, y la forma de escoger en `fabrica/lugares_reales.py`. Hay más de los tipos que más se usan en las historias (calles, casas, negocios, plazas) y menos de los raros (gimnasio, campo). Ninguno se repite mientras quede uno sin salir, según `historial/`, y dos videos seguidos no salen en el mismo tipo. Combinan con la sala del guion: playa con playa, tienda con negocios o calle, hogar con casas; y si la sala es de noche, afuera también. La foto del día se baja de Poly Haven y su luz se mide sola; si no se puede bajar, sale uno de los nueve que siempre están en `texturas/lugares/`. Un guion puede pedir el suyo con `"lugar": "kiosco"`. Para quitar uno, su nombre va en `sin_lugares`, en `ajustes.yaml`.

**Ambiente y reacciones (desde el 28 de diciembre):** el lugar está vivo y los personajes lo sienten. Cada video tiene un **clima** (calor, frío, viento, lluvia o traqueteo de camión) que se ve, se oye y se nota en el cuerpo, y un **suceso** (mosca, olla que se cae, pelota, frenón, trueno, apagón, humo o ráfaga). La regla para que se vea natural:
- Primero se mueven los ojos, luego la cabeza y al final el cuerpo. Nadie voltea todo junto ni al mismo tiempo que el otro.
- Cada quien reacciona según su carácter (`TEMPLE`, en `fabrica/ambiente.py`): Pugberto se hace el digno y se acomoda la corbata; el cliente se asusta, se enoja o ni se inmuta.
- El suceso pasa a media historia, con los dos a la vista, y nunca encima de un gag, de una cuenta o del remate. Después todos retoman la plática.
- Las manos solo dejan su pose si están libres, y nunca brincan de un lugar a otro (`pruebas/probar_ambiente.py` lo mide).

Un guion puede pedirlo: `"clima": "lluvia"` arriba, y en una escena `"suceso": "trueno"` con `"suceso_palabra"` (la palabra en que pasa). Con `"suceso": null` arriba no pasa nada. Si no pide, la fábrica escoge lo que le queda al lugar. Se apaga en `ajustes.yaml`, `ambiente`. Lo que se ve está en `fabrica/ambiente3d.py`. Las tomas donde pasa el suceso siempre las dibuja Blender, no la IA.

**Cómo se acomodan (`puesta`, en `fabrica/puestas.py`):** siete formas que se turnan: juntos, al revés, Pugberto en su escritorio, uno atrás del otro y, rara vez, alguien subido en algo. El cliente ya no sale siempre arriba de un banco.

**Acciones (`accion`, en `fabrica/acciones.py`):** solo en ciertos videos; en muchos toca `ninguna`.
- De paso, mientras platican: `paseo`, `cruce`, `acecha`, `vuelta`, `discusion`, `jaloneo`. La cámara los sigue.
- Fuertes, con su rato sin palabras y una sola por video: `pleito`, `persecucion`, `camarazo`, `resbalon`. Cambia quién sale volando y hacia dónde gira la cámara. Es pleito de caricatura: trancazos y jalones, sin sangre, moretones ni armas, y nadie sale lastimado.
- La frase que sigue a una acción fuerte es parte del chiste: hacen como que no pasó nada.
- Un guion la pide con `"accion": "pleito"` arriba, o con `"gag": "pleito"` en la escena exacta. Qué tan seguido sale cada una: el número al final de su renglón y `NINGUNA`.
- La fábrica junta sola: cliente, lugar, luz, clima, suceso, puesta y acción, sin repetir los últimos.

**Que se vea natural (`fabrica/grabados.py`):** los pleitos, jalones, discusiones y caídas son movimientos de personas reales, grabadas con sensores en la Universidad Carnegie Mellon (mocap.cs.cmu.edu, gratis para todo uso menos revender los datos sueltos; la base se hizo con apoyo de NSF EIA-0196217). También sale de ahí cómo se mecen al platicar.
- Los dos actores se grabaron juntos: cuando uno jala, el otro de verdad se resiste. La mano que agarra toca a la otra y los pies plantados no patinan (`pruebas/probar_acciones.py` lo mide).
- En el `pleito` de veras se pegan: son dos boxeadores grabados, escogidos para que los golpes de uno caigan entre los del otro (`GOLPES` y `pelea`). El puño toca la cara o la panza, y al que le pegan se le va la cabeza, se dobla y retrocede; a veces lo ve venir y se hace para atrás. Las dos caras quedan a la vista y pegan con el brazo que da a la cámara.
- Quien jala se echa para atrás; nadie se queda derecho mientras hace fuerza.
- Las orejas y la corbata llegan después que el cuerpo (`inercia`, en `fabrica/acciones.py`).
- Lo que se mueve rápido sale barrido: también los brazos y la cabeza, no solo la cámara.
- El polvo sale donde pisan, y no tapa a nadie.
- Para agregar un movimiento: un renglón en `CLIPS`, de `herramientas/extraer_grabados.py`, y otro en `_graba`, de `fabrica/acciones.py`. Hay más de 2,400 grabaciones para escoger.

Los guiones guardados en `guiones/pendientes/` salen primero, uno por día. Cuando se acaban, la fábrica escribe uno nuevo.

Para volver al estilo anterior, en `ajustes.yaml` cambia `formato: comedia` por `formato: abonos`.

## 9. Los dos motores de imagen (reglas 60 a 65)

- **Blender** hace todo lo que lleva letras, cifras, cosas y gags, donde un error se nota.
- **La IA (LTX-2.5)** hace las tomas donde alguien habla o actúa: mueve cara, boca y cuerpo siguiendo la voz ya grabada. Blender le da la primera y la última foto, así que empieza y acaba exactamente donde debe.
- Cada clip se mide (que el personaje no cambie, que se mueva, que la boca siga la voz, que dure lo justo) y Gemini mira una tira de cada uno. El que no pasa se intenta otra vez; si tampoco pasa, esa toma la dibuja Blender.
- Si la IA no contesta o se llega al tope de gasto, el video sale igual, todo en Blender. El informe dice quién dibujó cada toma y cuánto crédito se usó.
- En un guion, `"motor": "3d"` en una toma la deja en Blender, y `"motor": "ia"` le da prioridad.
- Al publicar hay que marcar el video como hecho con IA (también lo pide la licencia de LTX).

## 10. Ojos y oídos (reglas 66 a 93): revisan el video ya terminado
- **Los oídos** escuchan el video completo: que cada frase se entienda con la música encima, que nada tape la voz, que todas las frases suenen parejas, que ningún personaje suene plano, que nada truene y que el volumen final sea el de TikTok.
- **Los ojos** lo ven cuadro por cuadro y toma por toma:
  - **Fallas:** destellos, cuadros repetidos, imagen congelada o brincos que no son cortes.
  - **Luz y color:** ninguna toma oscura, quemada, deslavada ni apagada; que la luz no parpadee y que el tono no cambie dentro de un mismo lugar.
  - **Definición:** que ninguna toma se vea borrosa, con ruido o con cuadritos.
  - **Cámara:** que se mueva pareja, que en todas las tomas pase algo y que ningún corte frene el movimiento o parezca un error.
  - **Ritmo:** movimiento desde el primer segundo y medio, algo nuevo cada 5.5 segundos o menos y encuadres variados.
  - **Subtítulos:** que dé tiempo de leerlos, que resalten del fondo y que no los tapen los botones de TikTok.
- **Se corrige solo:** aclara las tomas oscuras, define las borrosas, aparta la música y los efectos hasta que la voz quede unos 14 dB arriba y empareja las frases. Vuelve a medir y se queda con la versión nueva solo si salió mejor.
- Las notas (0 a 10) salen en el informe y la fábrica las guarda para aprender. Si un revisor se descompone, el video sale igual y el informe lo dice.
- **Los efectos** son grabaciones reales y gratis, en `sonidos/`. Para cambiar uno, pon otro archivo con el mismo nombre.

## 11. Cómo cambiar algo sin tocar código
| Quiero... | Cambio en `ajustes.yaml` |
| --- | --- |
| Cifras más grandes o más chicas | `cifras.tamano` |
| Que el contador suba más lento o rápido | `cifras.segundos_de_conteo` |
| Cámara más quieta o más movida | `animacion.intensidad_camara` |
| Quitar el barrido entre escenarios | `animacion.transiciones: false` |
| Efectos de sonido más bajos | `efectos_de_sonido.volumen` |
| Prueba rápida sin 3D | `imagen.estilo: 2d` |
| Movimiento más fluido (tarda más) | `imagen.tres_d.cuadros_por_segundo: 30` |
| Imagen más limpia (tarda más) | `imagen.tres_d.calidad` |
| Tomas más largas o más cortas | `tomas.duracion_min` y `tomas.duracion_max` |
| Más o menos tomas por video | `tomas.minimas` y `tomas.maximas` |
| Pausa antes de la revelación | `tomas.pausa_dramatica` (0 la quita) |
| Cambiar el tono de un color | `colores` |
| Música de fondo más baja o quitarla | `sonido.volumen_musica` o `sonido.cama: false` |
| Subtítulos más arriba o abajo | `subtitulos.altura` (3D) y `subtitulos.altura_2d` |
| Prender o apagar las tomas con IA | `motor_ia.activo` |
| Más o menos tomas con IA, o gastar menos | `motor_ia.tomas_max`, `motor_ia.gasto_max_video` y `motor_ia.gasto_max_mes` |
| Apagar o cambiar una regla | `estandares.yaml` (`activo: false` o el `valor`) |

## 12. Lo que cuesta
- Todo es gratis. Un video en 3D tarda cerca de 50 minutos en dibujarse en la nube; la fábrica lo hace sola.
- Las tomas con IA gastan del crédito gratis que Modal da cada mes (30 dólares): menos de 0.60 por video y con tope mensual. Nunca se cobra de más si en Modal el límite de gasto está en 0.
- Si un supervisor rechaza algo, el informe del video dice qué regla falló y por qué.
