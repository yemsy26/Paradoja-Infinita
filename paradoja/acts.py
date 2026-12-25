"""Generacion de actos: cada tipo de reto crea sus parametros, narracion natural y elementos en pantalla."""
import json
import textwrap
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import copy_es
from . import texts_es as T
from .config import CAPTION_Y, SWARM_MAX, VideoSpec
from .scene import ILLUSIONS, TYPES, Act, Palette
from .style import TEXT_CARD, YELLOW

CONTENT_DIR = Path(__file__).resolve().parent.parent / "content"
RIDDLES_PATH = CONTENT_DIR / "acertijos.json"
WORDS_PATH = CONTENT_DIR / "palabras.json"
INTRUDER_PATH = CONTENT_DIR / "intruso.json"
TRIVIA_PATH = CONTENT_DIR / "trivia.json"
MYTHS_PATH = CONTENT_DIR / "mitos.json"

CAPTION_TYPES = {"illusion", "sync", "cups", "simon"}
MIN_DELTA_RANGE = 0.55

# Pares de palabras/letras muy parecidas para "Palabra distinta" (de facil a dificil)
WORDODD_TIERS = (
    (("CASA", "CAMA"), ("GATO", "PATO"), ("MESA", "MASA"), ("LUNA", "LUPA"),
     ("SOLO", "SOLA"), ("PELO", "PALO"), ("ROSA", "ROCA"), ("VIDA", "VIGA"),
     ("PATO", "PISO"), ("MANO", "MONO"), ("LAGO", "LOBO"), ("NUBE", "NUEZ")),
    (("AMOR", "AROM"), ("PERO", "PERRO"), ("COSA", "CASO"), ("PASO", "PESO"),
     ("CARA", "CAVA"), ("RAMA", "RANA"), ("PATA", "PALA"), ("TAPA", "PAPA"),
     ("M", "N"), ("Q", "O"), ("6", "9"), ("B", "8")),
    (("8888", "88B8"), ("OOOO", "OO0O"), ("MMMM", "MMNM"), ("5555", "55S5"),
     ("9999", "9969"), ("AAAA", "AA4A"), ("EEEE", "EE3E"), ("LLLL", "LL1L"),
     ("CAMA", "CANA"), ("PESO", "BESO"), ("VELA", "TELA"), ("TORO", "CORO")),
)

_GREEN_BGR = "60E840"
_RED_BGR = "4848FF"
_CYAN_BGR = "FFE060"
_GRAY_BGR = "666678"
_LETTERS = ("A", "B", "C", "D")


@dataclass(frozen=True)
class Ctx:
    pal: Palette
    shape: int
    cols: int
    rows: int
    cell: int
    hex_layout: bool
    hue_off: int
    hue_jit: float
    spec: VideoSpec
    avail: float
    lead: float = 0.0


@lru_cache(maxsize=8)
def _load_json(path: Path) -> tuple:
    return tuple(json.loads(path.read_text("utf-8")))


def load_riddles() -> list:
    return list(_load_json(RIDDLES_PATH))


def load_words() -> list:
    return list(_load_json(WORDS_PATH))


def load_intruders() -> list:
    return list(_load_json(INTRUDER_PATH))


def load_trivia() -> list:
    return list(_load_json(TRIVIA_PATH))


def load_myths() -> list:
    return list(_load_json(MYTHS_PATH))


def _bgr(rgb) -> str:
    r, g, b = (round(max(0.0, min(1.0, c)) * 255) for c in rgb)
    return f"{b:02X}{g:02X}{r:02X}"


# --------------------------------------------------------------------------- planificacion adaptativa (corto y largo)
def _plan(rng, mode: str, avail: float) -> list:
    """[(tipo, inicio, duracion, busqueda, reveal)] que llena exactamente `avail` segundos."""
    if mode == "mix":
        pool = list(TYPES)
        # En modo corto (~22-35s): 2 o 3 retos; en modo largo (~55-65s): 5 o 6 retos
        k_choices = (2, 3) if avail < 36.0 else (3, 4) if avail < 46.0 else (5, 6)
        chosen = None
        for _ in range(300):
            k = rng.choice(k_choices)
            cand = rng.sample(pool, k)
            ratio = avail / sum(TYPES[t].base_len for t in cand)
            if 0.78 <= ratio <= 1.38:
                chosen = cand
                break
        types = chosen or rng.sample(pool, k_choices[0])
    else:
        n = max(1, round(avail / TYPES[mode].base_len))
        if avail < 36.0:
            n = max(1, min(3, n))
        types = [mode] * n

    f = avail / sum(TYPES[t].base_len for t in types)
    plan, t = [], 0.0
    for ty in types:
        length = TYPES[ty].base_len * f
        rev = min(TYPES[ty].reveal, max(2.2, length * 0.36))
        if length - rev < 4.5:
            rev = max(1.8, length - 4.5)
        plan.append((ty, t, length, length - rev, rev))
        t += length
    return plan


# --------------------------------------------------------------------------- utilidades de narracion y texto
def _voice(rng, i, ty, S, instr, mid_pool=None, reveal="", countdown=True):
    """Narracion agil y con espacio real para voz humana sin aceleracion forzada."""
    text = f"{T.SPOKEN_LABEL[ty]} {T.NUMS[i]}. {instr}" if instr else f"{T.SPOKEN_LABEL[ty]} {T.NUMS[i]}."
    v = [(0.20, text)]
    end_first = 0.20 + 0.42 * len(text.split()) + 0.35
    if mid_pool and S >= 8.0 and end_first + 1.5 <= S - 3.0:
        v.append((max(3.6, end_first), rng.choice(mid_pool)))
    if countdown and S >= 6.8 and end_first <= S - 3.1:
        v.append((S - 3.0, "Tres, dos, uno."))
    if reveal:
        v.append((S + 0.20, reveal))
    return tuple(v)


