"""Modelo de datos y generacion procedural determinista.

Un video es una lista de *actos*. Cada acto es un reto de un tipo (TYPES). Un video de tipo unico repite el mismo
tipo; el video "mix" combina tipos distintos. La semilla decide paleta, figura, estructura y contenido."""
import colorsys
import random
from dataclasses import dataclass

from . import copy_es, style
from .config import ANSWER_TOP, BOTTOM_SAFE, SUB_BAND, VideoSpec
from .spin import fill


@dataclass(frozen=True)
class TypeInfo:
    name: str
    scene_id: int      # valor de u_scene en el shader
    hud: str           # etiqueta en pantalla
    base_len: float    # duracion base de un acto (busqueda + revelacion)
    countdown: bool    # muestra cuenta atras 5..1
    category: str
    menu: str          # nombre en el menu
    desc: str
    reveal: float = 2.8


TYPES = {t.name: t for t in (
    # Palabras y Mente (nuevas categorias de alta retencion + ganadoras del canal)
    TypeInfo("wordfill", 10, "PALABRA",   9.0,  True,  "Palabras", "Completa la palabra", "Completa palabras, refranes y anagramas", 2.8),
    TypeInfo("intruder", 10, "INTRUSO",   9.2,  True,  "Mente",    "¿Cuál sobra?",        "Detecta el elemento que no encaja",       3.0),
    TypeInfo("trivia",   10, "TRIVIA",    9.5,  True,  "Mente",    "Cultura general",     "Pregunta rápida con tres opciones",       3.0),
    TypeInfo("myth",     10, "MITO",      9.5,  True,  "Mente",    "Verdadero o Falso",   "Mitos sorprendentes con explicación",     3.2),
    TypeInfo("wordodd",  10, "DIFERENTE", 8.8,  True,  "Visual",   "Palabra distinta",    "Encuentra la palabra o letra intrusa",    2.6),
    TypeInfo("riddle",   10, "ACERTIJO",  11.5, False, "Mente",    "Acertijo trampa",     "Acertijos y paradojas para pensar",       3.8),
    TypeInfo("math",     10, "CÁLCULO",   12.0, True,  "Mente",    "Cálculo",             "Jerarquía de operaciones paso a paso",    5.0),
    TypeInfo("sequence", 10, "SECUENCIA", 9.5,  True,  "Mente",    "Secuencia",           "¿Qué número sigue en el patrón?",         3.0),
    TypeInfo("stroop",   10, "COLORES",   8.5,  False, "Mente",    "Efecto Stroop",       "Di el color de la tinta, no la palabra",  2.8),
    # Visual, Atencion, Memoria y Reflejos (las mejores en datos reales)
    TypeInfo("cups",     11, "VASOS",     10.5, False, "Atención", "Vasos",               "¿En qué vaso quedó la bola?",             2.8),
    TypeInfo("simon",    12, "SIMÓN",     10.0, False, "Memoria",  "Simón musical",       "Recuerda el orden de las luces",          2.8),
    TypeInfo("sync",     3,  "PAUSA",     9.2,  True,  "Reflejos", "Sincronización",      "Pausa justo cuando la figura encaja",     2.6),
    TypeInfo("illusion", 1,  "ILUSIÓN",   9.8,  True,  "Visual",   "Ilusión óptica",      "Ilusiones nítidas que engañan la mente",  2.8),
)}
MODES = (*TYPES, "mix")

# 8 ilusiones mas nitidas y resistentes a la compresion de Reels en movil
ILLUSIONS = ("cafe", "ebbinghaus", "scintillating", "spiral", "hermann", "mullerlyer", "kanizsa", "zollner")

# (sustantivo, es femenino). Indice = u_shape
SHAPES = (("círculo", False), ("triángulo", False), ("rombo", False), ("hexágono", False),
          ("estrella", True), ("pentágono", False), ("cuadrado", False))


def _rgb(h, s, v):
    return colorsys.hsv_to_rgb(h, s, v)


@dataclass(frozen=True)
class Palette:
    name: str
    hues: tuple
    sat: float
    val: float
    bg1: tuple
    bg2: tuple
    tun_a: tuple
    tun_b: tuple
    accent: tuple
    mono: bool = False


PALETTES = (
    Palette("neon cyberpunk", (0.50, 0.85, 0.30, 0.08, 0.95), 0.85, 0.78,
            _rgb(.72, .9, .07), _rgb(.80, .8, .24), _rgb(.88, .9, 1.0), _rgb(.55, .9, .14), _rgb(.15, .9, 1.0)),
    Palette("tonos calidos", (0.02, 0.06, 0.10, 0.0, 0.97), 0.85, 0.78,
            _rgb(.03, .8, .08), _rgb(.05, .7, .26), _rgb(.09, .9, 1.0), _rgb(.0, .9, .16), _rgb(.13, .3, 1.0)),
    Palette("blanco y negro", (0.0,), 0.0, 0.76,
            (0.03, 0.03, 0.03), (0.15, 0.15, 0.15), (0.97, 0.97, 0.97), (0.04, 0.04, 0.04), (1.0, 0.18, 0.18), True),
    Palette("oceano", (0.50, 0.55, 0.60, 0.45, 0.52), 0.80, 0.78,
            _rgb(.60, .9, .06), _rgb(.52, .8, .25), _rgb(.50, .6, 1.0), _rgb(.62, .95, .18), _rgb(.08, .9, 1.0)),
    Palette("acido toxico", (0.28, 0.22, 0.33, 0.18, 0.40), 0.90, 0.78,
            _rgb(.78, .9, .07), _rgb(.80, .8, .23), _rgb(.25, .95, 1.0), _rgb(.80, .9, .18), _rgb(.92, .9, 1.0)),
)


