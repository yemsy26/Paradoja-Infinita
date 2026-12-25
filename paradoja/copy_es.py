"""Reservas de texto con *text spinning*: ganchos de apertura alineados a la categoria, cierres rapidos, debate y copy.

Politica de texto (ver `copy_guard.py`): ganchos curiosos y naturales centrados en resolver el reto. Nada de estadisticas
inventadas («el 99 % falla»), ni afirmaciones sobre «la mayoria», ni peticiones de comentar, compartir, etiquetar o dar like.
Lo unico que se pide es seguir la pagina, y solo en el cierre del video.
"""
import random
import re

from .spin import fill, pick, spin

# ============================================================================ 1. GANCHOS DE APERTURA
# Ganchos genericos NEUTROS: nunca mencionan una categoria equivocada (ej. no dicen «memoria» en un reto visual).
HOOKS_GENERIC_SHORT = (
    "<n> retos rápidos. {¿Cuántos aciertas?|¿Listo?|¿Te atreves?}",
    "{Atento|Cuidado|Ojo}: {esto tiene trampa|el último engaña|no te confíes}.",
    "{Parece fácil|Suena fácil|Parece simple}... {¿seguro?|hasta que pruebas|cuidado}.",
    "{¿Te atreves?|¿Estás listo?|¿Preparado?} {Aquí va el primero|Empezamos ya|Vamos allá}.",
    "{Pon a prueba|Activa|Despierta} tu mente {ahora|ya|en segundos}.",
    "{Un reto con truco|Prueba rápida|Desafío exprés}: {no te confíes|piensa bien|sin pausar}.",
    "{¿Cuántos de <n>|¿Logras} {sacar sin dudar|acertar sin pausar|resolver a la primera}?",
    "{Ojo con el último|Cuidado con este|Atento al final}: {tiene truco|engaña rápido|no perdona}.",
    "{Tu mente|Tu cerebro|Tu ingenio} contra <n> retos.",
    "{Piensa rápido|Sin pausar|Concéntrate}: {arranca el primero|empieza ya|aquí vamos}.",
    "{Mira con calma|Concéntrate|Fíjate bien}: {algo tiene truco|no te precipites|hay trampa}.",
    "{El reto de hoy|Desafío del día|Prueba de hoy}: <n> pruebas rápidas.",
)

HOOKS_GENERIC = HOOKS_GENERIC_SHORT + (
    "{Pon a prueba|Entrena|Activa} tu cerebro en pocos segundos.",
    "{Atento|Concéntrate}: {esto no es tan fácil|esto tiene trampa|esto es más difícil de lo que parece}.",
    "{Tienes muy poco tiempo|Solo tienes unos segundos} para {pensar|decidir|acertar}.",
    "<n> retos. {¿Cuántos puedes pasar?|¿Cuántos aciertas?|¿Llegas hasta el final?}",
    "{Prepárate|Prepara tu mente} para {el reto|la prueba} más {curioso|engañoso} del día.",
    "{Este reto|Esta prueba} {te va a confundir|te va a hacer dudar}.",
    "{Tu cerebro|Tu mente} está a punto de {caer en la trampa|dudar en grande}.",
    "{Un reto nuevo|Una prueba nueva|Un desafío nuevo}: {¿lo resuelves?|¿lo sacas?}",
    "{El reto de hoy|El desafío de hoy}: <n> pruebas, {cero errores|toda tu atención}.",
    "{Te lo advierto|Te aviso|Cuidado}: {el último es el más difícil|esto no es lo que parece}.",
    "{¿Aguantas|¿Puedes con} <n> retos {sin fallar|sin pausar|sin distraerte}?",
    "{¿Ves la trampa?|¿Dónde está el truco?} {Piénsalo bien|Sin prisa}.",
    "{Piénsalo dos veces|Piensa antes de responder}: {la primera idea puede fallar|hay trampa}.",
    "{Hoy traigo|Hoy vamos con} <n> {retos|pruebas|desafíos} {con truco|con trampa|de ingenio}.",
    "{Antes de responder|Antes de decidir}, {piensa dos veces|respira hondo}.",
)

