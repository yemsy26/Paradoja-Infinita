"""Pruebas del text spinning: gancho alineado, llamada a seguir, debate y copy unico para Meta."""
import random
import re
from pathlib import Path

import pytest

from paradoja import catalog, copy_es
from paradoja.config import VideoSpec
from paradoja.metadata import MAX_REROLL, build_post, post_hash
from paradoja.scene import MODES, TYPES, build_scene
from paradoja.script_es import build_script
from paradoja.spin import count_variants, expand_all, fill, pick, spin
from paradoja.texts_es import num_es
from paradoja.timeline import Timeline

SPEC = VideoSpec()
FOLLOW = re.compile(r"[Ss]íg|[Ss]igue la cuenta|[Ss]eguir|[Ss]eguirme")


def _make(mode, seed, spec=SPEC):
    sc = build_scene(seed, mode, spec)
    return sc, Timeline(spec, sc)


def _all(pool, **slots):
    return sorted({fill(v, **slots) for t in pool for v in expand_all(t)})


def test_spin_is_deterministic_and_uses_every_option():
    tpl = "{Hola|Buenas}, <n> {retos|pruebas}."
    assert spin(random.Random(3), tpl, n=5) == spin(random.Random(3), tpl, n=5)
    seen = {spin(random.Random(s), tpl, n=5) for s in range(200)}
    assert seen == {f"{a}, 5 {b}." for a in ("Hola", "Buenas") for b in ("retos", "pruebas")}


def test_spin_handles_nesting_slots_and_punctuation():
    assert spin(random.Random(1), "{a|{b|c} d}") in {"a", "b d", "c d"}
    assert fill("Hay <n> y <otro>", n=3) == "Hay 3 y <otro>"
    assert spin(random.Random(1), "{¿Listo?|¿Seguro?}.") in {"¿Listo?", "¿Seguro?"}
    assert spin(random.Random(1), "Hola , mundo !") == "Hola, mundo!"
    assert "{N}" in spin(random.Random(1), "plantilla {N}")
    assert len(expand_all("{a|b} {c|d|e}")) == 6 and count_variants(["{a|b}", "{b|c}"]) == 3
    assert pick(random.Random(2), ("x", "y")) in ("x", "y")


def test_hook_pool_is_large_clean_and_category_aligned():
    hooks = _all(copy_es.HOOKS_GENERIC, n=3)
    assert len(hooks) >= 150
    for pool in [copy_es.HOOKS_GENERIC, *copy_es.HOOKS_BY_CATEGORY.values()]:
        for h in _all(pool, n=3):
            assert h.strip() and not re.search(r"[{}|<>]", h) and "  " not in h
            assert 1 <= len(h.split()) <= 12 and len(h) <= 80, h
    # Ningun gancho generico debe decir «memoria» en un reto visual/palabras
    assert all("memoria" not in h.lower() for h in hooks)


def test_hook_lead_is_bounded_for_short_and_long():
    assert copy_es.hook_lead("Atento.", short=True) == 1.6
    assert copy_es.hook_lead("a " * 30, short=True) == 2.4
    assert copy_es.hook_lead("Atento.", short=False) == 2.1
    assert copy_es.hook_lead("a " * 30, short=False) == 3.4


@pytest.mark.parametrize("mode", MODES)
def test_every_video_opens_with_its_seeded_hook(mode):
    sc, tl = _make(mode, 31)
    assert sc.hook and "<" not in sc.hook and "{" not in sc.hook
    segs = build_script(sc, tl)
    assert segs[0].text == sc.hook and segs[0].start == pytest.approx(0.12)
    assert 1.5 <= sc.lead <= 3.4 and sc.acts[0].start == pytest.approx(sc.lead)


def test_cta_pool_always_asks_to_follow_and_is_clean():
    from paradoja.copy_guard import find_issues
    ctas = _all(copy_es.CTAS)
    assert len(ctas) >= 35
    for c in ctas:
        assert FOLLOW.search(c), c
        assert not find_issues(c, allow_follow=True), c


@pytest.mark.parametrize("mode", MODES)
def test_every_video_closes_with_its_seeded_cta_spoken_and_burned(mode, tmp_path):
    from paradoja.subtitles import build_ass
    sc, tl = _make(mode, 5)
    segs = build_script(sc, tl)
    assert segs[-1].text == sc.cta and FOLLOW.search(sc.cta)
    assert segs[-1].start == pytest.approx(SPEC.duration - sc.outro_len + 0.15)
    ass = build_ass(tmp_path / "s.ass", [], tl, SPEC).read_text("utf-8")
    assert sc.cta.upper().split()[0] in ass