def _first(i, ty, instr):
    return [(0.20, f"{T.SPOKEN_LABEL[ty]} {T.NUMS[i]}. {instr}" if instr else f"{T.SPOKEN_LABEL[ty]} {T.NUMS[i]}.")]


def _speech_end(voice) -> float:
    t, text = voice[-1]
    return t + 0.44 * len(text.split())


def _big(text: str, max_px: int = 150) -> int:
    longest = max(len(line) for line in text.split("\\N"))
    return int(min(max_px, 920 / (0.58 * max(longest, 1))))


def _card_big(text: str, max_size: int = 155) -> int:
    return int(min(max_size, 880 / (0.44 * max(len(text), 1))))


def _fit_line(t: str) -> tuple:
    lines = textwrap.wrap(t, 36) if len(t) > 46 else [t]
    return "\\N".join(lines), int(max(34, min(48, 920 / (0.62 * max(len(x) for x in lines)))))


def _wrap_card(text: str, max_h: int = 380, sizes=((20, 84), (24, 74), (28, 64), (32, 56), (38, 48))) -> tuple:
    for width, size in sizes:
        lines = textwrap.wrap(text, width)
        if len(lines) * size * 1.22 <= max_h:
            return "\\N".join(lines), size
    return "\\N".join(lines), sizes[-1][1]


def _caption(text: str, S: float, length: float, rcap: str, accent: str, t0: float = 0.0) -> tuple:
    q, qs = _fit_line(text)
    items = [(t0, S, q, qs, "", CAPTION_Y)]
    if rcap:
        r, rs = _fit_line(rcap)
        items.append((S, length - 0.08, r, rs, accent, CAPTION_Y))
    return tuple(items)


def _pick(rng, pool, seen: list):
    fresh = [x for x in pool if x not in seen] or list(pool)
    x = rng.choice(fresh)
    seen.append(x)
    return x


def _debate(rng, a, ans: str, trap, q_end: float, trap_screen=None) -> tuple:
    S = a["S"]
    voice = []
    if q_end + 0.45 <= S - 2.0:
        voice.append((S - 2.0, copy_es.make_debate_pre(rng)))
    budget = max(5, int((a["length"] - S - 0.35) * 1.12 / 0.40))
    voice.append((S + 0.20, copy_es.make_debate(rng, ans, trap, budget)))
    text, size = _fit_line(copy_es.make_debate_screen(rng, trap_screen or trap))
    return voice, (S + 0.20, a["length"] - 0.08, text, size, a["accent"], CAPTION_Y)


# --------------------------------------------------------------------------- 1. NUEVAS CATEGORIAS VIRALES
def _wordfill(rng, ctx, a, st):
    """Completa la palabra, refran popular, anagrama o palabra multiple."""
    S, i, end = a["S"], a["i"], a["length"] - 0.08
    pool = load_words()
    # Variar sub-tipos y categorias dentro del mismo video
    seen = st.setdefault("words", [])
    seen_kinds = st.setdefault("word_kinds", [])
    seen_cats = st.setdefault("word_cats", [])
    cands = [k for k, row in enumerate(pool)
             if k not in seen and row["kind"] not in seen_kinds and row["cat"] not in seen_cats]
    if not cands:
        cands = [k for k, row in enumerate(pool) if k not in seen and row["cat"] not in seen_cats]
    if not cands:
        cands = [k for k in range(len(pool)) if k not in seen] or list(range(len(pool)))
    idx = rng.choice(cands)
    seen.append(idx)
    w = pool[idx]
    seen_kinds.append(w["kind"])
    seen_cats.append(w["cat"])
    kind, cat, shown, ans, hint = w["kind"], w["cat"], w["shown"], w["answer"], w["hint"]

    if kind == "refran":
        top_label = "COMPLETA EL REFRÁN"
        instr = f"Completa el refrán: {shown}"
        w_shown, s_shown = _wrap_card(shown, max_h=240, sizes=((18, 86), (22, 74), (26, 64), (32, 54)))
        w_ans, s_ans = _wrap_card(ans.upper(), max_h=240, sizes=((18, 84), (22, 72), (28, 60)))
        rev_voice = f"{ans}. ¿Lo sabías?"
        rcap = "¡REFRÁN COMPLETO!"
    elif kind == "anagrama":
        top_label = f"{cat}"
        instr = f"Ordena las letras. Pista: {hint}."
        w_shown, s_shown = shown, _card_big(shown, 120)
        w_ans, s_ans = ans, _card_big(ans, 130)
        rev_voice = f"Era {ans.lower()}. ¿La ordenaste?"
        rcap = f"ERA {ans}"
    elif kind == "multiple":
        top_label = "¿QUÉ PALABRA VES PRIMERO?"
        instr = "Completa esta palabra en tu mente."
        w_shown, s_shown = shown, _card_big(shown, 145)
        w_ans, s_ans = _wrap_card(ans, max_h=220, sizes=((16, 86), (22, 68)))
        rev_voice = f"Podía ser {ans.replace('·', 'o').lower()}. ¿Cuál pensaste?"
        rcap = "¿CUÁL VISTE PRIMERO?"
    else:  # huecos
        top_label = f"COMPLETA · {cat}"
        instr = f"Completa la palabra. {cat.capitalize()}: {hint}."
        w_shown, s_shown = shown, _card_big(shown, 118)
        w_ans, s_ans = ans, _card_big(ans, 128)
        rev_voice = f"Era {ans.lower()}. ¿La completaste?"
        rcap = f"ERA {ans}"

    q_chip, q_sz = _fit_line(top_label)
    r_chip, r_sz = _fit_line(rcap)
    hint_txt, hint_sz = _fit_line(f"Pista: {hint}" if kind != "multiple" else hint)
    items = (
        (0.0, S, q_chip, q_sz, "", CAPTION_Y),
        (0.0, S, w_shown, s_shown, "", 745),
        (0.0, S, hint_txt, min(46, hint_sz), _CYAN_BGR, 925),
        (S, end, r_chip, r_sz, a["accent"], CAPTION_Y),
        (S, end, w_ans, s_ans, a["accent"], 795),
    )
    voice = _voice(rng, i, "wordfill", S, instr, T.WORD_MID, rev_voice)
    return dict(sym=idx, kind=4, q=TEXT_CARD, p=(rng.random(), rng.random()), items=items,
                question=f"{top_label}: {shown}", answer=ans, voice=voice)