HOOKS_BY_CATEGORY = {
    "Palabras": (
        "{¿Completas esta palabra|¿Sacas la palabra oculta} a tiempo?",
        "{Palabra incompleta|Faltan letras}: {¿la adivinas rápido?|¿la sacas antes del final?}",
        "{¿Qué palabra se esconde|¿Qué palabra ves} {aquí|en pantalla}?",
        "<n> palabras {con truco|incompletas}. {¿Cuántas completas?|¿Las sacas todas?}",
        "{Tu mente|Tu vocabulario} a prueba: {completa la palabra|ordena las letras}.",
    ),
    "Visual": (
        "{Tus ojos|Tu vista} te van a {jugar una mala pasada|engañar}.",
        "{¿Tienes vista de águila?|¿Buena vista?} {Compruébalo ya|Ponte a prueba}.",
        "{Encuentra|Localiza} lo que {no encaja|es diferente} a tiempo.",
        "{Lo que ves|Lo que crees ver} {no siempre es real|engaña rápido}.",
    ),
    "Mente": (
        "{¿Le ganas a|¿Resuelves} {este reto mental|esta pregunta trampa}? {Demuéstralo|Inténtalo}.",
        "{Piensa dos veces|No te precipites}: {la primera idea puede fallar|hay trampa}.",
        "{Reto de lógica|Prueba mental}: {sin calculadora|sin pausar}.",
        "{¿Verdad o trampa?|¿Cuál eliges?} {Piensa rápido|Atento}.",
    ),
    "Atención": (
        "Un {descuido|parpadeo} y {pierdes la bola|te pierdes}.",
        "{Mantén los ojos fijos|No parpadees}: {se mueven rápido|esto acelera}.",
        "{¿Puedes seguir la bola|¿Sigues el ritmo} {hasta el final|sin perderte}?",
    ),
    "Memoria": (
        "{¿Tienes buena memoria?|¿Buena memoria?} {Compruébalo ahora|Demuéstralo}.",
        "{Memoriza el orden|Graba la secuencia}: {luego te pregunto|viene la prueba}.",
    ),
    "Reflejos": (
        "{Un solo fotograma|Una fracción de segundo} {decide|define} si {aciertas|ganas}.",
        "{¿Buenos reflejos?|¿Pausas justo a tiempo?} {Vamos a ver|Compruébalo}.",
    ),
}

# ============================================================================ 2. LLAMADAS A SEGUIR (cierre agil)
CTAS_SHORT = (
    "Sígueme para el {reto|desafío} de mañana.",
    "{¿Fallaste?|¿Acertaste?|¿Casi?} Sígueme para tu {revancha|desquite}.",
    "Sígueme: mañana viene {uno más difícil|otro nivel|un reto peor}.",
    "{Cada día|Todos los días} un reto nuevo. Sígueme.",
    "{¿Quieres otro nivel?|¿Quieres revancha?|¿Quieres más?} Sígueme.",
    "Sígueme y {entrena|activa|reta} tu mente cada día.",
    "Sigue la cuenta para el {próximo reto|siguiente nivel}.",
    "Esto fue el {calentamiento|principio}. Sígueme.",
)

CTAS = CTAS_SHORT + (
    "{¿Perdiste?|¿Te ganó el reto?} Sígueme para tu {revancha|desquite} mañana.",
    "{¿Te engañó tu mente?|¿Casi lo logras?} Sígueme para el siguiente nivel.",
    "{Sígueme y no te pierdas|Sígueme para ver} el reto de mañana.",
    "{¿Cuántos acertaste?|¿Hasta dónde llegaste?} Sígueme para más retos.",
    "{Si te gustó|Si te sorprendió}, sígueme: mañana hay revancha.",
    "{No te vayas sin seguirme|Sígueme ahora}: mañana hay un desafío nuevo.",
    "{¿Te gustan los retos?|¿Te gusta pensar?} Sígueme y juega cada día.",
)

