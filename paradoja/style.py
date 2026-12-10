"""Estilo de color de los videos, el mismo de las imagenes del feed: degradado vivo, rayos, amarillo y azul marino.

El shader dibuja las formas (franjas, fichas, tarjeta) y los subtitulos ASS ponen el texto encima: las medidas que
comparten estan aqui.
"""
import random
import shutil
from pathlib import Path

from .feed.canvas import PALETTES

YELLOW = (1.0, 0.839, 0.039)
BRAND_Y = 205                  # centro de la ficha de marca
BANNER_H = 170                 # ficha de pregunta de la parte baja
TEXT_SCENE = 10                # u_scene de los retos de texto (fondo de color completo, sin franjas)
TEXT_CARD = (305 / 1080, (820 - 960) / 1080)        # u_q: tarjeta de 515 a 1125 px
TEXT_SUB_Y = 1190              # subtitulos palabra a palabra: bajo la tarjeta
OUTRO_SUB_Y = 1200
MOVING_SCENES = (5, 8)         # enjambre y conteo: figuras que bajan hasta y = 1500, franja de abajo despues

FONT_FILE = Path(__file__).resolve().parent.parent / "fonts" / "Montserrat-Black.ttf"
FONT_NAME = "Montserrat Black"
FONT_SCALE = 1.12              # Montserrat es mas baja que Arial Black al mismo tamaño nominal


def frame_for(scene_id: int) -> tuple:
    """u_frame: (fin de la franja de arriba, inicio de la de abajo, inicio de la ficha de pregunta) en px."""
    if scene_id == TEXT_SCENE:
        return (0.0, 1920.0, 1290.0)
    if scene_id in MOVING_SCENES:
        return (300.0, 1500.0, 1530.0)
    return (300.0, 1350.0, 1380.0)


LOOP_FRAME = (300.0, 1350.0, 0.0)       # el bucle no es un reto con respuesta: sin ficha de pregunta


def colors(seed: int) -> tuple:
    """Los dos colores del degradado (0-1), con generador propio para no alterar los retos de cada semilla."""
    pal = random.Random(seed ^ 0x57F1).choice(PALETTES)
    return tuple(c / 255 for c in pal.c1), tuple(c / 255 for c in pal.c2)


def install_font(workdir: Path):
    """Copia Montserrat a `workdir/fonts` (el codificador la pasa a libass). Devuelve la familia, o None si no esta."""
    if not FONT_FILE.is_file():
        return None
    (workdir / "fonts").mkdir(parents=True, exist_ok=True)
    shutil.copy2(FONT_FILE, workdir / "fonts" / FONT_FILE.name)
    return FONT_NAME
