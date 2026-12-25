# Arquitectura

## Pipeline

```text
semilla ──► scene.py ──► Scene (paleta, figura, actos, parámetros)
                │
                ├─► timeline.py ──► uniforms por frame ──► renderer.py ──► frames RGB24 ─┐
                ├─► script_es.py ─► segmentos de texto ──► tts.py ─► clips + tiempos ────┤
                │                                          audio.py ─► cama sonora       ├─► encoder.py (FFmpeg + NVENC) ─► .mp4
                └─► subtitles.py ─► subs.ass ───────────────────────────────────────────┘
                └─► metadata.py ──► .txt de publicación
copy_es.py (pools) ─► spin.py (expande {a|b} con el rng de la semilla) ─► scene / acts / script_es / subtitles / metadata
```

1. `scene.build_scene(seed, mode, spec)` es **determinista**: usa un único `random.Random(seed)`. Misma semilla y modo
   producen la misma escena. No añadas llamadas a `rng` en las ramas comunes sin tener en cuenta que cambian los
   videos de semillas antiguas.
2. `Timeline.uniforms(t)` convierte el instante `t` en valores para el shader. Es una función pura de `t`.
3. `GpuRenderer.frames()` renderiza un frame por iteración y entrega los bytes a `FfmpegEncoder`, que los escribe en
   un hilo aparte (cola acotada) para solapar render y codificación.
4. El audio de voz se sintetiza por segmentos (cada uno en su instante) y se mezcla con la cama procedural dentro del
   mismo comando de FFmpeg (`adelay` + `amix`); los subtítulos ASS se queman con el filtro `ass`.

## Estructura temporal

```text
| apertura 1,6-3,4 s | acto 1 | acto 2 | … | acto N | cierre 2,2-3,6 s |
                              └ búsqueda (largo − R) ┘└ revelación R ┘      (R = `TypeInfo.reveal`, ajustada a la duración)
```

Un video es una lista de **actos** (`scene.Act`); cada acto es un reto de un tipo (`scene.TYPES`). Un video de tipo único
repite el tipo; el video `mix` combina tipos distintos. La **apertura** (`Scene.lead`) deja el primer reto ya formado y
quieto mientras suena y se lee el gancho (`Scene.hook`). El **cierre** (`Scene.outro_len`) narra y quema la llamada a
seguir (`Scene.cta`).

`acts._plan` reparte el tiempo disponible (preset `corto` 28 s, `largo` 63 s o 18–65 s) entre los actos escalando la
duración base de cada tipo (`TypeInfo.base_len`). `acts.build_acts` llama al constructor del tipo, que devuelve todo lo que
el acto necesita: parámetros del shader, **narración** (`voice`), **texto en pantalla** (`items`), pregunta y respuesta.

## Voz y caché

`tts.synthesize_all` usa `tts_local_worker.py` dentro de `.venv_tts` (Qwen3-TTS + faster-whisper) y, si no existe,
`edge-tts`. La caché de frases vive en `<carpeta del video>/work/tts` y `main.clean_work` la borra al terminar, también si
el render falla (salvo con `--keep-work`).

## Convenciones del shader (`shaders/scene.frag`)

- `px.y` crece **hacia abajo**: la fila 0 de `glReadPixels` es el borde superior del video, así no hace falta `vflip`.
- `u_scene` selecciona el tipo de reto **del acto actual** (`TypeInfo.scene_id`); la rejilla (`u_grid`, `u_cell`, `u_hex`)
  también es por acto. `u_kind` es la variante dentro del tipo.
- `u_pop` (0–1) escala/desvanece la escena al entrar y salir del acto (el primer acto entra ya formado: el primer fotograma sirve de miniatura); `u_reveal` (0–1) activa la revelación.
- `u_actph` es el reloj de movimiento del acto: se congela al empezar la revelación.
- Las figuras comparten SDF (`shapeSDi`) para que el vocabulario geométrico sea común a todos los modos.
- Los textos nunca se dibujan en el shader (excepto las etiquetas numéricas de la revelación de los vasos): van en ASS.
- Escenas disponibles: ilusiones (`u_scene = 1`), sincronización (3), tarjeta de texto (10), vasos (11) y Simón (12).
  Mantén el objetivo del reto fuera de la franja `config.SUB_BAND` (la que tapan los subtítulos).

