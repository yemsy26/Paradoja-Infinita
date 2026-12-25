"""Nombre de archivo descriptivo + borrador de publicacion (.txt) limpio para Meta."""
import hashlib
import random
import unicodedata
from pathlib import Path

from . import copy_es
from . import texts_es as T
from .scene import SHAPES, TYPES, Scene
from .timeline import Timeline

MODE_LABEL = {
    "wordfill": "Completa la Palabra",
    "intruder": "¿Cuál Sobra? (El Intruso)",
    "trivia":   "Cultura General Express",
    "myth":     "Verdadero o Falso (Mitos)",
    "wordodd":  "Encuentra la Palabra Distinta",
    "riddle":   "Acertijos y Paradojas",
    "math":     "Jerarquía de Operaciones",
    "sequence": "Secuencia Numérica",
    "stroop":   "Efecto Stroop",
    "cups":     "Vasos (¿Dónde está la bola?)",
    "simon":    "Simón Musical",
    "sync":     "Reto de Sincronización (Pausa)",
    "illusion": "Ilusión Óptica",
    "mix":      "Video Mixto (varios retos)",
}
MODE_SLUG = {
    "wordfill": "palabra",
    "intruder": "intruso",
    "trivia":   "trivia",
    "myth":     "mito",
    "wordodd":  "distinta",
    "riddle":   "acertijo",
    "math":     "calculo",
    "sequence": "secuencia",
    "stroop":   "stroop",
    "cups":     "vasos",
    "simon":    "simon",
    "sync":     "sincronia",
    "illusion": "ilusion",
    "mix":      "mixto",
}


