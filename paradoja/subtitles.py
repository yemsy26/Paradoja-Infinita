"""Subtitulos ASS: karaoke palabra a palabra en zona segura (debajo del reto y sobre la UI de Reels) + HUD y cierre."""
import re
import textwrap
from pathlib import Path

from . import style
from .config import BRAND, CAPTION_Y, HUD_Y, VideoSpec
from .scene import TYPES
from .timeline import Timeline

_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Arial Black,88,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,8,3,5,50,50,0,1
Style: Hud,Arial Black,56,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,5,2,7,0,0,0,1
Style: Title,Arial Black,86,&H00{hl},&H00{hl},&H00000000,&H80000000,0,0,0,0,100,100,2,0,1,7,3,8,40,40,0,1
Style: Big,Arial Black,116,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,9,3,5,40,40,0,1
Style: Cap,Arial Black,48,&H00FFFFFF,&H00FFFFFF,&H002A1814,&H00000000,0,0,0,0,100,100,0,0,3,13,0,5,40,40,0,1
Style: Cta,Arial Black,78,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,8,3,5,40,40,0,1
Style: Brand,Arial Black,36,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,2,0,1,0,0,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
HOOK_Y = CAPTION_Y - 12
_WHITE = r"{\c&HFFFFFF&}"
_POP = r"{\fscx80\fscy80\t(0,85,\fscx100\fscy100)}"


def _bgr(rgb) -> str:
    r, g, b = (round(max(0.0, min(1.0, c)) * 255) for c in rgb)
    return f"{b:02X}{g:02X}{r:02X}"


def _luma(bgr: str) -> float:
    b, g, r = (int(bgr[i:i + 2], 16) for i in (0, 2, 4))
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255


def _ts(t: float) -> str:
    cs = round(max(0.0, t) * 100)
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _line(start, end, name, text, pos=None):
    p = f"{{\\pos({pos[0]},{pos[1]})}}" if pos else ""
    return f"Dialogue: 0,{_ts(start)},{_ts(end)},{name},,0,0,0,,{p}{text}"


def _tokens(clip) -> list:
    orig = clip.text.split()
    if len(orig) == len(clip.words):
        return [(o, w.start, w.end) for o, w in zip(orig, clip.words)]
    return [(w.text, w.start, w.end) for w in clip.words]


def _chunks(tokens, max_words=3, max_chars=15):
    cur, out = [], []
    for tok in tokens:
        if cur and (len(cur) >= max_words or sum(len(x[0]) + 1 for x in cur) + len(tok[0]) > max_chars):
            out.append(cur)
            cur = []
        cur.append(tok)
        if re.search(r"[.?!]$", tok[0]):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def _chip_color(bgr: str) -> str:
    """Ficha solida de alto contraste (100% opaca, sin efecto fantasma sobre fondos claros)."""
    return r"\3c&H" + bgr + r"&\3a&H00&\c&H" + ("14102C" if _luma(bgr) > 0.55 else "FFFFFF") + "&"


def _wrap_big(text: str, width: int = 24, max_size: int = 66, max_height: int = 180) -> tuple:
    text, best = text.upper(), None
    for w in range(max(12, width - 8), width + 9):
        lines = textwrap.wrap(text, w)
        size = int(min(max_size, 940 / (0.66 * max(len(x) for x in lines))))
        fits = len(lines) * size * 1.2 <= max_height
        key = (fits, size if fits else -len(lines) * size)
        if best is None or key > best[0]:
            best = (key, lines, size)
    return r"\N".join(best[1]), best[2]


def _outro(start: float, end: float, cx: int, hl: str, question: str, cta: str) -> list:
    cta_text, cta_size = _wrap_big(cta, 22, 72, 260)
    rows = ((0.0, "Title", "", BRAND, 420),
            (0.0, "Cap", r"\fs" + str(cta_size) + _chip_color(hl), cta_text, 660),
            (0.25, "Cta", r"\fs60" + r"\c&H" + hl + "&", question, 900))
    return [_line(min(start + dt, end - 0.25), end, name, "{" + over + r"\fad(100,0)}" + text, (cx, y))
            for dt, name, over, text, y in rows]


def _sub_y(t: float, tl: Timeline, outro: float) -> int:
    """Altura del subtitulo karaoke: siempre debajo del reto y dentro de BOTTOM_SAFE (1248)."""
    if t >= outro:
        return style.OUTRO_SUB_Y
    if TYPES[tl.acts[tl.act_index(t)].type].scene_id == style.TEXT_SCENE:
        return style.TEXT_SUB_Y
    return style.VISUAL_SUB_Y


def _use_font(ass: str, family: str) -> str:
    ass = re.sub(r"\\fs(\d+)", lambda m: "\\fs" + str(round(int(m[1]) * style.FONT_SCALE)), ass)
    return re.sub(r"(?m)^(Style: \w+,)Arial Black,(\d+),",
                  lambda m: f"{m[1]}{family},{round(int(m[2]) * style.FONT_SCALE)},", ass)