## Detalles por modo

| Modo | Detalle técnico |
|---|---|
| `wordfill`, `intruder`, `trivia`, `myth`, `riddle` | Tarjeta de texto; el contenido sale de `content/*.json` (y familias generadas) |
| `wordodd`, `math`, `sequence`, `stroop` | Tarjeta de texto con contenido generado desde la semilla |
| `cups` | Bola bajo uno de tres vasos que se intercambian a velocidad creciente |
| `simon` | Cuatro pads que se iluminan con su nota |
| `sync` | La figura usa una trayectoria de Lissajous con frecuencias inconmensurables; `tau == 0` solo en el frame del encaje |
| `illusion` | 8 ilusiones ópticas (`scene.ILLUSIONS`) que se desenmascaran al revelar |

## Cómo añadir un tipo de reto

1. `scene.py`: añade un `TypeInfo` a `TYPES` (id de escena, etiqueta, duración base, si lleva cuenta atrás, categoría).
2. `acts.py`: escribe el constructor `_mi_tipo(rng, ctx, a, st)` que devuelva los campos del `Act` (parámetros,
   `voice`, `items`, `question`, `answer`) y regístralo en `_BUILDERS`. Cuida que cada línea de `voice` quepa en su hueco.
3. `shaders/scene.frag`: si necesita una escena propia, escribe `miTipoScene(px)` y enlázala en `mainScene`; si solo es
   texto, reutiliza `u_scene = 10` y dibuja el texto con `items`.
4. `timeline.py`: añade uniforms por acto si hacen falta.
5. `metadata.py`: añade nombre, *slug*, hashtags y un constructor de títulos/descripciones que pida interacción.
6. `tests/`: las pruebas parametrizadas por `MODES` ya cubren determinismo, estructura, guion y metadata; añade las del tipo.
7. Documenta el reto en `README.md`, `README.en.md` y `CHANGELOG.md`.

## Textos por semilla

`spin.spin(rng, plantilla, **huecos)` expande los grupos `{a|b|c}` (anidados, de dentro hacia fuera) con `rng.choice` y
rellena los huecos `<nombre>`. `copy_es.py` guarda los pools (ganchos, llamadas a seguir, debate, fragmentos de título,
descripción y hashtags) y las funciones `make_*` que eligen de ellos.

- `scene.build_scene` usa un generador aparte para ganchos y llamadas (`seed ^ 0x7E27`): elegirlos no consume números
  del generador de los retos. El gancho se elige antes de repartir los actos porque su duración (`copy_es.hook_lead`)
  fija `Scene.lead` (y con él el tiempo disponible para los actos), así que cambiar los pools de ganchos cambia el
  reparto de actos de una semilla; el hueco `<n>` (número de retos) se rellena después.
- Debate: `acts._debate` recibe la respuesta y, si existe, la **trampa** (respuesta común equivocada). Las familias de
  acertijos generados devuelven `(pregunta, respuesta, trampa)`; los de `acertijos.json` usan el campo opcional `"t"`.
  Sin trampa solo se pregunta al espectador. Nunca se afirman porcentajes ni hechos no comprobables.
- `metadata.build_post` compone el texto con fragmentos y calcula su huella (`post_hash`). Si la huella ya está en
  `output/historial.json` (o el título se usó hace poco) recompone con otra «sal» hasta 64 veces. Sigue siendo
  determinista para un mismo historial.
- Para añadir variantes: agrega plantillas a `copy_es.py`. Las pruebas de `tests/test_copy.py` validan que no queden
  `{`, `<` ni `|`, que quepan en pantalla y que las llamadas de cierre pidan seguir.

## Imágenes del feed

`generador_imagenes.py` → `feed/studio.py` (`generate_one`) → `puzzles.generate` (reto con respuesta comprobada) →
`render.render` (Pillow) + `copy_feed.build_post` (texto) → PNG/JPG + `.txt`. Es independiente del pipeline de video (no
usa GPU ni FFmpeg) y solo comparte `spin.py`, `copy_es.BRAND_TAG` y `acts._gen_seq` (familias de secuencias).