def _ascii(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace(" ", "")


def video_slug(sc: Scene) -> str:
    a0 = sc.acts[0] if sc.acts else None
    if sc.mode == "mix":
        detail = "-".join(MODE_SLUG[a.type] for a in sc.acts[:3])
    elif sc.mode == "illusion":
        detail = ("cafewall", "ebbinghaus", "rejilla", "espiral", "hermann", "mullerlyer", "kanizsa", "zollner")[a0.kind]
    elif sc.mode == "wordfill":
        detail = _ascii(a0.answer.split("·")[0].split()[0])[:14] or "reto"
    elif sc.mode == "intruder":
        detail = _ascii(a0.answer.split("(")[0].strip())[:14] or "reto"
    elif sc.mode == "trivia":
        detail = "cultura"
    elif sc.mode == "myth":
        detail = "verdadfalso"
    elif sc.mode == "wordodd":
        detail = "palabras"
    elif sc.mode == "math":
        detail = "operaciones"
    elif sc.mode == "sequence":
        detail = "numeros"
    elif sc.mode == "stroop":
        detail = "colores"
    elif sc.mode == "riddle":
        detail = "preguntas"
    elif sc.mode == "cups":
        detail = "bola"
    elif sc.mode == "simon":
        detail = "musical"
    else:
        detail = _ascii(SHAPES[sc.shape][0])
    return f"{MODE_SLUG[sc.mode]}_{detail}_{sc.seed}"


class _Pick:
    def __init__(self, rng, avoid):
        self.rng, self.avoid = rng, set(avoid)

    def choice(self, seq):
        return self.rng.choice(seq)

    def title(self, options):
        fresh = [o for o in options if o not in self.avoid]
        return self.rng.choice(fresh or list(options))


def _answers_text(sc) -> str:
    return "; ".join(f"{a.index + 1}) {a.answer}" for a in sc.acts)


# ----------------------------------------------------------------------------- textos por tipo
def _wordfill(sc, tl):
    n, first_q = len(sc.acts), sc.acts[0].question
    titles = (f"¿Completas esta palabra a tiempo? ({n} retos)",
              f"Juego de palabras: {n} retos antes de que acabe el tiempo",
              f"{first_q} ¿La sacas a la primera?",
              f"Faltan letras: ¿cuántas de estas {n} palabras completas?")
    descs = (f"{n} retos de palabras, refranes y letras desordenadas con pista en pantalla. 🔤\n\n"
             f"¿Cuántas de las {n} lograste sacar antes del cero?",
             f"Empieza con: {first_q}. Cada ronda sube el ritmo. 🧠\n\n"
             "¿En cuál te quedaste con la palabra en la punta de la lengua?",
             f"Pon a prueba tu agilidad verbal con {n} pruebas rápidas. ⚡\n\n"
             "¿Cuál fue la primera palabra que vino a tu cabeza en la última?")
    return titles, descs, ["Palabras: " + _answers_text(sc)]


def _intruder(sc, tl):
    n = len(sc.acts)
    titles = (f"¿Cuál sobra? {n} retos de lógica rápida",
              f"Uno de los cuatro no encaja: ¿cuántos de {n} detectas?",
              "Encuentra al intruso antes de que acabe el tiempo",
              f"Test de ingenio: {n} grupos con un elemento infiltrado")
    descs = (f"En cada ronda tres opciones siguen una regla y una sobra. 🧩\n\n"
             f"¿Cuántos intrusos encontraste de 0 a {n}?",
             f"Mira bien las cuatro opciones: el detalle está en la regla oculta. 🧠\n\n"
             "¿En cuál dudaste antes de ver la explicación?",
             f"{n} rondas rápidas para entrenar tu lógica y cultura general. ⚡\n\n"
             "¿Acertaste la última ronda a la primera?")
    return titles, descs, ["Respuestas: " + _answers_text(sc)]


def _trivia(sc, tl):
    n, q0 = len(sc.acts), sc.acts[0].question
    short = q0 if len(q0) <= 68 else f"{q0[:64].rsplit(' ', 1)[0]}..."
    titles = (short,
              f"Trivia rápida: {short}",
              f"Cultura general en segundos: {n} preguntas con truco",
              f"¿Cuántas de estas {n} preguntas de cultura general aciertas?")
    descs = (f"Empezamos con esta: «{short}» 🌍\n\n"
             f"¿Cuántas de las {n} respondiste antes de ver la letra correcta?",
             f"{n} preguntas rápidas con tres opciones y un dato curioso al final. 🧠\n\n"
             "¿Cuál respuesta te sorprendió más?",
             f"Pon a prueba tu cultura general sin pausar: {n} preguntas express. 🎯\n\n"
             f"¿Cuál fue tu puntaje de 0 a {n}?")
    return titles, descs, ["Preguntas: " + _answers_text(sc)]


def _myth(sc, tl):
    n, q0 = len(sc.acts), sc.acts[0].question.replace("¿Verdadero o falso? ", "")
    short = q0 if len(q0) <= 66 else f"{q0[:62].rsplit(' ', 1)[0]}..."
    titles = (f"¿Verdadero o falso? {short}",
              f"{n} mitos que parecen reales: ¿cuántos aciertas?",
              f"Mitos y realidades: {short}",
              f"¿Verdad o mito? {n} datos sorprendentes en segundos")
    descs = (f"¿Verdadero o falso?: «{short}» 🤔\n\n"
             f"¿Cuántos de los {n} mitos acertaste antes de la explicación?",
             f"{n} creencias muy extendidas puestas a prueba con hechos reales. 🧠\n\n"
             "¿Cuál te tomó por sorpresa?",
             f"No todo lo que parece obvio es cierto. {n} rondas de verdadero o falso. ⚡\n\n"
             "¿Acertaste el último?")
    return titles, descs, ["Mitos: " + _answers_text(sc)]


def _wordodd(sc, tl):
    n = len(sc.acts)
    titles = (f"Encuentra la palabra distinta antes del cero ({n} retos)",
              f"Todas parecen iguales menos una: ¿cuántas de {n} ves?",
              "Test de vista rápida: encuentra la infiltrada",
              f"{n} cuadrículas con una sola palabra diferente")
    descs = (f"Entre palabras casi idénticas se esconde una distinta. 👀\n\n"
             f"¿En qué fila y columna la encontraste en la última ronda?",
             f"Cada ronda las letras se parecen más. {n} retos de vista rápida. 🔍\n\n"
             f"¿Cuántas de las {n} viste antes de que acabara el tiempo?",
             f"Tu cerebro lee en automático y pasa por alto el cambio. 🧠\n\n"
             f"¿Lograste ver las {n} sin pausar?")
    return titles, descs, ["Ubicaciones: " + _answers_text(sc)]


def _illusion(sc, tl):
    n = len(sc.acts)
    names = [T.ILL_NAME[a.kind] for a in sc.acts]
    first, listing = names[0], ", ".join(names)
    ask = T.ILL_ASK[sc.acts[0].kind]
    titles = (f"Tu cerebro te miente: {first}",
              f"{n} ilusiones ópticas que engañan al instante",
              f"Lo que ves no es real: {first}",
              f"¿Caes en estas {n} ilusiones ópticas?")
    descs = (f"Ilusiones que engañan a la vista: {listing}. 🧠\n\n"
             f"{ask} ¿Cuántas de las {n} te engañaron?",
             f"Mira con calma: nada de esto es lo que parece ({listing}). 👀\n\n"
             f"{ask}",
             f"Tu cerebro rellena huecos y a veces te engaña. 👁️ Hoy: {listing}.\n\n"
             "¿Cuántas viste funcionar?")
    return titles, descs, ["Preguntas: " + " | ".join(f"{i + 1}) {T.ILL_ASK[a.kind]}" for i, a in enumerate(sc.acts))]


def _sync(sc, tl):
    g, n = T.g(sc.shape), len(sc.acts)
    titles = (f"¿Pausas justo cuando {g['el']} {g['noun']} encaja? 1 solo fotograma",
              f"Reto de reflejos: pausa en el instante exacto ({n} intentos)",
              f"Pausa cuando {g['el']} {g['noun']} encaje en la silueta",
              f"{n} pruebas, 1 fotograma para acertar. ¿Cuántas logras?")
    descs = (f"{g['el'].capitalize()} {g['noun']} se mueve rápido y solo encaja UN fotograma por ronda. ⏸️\n\n"
             f"¿En qué número del contador pausaste en la última?",
             f"Pon a prueba tus reflejos: pausa justo en el encaje exacto. ⚡\n\n"
             f"¿Cuántas de las {n} pruebas lograste?",
             f"Un solo fotograma decide si aciertas. ⏱️\n\n"
             f"¿En cuál intento te acercaste más (1 a {n})?")
    return titles, descs, [f"Figura: {g['noun'].capitalize()}"]


def _stroop(sc, tl):
    n = len(sc.acts)
    titles = ("Efecto Stroop: di el color de la tinta, no la palabra",
              f"{n} rondas que confunden a tu cerebro: ¿cuántas pasas?",
              "Lee el color, no la palabra: más difícil de lo que parece",
              "Test Stroop: tus ojos contra tu cerebro")
    descs = ("Di en voz alta el COLOR de la tinta, no lo que dice la palabra. 🎨\n\n"
             "¿Cuántas palabras lograste decir sin trabarte?",
             f"{n} rondas de palabras con tintas cruzadas. 🧠\n\n"
             f"¿Cuántas rondas pasaste sin error (0 a {n})?",
             "Tu cerebro lee más rápido de lo que ve el color. 👀\n\n"
             "¿En qué palabra dudaste primero?")
    return titles, descs, []


def _math(sc, tl):
    n, q = len(sc.acts), sc.acts[0].question
    titles = (f"{q} Cuidado con el orden",
              f"{n} operaciones combinadas: ¿cuántas aciertas sin calculadora?",
              "El orden de las operaciones cambia todo: ¿cuánto da?",
              f"{q} Sin calculadora")
    descs = ("Jerarquía de operaciones: el orden cambia por completo el resultado. 🔢\n\n"
             "¿Qué resultado te salió en la última operación sin calculadora?",
             f"{n} operaciones resueltas paso a paso. 🧠\n\n"
             f"¿Cuántas acertaste (0 a {n})?",
             "Resolver de izquierda a derecha sin respetar la jerarquía da otro número. 😅\n\n"
             "¿Cuál fue tu respuesta a la primera?")
    return titles, descs, []


def _sequence(sc, tl):
    n, q = len(sc.acts), sc.acts[0].question
    titles = (f"{q}", f"{n} secuencias numéricas: ¿cuántas adivinas?",
              "Test de lógica: ¿qué número sigue? Encuentra la regla",
              "¿Ves el patrón oculto? Completa la secuencia")
    descs = ("Cada secuencia sigue una regla distinta. ¿Puedes verla a tiempo? 🧩\n\n"
             "¿Qué número sigue en la última secuencia?",
             f"{n} secuencias numéricas de fácil a difícil. 🧠\n\n"
             f"¿Cuántas resolviste (0 a {n})?",
             "Los números esconden un patrón claro. ⏱️\n\n"
             "¿Cuál fue la regla que más te costó ver?")
    return titles, descs, []


def _riddle(sc, tl):
    n, q = len(sc.acts), sc.acts[0].question
    short = q if len(q) <= 68 else f"{q[:64].rsplit(' ', 1)[0]}..."
    titles = (short, f"Acertijo: {short}", f"{short} (solución al final)",
              f"{n} acertijos con trampa: ¿cuántos resuelves?", "Acertijos y paradojas: ¿los sacas a la primera?")
    descs = (f"Empezamos con este: «{short}» 🧩\n\n"
             "Piensa tu respuesta ANTES de ver la solución.",
             f"{n} acertijos para pensar dos veces. 😏\n\n"
             f"¿Cuántos acertaste (0 a {n})? ¿Cuál te engañó?",
             "La primera idea que aparece en tu cabeza no siempre es la correcta. 🤔\n\n"
             f"¿Qué responderías a «{short}»?")
    return titles, descs, ["Acertijos: " + " | ".join(f"{a.index + 1}) {a.question} -> {a.answer}" for a in sc.acts)]


def _cups(sc, tl):
    n = len(sc.acts)
    titles = (f"¿En qué vaso quedó la bola? {n} rondas cada vez más rápidas",
              "El juego de los vasos: ¿puedes seguir la bola hasta el final?",
              f"Sigue la bola sin parpadear: ¿cuántas de {n} aciertas?",
              "Tus ojos contra los vasos: ¿llegas a la última ronda?")
    descs = (f"{n} rondas del juego de los vasos acelerando en cada giro. 🥤\n\n"
             "¿En qué número de vaso quedó la bola en la última ronda?",
             "Sigue la bola sin pausar el video. Al final se levanta el vaso. 👀\n\n"
             f"¿Cuántas de las {n} rondas acertaste?",
             "Un segundo de distracción y pierdes el rastro. 🧠\n\n"
             "¿En qué ronda la perdiste por primera vez?")
    return titles, descs, ["Rondas: " + "; ".join(f"{a.index + 1}) {a.answer}" for a in sc.acts)]


def _simon(sc, tl):
    n = len(sc.acts)
    titles = (f"Simón musical: recuerda el orden de {n} secuencias",
              "¿Recuerdas el orden de luces y notas? Memoria tipo Simón",
              f"Mira, escucha y recuerda: ¿cuántas de {n} secuencias aciertas?",
              "Memoria de secuencias: ¿llegas a la última?")
    descs = (f"{n} secuencias de luces y notas cada vez más largas. 🔴🟢🔵🟡\n\n"
             f"¿Cuántas de las {n} acertaste (0 a {n})?",
             "Memoriza el orden exacto antes de que llegue la pregunta. 🧠\n\n"
             "¿Cuál número recordaste en la última secuencia?",
             "Tu memoria de trabajo a prueba en segundos. ⏱️\n\n"
             f"¿Cuántas acertaste de {n}?")
    return titles, descs, ["Secuencias: " + "; ".join(f"{a.index + 1}) {a.answer}" for a in sc.acts)]


def _mix(sc, tl):
    n = len(sc.acts)
    names = [TYPES[a.type].menu.lower() for a in sc.acts]
    listing = ", ".join(names)
    titles = (f"{n} mini-retos rápidos: ¿cuántos aciertas?",
              f"Test mental rápido: {n} pruebas, {n} trucos distintos",
              f"¿Puedes con esto? {names[0]} y {n - 1} retos más",
              f"¿Cuántos de estos {n} retos logras resolver?")
    descs = (f"{n} retos distintos en un solo video: {listing}. 🧠\n\n"
             f"¿Cuál fue tu puntaje de 0 a {n}? ¿Cuál te costó más?",
             f"Hoy: {listing}. Cada prueba es distinta y tiene solución inmediata. 👀\n\n"
             "¿Cuántos acertaste?",
             "Un reto distinto en cada ronda. Sin pausas. ⏱️\n\n"
             f"¿Cuántos de los {n} resolviste a la primera?")
    extra = ["Retos: " + "; ".join(f"{a.index + 1}) {TYPES[a.type].menu}" for a in sc.acts)]
    return titles, descs, extra


_BUILDERS = {
    "wordfill": _wordfill, "intruder": _intruder, "trivia": _trivia, "myth": _myth, "wordodd": _wordodd,
    "riddle": _riddle, "math": _math, "sequence": _sequence, "stroop": _stroop,
    "cups": _cups, "simon": _simon, "sync": _sync, "illusion": _illusion, "mix": _mix,
}

SEO = {
    "wordfill": ("Juego de palabras en español: completa las letras, refranes y anagramas.",
                 "Reto verbal rápido para entrenar vocabulario y agilidad mental."),
    "intruder": ("Encuentra al intruso: lógica y cultura general en pocos segundos.",
                 "Reto mental de deducción: identifica el elemento que no encaja."),
    "trivia":   ("Trivia rápida de cultura general, ciencia, historia y geografía.",
                 "Preguntas rápidas con tres opciones y datos curiosos."),
    "myth":     ("Verdadero o falso: mitos populares explicados en segundos.",
                 "Curiosidades y ciencia cotidiana para descubrir qué es real."),
    "wordodd":  ("Encuentra la palabra o letra distinta: reto de vista rápida.",
                 "Test de atención visual con palabras casi idénticas."),
    "riddle":   ("Acertijos y paradojas con respuesta para entrenar tu mente.",
                 "Preguntas trampa de lógica con la solución en pantalla."),
    "math":     ("Jerarquía de operaciones: primero paréntesis, luego × y ÷, al final + y -.",
                 "Orden de las operaciones explicado paso a paso."),
    "sequence": ("Secuencias numéricas: descubre el patrón con lógica.",
                 "Series de números con explicación de la regla al final."),
    "stroop":   ("Efecto Stroop: test de atención y control mental con colores.",
                 "Reto de colores y palabras que confunde al cerebro."),
    "cups":     ("Juego de los vasos: sigue la bola sin perder la concentración.",
                 "Reto de seguimiento visual: ¿en qué vaso quedó la bola?"),
    "simon":    ("Juego de memoria musical tipo Simón: recuerda el orden.",
                 "Test de memoria de secuencias con luces y notas."),
    "sync":     ("Reto de reflejos: pausa el video en el fotograma exacto.",
                 "Test de tiempo de reacción y precisión visual."),
    "illusion": ("Ilusiones ópticas nítidas que engañan a tu cerebro.",
                 "Trucos de percepción visual con la explicación al final."),
    "mix":      ("Mini-retos rápidos de palabras, lógica, atención y memoria.",
                 "Test mental variado con la solución de cada prueba."),
}

ACTION = {
    "wordfill": ("completar estas palabras", "retos de palabras"),
    "intruder": ("encontrar al intruso", "pruebas de lógica"),
    "trivia":   ("acertar estas preguntas", "preguntas de cultura general"),
    "myth":     ("distinguir el mito de la realidad", "mitos curiosos"),
    "wordodd":  ("encontrar la palabra distinta", "retos visuales"),
    "riddle":   ("resolver estos acertijos", "acertijos"),
    "math":     ("resolver estas operaciones sin calculadora", "operaciones combinadas"),
    "sequence": ("adivinar el número que sigue", "secuencias"),
    "stroop":   ("decir el color y no la palabra", "pruebas Stroop"),
    "cups":     ("seguir la bola", "rondas de vasos"),
    "simon":    ("recordar el orden de las luces", "secuencias musicales"),
    "sync":     ("pausar en el instante exacto", "pruebas de reflejos"),
    "illusion": ("no caer en estas ilusiones", "ilusiones ópticas"),
    "mix":      ("superar estos retos", "mini-retos"),
}


def _generic_titles(sc) -> list:
    if sc.mode not in ACTION:
        return []
    act, plural = ACTION[sc.mode]
    n, g = len(sc.acts), copy_es.agreement(plural)
    return [f"¿Puedes {act}? Hazlo sin pausar",
            f"{n} {plural}: ¿{g['cuantos'].lower()} aciertas?",
            f"¿Puedes {act}? {g['ultimo']}",
            f"{n} {plural}, cada {g['uno']} más difícil que {g['el']} anterior",
            f"¿Eres capaz de {act}? Compruébalo en {n} pruebas",
            f"{n} {plural} para activar tu mente"]


MAX_REROLL = 64


def post_hash(paste: str) -> str:
    return hashlib.sha1(paste.encode("utf-8")).hexdigest()[:12]


def _compose(sc: Scene, tl: Timeline, rng: random.Random, avoid) -> dict:
    pick = _Pick(rng, avoid)
    titles, descs, extra = _BUILDERS[sc.mode](sc, tl)
    n = len(sc.acts)
    act, plural = ACTION.get(sc.mode, ("", ""))
    own_title = sc.mode in ("riddle", "trivia", "myth", "wordfill") or rng.random() < 0.55
    title = pick.title(list(titles) + ([] if sc.mode in ("riddle", "trivia", "myth") else _generic_titles(sc))) if own_title \
        else copy_es.make_title(rng, act, plural, n, mind=sc.mode in TYPES and TYPES[sc.mode].category in ("Mente", "Palabras"))
    head, _, rest = pick.choice(descs).partition("\n\n")
    if sc.mode not in ("riddle", "trivia", "myth", "wordfill") and rng.random() < 0.5:
        head = copy_es.make_desc_open(rng, act, plural, n)
    if sc.mode not in ("riddle", "trivia", "myth") and rng.random() < 0.5:
        rest = copy_es.make_ask(rng, n)
    seo = pick.choice(SEO[sc.mode])
    if rng.random() < 0.5:
        seo += " " + copy_es.make_seo_tail(rng)
    desc = head + "\n" + seo + (("\n\n" + rest) if rest else "")
    footer = copy_es.make_closer(rng)
    tags = copy_es.make_tags(rng, sc.mode, [a.type for a in sc.acts])
    pinned = copy_es.make_pinned(rng, n, mode=sc.mode)
    paste = f"{title}\n\n{desc}\n\n{footer}\n\n{' '.join(tags)}"
    return dict(title=title, desc=desc, footer=footer, tags=tags, pinned=pinned, paste=paste, extra=extra)


def build_post(sc: Scene, tl: Timeline, avoid=(), avoid_posts=()) -> dict:
    avoid_posts = set(avoid_posts)
    post = {}
    for salt in range(MAX_REROLL):
        rng = random.Random(sc.seed ^ 0xCAFE ^ (salt * 0x9E3779B1))
        post = _compose(sc, tl, rng, avoid)
        post["salt"], post["hash"] = salt, post_hash(post["paste"])
        if post["hash"] not in avoid_posts and (post["title"] not in avoid or salt >= MAX_REROLL // 2):
            break
    return post


def write_metadata(path: Path, sc: Scene, tl: Timeline, video_name: str, avoid=(), avoid_posts=()) -> tuple:
    post = build_post(sc, tl, avoid, avoid_posts)
    variables = [
        f"Semilla: {sc.seed}",
        f"Paleta: {sc.palette.name.capitalize()}",
        f"Modo tiempo: {tl.spec.preset_name} ({tl.spec.duration:.0f}s a {tl.spec.fps} fps)",
        f"Estructura: {len(sc.acts)} retos de {', '.join(sorted({TYPES[a.type].menu for a in sc.acts}))}",
        "Respuestas (control interno): " + _answers_text(sc),
        *post["extra"],
    ]
    stem = video_name.rsplit(".", 1)[0]
    text = (
        "=== COPIAR Y PEGAR TODO JUNTO EN LA PUBLICACIÓN (título + descripción + hashtags) ===\n"
        f"{post['paste']}\n"
        "=== FIN DEL TEXTO A PEGAR ===\n\n"
        f"ARCHIVO: {video_name}\n\n"
        f"TIPO DE VIDEO: {MODE_LABEL[sc.mode]}\n\n"
        f"Portada: sube {stem}_portada.jpg como miniatura del Reel (lleva el gancho y el primer reto visibles).\n\n"
        "VARIABLES (control interno):\n" + "\n".join(f"  - {v}" for v in variables) + "\n\n"
        f"TÍTULO SUGERIDO:\n{post['title']}\n\n"
        f"DESCRIPCIÓN (COPY):\n{post['desc']}\n\n{post['footer']}\n\n"
        f"NOTA PARA FIJAR (opcional; informa, no pide nada):\n"
        f"{post['pinned']}\n\n"
        f"HASHTAGS:\n{' '.join(post['tags'])}\n"
    )
    path.write_text(text, encoding="utf-8-sig")
    path.with_name(f"{path.stem}_publicar.txt").write_text(post["paste"] + "\n", encoding="utf-8-sig")
    return path, post["title"], post["hash"]