def _intruder(rng, ctx, a, st):
    """¿Cual sobra? 4 opciones, 1 intruso con explicacion corta."""
    S, i, end = a["S"], a["i"], a["length"] - 0.08
    pool = load_intruders()
    idx = _pick(rng, range(len(pool)), st.setdefault("intruders", []))
    row = pool[idx]
    opts, odd, why = row["opts"], row["odd"], row["why"]
    ans_word = opts[odd]
    letter = _LETTERS[odd]

    q_chip, q_sz = _fit_line("¿CUÁL DE ESTOS SOBRA?")
    r_chip, r_sz = _fit_line(f"SOBRA LA {letter}")
    ys = (595, 725, 855, 985)
    items = [(0.0, S, q_chip, q_sz, "", CAPTION_Y)]
    for k, opt in enumerate(opts):
        txt = f"{_LETTERS[k]})  {opt}"
        items.append((0.0, S, txt, min(68, _big(txt, 68)), "", ys[k]))
    w_why, s_why = _wrap_card(why, max_h=200, sizes=((24, 52), (30, 46), (36, 40)))
    items += [
        (S, end, r_chip, r_sz, a["accent"], CAPTION_Y),
        (S, end, f"{letter})  {ans_word.upper()}", min(98, _big(f"{letter})  {ans_word}", 98)), a["accent"], 700),
        (S, end, w_why, s_why, "", 885),
    ]
    instr = f"¿Cuál sobra? {', '.join(opts[:-1])} o {opts[-1]}."
    full_rev = f"Sobra {ans_word}. {why}"
    rev_voice = full_rev if len(full_rev) <= int((a["length"] - S - 0.25) * 14) else f"Sobra {ans_word}."
    voice = _voice(rng, i, "intruder", S, instr, None, rev_voice)
    return dict(sym=idx, kind=4, q=TEXT_CARD, p=(rng.random(), rng.random()), items=tuple(items),
                question=f"¿Cuál sobra? {', '.join(opts)}", answer=f"{ans_word} ({why.rstrip('.')})", voice=voice)


def _trivia(rng, ctx, a, st):
    """Cultura general rapida con 3 opciones A, B, C."""
    S, i, end = a["S"], a["i"], a["length"] - 0.08
    pool = load_trivia()
    idx = _pick(rng, range(len(pool)), st.setdefault("trivia", []))
    row = pool[idx]
    cat, q, opts, ans_i, fact = row["cat"], row["q"], row["opts"], row["ans"], row["fact"]
    letter, ans_txt = _LETTERS[ans_i], opts[ans_i]

    q_chip, q_sz = _fit_line(f"TRIVIA · {cat}")
    r_chip, r_sz = _fit_line(f"CORRECTA: {letter}")
    wq, qs = _wrap_card(q, max_h=230, sizes=((22, 62), (28, 54), (34, 48)))
    w_fact, s_fact = _wrap_card(fact, max_h=190, sizes=((26, 48), (32, 42), (38, 38)))
    items = [
        (0.0, S, q_chip, q_sz, "", CAPTION_Y),
        (0.0, S, wq, qs, "", 625),
        (0.0, S, f"A)  {opts[0]}", 52, _CYAN_BGR, 815),
        (0.0, S, f"B)  {opts[1]}", 52, _CYAN_BGR, 905),
        (0.0, S, f"C)  {opts[2]}", 52, _CYAN_BGR, 995),
        (S, end, r_chip, r_sz, a["accent"], CAPTION_Y),
        (S, end, f"{letter})  {ans_txt.upper()}", min(90, _big(f"{letter})  {ans_txt}", 90)), a["accent"], 700),
        (S, end, w_fact, s_fact, "", 885),
    ]
    full_rev = f"{letter}: {ans_txt}. {fact}"
    rev_voice = full_rev if len(full_rev) <= int((a["length"] - S - 0.25) * 14) else f"Correcta: {letter}, {ans_txt}."
    voice = _voice(rng, i, "trivia", S, q, None, rev_voice)
    return dict(sym=idx, kind=4, q=TEXT_CARD, p=(rng.random(), rng.random()), items=tuple(items),
                question=q, answer=f"{letter}) {ans_txt}", voice=voice)


def _myth(rng, ctx, a, st):
    """Verdadero o Falso sobre mitos curiosos y ciencia cotidiana."""
    S, i, end = a["S"], a["i"], a["length"] - 0.08
    pool = load_myths()
    idx = _pick(rng, range(len(pool)), st.setdefault("myths", []))
    row = pool[idx]
    q, is_true, why = row["q"], row["is_true"], row["why"]
    verdict = "VERDADERO" if is_true else "FALSO"
    v_bgr = _GREEN_BGR if is_true else _RED_BGR

    q_chip, q_sz = _fit_line("¿VERDADERO O FALSO?")
    r_chip, r_sz = _fit_line(f"ERA {verdict}")
    wq, qs = _wrap_card(q, max_h=280, sizes=((20, 68), (24, 60), (30, 52), (34, 46)))
    w_why, s_why = _wrap_card(why, max_h=200, sizes=((24, 52), (30, 46), (36, 40)))
    items = (
        (0.0, S, q_chip, q_sz, "", CAPTION_Y),
        (0.0, S, wq, qs, "", 715),
        (0.0, S, "VERDADERO   ·   FALSO", 54, a["accent"], 985),
        (S, end, r_chip, r_sz, a["accent"], CAPTION_Y),
        (S, end, verdict, 118, v_bgr, 690),
        (S, end, w_why, s_why, "", 885),
    )
    full_rev = f"{verdict.capitalize()}. {why}"
    rev_voice = full_rev if len(full_rev) <= int((a["length"] - S - 0.25) * 14) else f"Era {verdict.lower()}."
    voice = _voice(rng, i, "myth", S, q, None, rev_voice)
    return dict(sym=idx, kind=4, q=TEXT_CARD, p=(rng.random(), rng.random()), items=items,
                question=f"¿Verdadero o falso? {q}", answer=f"{verdict.capitalize()}: {why.rstrip('.')}", voice=voice)


