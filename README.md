# Fábrica de videos

Produce sola videos verticales de Tepalcate ("el costo real de vivir en abonos en México"),
los revisa con supervisores contra estándares y entrega el video con su reporte.

> La receta completa que sigue cada video está en [CRITERIOS.md](CRITERIOS.md).

## Cómo se usa (sin instalar nada)

1. **Producir un video:** pestaña *Actions* → *Fabricar video* → *Run workflow*. Escribe un tema o déjalo vacío.
2. **Descargar:** pestaña *Releases*. Cada entrega trae `video.mp4`, portada, texto para publicar y el reporte de supervisores.
3. **Cambiar cómo salen:** edita `ajustes.yaml` (voz, subtítulos, ritmo, tono, música). Cada línea explica qué hace.
4. **Cambiar las reglas:** edita `estandares.yaml`. `activo: false` apaga una regla.
5. **Automático:** todos los días a las 9:00 AM (México) si `modo_automatico: true`.

## Línea de producción

| Etapa | Obrero | Supervisor | Estado |
| --- | --- | --- | --- |
| Tema y guion | `fabrica/modelo.py` (necesita la llave `GEMINI_API_KEY`) | `supervisores.guion` (código) | Guionista listo, sin probar con llave |
| Verificación de datos | pendiente | pendiente | Pendiente |
| Voz | `fabrica/voz.py` (voz de Google con la llave; respaldo edge-tts) | `supervisores.voz` | Listo, falta probar en la nube |
| Escenas | `fabrica/dibujo.py` + `montaje.escena` | pendiente (modelo que ve imágenes) | Obrero listo |
| Subtítulos | `fabrica/subtitulos.py` | `supervisores.subtitulos` | Listo |
| Montaje | `fabrica/montaje.py` | `supervisores.montaje` | Listo |
| Paquete | `fabricar.py` (descripción, hashtags, portada) | pendiente | Obrero listo |
| Jefe | pendiente | | Pendiente |

Sin llave de modelo la fábrica usa `guiones/ejemplo.json`, que es un video de prueba técnica y no se publica.

## Probar en una computadora

```
pip install -r requirements.txt      # y tener ffmpeg instalado
python -m fabrica.fabricar --guion guiones/ejemplo.json
```

El personaje y los escenarios se dibujan con código (`fabrica/dibujo.py`), sin imágenes de terceros.
Fuente: Fredoka (licencia OFL, en `fuentes/`).

## Animación (motor cuadro por cuadro)

`fabrica/animacion.py` dibuja cada cuadro. Un "director" decide lo que el guion no diga: dónde se para Tepalcate
(nunca repite lugar), cómo entra, qué hace con los brazos y cómo se mueve la cámara. Campos opcionales por escena en el guion:
`posicion`, `entrada`, `brazos`, `invitado` (vendedor, cobrador, tia), `objeto` (pantalla, billetes_salen, monedas_entran,
monedas_caen), `contador`, `cuenta`, `calendario`, `camara`. En `ajustes.yaml` se regula la cámara, las transiciones,
la vida de los escenarios y el volumen de los efectos de sonido (grabaciones reales libres de derechos, en `sonidos/`).

## Motor 3D (Blender)

Con `imagen.estilo: 3d` en `ajustes.yaml`, `fabrica/tresd.py` construye a Tepalcate, los 8 escenarios, invitados y objetos en 3D
con materiales con textura (barro, madera, tela, losa, metal, papel) y los dibuja con cámara real y fondo desenfocado.
Usa el mismo plan del director que el motor 2D. Tarda cerca de 4 s por cuadro en 4 núcleos (unos 50 minutos por video a 12 cuadros
por segundo); `--cuadros carpeta` guarda los cuadros para retomar. `estilo: 2d` vuelve al dibujo plano (1 minuto).

## Encuadre

`fabrica/encuadre.py` recibe, por cada toma, las cajas de lo que se lee y de los ojos del personaje, y elige la altura de cada
subtítulo. El motor 3D ensaya las tomas sin dibujarlas (`tresd.ensayar`, cerca de 15 s) y guarda el resultado en `cajas.json`;
el 2D lo calcula con `animacion.cajas_2d`. El supervisor de encuadre revisa los estándares 51 a 53.

El personaje se llama Tepalcate. En el código y en los guiones su clave interna sigue siendo `cochi`, para que sirvan los guiones viejos.

## Gráficos animados (HyperFrames)

`fabrica/graficos.py` arma con `graficos/plantilla.html` un video transparente que va encima de la imagen y debajo del subtítulo:
la cifra grande del gancho, la cuenta "Ya pagaste" y, en 2D, los carteles de cifras. Usa [HyperFrames](https://github.com/heygen-com/hyperframes)
(HeyGen, Apache-2.0) y GSAP, corre en la misma máquina, es gratis y no manda datos de uso. Se instala con `npm ci --prefix graficos` (Node 22.19 o más).
Si falta o falla, el video sale con los carteles de siempre. Se apaga con `graficos.activos: false` en `ajustes.yaml`.

## Texturas y luces

La madera, la tela, el yeso, la loseta y el barro del 3D usan texturas fotografiadas de [Poly Haven](https://polyhaven.com) (CC0, uso comercial libre),
guardadas en `texturas/`; no se descarga nada al fabricar. La fábrica les pone su propio color. Ver `texturas/LICENCIA.md`.

## 3D repartido entre 20 máquinas

En la nube el video diario en 3D (1080 x 1920) se hace en tres pasos: `fabricar` escribe el guion y graba la voz
(`--preparar trabajo`), `dibujar` reparte los cuadros entre 20 máquinas (`python -m fabrica.tresd plan.json cuadros 3/20`)
y `montar` arma el video (`--continuar trabajo --cuadros cuadros`). Si una máquina falla, el último paso dibuja lo que faltó.
Solo conviene con el repositorio público, porque ahí las máquinas son gratis; en privado el diario sale en 2D.

## Tomas con IA (LTX-2.5 en Modal)

Con `motor_ia.activo: true` y el secreto `MODAL_TOKEN_ID` (y `MODAL_TOKEN_SECRET`), la nube agrega el paso `animar` entre `fabricar` y `dibujar`:

1. `python -m fabrica.motor_ia claves trabajo ia` ensaya las tomas, escoge las de personajes sin letras y dibuja su primera y su última foto.
2. `fabrica/ltx_modal.py` anima entre las dos fotos en una tarjeta gráfica rentada por segundo, oyendo `voz-montada.flac`. Los pesos del modelo viven en el disco `ltx-2-5` de Modal.
3. `motor_ia.producir` mide cada clip (límites en `motor_ia.LIMITES`), reintenta los malos, cuida el gasto y escribe `ia/ia.json`.
4. `dibujar` se salta los cuadros que ya hizo la IA (`--sin ia/ia.json`) y `montar` junta todo (`--ia ia`). Lo que falte lo dibuja Blender.

Al lanzar a mano: `motor_ia` = `si` o `no` manda sobre los ajustes, y `clips` = etiqueta de una Entrega reutiliza su `clips-ia.zip` sin volver a pagar (con la misma voz y guion).
Pruebas sin gastar: `python -m unittest pruebas/probar_motor_ia.py`.

## Lo que va aprendiendo

`lecciones.json` guarda lo que la fábrica aprendió: reglas para el guionista, los tipos de humor que más gustan, los que falta probar y en qué orden hacer los guiones de `guiones/pendientes/`.
Se escribe solo; no hace falta editarlo. Si se borra, la fábrica trabaja como antes.
