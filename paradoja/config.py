"""Constantes globales del proyecto Paradoja Infinita."""
from dataclasses import dataclass

BRAND = "PARADOJA INFINITA"
BRAND_SPOKEN = "Paradoja Infinita"

SWARM_MAX = 40          # tamaño maximo de arrays de uniforms (vasos / simon)
REVEAL_LEN = 2.8        # segundos de revelacion base al final de cada acto
SUB_BAND = (1110, 1230) # franja vertical (px) de subtitulos: debajo de la tarjeta/juego y sobre la UI inferior de Reels

# Zona segura de Facebook Reels (14% superior y ~35% inferior ocupados por la interfaz de la app).
TOP_SAFE = 260
BOTTOM_SAFE = 1248
HUD_Y = 330             # etiqueta del reto (izquierda) y cuenta atras (derecha)
CAPTION_Y = 425         # gancho / pregunta fija / ficha de respuesta (siempre por encima de la tarjeta)
ANSWER_TOP = CAPTION_Y + 40
SAFE_Y = ((CAPTION_Y + 90) - 960) / 1080, ((BOTTOM_SAFE - 20) - 960) / 1080
COUNT_TOP_Y = ((CAPTION_Y + 180) - 960) / 1080

# Presets de duracion:
#   - "corto" (28 s): optimizado para retencion, re-visualizaciones y crecimiento de seguidores en Reels
#   - "largo" (63 s): pensado para superar el umbral de 60 s cuando la pagina ya monetiza videos largos
DURATION_PRESETS = {
    "corto": 28.0,
    "largo": 63.0,
}
DEFAULT_PRESET = "corto"
MIN_DURATION = 18.0
MAX_DURATION = 65.0

LAYOUTS = ((5, 7, 192), (6, 8, 160), (7, 9, 144), (9, 12, 112))
MEMORY_LAYOUTS = ((4, 5, 208), (3, 5, 224), (3, 5, 240))


def resolve_duration(value) -> float:
    """Acepta 'corto', 'largo', o un numero en segundos (18.0-65.0)."""
    if isinstance(value, (int, float)):
        return float(value)
    raw = str(value or "").strip().lower()
    aliases = {"crecimiento": "corto", "short": "corto", "monetizacion": "largo", "monetización": "largo", "long": "largo"}
    key = aliases.get(raw, raw)
    if key in DURATION_PRESETS:
        return DURATION_PRESETS[key]
    try:
        return float(raw.replace(",", "."))
    except ValueError as exc:
        raise ValueError(f"duración no válida: {value!r} (usa 'corto', 'largo' o segundos entre {MIN_DURATION:g} y {MAX_DURATION:g})") from exc


@dataclass(frozen=True)
class VideoSpec:
    width: int = 1080
    height: int = 1920
    fps: int = 60
    duration: float = DURATION_PRESETS[DEFAULT_PRESET]

    def __post_init__(self):
        if not MIN_DURATION <= self.duration <= MAX_DURATION:
            raise ValueError(f"duration debe estar entre {MIN_DURATION:g} y {MAX_DURATION:g} s")

    @property
    def is_short(self) -> bool:
        return self.duration < 45.0

    @property
    def preset_name(self) -> str:
        if abs(self.duration - DURATION_PRESETS["corto"]) <= 4.0:
            return "corto"
        if abs(self.duration - DURATION_PRESETS["largo"]) <= 4.0:
            return "largo"
        return f"{self.duration:g}s"

    @property
    def frames(self) -> int:
        return round(self.duration * self.fps)