def test_debate_with_and_without_trap():
    rng = random.Random(4)
    for _ in range(150):
        line = copy_es.make_debate(rng, "Siete segundos.", "8 segundos")
        assert "8 segundos" in line and "siete segundos" in line and line.rstrip().endswith("?")
    for _ in range(100):
        line = copy_es.make_debate(rng, "El silencio.", None)
        assert "silencio" in line.lower() and line.endswith("?")


@pytest.mark.parametrize("seed", range(1, 20))
def test_math_reveal_solves_step_by_step_and_names_the_trap(seed):
    from paradoja.config import CAPTION_Y
    from paradoja.feed.puzzles import evaluate
    sc, _ = _make("math", seed)
    for a in sc.acts:
        text, _eq, rest = a.answer.partition(" = ")
        value, _s, wrong = rest.partition(" (trampa: ")
        wrong = wrong.rstrip(")")
        lines = [it[2] for it in a.items if it[0] >= a.search and it[5] != CAPTION_Y]
        assert lines[0] == text and len(lines) >= 3 and lines[-1] == f"= {value}"
        for line in lines:
            tokens = [int(t) if t.isdigit() else t.replace("-", "−") for t in re.findall(r"\d+|[()+×÷-]", line.lstrip("= "))]
            assert evaluate(tokens) == int(value), line
        assert num_es(int(value)) in a.voice[-1][1]
        assert any(it[2].endswith(wrong) and it[0] > a.search for it in a.items)


def test_math_and_wordfill_posts_never_talk_about_sight():
    bad = re.compile(r"\b(estos|todos|cuántos|los)( \d+)? operaciones|vista|ojos|pestañ|parpade", re.IGNORECASE)
    for seed in range(1, 100):
        sc, tl = _make("math", seed)
        post = build_post(sc, tl)
        for text in (sc.hook, post["title"], post["paste"]):
            assert not bad.search(text), (seed, text)
        assert "Jerarquía de operaciones" in post["pinned"]


@pytest.mark.parametrize("mode", MODES)
def test_post_pieces_are_clean(mode):
    sc, tl = _make(mode, 8)
    seen = set()
    for _ in range(20):
        post = build_post(sc, tl, avoid_posts=seen)
        seen.add(post["hash"])
        paste = post["paste"]
        assert not re.search(r"[{}|<>]", paste) and "http" not in paste and "  " not in paste and "¿¿" not in paste
        assert 3 <= len(post["tags"]) <= 5 and post["tags"][-1] == copy_es.BRAND_TAG
        assert len(post["title"]) <= 110 and post["title"].strip()


def test_post_never_repeats_for_the_same_video():
    sc, tl = _make("wordfill", 11)
    first = build_post(sc, tl)
    assert first["salt"] == 0 and first["hash"] == post_hash(first["paste"])
    seen = {first["hash"]}
    for _ in range(30):
        nxt = build_post(sc, tl, avoid_posts=seen)
        assert nxt["hash"] not in seen and nxt["salt"] > 0
        seen.add(nxt["hash"])


def test_post_text_has_high_variety_across_seeds_and_modes():
    pastes, titles = set(), set()
    for mode in MODES:
        for seed in range(1, 26):
            post = build_post(*_make(mode, seed))
            pastes.add(post["paste"])
            titles.add(post["title"])
    assert len(pastes) == len(MODES) * 25
    assert len(titles) >= 0.65 * len(MODES) * 25


def test_hook_and_cta_chips_fit_safely():
    from paradoja.config import TOP_SAFE
    from paradoja.subtitles import HOOK_Y, _wrap_big
    for hook in [*_all(copy_es.HOOKS_GENERIC, n=5), *[h for p in copy_es.HOOKS_BY_CATEGORY.values() for h in _all(p, n=5)]]:
        text, size = _wrap_big(hook, width=26, max_size=58, max_height=145)
        lines = text.split(chr(92) + "N")
        assert size >= 38 and HOOK_Y - len(lines) * size * 1.2 / 2 >= TOP_SAFE, (hook, len(lines), size)
    for cta in _all(copy_es.CTAS):
        text, size = _wrap_big(cta, 22, 72, 260)
        lines = text.split(chr(92) + "N")
        assert size >= 40 and len(lines) * size * 1.2 <= 260, (cta, len(lines), size)
