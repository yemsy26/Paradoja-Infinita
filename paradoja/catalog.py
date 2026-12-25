"""Historial de videos y eleccion inteligente ponderada segun rendimiento real del canal."""
import json
import random
import secrets
from collections import Counter
from datetime import date
from pathlib import Path

from .config import VideoSpec
from .scene import MODES, TYPES, Scene, build_scene

HISTORY_FILE = "historial.json"
MIX_BONUS = 0.25
# Pesos basados en la auditoria real del canal + formatos de mayor retencion
WEIGHTS = {
    "wordfill": 2.2,
    "cups":     2.0,
    "intruder": 1.6,
    "trivia":   1.6,
    "myth":     1.6,
    "math":     1.5,
    "riddle":   1.5,
    "sequence": 1.4,
    "wordodd":  1.4,
    "mix":      1.3,
    "simon":    1.2,
    "stroop":   1.0,
    "sync":     1.0,
    "illusion": 0.9,
}
_POOLED_TYPES = ("riddle", "wordfill", "intruder", "trivia", "myth")


def load_history(out_dir: Path) -> list:
    try:
        data = json.loads((out_dir / HISTORY_FILE).read_text("utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def entry_for(sc: Scene, slug: str, title: str, post: str = "") -> dict:
    used_items = [f"{a.type}:{a.sym}" for a in sc.acts if a.type in _POOLED_TYPES and a.sym >= 0]
    return {
        "date": date.today().isoformat(),
        "seed": sc.seed,
        "mode": sc.mode,
        "slug": slug,
        "title": title,
        "post": post,
        "types": sorted({a.type for a in sc.acts}),
        "palette": sc.palette.name,
        "shape": sc.shape,
        "riddles": [a.sym for a in sc.acts if a.type == "riddle" and a.sym >= 0],
        "items": used_items,
    }


def append_history(out_dir: Path, entry: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    hist = load_history(out_dir)
    hist.append(entry)
    (out_dir / HISTORY_FILE).write_text(json.dumps(hist, ensure_ascii=False, indent=1), "utf-8")


def recent_titles(history: list, n: int = 80) -> list:
    return [e.get("title", "") for e in history[-n:]]


def recent_posts(history: list, n: int = 1000) -> set:
    return {e["post"] for e in history[-n:] if e.get("post")}


def pick_mode(mode: str, seed: int) -> str:
    if mode != "random":
        return mode
    return random.Random(seed ^ 0xA5A5).choices(MODES, [WEIGHTS.get(m, 1.0) for m in MODES])[0]


def novelty(sc: Scene, history: list) -> float:
    recent = history[-30:]
    uses = Counter(t for e in recent for t in e.get("types", []))
    types = {a.type for a in sc.acts}
    score = 3.0 * sum(1.0 / (1 + uses[t]) for t in types) / max(len(types), 1)
    if sc.mode == "mix":
        score += MIX_BONUS
    last_modes = [e.get("mode") for e in recent[-3:]]
    if last_modes and sc.mode == last_modes[-1]:
        score -= 3.0
    elif sc.mode in last_modes:
        score -= 1.5
    if recent and sc.palette.name == recent[-1].get("palette"):
        score -= 1.0
    if recent and sc.shape == recent[-1].get("shape"):
        score -= 0.5
    used_riddles = {r for e in history[-100:] for r in e.get("riddles", [])}
    used_items = {it for e in history[-100:] for it in e.get("items", [])}
    score -= 4.0 * sum(a.sym in used_riddles for a in sc.acts if a.type == "riddle" and a.sym >= 0)
    score -= 4.0 * sum(f"{a.type}:{a.sym}" in used_items for a in sc.acts if a.type in _POOLED_TYPES and a.sym >= 0)
    return score


def choose(mode: str, history: list, spec: VideoSpec, tries: int = 24, avoid=()) -> tuple:
    avoid = set(avoid)
    cands = []
    for _ in range(tries * 60):
        seed = secrets.randbits(32)
        m = pick_mode(mode, seed)
        if m not in avoid:
            cands.append((seed, m))
            if len(cands) >= tries:
                break
    while not cands:
        seed = secrets.randbits(32)
        cands = [(seed, pick_mode(mode, seed))]
    best, best_score = None, -1e9
    for seed, m in cands:
        score = novelty(build_scene(seed, m, spec), history) + random.random() * 0.3
        if score > best_score:
            best, best_score = (seed, m), score
    return best


def stats(history: list) -> list:
    if not history:
        return ["Aún no hay videos generados."]
    counts = Counter(t for e in history for t in e.get("types", []))
    lines = [f"Videos generados: {len(history)}", "Retos usados (actos por tipo, de más a menos):"]
    for t, c in counts.most_common():
        lines.append(f"   {TYPES[t].menu if t in TYPES else t:<20} {c}")
    never = [TYPES[t].menu for t in TYPES if t not in counts]
    if never:
        lines.append("Sin usar todavía: " + ", ".join(never))
    lines.append("Últimos videos:")
    for e in history[-8:]:
        lines.append(f"   {e['date']}  {e['slug']}")
    return lines
