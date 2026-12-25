"""Linea de tiempo: uniforms del shader por instante + eventos de sonido musicales."""
from bisect import bisect_right

from . import style
from .config import VideoSpec
from .scene import TYPES, Scene


def _ss(a: float, b: float, x: float) -> float:
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


class Timeline:
    def __init__(self, spec: VideoSpec, scene: Scene):
        self.spec, self.scene = spec, scene
        self.is_loop = False
        self.acts = scene.acts
        self._starts = [a.start for a in self.acts]
        self.outro_start = self.acts[-1].end if self.acts else 0.0

    def act_index(self, t: float) -> int:
        return min(len(self.acts) - 1, max(0, bisect_right(self._starts, t) - 1))

    def uniforms(self, t: float) -> dict:
        idx = self.act_index(t)
        act = self.acts[idx]
        ty = TYPES[act.type]
        S, L = act.search, act.length
        rt = t - act.start

        actph = min(max(rt, 0.0), S)
        tau = 0.0
        if act.type == "sync":
            tau = (t - act.hit) if rt <= S else (rt - S - 1.0) * 0.015

        cols, rows, cell, hexa = act.grid
        u = {
            "_act": idx, "_type": act.type,
            "u_scene": ty.scene_id,
            "u_frame": style.frame_for(ty.scene_id),
            "u_grid": (float(cols), float(rows)), "u_cell": float(cell), "u_hex": int(hexa),
            "u_sym": act.sym, "u_actshape": act.shape,
            "u_tau": tau, "u_hl": 0.0,
            "u_time": t,
            "u_mix": 1.0 - _ss(self.outro_start - 0.05, self.outro_start + 0.35, t),
            "u_pop": (1.0 if idx == 0 else _ss(0.0, 0.35, rt)) * (1.0 - _ss(L - 0.30, L, rt)),
            "u_reveal": _ss(S, S + 0.30, rt),
            "u_revt": max(0.0, rt - S),
            "u_progress": 1.0 - min(1.0, max(0.0, (rt - 0.35) / max(S - 0.35, 0.5))),
            "u_actph": actph,
            "u_kind": act.kind,
            "u_delta": act.delta,
            "u_target": (float(act.target[0]), float(act.target[1])),
            "u_hue": act.hue,
            "u_actp": act.p,
        }
        if act.type in ("cups", "simon", "stroop", "math", "sequence", "riddle",
                        "wordfill", "intruder", "trivia", "myth", "wordodd"):
            u["u_q"] = act.q
        if act.arrays:
            u["u_n"] = act.n
            u.update(act.arrays)
        return u

    def sfx(self) -> list:
        """[(tiempo, tipo)] con tipo en whoosh|tick|ding|chime|pop|slide|pad0..pad3."""
        ev = [(0.0, "whoosh")] if self.scene.lead > 0 else []
        for a in self.acts:
            ev.append((a.start, "whoosh"))
            if TYPES[a.type].countdown:
                ev += [(a.start + a.search - k, "tick") for k in (3, 2, 1) if a.search > k + 0.5]
            if a.type == "simon" and a.arrays and "u_pa" in a.arrays:
                import numpy as np
                pa = np.frombuffer(a.arrays["u_pa"], "f4").reshape(-1, 4)
                for k in range(a.n):
                    pad_id = int(round(float(pa[k, 0]))) % 4
                    ev.append((a.start + a.q[1] + k * a.q[0], f"pad{pad_id}"))
            if a.type == "cups" and a.arrays and "u_pa" in a.arrays:
                import numpy as np
                pa = np.frombuffer(a.arrays["u_pa"], "f4").reshape(-1, 4)
                for k in range(0, a.n, 2):  # suave sonido de deslizamiento en los intercambios
                    ev.append((a.start + float(pa[k, 0]), "slide"))
            if a.type in ("wordfill", "wordodd", "intruder", "trivia", "myth"):
                ev.append((a.start + a.search, "pop"))
            ev.append((a.start + a.search, "ding"))
        ev.append((self.outro_start, "chime"))
        return ev