def build_ass(path: Path, clips: list, tl: Timeline, spec: VideoSpec, font: str | None = None) -> Path:
    sc = tl.scene
    hl = _bgr(style.YELLOW)
    yellow = r"{\c&H" + hl + "&}"
    outro = tl.outro_start
    ev = []

    hook_end = (sc.lead if sc.lead > 0 else 2.2) if sc.hook else 0.0
    for idx_c, clip in enumerate(clips):
        # El gancho y el cierre ya aparecen en grande en su ficha amarilla: evitar duplicarlo abajo.
        if (sc.hook and clip.start < hook_end - 0.15) or clip.start >= outro:
            continue
        clip_cap = (clips[idx_c + 1].start - 0.04) if idx_c + 1 < len(clips) else (spec.duration - 0.04)
        chunks = _chunks(_tokens(clip))
        for ci, chunk in enumerate(chunks):
            words = [w[0].replace("{", "").replace("}", "").upper() for w in chunk]
            chunk_end = chunk[-1][2]
            if ci + 1 < len(chunks):
                chunk_end = max(chunk_end, chunks[ci + 1][0][1] - 0.02)
            for wi, (_, ws, _we) in enumerate(chunk):
                end = chunk[wi + 1][1] if wi + 1 < len(chunk) else chunk_end + 0.08
                if wi + 1 == len(chunk) and ci + 1 < len(chunks):
                    end = min(end, chunks[ci + 1][0][1])
                abs_s = clip.start + ws
                abs_e = min(clip.start + end, clip_cap)
                if abs_e <= abs_s + 0.03:
                    continue
                text = " ".join((yellow + w + _WHITE) if k == wi else w for k, w in enumerate(words))
                y = _sub_y(abs_s, tl, outro)
                ev.append(_line(abs_s, abs_e, "Sub", (_POP if wi == 0 else "") + text,
                                (spec.width // 2, y)))

    cx = spec.width // 2
    ev.append(_line(0.0, outro, "Brand", BRAND, (cx, style.BRAND_Y)))

    if sc.hook:
        text, size = _wrap_big(sc.hook, width=26, max_size=58, max_height=145)
        ev.append(_line(0.0, sc.lead if sc.lead > 0 else 2.2, "Cap",
                        "{" + r"\fs" + str(size) + _chip_color(hl) + r"\fad(0,100)}" + text, (cx, HOOK_Y)))

    n = len(sc.acts)
    ev += _outro(tl.outro_start + 0.15, spec.duration - 0.08, cx, hl, f"¿CUÁNTOS DE {n} ACERTASTE?", sc.cta)
    for a in sc.acts:
        info = TYPES[a.type]
        label = f"{info.hud} {a.index + 1}/{n}" + (" · FINAL" if a.index == n - 1 and n > 1 else "")
        ev.append(_line(a.start + 0.05, a.end - 0.25, "Hud", r"{\fs44}" + label, (70, HUD_Y)))
        if info.countdown:
            for k in range(min(5, int(a.search)), 0, -1):
                t0 = a.start + a.search - k
                ev.append(_line(t0, t0 + 1, "Hud",
                                r"{\an9\fs92\c&H" + hl + r"&\fscx72\fscy72\t(0,110,\fscx100\fscy100)}" + str(k),
                                (spec.width - 55, HUD_Y - 12)))
        for t0, t1, text, size, bgr, y in a.items:
            if bgr and y <= CAPTION_Y:
                color = _chip_color(bgr)
            else:
                color = r"\c&H" + bgr + "&" if bgr else ""
            # El contenido del reto 1 (y > CAPTION_Y) aparece desde t=0.0 (portada llena y gancho visual inmediato).
            # Su ficha superior (y <= CAPTION_Y) espera a `sc.lead` para no solaparse con el gancho amarillo.
            pulled = a.index == 0 and y > CAPTION_Y and t0 <= 0.5
            start_abs = 0.0 if pulled else (a.start + t0)
            if a.index == 0 and y <= CAPTION_Y and t0 <= 0.5:
                start_abs = max(start_abs, sc.lead)
            end_abs = a.start + t1
            if end_abs <= start_abs + 0.05:
                continue
            fade = r"\fad(60,0)" if t0 > 0.05 and not pulled else ""
            ev.append(_line(start_abs, end_abs, "Cap" if y <= CAPTION_Y else "Big",
                            "{\\fs" + str(size) + color + fade + "}" + text, (cx, y)))

    ass = _HEADER.format(w=spec.width, h=spec.height, hl=hl) + "\n".join(ev) + "\n"
    path.write_text(_use_font(ass, font) if font else ass, encoding="utf-8")
    return path
