# Paradoja Infinita

[![CI](https://github.com/yemsy26/Paradoja-Infinita/actions/workflows/ci.yml/badge.svg)](https://github.com/yemsy26/Paradoja-Infinita/actions/workflows/ci.yml)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)
![Plataforma](https://img.shields.io/badge/probado%20en-Windows%2011-lightgrey.svg)

**Generador procedural de videos verticales cortos** (1080×1920, 60 fps, duración configurable: **28 s** corto para
crecimiento o **63 s** largo para monetización) basado en shaders GLSL, voz neuronal local humana en GPU y codificación
por hardware NVENC. Pensado para canales de retos verbales, visuales y de lógica en Facebook Reels / In-Stream.

Cada ejecución parte de una **semilla** (`seed`) que decide paleta, figuras, estructura temporal, tipo de reto,
guion narrado y audio, de modo que cada video es estructuralmente distinto y a la vez **reproducible**.

> Idioma: Español · [English](README.en.md)

---

## Contenido

- [Características](#características)
- [Retos disponibles](#retos-disponibles)
- [Variedad y anti-saturación](#variedad-y-anti-saturación)
- [Requisitos](#requisitos)
- [Instalación](#instalación)
- [Espacio en disco y caché](#espacio-en-disco-y-caché)
- [Uso](#uso)
- [Salida generada](#salida-generada)
- [Qué cambia con la semilla](#qué-cambia-con-la-semilla)
- [Rendimiento y GPU](#rendimiento-y-gpu)
- [Solución de problemas](#solución-de-problemas)
- [Desarrollo y pruebas](#desarrollo-y-pruebas)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Aviso legal](#aviso-legal)
- [Autor y licencia](#autor-y-licencia)

## Características

- **Render 100 % en GPU** (OpenGL headless con [moderngl](https://github.com/moderngl/moderngl)): los frames se calculan
  en un fragment shader y se envían por pipe a FFmpeg, sin escribir imágenes en disco.
- **Codificación NVENC** (`h264_nvenc` / `hevc_nvenc`) con *fallback* automático a `libx264`.
- **Voz humana 100 % local en GPU** con `Qwen3-TTS-12Hz-1.7B-CustomVoice` + alineación por palabra `faster-whisper`
  en entorno aislado `.venv_tts` (voces `Aiden`, `Vivian`, `Serena`, `Ryan`, `Dylan`, `Eric`), con fallback automático a `edge-tts`.
- **Audio procedural dinámico**: música rítmica tipo concurso generada con NumPy (con *ducking* automático bajo la voz,
  soporte opcional de pistas en `assets/music/` y efectos diferenciados), sin música con derechos de autor.
- **13 retos curados + video mixto**, optimizados por retención (incluye *Completa la palabra*, *Cuál sobra*, *Trivia
  rápida*, *Mito o verdad*, *Palabra distinta*, *Vasos*, *Acertijo*, *Cálculo*, *Secuencia*, *Simón*, *Efecto Stroop*,
  *Sincronización* e *Ilusión óptica*).
- **Duración flexible**: preset **`corto` (28 s)** por defecto para maximizar retención y alcance orgánico, preset
  **`largo` (63 s)** para superar el umbral de monetización, o cualquier duración personalizada entre **18 y 65 s**.
- **Pensado para retención y alcance**: el primer fotograma ya lleva el reto y un gancho en pantalla, sin flechas ni
  cebos de interacción, subtítulos centrados en la zona segura de Reels (`y < 1248`) y **portada** (`*_portada.jpg`).
- **Autopiloto** (`autopiloto.py`): se queda en marcha y publica solo en tu página (imagen por la mañana, Reel por la tarde)
  con la Graph API de Meta, retraso aleatorio, registro de errores y sin duplicados (ver [docs/AUTOPILOTO.md](docs/AUTOPILOTO.md)).
- **Imágenes estáticas para el feed** (`generador_imagenes.py`): 4 retos virales de 1080×1350 dibujados con Pillow
  (sin IA generativa), cada uno con su copy para pegar y la respuesta oculta de control.
- **Texto único por video (text spinning)**: gancho de apertura, llamada a seguir del cierre, debate en acertijos y
  cálculo, título, descripción y hashtags se arman con fragmentos elegidos por la semilla (ver
  [Textos únicos](#textos-únicos-text-spinning)); el texto de publicación nunca se repite.
- **Metadata lista para publicar**: cada video genera un `.txt` con título, descripción (una pregunta sobre el reto, sin
  pedir comentar, compartir ni etiquetar), nota sugerida para fijar, hashtags y las respuestas del reto.

## Retos disponibles

Un video en modo **corto (28 s)** encadena 2-3 pruebas rápidas; en modo **largo (63 s)** encadena 5-6 pruebas con
dificultad creciente. Todos empiezan con el reto visible desde el segundo 0, revelan la respuesta con explicación clara
y cierran invitando a seguir la página sin cebos de interacción.

| Categoría | Reto | Clave | Mecánica |
|---|---|---|---|
| Palabras | **Completa la palabra** | `wordfill` | 4 variantes: letras faltantes, refrán incompleto, anagrama o palabra escondida (`content/palabras.json`) |
| Palabras | **Cuál sobra** | `intruder` | 4 opciones donde 3 comparten regla y 1 no encaja (`content/intruso.json`) |
| Palabras | **Palabra distinta** | `wordodd` | Rejilla de palabras casi iguales con una distinta (ej. CASA/COSA, PATO/PATA) |
| Cultura | **Trivia rápida** | `trivia` | Pregunta A/B/C de cultura general y ciencia con dato curioso (`content/trivia.json`) |
| Cultura | **Mito o verdad** | `myth` | Afirmación sorprendente para decidir Verdadero o Falso con explicación real (`content/mitos.json`) |
| Mente | **Acertijo** | `riddle` | 126 acertijos adultos de pensamiento lateral y trampa (`content/acertijos.json`) + acertijos numéricos |
| Mente | **Cálculo** | `math` | Operaciones con trampa de jerarquía de operaciones + revelación paso a paso |
| Mente | **Secuencia** | `sequence` | «¿Qué número sigue?» entre 17 familias matemáticas |
| Mente | **Efecto Stroop** | `stroop` | Palabras de color pintadas en tinta distinta |
| Atención | **Vasos** | `cups` | Bola bajo uno de tres vasos que se intercambian a velocidad creciente |
| Memoria | **Simón** | `simon` | Secuencia luminosa con notas musicales en 4 pads numerados |
| Reflejos | **Sincronización** | `sync` | Figura girando a alta velocidad que encaja en su silueta |
| Visual | **Ilusión óptica** | `illusion` | 8 ilusiones nítidas pensadas para pantalla móvil que se desenmascaran |
| Especial | **Mixto** | `mix` | Combina retos de distintas categorías en un solo video |

## Variedad y anti-saturación

El sistema está pensado para publicar varias veces al día sin repetir fórmula:

- **Contenido generado, no plantillas:** cada operación, secuencia, conteo, conjunto de palabras o tablero es nuevo, así que
  los retos de texto tienen variedad prácticamente ilimitada. Los acertijos salen de `content/acertijos.json`
  (añade los tuyos con el formato `{"q": "pregunta", "a": "respuesta"}`; ponlos al final para no alterar el historial) y
  de 11 familias con números generados. Las secuencias salen de 17 familias con parámetros amplios (el nivel difícil ya
  no son 24 series, sino miles).
- **Texto de publicación rotativo:** título, frase de búsqueda, pregunta y línea final se combinan de forma distinta en
  cada video (más de 40 combinaciones por tipo), siguiendo la guía de Meta: sin enlaces, pocas mayúsculas, como máximo
  cinco hashtags y sin cebos de interacción (ver «Política de texto»).
- **Aleatorio inteligente:** para cada video se evalúan 24 semillas candidatas y se elige la más distinta de lo publicado
  recientemente (según `output/historial.json`): evita repetir el mismo reto, formato, paleta, figura, acertijo o título.
- **Video mixto:** cambia de reto cada 8-12 s, lo que mantiene la atención y multiplica las combinaciones.
- La misma semilla + el mismo formato siguen dando el mismo video (reproducible).

## Requisitos

| Componente | Requisito |
|---|---|
| Sistema operativo | Windows 10/11 (probado en Windows 11). Linux/macOS no verificados |
| Python | 3.10 o superior (probado con 3.14) |
| FFmpeg y FFprobe | Versión reciente en el `PATH`. Para NVENC, una compilación con soporte `nvenc` (p. ej. *full build*) |
| GPU | Cualquier GPU con OpenGL 3.3. Recomendada NVIDIA RTX para NVENC; sin ella se usa `libx264` |
| Red | Voz `edge`: en cada video. Voz local: solo la primera vez, para descargar los modelos. El autopiloto la usa para publicar |
| Disco | Depende de si instalas la voz local (ver [Espacio en disco y caché](#espacio-en-disco-y-caché)) |

## Instalación

### Opción A: automática (Windows)

Haz doble clic en `iniciar.bat` (o ejecútalo desde una terminal). La **primera vez** el script:

1. Comprueba Python y, si falta, lo instala con `winget`.
2. Crea el entorno virtual `.venv` e instala las dependencias de `requirements.txt`.
3. Comprueba FFmpeg y, si falta, lo instala con `winget` (`Gyan.FFmpeg`).
4. Abre el menú interactivo.

En las siguientes ejecuciones solo instala lo que haya cambiado.

> Si `winget` instala Python o FFmpeg, cierra la ventana y vuelve a ejecutar `iniciar.bat` para que Windows
> actualice el `PATH`.

### Opción B: manual

```powershell
git clone https://github.com/yemsy26/Paradoja-Infinita.git
cd Paradoja-Infinita

python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

winget install -e --id Gyan.FFmpeg      # o instala FFmpeg manualmente y agrégalo al PATH
```

Verifica FFmpeg y NVENC:

```powershell
ffmpeg -hide_banner -encoders | Select-String nvenc
```

### Voz local en GPU (opcional)

Requiere una GPU NVIDIA con CUDA y Python 3.12. Se instala en un entorno aparte, `.venv_tts`; sin él, los videos usan
`edge-tts` automáticamente.

```powershell
py -3.12 -m venv .venv_tts
.\.venv_tts\Scripts\python.exe -m pip install torch==2.11.0 torchaudio==2.11.0 --index-url https://download.pytorch.org/whl/cu128
.\.venv_tts\Scripts\python.exe -m pip install -r requirements-tts.txt
```

La primera vez se descargan los modelos `Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice` (unos 4,3 GB) y
`Systran/faster-whisper-base` (unos 140 MB) en la caché de Hugging Face del usuario.

## Espacio en disco y caché

El proyecto **no acumula caché**: la voz y el audio intermedio de cada video se crean dentro de su carpeta de salida y se
borran al terminar, también si el render falla (en ese caso quedan solo el log de FFmpeg y los subtítulos). Usa
`--keep-work` si quieres conservarlos.

| Elemento | Tamaño aproximado | ¿Se puede borrar? |
|---|---|---|
| Código y textos | pocos MB | No |
| `.venv` | 100 MB | Sí; se vuelve a crear al instalar |
| `.venv_tts` (voz local) | 5 GB | Sí; los videos pasan a usar `edge-tts` |
| Modelos en la caché de Hugging Face (fuera del proyecto) | 4,5 GB | Sí; se vuelven a descargar |
| `output/`, `output_imagenes/` | según lo generado | Son tu contenido; conserva `historial.json` para no repetir retos |

## Uso

### Menú interactivo

```powershell
python main.py
```

```text
  [1] Aleatorio inteligente   (RECOMENDADO) prioriza retos de mayor retencion y evita repetir
  [2] Video mixto             2-3 retos (corto) o 5-6 (largo)
  [3] Elegir un reto concreto (13 retos curados)
  [4] Cambiar duracion        Corto 28s / Largo 63s / Personalizado
  [5] Cambiar voz             Local humana GPU (Aiden / Vivian / Serena) o Edge
  [6] Estadisticas y ultimos videos
  [0] Salir
```

Para publicar a diario basta con la opción **[1]** y la cantidad de videos que quieras: cada uno se elige según el
historial. Las opciones **[4]** y **[5]** cambian duración (`corto` 28 s, `largo` 63 s o segundos exactos) y voz.

### Línea de comandos (automatización)

```powershell
python main.py --mode random --tiempo corto --count 3   # 3 videos cortos de 28 s (crecimiento)
python main.py --mode random --tiempo largo --count 1   # 1 video largo de 63 s (monetizacion)
python main.py --mode wordfill --seed 42 --voice Vivian # Completa la palabra con voz femenina local
python main.py --mode math --duration 35 --tts edge     # 35 s personalizados con fallback edge-tts
```

| Opción | Descripción | Por defecto |
|---|---|---|
| `--mode` | `random`, `mix` o un reto: `wordfill`, `intruder`, `trivia`, `myth`, `wordodd`, `riddle`, `math`, `sequence`, `stroop`, `cups`, `simon`, `sync`, `illusion`. Omite el menú | — (menú) |
| `--tiempo` | Preset de duración: `corto` (28 s), `largo` (63 s) o segundos (`18`–`65`) | `corto` |
| `--duration` | Duración exacta en segundos (18–65); sobrescribe `--tiempo` | — |
| `--tts` | Motor de voz: `local` (Qwen3-TTS GPU en `.venv_tts`) o `edge` (`edge-tts`) | `local` |
| `--voice` | Voz local (`Aiden`, `Vivian`, `Serena`, `Ryan`, `Dylan`, `Eric`) o voz de edge-tts (`es-MX-JorgeNeural`, etc.) | `Aiden` |
| `--count` | Videos a generar con `--mode` (la semilla se incrementa si se fija `--seed`) | `1` |
| `--seed` | Semilla entera. Misma semilla + mismo formato = mismo video | la más novedosa |
| `--codec` | `auto`, `h264_nvenc`, `hevc_nvenc`, `libx264` | `auto` |
| `--out` | Carpeta de salida | `output` |
| `--keep-work` | Conserva audio, subtítulos y log de FFmpeg | no |
| `--no-copy` | No copiar el texto de publicación al portapapeles (Windows) | copia |

## Salida generada

Cada video se guarda en su propia carpeta, dentro de la carpeta de la fecha:

```text
output/
└── 2026-11-15/
    └── <formato>_<detalle>_<semilla>/
        ├── <nombre>.mp4
        ├── <nombre>_portada.jpg
        ├── <nombre>_publicar.txt
        └── <nombre>.txt
```

El nombre sigue el patrón `<formato>_<detalle>_<semilla>`. El `.txt` contiene el borrador de publicación.

`<nombre>_publicar.txt` contiene **solo** lo que se pega en la publicación (título, descripción y hashtags, sin
etiquetas), y al terminar cada video ese texto queda **copiado en el portapapeles** (Windows; desactívalo con
`--no-copy`): basta con pegarlo con Ctrl+V. El `.txt` completo empieza con ese mismo bloque y añade lo demás:

```text
TIPO DE VIDEO:       tipo de reto
VARIABLES:           semilla, paleta, figura, respuestas de cada prueba (control interno)
TÍTULO SUGERIDO:     ...
DESCRIPCIÓN (COPY):  ... (una pregunta sobre el reto del modo + una línea final neutra)
NOTA PARA FIJAR:     opcional; informa (dónde está la solución), no pide nada
PORTADA:             <slug>_portada.jpg (miniatura con el gancho a pantalla completa)
HASHTAGS:            3-5 etiquetas del modo, siempre #ParadojaInfinita
```

**Etiqueta de IA.** Ni los textos ni los archivos que genera el proyecto mencionan la IA, y el autopiloto **no envía la
etiqueta por defecto** (`IA_ETIQUETA=0`: el parámetro `is_ai_generated` no se manda en ninguna fase). Con `IA_ETIQUETA=1`
se envía `is_ai_generated=true` al finalizar cada Reel. Ten en cuenta que Meta pide declarar el contenido de aspecto
realista creado o alterado digitalmente ([anuncio de Meta](https://about.fb.com/news/2026/02/meta-prepares-for-2026-us-midterms/))
y la narración de estos videos es una voz neuronal sintética: es una decisión y una responsabilidad tuyas; comprueba la
política vigente.

Título, descripción, línea final, nota para fijar y hashtags se arman con fragmentos (ver más abajo) y
cada video guarda en `output/historial.json` la huella del texto: si saliera idéntico a uno reciente, se recompone. El
historial también alimenta la elección inteligente y la opción de estadísticas.

## Textos únicos (text spinning)

Todo lo que se dice y se muestra sale de listas de plantillas en `paradoja/copy_es.py` que `paradoja/spin.py` expande
con el generador de la semilla (`random.Random`), así que la misma semilla da el mismo video y semillas distintas dan
textos distintos. Una plantilla admite grupos `{opción A|opción B}` (anidables) y huecos como `<n>` o `<ans>`:

```python
"{El|Más del} {90|95|97|99}% de las personas falla {este nivel|este reto|esta prueba}."   # 24 variantes
```

| Pieza | Dónde aparece | Variantes |
|---|---|---|
| **Gancho de apertura** (1,6–3,4 s) | Se narra desde 0,15 s y se muestra en una ficha grande mientras el primer reto está quieto y visible. Genérico + por categoría del reto | 600+ |
| **Llamada a seguir** (últimos 2–4 s) | Se narra y se quema en pantalla; todas piden seguir la cuenta | 290+ (65+ en el bucle) |
| **Debate** (acertijos y cálculo) | En la revelación: «Muchos dicen X, pero es Y. ¿Tú qué opinas?» y una ficha con la respuesta común | decenas por reto |
| **Título, descripción, línea final, nota para fijar, hashtags** | `<nombre>.txt` y `<nombre>_publicar.txt` | miles de combinaciones |

Reglas del debate: solo se afirma lo cierto. El enfrentamiento «X vs Y» se usa cuando existe una **trampa real** (la
respuesta equivocada típica: en los acertijos con números generados y en el cálculo es exacta; en `acertijos.json` se
marca con el campo opcional `"t"`); en los demás casos solo se pregunta al espectador, sin inventar porcentajes.

Para ampliar las listas basta con añadir plantillas a `copy_es.py`; `pytest` comprueba que todas las variantes
expandidas están limpias, caben en pantalla y en su hueco de voz, y que todas las llamadas de cierre piden seguir.

> **Sobre las políticas de Meta.** Variar el texto reduce la repetición, pero no basta por sí solo para cumplir las
> políticas de contenido original y spam: si publicas decenas de videos casi idénticos al día, Meta puede tratarlos como
> contenido repetitivo aunque cada texto sea distinto. Mantén un ritmo de publicación razonable, evita enlaces y
> exceso de mayúsculas en la descripción (el generador ya lo respeta) y usa como máximo 5 hashtags.

### Política de texto (sin cebos de interacción)

Meta reduce el alcance de lo que *pide* reacciones («comenta SÍ si...», «etiqueta a...», «compártelo...», «guarda este
video») y de los ganchos con estadísticas inventadas o afirmaciones sobre «la mayoría» («el 99 % falla», «casi nadie
acierta»). Por eso los ganchos, cierres, títulos, descripciones y fichas en pantalla son directos y centrados en resolver
el reto (preguntas, pistas, «mira con calma»), y lo único que se pide, solo en el cierre del video, es seguir la página.
`paradoja/copy_guard.py` reúne esos patrones (y las menciones a la IA): las pruebas revisan cientos de videos e imágenes
con él y el autopiloto descarta y vuelve a generar cualquier resultado que lo incumpla antes de publicarlo.

## Imágenes para el feed

`generador_imagenes.py` (o `iniciar_imagenes.bat` en Windows) crea **imágenes estáticas de 1080×1350** pensadas para
que la gente comente su respuesta y siga la página. Se dibujan con [Pillow](https://python-pillow.org/): el texto sale
perfecto y cada imagen tarda 1-2 s. Sin argumentos abre un menú; también se puede automatizar:

```text
python generador_imagenes.py --modo aleatorio --count 5
python generador_imagenes.py --modo cubos --seed 42 --estilo montserrat --formato jpg
```

| Modo | Qué dibuja | Trampa |
|---|---|---|
| `pemdas` | **La Ecuación de la Discordia**: «¡La respuesta NO es 0!» y una operación como `7 − 7 × 7` | el orden de las operaciones (se calcula de izquierda a derecha) |
| `cubos` | **Cubos isométricos** con algunos cubos escondidos detrás o debajo de otros | contar solo los que se ven |
| `fracciones` | Polígono (cuadrado, hexágono u octógono) en triángulos, unos partidos en 4, con regiones grises y blancas | contar piezas en vez de áreas |
| `opciones` | **Opción múltiple**: números romanos que se parecen, secuencias numéricas y preguntas clásicas con truco | opciones diseñadas para confundir |
| `aleatorio` | Mezcla los cuatro y elige el menos usado recientemente | |

Cada imagen se guarda en `output_imagenes/AAAA-MM-DD/` (PNG o JPG) con:

- `<nombre>.txt`: el copy para pegar, la **respuesta correcta** (control interno, no publicar), la explicación, la respuesta
  equivocada más común, el comentario para revelar la solución horas después y el texto alternativo de la imagen.
- `<nombre>_publicar.txt`: solo el copy; queda además copiado al portapapeles en Windows (`--no-copy` lo desactiva).

El reto y el copy salen de la semilla (misma semilla = misma imagen) y se anotan en `output_imagenes/historial.json`
para no repetir nunca la misma ecuación, apilamiento, fracción, pregunta ni el mismo texto. Las respuestas se
comprueban por código: la ecuación tiene resultado entero con y sin la prioridad, los cubos tienen siempre alguno
oculto y cada columna se ve por arriba, la fracción distingue «contar piezas» de «medir áreas» y las opciones tienen una
sola correcta.

**Fuentes.** Copia a la carpeta `fonts/` los `.ttf` que prefieras (Montserrat, Poppins, Comic Neue, Anton...; ver
`fonts/LEEME.txt`) y elige el estilo con `--estilo montserrat|poppins|comic|impacto` o `--fuente ruta.ttf` (en el menú,
opción 6). Sin ellas usa Arial Black / Segoe UI Black / Impact del sistema. Solo se aceptan fuentes con los signos
× ÷ − ¿ ¡ ñ y las tildes. Los videos comparten el estilo de color de las imágenes y usan
`fonts/Montserrat-Black.ttf` si está (Arial Black si no).

> El copy plantea el reto y cierra con una pregunta sobre el propio reto; no pide comentar, compartir, etiquetar ni
> seguir, no promete premios ni afirma nada sobre lo que hace «la mayoría». Meta trata «comenta SÍ/NO», «etiqueta a 3
> amigos» o «comparte para ganar» como cebo de interacción y reduce el alcance.

## Autopiloto: publicar solo

`autopiloto.py` genera y **publica en tu página de Facebook** con la Graph API oficial: imágenes (`generador_imagenes.py
--modo aleatorio`) y Reels (`main.py --mode random`) en las franjas que pongas (`HORARIOS_FOTOS=11:30,17:00`,
`HORARIOS_VIDEOS=18:00`, con límites propios `MAX_FOTOS_DIA` y `MAX_VIDEOS_DIA`), cada una con un retraso aleatorio de 1 a
15 minutos. Lee `PAGE_ID` y `PAGE_ACCESS_TOKEN` de un archivo `.env` (copia `.env.example`; **nunca** lo subas a Git).

```powershell
python autopiloto.py --check               # comprueba el token y la página, sin publicar
python autopiloto.py --dry-run --ahora foto  # ensayo: genera pero no publica
python autopiloto.py --estado              # lo publicado hoy y lo pendiente (solo lee)
python comparar_reels.py                   # vistas de los Reels del autopiloto frente a los subidos a mano (solo lee)
python autopiloto.py                       # modo autopiloto (o iniciar_autopiloto.bat en Windows)
```

Los errores del render o de la API se anotan en `autopiloto.log` y el programa sigue vivo; lo publicado cada día queda en
`estado_autopiloto.json` (con escritura atómica: si cierras el programa o reinicias Windows recuerda cuántas fotos y vídeos
salieron hoy, con su archivo e id, y al volver programa solo las franjas pendientes dentro del límite diario). Los Reels siguen la guía oficial (inicio,
subida con reanudación y finalización); la etiqueta de IA solo se envía con `IA_ETIQUETA=1`. Guía de credenciales, ajustes y errores frecuentes
en [docs/AUTOPILOTO.md](docs/AUTOPILOTO.md).

> El retraso aleatorio solo evita publicar siempre en el mismo segundo: no protege frente a las normas de Meta sobre contenido
> original, spam o contenido repetitivo. Publica a un ritmo razonable y revisa tu página con frecuencia.

## Qué cambia con la semilla

| Elemento | Variación |
|---|---|
| Paleta | 5: neón cyberpunk, tonos cálidos, blanco y negro, océano, ácido tóxico (también colorean subtítulos y HUD) |
| Figura | círculo, triángulo, rombo, hexágono, estrella, pentágono, cuadrado |
| Layout | 4 tamaños de rejilla, normal u hexagonal, 4 estilos de movimiento y de fondo, giro |
| Velocidad | 0,5×–1,9× en fondo, figuras y gancho |
| Estructura | 2-3 retos en 28 s o 5-6 en 63 s, de duración variable; en el video mixto, qué retos y en qué orden |
| Guion | frases y género gramatical adaptados a la figura y al reto |

## Rendimiento y GPU

El render de un video de 63 s (3780 frames) tarda entre 45 y 90 s en un portátil con Intel UHD + RTX 4060; la voz local
añade tiempo aparte.

En portátiles con gráfica dual, Windows puede asignar la GPU integrada a Python (el programa avisa al arrancar).
Funciona igual, pero se acelera asignando la RTX: *Configuración → Sistema → Pantalla → Gráficos → Examinar →*
`.venv\Scripts\python.exe` *→ Opciones → Alto rendimiento*.

## Solución de problemas

| Síntoma | Causa probable y solución |
|---|---|
| `ffmpeg` / `ffprobe` no se reconoce | No está en el `PATH`. Instálalo (`winget install Gyan.FFmpeg`) y reinicia la terminal |
| Avisa «OpenGL no usa la RTX» | Ver [Rendimiento y GPU](#rendimiento-y-gpu). Es solo un aviso de velocidad |
| `h264_nvenc` falla o no existe | Sin GPU NVIDIA o FFmpeg sin NVENC: usa `--codec libx264` (modo `auto` lo hace solo) |
| Error de red al generar la voz | edge-tts necesita Internet; la voz local solo la primera vez, para descargar los modelos |
| «.venv_tts no encontrado» | No está instalada la [voz local](#voz-local-en-gpu-opcional); se usa `edge-tts` |
| `moderngl` no crea el contexto | Controlador de vídeo desactualizado o sin OpenGL 3.3. Actualiza el controlador |
| Los subtítulos salen con otra fuente | Falta *Arial Black*; instálala o cambia la fuente en `paradoja/subtitles.py` |

## Desarrollo y pruebas

```powershell
pip install -r requirements-dev.txt
python -m pytest
```

Las pruebas cubren la lógica pura (escena, línea de tiempo, guion, metadata) y no requieren GPU, FFmpeg ni red.
La integración continua las ejecuta en cada *push* y *pull request*. Consulta [CONTRIBUTING.md](CONTRIBUTING.md) y la
[documentación de arquitectura](docs/ARQUITECTURA.md).

## Estructura del proyecto

```text
main.py                  Menú interactivo / CLI de videos
iniciar.bat              Lanzador con instalación automática (Windows)
generador_imagenes.py    Menú interactivo / CLI de imágenes para el feed
autopiloto.py            Orquestador: genera y publica solo (Graph API) a sus horas
iniciar_autopiloto.bat   Lanzador del autopiloto (Windows)
.env.example             Modelo del .env (PAGE_ID y PAGE_ACCESS_TOKEN)
iniciar_imagenes.bat     Lanzador de las imágenes (Windows)
fonts/                   Fuentes .ttf/.otf opcionales (Montserrat, Comic Neue...)
paradoja/
  config.py              Constantes y VideoSpec (1080x1920, 60 fps)
  scene.py               Modelo de datos, tipos de reto y paletas
  acts.py                Generación de cada reto: parámetros, narración y texto en pantalla
  texts_es.py            Textos en español, números en palabras y gramática de figuras
  spin.py                Motor de text spinning por semilla: {a|b} y <huecos>
  copy_es.py             Pools de ganchos, llamadas a seguir, debate y fragmentos de publicación
  catalog.py             Historial y elección inteligente de retos
  timeline.py            Tiempo → uniforms del shader y eventos de sonido
  renderer.py            OpenGL headless (moderngl) → frames RGB24
  shaders/scene.frag     Todos los modos en GLSL
  script_es.py, tts.py   Guion del video + síntesis de voz con tiempos por palabra
  tts_local_worker.py    Voz local Qwen3-TTS (se ejecuta dentro de .venv_tts)
  audio.py               Música y efectos procedurales
  subtitles.py           Subtítulos ASS y HUD
  encoder.py             FFmpeg: pipe crudo + mezcla + subtítulos → NVENC
  metadata.py            Nombres de archivo y borrador de publicación (.txt)
  clipboard.py           Copia el texto de publicación al portapapeles (Windows)
  autopilot/             Autopiloto: graph.py (Reels y fotos), core.py (horarios, estado, errores), media.py, envfile.py
  feed/                  Imágenes del feed: puzzles.py (retos), render.py + canvas.py (Pillow),
                         copy_feed.py (texto), fonts.py, history.py, studio.py
content/                 Retos editables: acertijos, intruso, mitos, palabras y trivia (.json)
comparar_reels.py        Compara las vistas de los Reels (solo lectura)
requirements*.txt        Dependencias: programa, voz local y desarrollo
tests/                   Pruebas automatizadas
docs/ARQUITECTURA.md     Diseño interno y cómo añadir un modo
```

## Aviso legal

- El software se entrega «tal cual», sin garantías (ver [LICENSE](LICENSE)).
- La voz local usa modelos de terceros (Qwen3-TTS, faster-whisper) y el respaldo usa el servicio en línea de Microsoft
  Edge a través de `edge-tts`, que no es un producto oficial: revisa sus licencias y condiciones antes de uso comercial.
- Eres responsable de que el contenido publicado cumpla las políticas de la plataforma de destino.
- Este proyecto no está afiliado a Meta, Microsoft, NVIDIA ni FFmpeg.

## Autor y licencia

Proyecto creado y mantenido por [yemsy26](https://github.com/yemsy26), su único autor.

© 2026 yemsy26. Distribuido bajo la licencia [MIT](LICENSE).