@dataclass(frozen=True)
class Act:
    index: int
    type: str
    start: float             # segundo de inicio en el video
    length: float            # duracion total (busqueda + revelacion)
    search: float            # duracion de la fase de busqueda
    kind: int = 0            # variante dentro del tipo (u_kind)
    delta: float = 1.0       # facilidad: 1.0 facil -> 0.45 dificil
    target: tuple = (0, 0)
    hue: float = 0.0
    p: tuple = (0.5, 0.5)
    q: tuple = (0.0, 0.0)
    sym: int = -1            # indice en el banco JSON (para evitar repeticiones en historial)
    shape: int = 0
    hit: float = 0.0         # sync: instante global del encaje, alineado a un frame
    n: int = 0
    arrays: object = None    # {uniform: bytes} para vasos y simon
    grid: tuple = (0, 0, 0, 0)
    voice: tuple = ()        # ((t_rel, texto), ...) narracion del acto
    items: tuple = ()        # ((t0, t1, texto, tamaño, bgr, y), ...) texto en pantalla
    question: str = ""
    answer: str = ""

    @property
    def end(self) -> float:
        return self.start + self.length


@dataclass(frozen=True)
class Scene:
    seed: int
    mode: str
    palette: Palette
    shape: int
    hex_layout: bool
    cols: int
    rows: int
    cell: int
    motion: int
    speed: float
    bgstyle: int
    spin: float
    hook_kind: int
    hook_sides: int
    outro_len: float
    rnd: tuple
    acts: tuple
    loop_kind: int
    loop_k: int
    loop_period: float
    loop_ints: tuple
    hook: str = ""
    lead: float = 0.0
    cta: str = ""


def blocked_rows(rows: int, cell: int, height: int = 1920) -> tuple:
    """Filas fuera de la zona segura de Reels o tapadas por subtitulos."""
    top = (height - rows * cell) / 2
    out = []
    for r in range(rows):
        y0, y1 = top + r * cell, top + (r + 1) * cell
        centre = (y0 + y1) / 2
        if (y0 < SUB_BAND[1] and y1 > SUB_BAND[0]) or not ANSWER_TOP + 0.4 * cell <= centre <= BOTTOM_SAFE - 20:
            out.append(r)
    return tuple(out)


def build_scene(seed: int, mode: str, spec: VideoSpec) -> Scene:
    from . import acts as acts_mod

    if mode not in MODES:
        raise ValueError(f"modo desconocido: {mode}")
    rng = random.Random(seed)
    pal = rng.choice(PALETTES)
    shape = rng.randrange(len(SHAPES))
    cols, rows, cell = (6, 8, 160)
    hex_layout = rng.random() < 0.4
    outro_len = rng.choice((2.2, 2.5)) if spec.is_short else rng.choice((3.2, 3.6))
    hue_off = rng.randrange(len(pal.hues))
    hue_jit = rng.uniform(-0.02, 0.02)

    trng = random.Random(seed ^ 0x7E27)
    category = TYPES[mode].category if mode in TYPES else None
    hook = copy_es.make_hook(trng, category, "<n>", short=spec.is_short)
    cta = copy_es.make_cta(trng, short=spec.is_short)
    lead = copy_es.hook_lead(hook, short=spec.is_short)

    ctx = acts_mod.Ctx(pal, shape, cols, rows, cell, hex_layout, hue_off, hue_jit, spec,
                       spec.duration - outro_len - lead, lead)
    acts = acts_mod.build_acts(rng, mode, ctx)
    hook = fill(hook, n=len(acts))

    k = rng.choice((3, 5, 7))
    ints = tuple(rng.choice((-3, -2, -1, 1, 2, 3)) for _ in range(3))
    return Scene(
        seed, mode, pal, shape, hex_layout, cols, rows, cell,
        rng.randrange(4), rng.uniform(0.5, 1.8), rng.randrange(4), rng.choice((0.0, 0.0, 0.5, -0.5)),
        rng.randrange(3), rng.choice((3, 4, 5, 6, 8)), outro_len,
        tuple(rng.random() for _ in range(4)), tuple(acts),
        rng.randrange(3), k, spec.duration / k, ints, hook=hook, lead=lead, cta=cta,
    )


def shader_static(sc: Scene) -> dict:
    """Uniforms constantes durante todo el video."""
    p = sc.palette
    c1, c2 = style.colors(sc.seed)
    return {
        "u_c1": c1, "u_c2": c2,
        "u_shape": sc.shape, "u_motion": sc.motion, "u_speed": sc.speed, "u_bgstyle": sc.bgstyle, "u_spin": sc.spin,
        "u_hook": sc.hook_kind, "u_hooksides": sc.hook_sides, "u_rnd": sc.rnd,
        "u_loopkind": sc.loop_kind, "u_lint": tuple(float(x) for x in sc.loop_ints), "u_loopP": sc.loop_period,
        "u_bg1": p.bg1, "u_bg2": p.bg2, "u_tuna": p.tun_a, "u_tunb": p.tun_b, "u_accent": p.accent,
        "u_sv": (p.sat, p.val),
    }
