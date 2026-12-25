"""Guion de narracion: convierte la voz de cada acto (generada en acts.py) en segmentos con su instante."""
from dataclasses import dataclass

from .scene import Scene
from .texts_es import num_es  # noqa: F401
from .timeline import Timeline


@dataclass(frozen=True)
class Segment:
    start: float
    text: str


HOOK_AT = 0.12          # el gancho suena casi desde el primer fotograma
CTA_DELAY = 0.15        # la llamada a seguir suena justo al empezar el cierre


def build_script(scene: Scene, tl: Timeline) -> list:
    segs = [Segment(HOOK_AT, scene.hook)] if scene.hook else []
    segs += [Segment(a.start + t, text) for a in scene.acts for t, text in a.voice]
    segs.append(Segment(tl.outro_start + CTA_DELAY, scene.cta))
    return segs