# ============================================================================ 3. DEBATE EN ACERTIJOS Y CALCULO
DEBATE_TRAP = (
    "{El instinto dice|Lo rápido es|Tu primera idea fue} <trap>, pero {es|la correcta es} <ans>. {¿Caíste?|¿Y tú?}",
    "<trap> {es la trampa|tienta rápido}, pero {es|resulta ser} <ans>. {¿Cuál elegiste?|¿Caíste?}",
    "{Ojo|Cuidado}: <trap> {es la trampa|no es}. {La correcta es|Es} <ans>. {¿Lo viste venir?|¿Y tú?}",
)
DEBATE_TRAP_SCREEN = ("{LA TRAMPA ERA|EL INSTINTO DICE|ES TENTADOR DECIR} <trap>",)
DEBATE_PLAIN = (
    "<ans> {¿Lo acertaste?|¿Coincide con tu respuesta?|¿Lo sacaste?}",
    "<ans> {¿Era la tuya?|¿Lo viste venir?|¿Te sorprendió?}",
    "{Respuesta:|Solución:} <ans_l>. {¿Lo sacaste a la primera?|¿Y tú?}",
)
DEBATE_PLAIN_SCREEN = ("{¿Y TÚ QUÉ PENSASTE?|¿LO ACERTASTE?|¿COINCIDE CONTIGO?|¿LO SACASTE?}",)
DEBATE_PRE = ("{Piénsalo bien|Tómate un segundo|¿Ya lo tienes?}", "{¿Seguro?|¿Tienes tu respuesta?}")

# ============================================================================ 4. FRAGMENTOS DE LA PUBLICACION
TITLE_OPEN = ("Parece fácil", "Tiene truco", "Cuidado con la trampa", "Nivel difícil", "Reto del día", "Prueba rápida",
              "Piénsalo dos veces", "No es tan fácil", "Un reto con truco", "Pon a prueba tu mente")
TITLE_CLOSE = ("¿Y tú?", "¿Lo logras?", "Demuéstralo.", "Compruébalo.", "¿Te atreves?", "Solución al final.",
               "Sin pausar.", "¿<cuantos> aciertas?")
TITLE_FRAMES = (
    "<open>: ¿puedes <act>? <close>",
    "¿Puedes <act>? <open>. <close>",
    "<n> <plural>: <open_l>. <close>",
    "<open> en <estos> <n> <plural>. <close>",
    "<n> <plural> y {una sola oportunidad|cero pausas|mucha atención}. <close>",
)
DESC_OPEN = (
    "<n> <plural> para {poner a prueba|entrenar|activar} {tu cerebro|tu mente|tu atención}. <emo>",
    "{Hoy traigo|Nuevo reto:|Hoy toca} <n> <plural>. {¿Podrás con <todos>?|¿<cuantos> sacas?|Sin pausar.} <emo>",
    "{Un reto|Una prueba|Un desafío} {con truco|de ingenio}: <n> <plural>. ¿Puedes <act>? <emo>",
    "{Atento|Concéntrate}: <n> <plural> y {más dificultad en cada <uno>|la respuesta al final}. <emo>",
)
EMOJIS = ("🧠", "👀", "⚡", "🔥", "🎯", "⏱️", "🤔")
COMMENT_ASK = (
    "{¿Cuántos de los <n> retos lograste resolver?|¿Cuántos de los <n> retos acertaste?}",
    "{¿Qué reto te costó más?|¿En cuál dudaste primero?} La solución llega al final de cada uno.",
    "{¿Cuál de los <n> retos te pareció más difícil?|¿Cuál te sorprendió más?}",
    "{¿Lo sacaste antes del cero?|¿Coincidió con tu primera idea?} La solución aparece en pantalla.",
)
CLOSERS = (
    "{Retos mentales cortos|Juegos de ingenio y palabras|Entrenamiento mental en segundos} en esta página.",
    "{Piensa rápido y sin pausas|Un reto nuevo cada día}: solución al final de cada prueba.",
    "{Un reto corto para activar la mente|Entretenimiento mental diario}.",
)
SEO_TAIL = ("{Ideal para entrenar la mente|Perfecto para activar el cerebro|Un reto rápido para tu día}.",)