def _wordodd(rng, ctx, a, st):
    """Grilla nitida de palabras o caracteres reales con 1 diferente (reemplaza anomalia/digitos 7-seg)."""
    S, i, prog, end = a["S"], a["i"], a["prog"], a["length"] - 0.08
    tier = 0 if prog < 0.34 else 1 if prog < 0.67 else 2
    pair = _pick(rng, WORDODD_TIERS[tier], st.setdefault("pairs", []))
    base, odd = (pair[1], pair[0]) if rng.random() < 0.5 else pair

    single = len(base) == 1
    rows, cols = (5, 6) if single else (5, 4)
    tr, tc = rng.randrange(rows), rng.randrange(cols)
    if (tr, tc) == st.get("prev_cell"):
        tr = (tr + 1) % rows
    st["prev_cell"] = (tr, tc)

    sep = "   " if single else "  "
    search_lines, reveal_lines = [], []
    for r in range(rows):
        s_row, r_row = [], []
        for c in range(cols):
            val = odd if (r, c) == (tr, tc) else base
            s_row.append(val)
            if (r, c) == (tr, tc):
                r_row.append(r"{\c&H" + a["accent"] + r"&}" + val + r"{\c&H" + _GRAY_BGR + r"&}")
            else:
                r_row.append(val)
        search_lines.append(sep.join(s_row))
        reveal_lines.append(r"{\c&H" + _GRAY_BGR + r"&}" + sep.join(r_row))

    grid_s = "\\N".join(search_lines)
    grid_r = "\\N".join(reveal_lines)
    fsize = 82 if single else 56
    q_chip, q_sz = _fit_line(f"ENCUENTRA LA DISTINTA" if not single else "ENCUENTRA EL DISTINTO")
    r_chip, r_sz = _fit_line(f"FILA {tr + 1} · COLUMNA {tc + 1} ({odd})")
    items = (
        (0.0, S, q_chip, q_sz, "", CAPTION_Y),
        (0.0, S, grid_s, fsize, "", 795),
        (S, end, r_chip, r_sz, a["accent"], CAPTION_Y),
        (S, end, grid_r, fsize, "", 795),
    )
    instr = "Encuentra la palabra distinta." if not single else "Encuentra el símbolo distinto."
    rev_voice = f"Estaba en la fila {T.num_es(tr + 1)}, columna {T.num_es(tc + 1)}: {odd}."
    voice = _voice(rng, i, "wordodd", S, instr, T.MID, rev_voice)
    return dict(kind=4, q=TEXT_CARD, target=(tc, tr), grid=(cols, rows, 0, 0), p=(rng.random(), rng.random()),
                items=items, question=instr,
                answer=f"fila {tr + 1}, columna {tc + 1}: {odd} entre {base}", voice=voice)


# --------------------------------------------------------------------------- 2. CATEGORIAS GANADORAS CONSERVADAS
def _stroop(rng, ctx, a, st):
    """Efecto Stroop (ARREGLADO: primera palabra desde t0=0.0 para portada llena e impacto inmediato)."""
    S, i = a["S"], a["i"]
    nw = max(3, min(5, int((S - 0.5) / 1.15)))
    step = S / nw
    inks, items = [], []
    last = None
    for j in range(nw):
        word = rng.choice(T.STROOP_COLORS)
        ink = rng.choice([c for c in T.STROOP_COLORS if c[0] != word[0] and c[0] != last])
        last = ink[0]
        inks.append(ink[0])
        t0 = j * step
        items.append((t0, t0 + step * 0.94, word[0].upper(), 158, ink[1], 795))
    answer = ", ".join(inks)
    rows = ["  ".join(c.upper() for c in inks[k:k + 2]) for k in range(0, len(inks), 2)]
    q_chip, q_sz = _fit_line("DI EL COLOR DE LA TINTA")
    r_chip, r_sz = _fit_line("COLORES CORRECTOS")
    items.insert(0, (0.0, S, q_chip, q_sz, "", CAPTION_Y))
    items.append((S, a["length"] - 0.08, r_chip, r_sz, a["accent"], CAPTION_Y))
    items.append((S, a["length"] - 0.08, "\\N".join(["TINTAS", *rows]), 76, "", 795))
    instr = "Di el color de la tinta, no la palabra."
    voice = _first(i, "stroop", instr) + [(S + 0.20, answer.capitalize() + ".")]
    return dict(p=(rng.random(), rng.random()), items=tuple(items), question=instr, answer=answer,
                voice=tuple(voice), kind=1, q=TEXT_CARD)


# --- calculo (jerarquia de operaciones)
_MATH_ROWS = {3: ((650, 795, 940), 118, (0.0, 1.0, 2.5)),
              4: ((600, 730, 860, 990), 102, (0.0, 0.9, 2.0, 3.1))}
_MATH_RULES = {"mul": ("PRIMERO SE MULTIPLICA", "SUMAR PRIMERO DA MAL: {}"),
               "par": ("PRIMERO EL PARÉNTESIS", "SIN PARÉNTESIS DA MAL: {}"),
               "two": ("PRIMERO MULTIPLICACIONES", "SIN JERARQUÍA DA MAL: {}"),
               "mix": ("PRIMERO ×, LUEGO + Y -", "SIN JERARQUÍA DA MAL: {}")}
