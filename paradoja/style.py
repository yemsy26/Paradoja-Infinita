"""Estilo visual de los videos: degradado vivo, rayos, amarillo y azul marino, respetando la zona segura de Reels."""
import random
import shutil
from pathlib import Path

from .feed.canvas import PALETTES

YELLOW = (1.0, 0.839, 0.039)
BRAND_Y = 200                  # centro de la ficha de marca (arriba, dentro de zona limpia)
TEXT_SCENE = 10                # u_scene de los retos de tarjeta (fondo degradado completo)
# u_q = (semialto, centro_y) en unidades de ancho (1080 px). Tarjeta de y=495 a y=1095 (alto 600 px, centro 795).
TEXT_CARD = (300 / 1080, (795 - 960) / 1080)
TEXT_SUB_Y = 1168              # subtitulos palabra a palabra: debajo de la tarjeta, dentro de BOTTOM_SAFE (1248)
VISUAL_SUB_Y = 1175            # subtitulos en escenas visuales (vasos, simon, ilusion, pausa): debajo de la accion
OUTRO_SUB_Y = 1120

FONT_FILE = Path(__file__).resolve().parent.parent / "fonts" / "Montserrat-Black.ttf"
FONT_NAME = "Montserrat Black"
FONT_SCALE = 1.10              # ajuste para igualar altura visual con Arial Black


def frame_for(scene_id: int) -> tuple:
    """u_frame: (fin de la franja superior, inicio de la franja inferior, 0.0 sin banner inferior tapado por Reels)."""
    if scene_id == TEXT_SCENE:
        return (0.0, 1920.0, 0.0)
    return (295.0, 1255.0, 0.0)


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