TAG_POOLS = {
    "wordfill": ("#CompletaLaPalabra", "#JuegoDePalabras", "#RetoMental", "#AdivinaLaPalabra", "#Vocabulario", "#JuegosMentales"),
    "intruder": ("#CualSobra", "#RetoDeLogica", "#JuegoMental", "#TestDeIngenio", "#CulturaGeneral", "#JuegosMentales"),
    "trivia":   ("#CulturaGeneral", "#Trivia", "#QuizRapido", "#PreguntasYRespuestas", "#RetoMental", "#Curiosidades"),
    "myth":     ("#VerdaderoOFalso", "#Curiosidades", "#MitosYRealidades", "#SabiasQue", "#DatosCuriosos", "#RetoMental"),
    "wordodd":  ("#EncuentraLaDiferencia", "#RetoVisual", "#TestVisual", "#VistaDeAguila", "#JuegoDePalabras", "#TestDeAtencion"),
    "riddle":   ("#Acertijos", "#Adivinanzas", "#RetoMental", "#PreguntasTrampa", "#TestDeLogica", "#JuegosMentales"),
    "math":     ("#RetoMatematico", "#Matematicas", "#CalculoMental", "#AcertijosMatematicos", "#TestDeLogica", "#RetoMental"),
    "sequence": ("#QueNumeroSigue", "#RetoDeLogica", "#SeriesNumericas", "#TestDeLogica", "#Matematicas", "#RetoMental"),
    "stroop":   ("#EfectoStroop", "#RetoMental", "#TestDeColores", "#TuCerebro", "#Psicologia", "#JuegosMentales"),
    "cups":     ("#JuegoDeLosVasos", "#SigueLaBola", "#RetoDeAtencion", "#RetoVisual", "#DondeEstaLaBola", "#JuegosMentales"),
    "simon":    ("#Simon", "#TestDeMemoria", "#RetoMental", "#Memoria", "#MemoriaDeTrabajo", "#JuegosMentales"),
    "sync":     ("#RetoDeReflejos", "#PausaElVideo", "#TiempoDeReaccion", "#TestDeReflejos", "#RetoVisual", "#JuegosMentales"),
    "illusion": ("#IlusionOptica", "#IlusionesOpticas", "#TuCerebroTeEngana", "#TrucoVisual", "#Percepcion", "#Curiosidades"),
    "mix":      ("#RetoMental", "#TestDeCerebro", "#JuegosMentales", "#RetoVisual", "#CompletaLaPalabra", "#EntrenaTuMente"),
}

_SIGHT = re.compile(r"vista|ojos|visual|pestañ|parpade|mirar|observa|¿qué ves|¿lo ves", re.IGNORECASE)
_FEMININE = ("ilusiones", "figuras", "pruebas", "rondas", "secuencias", "operaciones", "palabras", "preguntas")


def agreement(plural: str) -> dict:
    if plural.split()[0] in _FEMININE:
        return dict(estos="estas", cuantos="Cuántas", todos="todas", uno="una", el="la", ultimo="La última es la más difícil")
    return dict(estos="estos", cuantos="Cuántos", todos="todos", uno="uno", el="el", ultimo="El último es el más difícil")


def make_hook(rng: random.Random, category: str | None, n: int | str, short: bool = False) -> str:
    """Gancho de apertura coherente con la categoria (corto y rapido en formato crecimiento)."""
    cat_pool = HOOKS_BY_CATEGORY.get(category or "", ())
    base = HOOKS_GENERIC_SHORT if short else HOOKS_GENERIC
    # En retos de una categoria concreta, favorece los ganchos propios de esa categoria (65%)
    pool = (cat_pool * 2 + base) if cat_pool else base
    hook = pick(rng, pool, n=n)
    for _ in range(20):
        if category not in ("Mente", "Palabras") or not _SIGHT.search(hook):
            break
        hook = pick(rng, pool, n=n)
    return hook


def hook_lead(hook: str, short: bool = False) -> float:
    """Segundos de apertura antes del primer acto (el reto 1 ya esta visible desde t=0)."""
    words = len(hook.split())
    if short:
        return round(min(2.4, max(1.6, 0.34 * words + 0.45)), 2)
    return round(min(3.4, max(2.1, 0.38 * words + 0.55)), 2)