- `puzzles.py` no importa Pillow: cada generador devuelve un `Puzzle` (datos de dibujo, `answer`, `trap`, `explanation`,
  `key`). Con `avoid` (firmas del historial) se vuelve a sortear. Los cubos se rasterizan en un mapa de ids con el algoritmo
  del pintor (`analyse`) para saber cuáles quedan ocultos y que cada columna se vea por arriba.
- `canvas.py` dibuja a doble resolución (SS = 2) y reduce con LANCZOS; `Canvas.text` ajusta el tamaño de letra a la caja,
  con contorno y relieve. Las caritas y la flecha se dibujan con formas, así que no dependen de una fuente de emojis.
- `fonts.py` busca fuentes en `fonts/`, en las del usuario y en las del sistema, y solo acepta las que tienen los signos
  necesarios; sin ninguna usa la de Pillow. Para añadir un modo: generador en `puzzles.py` (+ `GENERATORS`), función
  `draw_*` en `render.py` (+ `DRAWERS`), plantillas en `copy_feed.py` y una opción en el menú.

## Autopiloto

`autopiloto.py` → `autopilot/core.py` (`Autopilot`: `plan`/`start_day` programan las franjas pendientes de cada tipo,
`execute` genera, `publish` anota y envía) → `autopilot/state.py` (`State`: estado diario persistente) →
`media.py` (ejecuta los generadores con `subprocess`, localiza el `_publicar.txt` más reciente y comprueba requisitos con
`ffprobe`) → `graph.py` (`GraphClient`: `post_photo`, `post_reel`, `check`). Todo se inyecta (HTTP, `subprocess`, reloj, `sleep`,
planificador) para probarlo sin red ni GPU (`tests/test_autopilot.py`).

- Errores: `GraphError` distingue `retry` (límite de llamadas, 5xx antes de recibir nada) de `ambiguous` (la publicación pudo
  llegar a Meta: no se reintenta, se anota «ambiguo» y cuenta como publicada). Un fallo de generación no se confunde con uno
  de publicación, y los reintentos de publicación no vuelven a renderizar.
- Política de texto: `copy_guard.py` define los patrones prohibidos (menciones a la IA y cebos de interacción). Las pruebas lo
  aplican a miles de textos generados y `Autopilot.generate` lo usa como última barrera (descarta y regenera hasta 3 veces).
- Separación y variedad: `MIN_INTERVALO_MINUTOS` se aplica al planificar (`_space`), antes de generar (`execute` aplaza la
  franja) y justo antes de publicar (`publish` espera con el archivo ya listo); la plantilla de cada publicación se guarda en
  el estado y se pasa a los generadores con `--evitar` para no repetirla el mismo día.
- El token solo vive en `Config` (que lo enmascara) y en las llamadas; `redact()` lo borra de mensajes y del log.
- Estado y bloqueo: `estado_autopiloto.json` (por día: contadores, `publicaciones` con archivo e id y estado de cada franja
  `foto@11:30`) y `autopiloto.lock` (`msvcrt`/`fcntl`, se libera si el proceso muere). `State` escribe de forma atómica
  (temporal + `fsync` + `os.replace`, con copia `.bak`) y `Autopilot.publish` anota la franja como `en_curso` **antes** de
  llamar a Meta: si el proceso muere, al reabrir queda `ambigua` y no se repite. `plan` reparte el cupo de cada tipo
  (`MAX_FOTOS_DIA`, `MAX_VIDEOS_DIA`) entre las franjas pendientes por orden de hora; `ensure_plan` replanifica a medianoche.
- Para otro destino (p. ej. Instagram) basta con un cliente nuevo con los mismos métodos y pasarlo a `Autopilot`.

## Elección inteligente

`catalog.choose` genera 24 semillas candidatas, construye cada escena (barato: no renderiza) y puntúa su novedad frente a
`output/historial.json` (tipos usados recientemente, formato, paleta, figura, acertijos y títulos). Elige la mejor. La
semilla elegida se guarda en el nombre del video, así que sigue siendo reproducible.

## Límites conocidos

- El render usa el contexto OpenGL por defecto de Windows; en portátiles con dos GPU puede ser la integrada.
- Los guiones están en español. Soportar otros idiomas implica un módulo equivalente a `script_es.py`.
- `edge-tts` requiere conexión a Internet; la voz local, solo para descargar los modelos la primera vez.
