"""Biblioteca de textos en español: numeros en palabras, gramatica de figuras y colores, frases por tipo de reto."""
from .scene import SHAPES

NUMS = ("uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho")
SPOKEN_LABEL = {
    "wordfill": "Palabra",
    "intruder": "Intruso",
    "trivia": "Trivia",
    "myth": "Mito",
    "wordodd": "Reto",
    "riddle": "Acertijo",
    "math": "Cálculo",
    "sequence": "Secuencia",
    "stroop": "Colores",
    "cups": "Vasos",
    "simon": "Simón",
    "sync": "Prueba",
    "illusion": "Ilusión",
}

_UNI = ("cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce",
        "trece", "catorce", "quince", "dieciséis", "diecisiete", "dieciocho", "diecinueve")
_VEINTI = {20: "veinte", 21: "veintiuno", 22: "veintidós", 23: "veintitrés", 24: "veinticuatro", 25: "veinticinco",
           26: "veintiséis", 27: "veintisiete", 28: "veintiocho", 29: "veintinueve"}
_DEC = {3: "treinta", 4: "cuarenta", 5: "cincuenta", 6: "sesenta", 7: "setenta", 8: "ochenta", 9: "noventa"}
_CENT = {1: "ciento", 2: "doscientos", 3: "trescientos", 4: "cuatrocientos", 5: "quinientos", 6: "seiscientos",
         7: "setecientos", 8: "ochocientos", 9: "novecientos"}


def num_es(n: int) -> str:
    """Entero (hasta 999 999) en palabras, para que la voz lo lea natural."""
    if n < 0:
        return "menos " + num_es(-n)
    if n < 20:
        return _UNI[n]
    if n < 30:
        return _VEINTI[n]
    if n < 100:
        t, u = divmod(n, 10)
        return _DEC[t] + (f" y {_UNI[u]}" if u else "")
    if n == 100:
        return "cien"
    if n < 1000:
        c, r = divmod(n, 100)
        return _CENT[c] + (f" {num_es(r)}" if r else "")
    k, r = divmod(n, 1000)
    return ("mil" if k == 1 else num_es(k) + " mil") + (f" {num_es(r)}" if r else "")


def g(shape: int) -> dict:
    """Gramatica de la figura: articulos, terminaciones y plural."""
    noun, fem = SHAPES[shape]
    return dict(noun=noun, pl=noun + "s", el="la" if fem else "el", los="las" if fem else "los",
                un="una" if fem else "un", Uno="Una" if fem else "Uno", o="a" if fem else "o", fem=fem)


# tinta del efecto Stroop: (nombre, BGR para ASS)
STROOP_COLORS = (("rojo", "2020FF"), ("verde", "30E050"), ("azul", "FF6A20"), ("amarillo", "00E6FF"),
                 ("naranja", "0080FF"), ("morado", "FF3399"), ("rosa", "9933FF"), ("celeste", "FFD500"))

HOOK_SHORT = ("Tiene truco.", "Piénsalo bien.", "Atento.", "¿Estás listo?", "Mira bien.")
MID = ("Mira bien.", "No parpadees.", "Concéntrate.", "Piensa rápido.")
REVEAL = ("Ahí estaba. ¿Lo viste?", "Ese era. ¿Acertaste?", "¿Lo sacaste a tiempo?")
OUTRO = ("¿Cuántos acertaste?", "¿Cuántos lograste?", "Hasta aquí el reto de hoy.")

HOOK_TEXT = {
    "Palabras": ("¿COMPLETAS ESTA PALABRA?", "PALABRA OCULTA", "{N} RETOS DE PALABRAS"),
    "Visual":   ("¿LO ENCUENTRAS A TIEMPO?", "¿TIENES VISTA DE ÁGUILA?", "TU CEREBRO TE VA A ENGAÑAR"),
    "Reflejos": ("¿TUS REFLEJOS SON REALES?", "UN SOLO FOTOGRAMA", "{N} PRUEBAS DE REFLEJOS"),
    "Atención": ("NO PIERDAS LA BOLA", "¿PUEDES SEGUIRLO?", "{N} RONDAS DE ATENCIÓN"),
    "Memoria":  ("¿TIENES BUENA MEMORIA?", "MEMORIZA EL ORDEN", "{N} SECUENCIAS"),
    "Mente":    ("¿CAES EN LA TRAMPA?", "EL ÚLTIMO TIENE TRUCO", "{N} RETOS MENTALES"),
}

# 8 ilusiones nitidas (indice = scene.ILLUSIONS)
ILL_TEXT = {
    0: (("¿Estas líneas están torcidas o rectas?", "¿Las líneas están inclinadas?"),
        ("¿Torcidas?", "Mira bien."),
        ("Son totalmente paralelas.", "Todas son rectas. Tu cerebro te engañó.")),
    1: (("¿Cuál círculo central es más grande?", "¿Cuál de los dos círculos es mayor?"),
        ("Decide ya.", "Elige rápido."),
        ("Son idénticos.", "Miden exactamente lo mismo.")),
    2: (("¿Ves puntos negros parpadeando?", "Hay puntos negros apareciendo. ¿Los ves?"),
        ("Mira bien.", "Cuéntalos."),
        ("No hay ninguno. Todos son blancos.", "Nunca hubo puntos negros.")),
    3: (("Mira fijamente el punto central.", "No apartes los ojos del centro."),
        ("No parpadees.", "Sigue mirando."),
        ("Ahora mira tu mano. ¡Se mueve!", "Mira tu mano. ¿Se mueve?")),
    4: (("¿Ves puntos grises en los cruces?", "¿Ves puntitos grises entre los cuadros?"),
        ("Mira un cruce.", "Fíjate bien."),
        ("No hay puntos grises.", "Todos los cruces son blancos.")),
    5: (("¿Cuál línea es más larga?", "¿Es más larga la de arriba o la de abajo?"),
        ("Decide ya.", "Elige rápido."),
        ("Son iguales. Miden lo mismo.", "Exactamente iguales.")),
    6: (("¿Ves un triángulo blanco en el centro?", "¿Ves un triángulo entre los círculos?"),
        ("Míralo bien.", "¿Seguro?"),
        ("No hay triángulo. Tu cerebro lo inventó.", "Nunca hubo triángulo.")),
    7: (("¿Las líneas largas son paralelas?", "¿Estas líneas están inclinadas?"),
        ("¿Paralelas?", "Mira bien."),
        ("Son totalmente paralelas.", "Todas son paralelas.")),
}
ILL_NAME = ("ilusión del Café Wall", "ilusión de Ebbinghaus", "rejilla centelleante", "espiral hipnótica",
            "rejilla de Hermann", "ilusión de Müller-Lyer", "triángulo de Kanizsa", "ilusión de Zöllner")
ILL_ASK = ("¿Te parecieron torcidas las líneas?",
           "¿Cuál círculo del centro viste más grande: izquierdo o derecho?",
           "¿Cuántos puntos negros alcanzaste a ver?",
           "Después de mirarla, ¿se movió tu mano?",
           "¿Viste puntos grises en los cruces?",
           "¿Cuál de las dos líneas viste más larga?",
           "¿Viste un triángulo blanco en el centro?",
           "¿Te parecieron paralelas las líneas largas?")

SYNC_MID = ("Prepárate.", "Atento.", "Ya casi.")
CUPS_MID = ("Más rápido.", "No la pierdas.", "Atento.")
WORD_MID = ("Piensa rápido.", "¿Ya la tienes?", "Fíjate en la pista.")
ORDINALS = ("primero", "segundo", "tercero", "cuarto", "quinto", "sexto")