def make_cta(rng: random.Random, short: bool = False) -> str:
    return pick(rng, CTAS_SHORT if short else CTAS)


def lc_first(text: str) -> str:
    text = text.strip().rstrip(".")
    return text[:1].lower() + text[1:]


def make_debate(rng: random.Random, ans: str, trap: str | None, max_words: int | None = None) -> str:
    ans = ans.strip()
    plain = ans if ans[-1:] in (".", "!", "?") else ans + "."

    def one() -> str:
        if trap:
            return spin(rng, rng.choice(DEBATE_TRAP), ans=lc_first(ans), trap=lc_first(trap))
        return spin(rng, rng.choice(DEBATE_PLAIN), ans=plain, ans_l=lc_first(plain))

    if not max_words:
        return one()
    lines = [one() for _ in range(8)]
    return next((x for x in lines if len(x.split()) <= max_words), min(lines, key=lambda x: len(x.split())))


def make_debate_screen(rng: random.Random, trap: str | None) -> str:
    if trap:
        return spin(rng, rng.choice(DEBATE_TRAP_SCREEN), trap=trap.strip().rstrip(".").upper())
    return spin(rng, rng.choice(DEBATE_PLAIN_SCREEN))


def make_debate_pre(rng: random.Random) -> str:
    return spin(rng, rng.choice(DEBATE_PRE))


BRAND_TAG = "#ParadojaInfinita"


def make_title(rng: random.Random, act: str, plural: str, n: int, mind: bool = False) -> str:
    g = agreement(plural)
    op = rng.choice([t for t in TITLE_OPEN if not (mind and _SIGHT.search(t))])
    return spin(rng, rng.choice(TITLE_FRAMES), open=op, open_l=lc_first(op), close=fill(rng.choice(TITLE_CLOSE), **g),
                act=act, plural=plural, n=n, **g)


def make_desc_open(rng: random.Random, act: str, plural: str, n: int) -> str:
    return spin(rng, rng.choice(DESC_OPEN), act=act, plural=plural, n=n, emo=rng.choice(EMOJIS), **agreement(plural))


def make_ask(rng: random.Random, n: int) -> str:
    return pick(rng, COMMENT_ASK, n=n)


def make_closer(rng: random.Random) -> str:
    return pick(rng, CLOSERS)


def make_seo_tail(rng: random.Random) -> str:
    return pick(rng, SEO_TAIL)


def make_tags(rng: random.Random, mode: str, types=()) -> list:
    """Hasta 4 etiquetas del tipo + la marca al final: maximo 5 (guia de Meta)."""
    pool = list(TAG_POOLS[mode])
    if mode == "mix":
        own = [TAG_POOLS[t][0] for t in dict.fromkeys(types) if t in TAG_POOLS]
        tags = rng.sample(pool, 2) + rng.sample(own, min(2, len(own)))
    else:
        tags = rng.sample(pool, min(rng.choice((3, 4)), len(pool)))
    return list(dict.fromkeys(tags))[:4] + [BRAND_TAG]


PINNED = (
    "{La solución de cada uno de los <n> retos aparece en pantalla.|Los <n> retos muestran su solución al final de cada ronda.} {Piénsalo sin pausar.|¿En cuál dudaste más?}",
    "{Pista|Nota}: {no te precipites con la primera idea|tómate un segundo antes de decidir}. Hoy son <n> retos.",
)
PINNED_MATH = (
    "Jerarquía de operaciones: 1º paréntesis, 2º multiplicaciones y divisiones, 3º sumas y restas de izquierda a derecha.",
)
PINNED_WORD = (
    "{En los retos de palabras hay pistas clave arriba de cada tarjeta.|Cada palabra tiene su categoría como pista.} {¿Cuál salió primero en tu cabeza?|¿Pensaste en la misma palabra?}",
)


def make_pinned(rng: random.Random, n: int, mode: str = "") -> str:
    if mode == "math":
        return pick(rng, PINNED_MATH, n=n)
    if mode == "wordfill":
        return pick(rng, PINNED_WORD, n=n)
    return pick(rng, PINNED, n=n)