_MATH_ASK = ("Resuelve la operación sin calculadora.", "¿Cuánto da esta operación?", "Calcula antes del cero.")


def _gen_math(rng, level: int):
    w = T.num_es
    for _ in range(500):
        if level == 0:
            a, b, c = rng.randint(2, 18), rng.randint(2, 9), rng.randint(2, 9)
            rule, text, wrong = "mul", f"{a} + {b} × {c}", (a + b) * c
            steps = (f"{a} + {b * c}", a + b * c)
            how = f"Primero {w(b)} por {w(c)}, {w(b * c)}. Más {w(a)}"
        elif level == 1:
            if rng.random() < 0.5:
                a, b, c = rng.randint(2, 14), rng.randint(2, 14), rng.randint(2, 9)
                rule, text, wrong = "par", f"({a} + {b}) × {c}", a + b * c
                steps = (f"{a + b} × {c}", (a + b) * c)
                how = f"Primero el paréntesis: {w(a + b)}. Por {w(c)}"
            else:
                a, b, c, d = (rng.randint(2, 9) for _ in range(4))
                rule, text, wrong = "two", f"{a} × {b} - {c} × {d}", (a * b - c) * d
                steps = (f"{a * b} - {c * d}", a * b - c * d)
                how = f"Multiplicaciones: {w(a * b)} menos {w(c * d)}"
        else:
            a, b, c, d = rng.randint(5, 28), rng.randint(2, 9), rng.randint(2, 9), rng.randint(2, 12)
            rule = "mix"
            if rng.random() < 0.5:
                text, wrong = f"{a} + {b} × {c} - {d}", (a + b) * c - d
                x, y = b, c
                steps = (f"{a} + {b * c} - {d}", f"{a + b * c} - {d}", a + b * c - d)
            else:
                if a <= b:
                    continue
                text, wrong = f"{a} - {b} + {c} × {d}", (a - b + c) * d
                x, y = c, d
                steps = (f"{a} - {b} + {c * d}", f"{a - b} + {c * d}", a - b + c * d)
            how = f"Primero {w(x)} por {w(y)}, {w(x * y)}. Luego en orden"
        value = steps[-1]
        if 0 < value < 1000 and wrong != value and wrong > 0:
            return text, value, wrong, rule, tuple(str(s) for s in steps), f"{how}: {w(value)}."
    raise RuntimeError("no se pudo generar una operacion")


def _math(rng, ctx, a, st):
    S, i, prog, end = a["S"], a["i"], a["prog"], a["length"] - 0.08
    level = 0 if prog < 0.34 else 1 if prog < 0.67 else 2
    text, value, wrong, rule, steps, how = _gen_math(rng, level)
    q = f"{text} = ?"
    voice = _first(i, "math", rng.choice(_MATH_ASK))
    if _speech_end(voice) + 0.4 <= S - 2.0:
        voice.append((S - 2.0, copy_es.make_debate_pre(rng)))
    ask = rng.choice(("¿Te salió igual?", "¿Caíste en la trampa?"))
    budget = max(8, int((a["length"] - S - 0.3) * 1.15 / 0.38))
    voice.append((S + 0.20, f"{how} {ask}" if len(f"{how} {ask}".split()) <= budget else how))

    lines = (text, *(f"= {s}" for s in steps))
    ys, cap, delays = _MATH_ROWS[len(lines)]
    size = min(cap, _big(text, cap))
    q_chip, q_sz = _fit_line("JERARQUÍA DE OPERACIONES")
    items = [(0.0, S, q_chip, q_sz, "", CAPTION_Y), (0.0, S, q, _card_big(q), "", 795)]
    items += [(S + d, end, line, size, a["accent"] if k == len(lines) - 1 else "", y)
              for k, (line, y, d) in enumerate(zip(lines, ys, delays))]
    why = _MATH_RULES[rule]
    mid_rev = S + (end - S) * 0.52
    for t0, t1, chip in ((S, mid_rev, why[0]), (mid_rev, end, why[1].format(wrong))):
        items.append((t0, t1, *_fit_line(chip), a["accent"], CAPTION_Y))
    return dict(p=(rng.random(), rng.random()), items=tuple(items), question=f"¿Cuánto es {text}?",
                answer=f"{text} = {value} (trampa: {wrong})", voice=tuple(voice), kind=2, q=TEXT_CARD)


# --- secuencia
_PRIMES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41)


def _terms(first, step, n=6):
    seq = [first]
    for j in range(n - 1):
        seq.append(step(seq[-1], j))
    return seq


def _sq_arith_up(rng):
    a, d = rng.randint(1, 30), rng.randint(2, 12)
    return [a + d * j for j in range(6)], f"Suma {T.num_es(d)}."


def _sq_arith_down(rng):
    a, d = rng.randint(40, 99), rng.randint(3, 12)
    return [a - d * j for j in range(6)], f"Resta {T.num_es(d)}."


def _sq_arith_big(rng):
    a, d = rng.randint(50, 200), rng.choice((15, 20, 25, 30, 35, 40, 45))
    return [a + d * j for j in range(6)], f"Suma {T.num_es(d)}."


def _sq_squares(rng):
    s = rng.randint(1, 8)
    return [(s + j) ** 2 for j in range(6)], "Son cuadrados."


def _sq_double(rng):
    a = rng.randint(1, 9)
    return [a * 2 ** j for j in range(6)], "Multiplica por dos."


def _sq_geom3(rng):
    a = rng.randint(1, 4)
    return [a * 3 ** j for j in range(6)], "Multiplica por tres."


def _sq_tri(rng):
    s = rng.randint(1, 6)
    return [(s + j) * (s + j + 1) // 2 for j in range(6)], "Números triangulares."


def _sq_alt(rng):
    a, u, v = rng.randint(1, 20), rng.randint(3, 9), rng.randint(1, 2)
    return _terms(a, lambda x, j: x + (u if j % 2 == 0 else -v)), f"Suma {T.num_es(u)}, resta {T.num_es(v)}."


def _sq_diffinc(rng):
    a, d0, k = rng.randint(1, 10), rng.randint(1, 4), rng.randint(1, 3)
    return _terms(a, lambda x, j: x + d0 + k * j), f"Cada vez suma {T.num_es(k)} más."


def _sq_sqpm(rng):
    s, sign = rng.randint(2, 8), rng.choice((1, -1))
    return [(s + j) ** 2 + sign for j in range(6)], "Cuadrados más uno." if sign > 0 else "Cuadrados menos uno."


def _sq_fib(rng):
    a, b = rng.randint(1, 9), rng.randint(1, 9)
    seq = [a, b]
    for _ in range(4):
        seq.append(seq[-1] + seq[-2])
    return seq, "Suma los dos anteriores."


def _sq_muladd(rng):
    m, k = rng.choice(((2, 1), (2, -1), (2, 2), (2, 3), (3, 1), (3, -1), (3, -2)))
    a = rng.randint(1, 4)
    verb = f"suma {T.num_es(k)}" if k > 0 else f"resta {T.num_es(-k)}"
    return _terms(a, lambda x, j: m * x + k), f"Por {T.num_es(m)} y {verb}."


def _sq_cubes(rng):
    s = rng.randint(1, 5)
    return [(s + j) ** 3 for j in range(6)], "Son cubos."


def _sq_interleave(rng):
    a, p, b, q = rng.randint(1, 9), rng.randint(2, 5), rng.randint(30, 60), rng.randint(2, 6)
    return [a, b, a + p, b - q, a + 2 * p, b - 2 * q], "Dos secuencias alternadas."


def _sq_oblong(rng):
    s = rng.randint(1, 6)
    return [(s + j) * (s + j + 1) for j in range(6)], "Número por el siguiente."


def _sq_primes(rng):
    s = rng.randint(0, 5)
    return list(_PRIMES[s:s + 6]), "Son números primos."


def _sq_pow2plus(rng):
    s, k = rng.randint(1, 3), rng.choice((1, -1))
    return [2 ** (s + j) + k for j in range(6)], "Potencias de dos " + ("más uno." if k > 0 else "menos uno.")


_SEQ_LEVELS = ((_sq_arith_up, _sq_arith_down, _sq_squares, _sq_double),
               (_sq_geom3, _sq_tri, _sq_alt, _sq_diffinc, _sq_sqpm, _sq_arith_big),
               (_sq_fib, _sq_muladd, _sq_cubes, _sq_interleave, _sq_oblong, _sq_primes, _sq_pow2plus))


def _gen_seq(rng, level: int):
    while True:
        seq, rule = rng.choice(_SEQ_LEVELS[level])(rng)
        if len(set(seq)) == 6 and all(0 < x < 5000 for x in seq):
            return seq[:5], seq[5], rule


def _sequence(rng, ctx, a, st):
    S, i, prog, end = a["S"], a["i"], a["prog"], a["length"] - 0.08
    seen = st.setdefault("seen", set())
    for _ in range(12):
        shown, nxt, rule = _gen_seq(rng, 0 if prog < 0.34 else 1 if prog < 0.67 else 2)
        if tuple(shown) not in seen:
            break
    seen.add(tuple(shown))
    seq_txt = ", ".join(map(str, shown))
    q, full = f"{seq_txt}, ?", f"{seq_txt}, {nxt}"
    q_chip, q_sz = _fit_line("¿QUÉ NÚMERO SIGUE?")
    r_chip, r_sz = _fit_line(f"SIGUE EL {nxt}")
    items = (
        (0.0, S, q_chip, q_sz, "", CAPTION_Y),
        (0.0, S, q, _card_big(q), "", 795),
        (S, end, r_chip, r_sz, a["accent"], CAPTION_Y),
        (S, end, full, _card_big(full), a["accent"], 730),
        (S, end, rule.rstrip("."), _card_big(rule.rstrip("."), 62), "", 900),
    )
    voice = _first(i, "sequence", "¿Qué número sigue?") + [(S + 0.20, f"Sigue el {T.num_es(nxt)}. {rule}")]
    return dict(p=(rng.random(), rng.random()), items=items, question=f"¿Qué número sigue? {q}",
                answer=f"{nxt} ({rule.rstrip('.').lower()})", voice=tuple(voice), kind=3, q=TEXT_CARD)


# --- acertijos (adultos y paradojas)
_DAYS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
_PAIRS = (("un bate", "una pelota", "El bate", "la pelota"), ("una raqueta", "una pelota", "La raqueta", "la pelota"),
          ("un libro", "un separador", "El libro", "el separador"), ("una jarra", "un vaso", "La jarra", "el vaso"))


def _rid_age(rng):
    son, diff = rng.randint(3, 14), rng.randint(24, 36)
    return (f"Entre padre e hijo suman {2 * son + diff} años y el padre tiene {diff} más. ¿Cuántos años tiene el hijo?",
            f"{T.num_es(son).capitalize()} años.", None)


def _rid_bat(rng):
    cents = rng.choice((5, 10, 15, 20, 25))
    a, b, A, bb = rng.choice(_PAIRS)
    total = f"{1 + 2 * cents / 100:.2f}".replace(".", ",")
    return (f"{a.capitalize()} y {b} cuestan {total} dólares. {A} cuesta 1 dólar más que {bb}. ¿Cuánto vale {bb}?",
            f"{cents} centavos.", f"{2 * cents} centavos")


def _rid_machines(rng):
    n = rng.choice((3, 4, 6, 7, 8, 9))
    return (f"{T.num_es(n).capitalize()} máquinas hacen {T.num_es(n)} piezas en {T.num_es(n)} minutos. "
            f"¿Cuánto tardan 100 máquinas en hacer 100 piezas?", f"{T.num_es(n).capitalize()} minutos.", "100 minutos")


def _rid_lily(rng):
    d = rng.randint(20, 60)
    return (f"Un nenúfar duplica su tamaño cada día y cubre un lago en {d} días. ¿Cuándo cubre la mitad?",
            f"El día {d - 1}.", f"el día {d // 2}")


def _rid_bells(rng):
    k = rng.choice((1, 2, 3))
    n, m = rng.choice(((3, 6), (3, 9), (3, 12), (4, 8), (4, 12), (5, 10), (6, 12)))
    t = k * (n - 1)
    return (f"Un reloj da {n} campanadas en {t} segundos. ¿Cuánto tarda en dar {m}?", f"{k * (m - 1)} segundos.",
            f"{t * m // n} segundos")


def _rid_cats(rng):
    c, b = rng.choice((2, 3, 4, 5)), rng.choice((50, 60, 80, 100))
    return (f"Si {T.num_es(c)} gatos cazan {T.num_es(c)} ratones en {T.num_es(c)} minutos, ¿cuántos gatos cazan {b} "
            f"ratones en {b} minutos?", f"{T.num_es(c).capitalize()} gatos.", f"{b} gatos")


def _rid_coins(rng):
    x, y = rng.choice(((20, 10), (50, 20), (50, 10), (20, 5), (10, 5), (50, 5), (5, 2), (10, 2), (20, 2)))
    return (f"Dos monedas suman {x + y} centavos y una no es de {y} centavos. ¿Cuáles son?",
            f"Una de {x} y una de {y}.", "imposible")


def _rid_digits(rng):
    hi, lo = rng.randint(3, 9), rng.randint(1, 2)
    return (f"Soy un número de dos cifras: suman {hi + lo} y, si las invierto, el número baja {9 * (hi - lo)}. ¿Cuál soy?",
            f"{10 * hi + lo}.", None)


def _rid_piles(rng):
    d, t = rng.choice((10, 20, 30, 40)), rng.choice((60, 80, 100, 120))
    return (f"Reparto {t} monedas en dos montones y uno tiene {d} más que el otro. ¿Cuántas tiene el mayor?",
            f"{(t + d) // 2}.", f"{t // 2 + d}")


def _rid_days(rng):
    k = rng.randrange(7)
    return (f"Si anteayer fue {_DAYS[k]}, ¿qué día será pasado mañana?", f"{_DAYS[(k + 4) % 7].capitalize()}.", None)


def _rid_half(rng):
    a, b = rng.choice((10, 12, 14, 15, 18, 20, 24, 30, 40)), rng.randint(5, 20)
    half = f"{a / 2 + b:g}".replace(".", ",")
    return (f"¿Cuánto es {a} dividido entre un medio, más {b}?", f"{2 * a + b}.", half)


_RIDDLE_FAMILIES = (_rid_age, _rid_bat, _rid_machines, _rid_lily, _rid_bells, _rid_cats, _rid_coins, _rid_digits,
                    _rid_piles, _rid_days, _rid_half)

RIDDLE_Y = 845
RIDDLE_ANSWER_Y = 795


def _riddle_layout(q: str) -> tuple:
    for width, size in ((22, 86), (24, 78), (28, 68), (32, 60), (36, 54)):
        lines = textwrap.wrap(q, width)
        if len(lines) * size * 1.2 <= 360:
            break
    return "\\N".join(lines), size


def _riddle(rng, ctx, a, st):
    S, i = a["S"], a["i"]
    riddles = load_riddles()
    if rng.random() < 0.25:
        fam = _pick(rng, _RIDDLE_FAMILIES, st.setdefault("fam", []))
        (q, ans, trap), idx = fam(rng), -1
    else:
        idx = _pick(rng, range(len(riddles)), st.setdefault("riddles", []))
        q, ans, trap = riddles[idx]["q"], riddles[idx]["a"], riddles[idx].get("t")
    wq, qsize = _riddle_layout(q)
    wa, asize = _riddle_layout(ans)
    first = [(0.20, f"{T.SPOKEN_LABEL['riddle']} {T.NUMS[i]}. {q}")]
    dvoice, chip = _debate(rng, a, ans, trap, _speech_end(first))
    q_chip, q_sz = _fit_line("PIENSA ANTES DE RESPONDER")
    items = (
        (0.0, S, q_chip, q_sz, "", CAPTION_Y),
        (0.0, S, wq, qsize, "", RIDDLE_Y),
        (S, a["length"] - 0.08, "RESPUESTA\\N" + wa, asize, a["accent"], RIDDLE_ANSWER_Y),
        chip,
    )
    return dict(sym=idx, p=(rng.random(), rng.random()), items=items, question=q, answer=ans,
                voice=tuple(first + dvoice), kind=0, q=TEXT_CARD)


# --- vasos (estrella #1 del canal)
def _cups(rng, ctx, a, st):
    S, prog, i = a["S"], a["prog"], a["i"]
    nc = 3 if prog < 0.5 else 4
    t0, t_end = 1.8, max(3.6, S - 2.0)
    dur0 = 0.56 - 0.20 * prog
    swaps, t, last = [], t0, None
    while len(swaps) < 36:
        dur = max(0.24, dur0 * (1.0 - 0.3 * min(1.0, (t - t0) / max(t_end - t0, 1.0))) * rng.uniform(0.92, 1.08))
        if t + dur > t_end:
            break
        pair = tuple(rng.sample(range(nc), 2))
        if set(pair) == last:
            continue
        swaps.append((t, dur, pair[0], pair[1]))
        last = set(pair)
        t += dur + 0.04
    ball = rng.randrange(nc)
    slot = ball
    for _, _, x, y in swaps:
        slot = y if slot == x else x if slot == y else slot
    pa = np.zeros((SWARM_MAX, 4), "f4")
    for k, sw in enumerate(swaps):
        pa[k] = sw
    voice = [(0.20, f"{T.SPOKEN_LABEL['cups']} {T.NUMS[i]}. Sigue la bola.")]
    if S >= 8.2:
        voice.append((4.0, rng.choice(T.CUPS_MID)))
    voice += [(S - 1.5, "¿Dónde quedó?"),
              (S + 0.20, f"Estaba en el {T.num_es(slot + 1)}. " + ("¿Cuántos acertaste?" if a["last"] else "¿La seguiste?"))]
    return dict(n=len(swaps), q=(float(nc), float(ball)), arrays={"u_pa": pa.tobytes()}, p=(S - 1.9, rng.random()),
                question="¿En qué vaso quedó la bola?", rcap=f"ESTABA EN EL {slot + 1}",
                answer=f"vaso {slot + 1} de {nc} ({len(swaps)} cambios)", voice=tuple(voice))


# --- Simon musical
def _simon(rng, ctx, a, st):
    S, prog, i = a["S"], a["prog"], a["i"]
    period, t0 = 0.74 - 0.12 * prog, 1.0
    L = max(3, min(3 + round(3 * prog), int((S - 2.6 - t0) / period)))
    seq = [rng.randrange(4)]
    while len(seq) < L:
        x = rng.randrange(4)
        if x != seq[-1] or rng.random() < 0.25:
            seq.append(x)
    asked = rng.randint(2, L)
    pad = seq[asked - 1] + 1
    pa = np.zeros((SWARM_MAX, 4), "f4")
    for k, x in enumerate(seq):
        pa[k, 0] = x
    ordinal = T.ORDINALS[asked - 1]
    question = f"¿Qué número fue el {ordinal}?"
    voice = _first(i, "simon", "Memoriza el orden.") + [
        (S - 2.2, question),
        (S + 0.20, f"Fue el {T.num_es(pad)}. " + ("¿Cuántos acertaste?" if a["last"] else "¿Lo recordaste?")),
    ]
    return dict(n=L, q=(period, t0), arrays={"u_pa": pa.tobytes()}, p=(float(asked), rng.random()), question=question,
                rcap=f"FUE EL {pad}", answer=f"secuencia {'-'.join(str(x + 1) for x in seq)}; el {ordinal} fue el {pad}",
                voice=tuple(voice))


# --- sincronizacion (pausa exacta)
def _sync(rng, ctx, a, st):
    gr, S = T.g(ctx.shape), a["S"]
    rt_hit = rng.uniform(max(1.5, S - 4.0), S - 0.9)
    hit = round((a["start"] + rt_hit) * ctx.spec.fps) / ctx.spec.fps
    digit = int(S - (hit - a["start"])) + 1
    instr = f"Pausa cuando {gr['el']} {gr['noun']} encaje."
    reveal = f"Encajó en el {T.NUMS[min(len(T.NUMS) - 1, max(0, digit - 1))]}. " + (
        "¿Cuántas acertaste?" if a["last"] else "¿Pausaste a tiempo?")
    return dict(p=(rng.random(), rng.random()), hit=hit, question=instr, rcap=f"ENCAJÓ EN EL {digit}",
                answer=f"encaja cuando el contador marca {digit} (segundo {hit:.2f} del video)",
                voice=_voice(rng, a["i"], "sync", S, instr, T.SYNC_MID, reveal))


# --- ilusiones opticas (8 nitidas)
def _illusion(rng, ctx, a, st):
    iid = _pick(rng, range(len(ILLUSIONS)), st.setdefault("ill", []))
    instr_pool, mid_pool, rev_pool = T.ILL_TEXT[iid]
    instr, reveal = rng.choice(instr_pool), rng.choice(rev_pool)
    return dict(kind=iid, p=(rng.random(), rng.random()), question=instr, rcap=reveal.upper(),
                answer=f"{T.ILL_NAME[iid]}: {reveal}",
                voice=_voice(rng, a["i"], "illusion", a["S"], instr, mid_pool, reveal))


_BUILDERS = {
    "wordfill": _wordfill, "intruder": _intruder, "trivia": _trivia, "myth": _myth, "wordodd": _wordodd,
    "riddle": _riddle, "math": _math, "sequence": _sequence, "stroop": _stroop,
    "cups": _cups, "simon": _simon, "sync": _sync, "illusion": _illusion,
}


def build_acts(rng, mode: str, ctx: Ctx) -> tuple:
    plan = _plan(rng, mode, ctx.avail)
    n = len(plan)
    accent = _bgr(YELLOW)
    state, acts = {}, []
    for i, (ty, t_rel, length, S, _rev) in enumerate(plan):
        prog = i / max(n - 1, 1)
        start = ctx.lead + t_rel
        hue = (ctx.pal.hues[(ctx.hue_off + i) % len(ctx.pal.hues)] + ctx.hue_jit) % 1.0
        meta = dict(i=i, n=n, last=i == n - 1, prog=prog, start=start, length=length, S=S, accent=accent)
        data = _BUILDERS[ty](rng, ctx, meta, state.setdefault(ty, {}))
        rcap = data.pop("rcap", "")
        if ty in CAPTION_TYPES:
            data["items"] = _caption(data["question"], S, length, rcap, accent) + tuple(data.get("items", ()))
        data.setdefault("grid", (ctx.cols, ctx.rows, ctx.cell, int(ctx.hex_layout)))
        data.setdefault("delta", 1.0 - MIN_DELTA_RANGE * prog)
        data.setdefault("hue", hue)
        acts.append(Act(index=i, type=ty, start=start, length=length, search=S, **data))
    return tuple(acts)
