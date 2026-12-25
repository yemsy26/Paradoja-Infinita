"""Pruebas de la logica pura (sin GPU, sin FFmpeg y sin red): escena, actos, duraciones corto/largo, guion, metadata y catalogo."""
import re
from pathlib import Path

import numpy as np
import pytest

from paradoja import catalog
from paradoja.config import (
    BOTTOM_SAFE, CAPTION_Y, DURATION_PRESETS, HUD_Y, MAX_DURATION, MIN_DURATION, TOP_SAFE, VideoSpec, resolve_duration,
)
from paradoja.metadata import MODE_SLUG, video_slug, write_metadata
from paradoja.scene import ILLUSIONS, MODES, TYPES, build_scene
from paradoja.script_es import build_script
from paradoja.texts_es import STROOP_COLORS, num_es
from paradoja.timeline import Timeline

SPEC_SHORT = VideoSpec(duration=DURATION_PRESETS["corto"])
SPEC_LONG = VideoSpec(duration=DURATION_PRESETS["largo"])
SEEDS = (1, 42, 101, 998877, 3380163066)


def _make(mode, seed, spec=SPEC_SHORT):
    sc = build_scene(seed, mode, spec)
    return sc, Timeline(spec, sc)


# --------------------------------------------------------------------------- presets de duracion (corto / largo / custom)
def test_spec_presets_and_range():
    assert VideoSpec().duration == 28.0 and VideoSpec().is_short
    assert SPEC_SHORT.preset_name == "corto" and SPEC_SHORT.frames == 28 * 60
    assert SPEC_LONG.preset_name == "largo" and not SPEC_LONG.is_short and SPEC_LONG.frames == 63 * 60
    assert resolve_duration("corto") == 28.0 and resolve_duration("largo") == 63.0
    assert resolve_duration("crecimiento") == 28.0 and resolve_duration("monetizacion") == 63.0
    assert resolve_duration("35") == 35.0 and VideoSpec(duration=35.0).duration == 35.0
    for bad in (10.0, 17.9, 66.0):
        with pytest.raises(ValueError):
            VideoSpec(duration=bad)


def test_curated_catalog_removed_broken_modes_and_added_viral_formats():
    assert set(TYPES) | {"mix"} == set(MODES)
    for removed in ("magiceye", "loop", "contrast", "memory", "flicker", "anomaly", "swarm"):
        assert removed not in MODES
    for added in ("wordfill", "intruder", "trivia", "myth", "wordodd"):
        assert added in TYPES and added in MODES


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("seed", SEEDS)
def test_scene_is_deterministic(mode, seed):
    a, b = build_scene(seed, mode, SPEC_SHORT), build_scene(seed, mode, SPEC_SHORT)
    assert video_slug(a) == video_slug(b)
    assert [(x.type, x.answer, x.voice, x.items) for x in a.acts] == [(x.type, x.answer, x.voice, x.items) for x in b.acts]


@pytest.mark.parametrize("mode", MODES)
def test_different_seeds_give_different_content(mode):
    sigs = {tuple(a.answer for a in build_scene(i, mode, SPEC_SHORT).acts) for i in range(40)}
    assert len(sigs) > 20


@pytest.mark.parametrize("spec", (SPEC_SHORT, SPEC_LONG, VideoSpec(duration=20.0), VideoSpec(duration=42.0)))
@pytest.mark.parametrize("mode", MODES)
def test_acts_are_contiguous_and_fill_duration(spec, mode):
    sc, tl = _make(mode, 42, spec)
    assert 1.5 <= sc.lead <= 3.5 and sc.acts[0].start == pytest.approx(sc.lead)
    for a, b in zip(sc.acts, sc.acts[1:]):
        assert a.end == pytest.approx(b.start)
    assert sc.acts[-1].end + sc.outro_len == pytest.approx(spec.duration)
    assert all(a.search >= 4.4 and a.length > a.search for a in sc.acts)
    assert tl.outro_start == pytest.approx(sc.acts[-1].end)


@pytest.mark.parametrize("seed", SEEDS)
def test_mix_combines_distinct_types_in_short_and_long(seed):
    sc_s, _ = _make("mix", seed, SPEC_SHORT)
    types_s = [a.type for a in sc_s.acts]
    assert 2 <= len(types_s) <= 3 and len(set(types_s)) == len(types_s)
    sc_l, _ = _make("mix", seed, SPEC_LONG)
    types_l = [a.type for a in sc_l.acts]
    assert 5 <= len(types_l) <= 6 and len(set(types_l)) == len(types_l)


@pytest.mark.parametrize("mode", list(TYPES))
def test_single_type_videos_repeat_one_type(mode):
    sc_s, _ = _make(mode, 7, SPEC_SHORT)
    sc_l, _ = _make(mode, 7, SPEC_LONG)
    assert {a.type for a in sc_s.acts} == {mode} and 2 <= len(sc_s.acts) <= 3
    assert {a.type for a in sc_l.acts} == {mode} and 4 <= len(sc_l.acts) <= 7


@pytest.mark.parametrize("mode", MODES)
def test_timeline_uniforms_are_well_formed(mode):
    _, tl = _make(mode, 5, SPEC_SHORT)
    for t in (0.0, 5.0, 14.0, 27.95):
        u = tl.uniforms(t)
        assert 0.0 <= u["u_mix"] <= 1.0 and 0.0 <= u["u_pop"] <= 1.0 and isinstance(u["u_scene"], int)


# --------------------------------------------------------------------------- retos especificos
@pytest.mark.parametrize("seed", SEEDS)
def test_sync_hit_is_frame_aligned_and_tau_zero(seed):
    sc, tl = _make("sync", seed)
    for a in sc.acts:
        frame = round(a.hit * SPEC_SHORT.fps)
        assert a.hit == frame / SPEC_SHORT.fps
        assert tl.uniforms(frame / SPEC_SHORT.fps)["u_tau"] == 0.0
        assert tl.uniforms((frame - 1) / SPEC_SHORT.fps)["u_tau"] != 0.0


@pytest.mark.parametrize("seed", SEEDS)
def test_math_answer_is_correct_and_has_a_trap(seed):
    sc, _ = _make("math", seed)
    for a in sc.acts:
        expr, rest = a.answer.split(" = ")
        value, trap = int(rest.split()[0]), int(rest.split("trampa: ")[1].rstrip(")"))
        assert eval(expr.replace("×", "*")) == value and trap != value and value > 0


@pytest.mark.parametrize("seed", SEEDS)
def test_stroop_starts_at_frame_zero_and_ink_never_matches_word(seed):
    sc, _ = _make("stroop", seed)
    names = {c[0] for c in STROOP_COLORS}
    for a in sc.acts:
        words = [it for it in a.items if it[3] == 158]
        inks = a.answer.split(", ")
        assert len(words) == len(inks) >= 3 and set(inks) <= names
        assert words[0][0] == 0.0                                   # regresion: sin tarjeta vacia en portada
        assert all(w[2].lower() != ink for w, ink in zip(words, inks))


@pytest.mark.parametrize("seed", SEEDS)
def test_wordfill_intruder_trivia_myth_and_wordodd_valid(seed):
    for mode in ("wordfill", "intruder", "trivia", "myth", "wordodd"):
        sc, _ = _make(mode, seed, SPEC_SHORT)
        assert len(sc.acts) >= 2
        for a in sc.acts:
            assert a.question and a.answer and len(a.items) >= 4
            assert any(it[0] == 0.0 and it[5] > CAPTION_Y for it in a.items)     # contenido visible en Frame 0


@pytest.mark.parametrize("seed", SEEDS)
def test_riddles_do_not_repeat_inside_a_video(seed):
    sc, _ = _make("riddle", seed, SPEC_LONG)
    ids = [a.sym for a in sc.acts if a.sym >= 0]
    assert len(set(ids)) == len(ids)
    assert len({a.question for a in sc.acts}) == len(sc.acts)


@pytest.mark.parametrize("seed", SEEDS)
def test_cups_answer_matches_the_shuffle(seed):
    sc, _ = _make("cups", seed)
    for a in sc.acts:
        pa = np.frombuffer(a.arrays["u_pa"], "f4").reshape(-1, 4)[: a.n]
        nc, ball = int(a.q[0]), int(a.q[1])
        slot, last_end = ball, 0.0
        for t0, dur, x, y in pa:
            x, y = int(x), int(y)
            assert t0 >= last_end - 1e-3 and x != y and 0 <= x < nc and 0 <= y < nc
            slot = y if slot == x else x if slot == y else slot
            last_end = t0 + dur
        assert a.n >= 3 and a.answer.startswith(f"vaso {slot + 1} de {nc}")


@pytest.mark.parametrize("seed", SEEDS)
def test_simon_sequence_uses_musical_pads(seed):
    sc, tl = _make("simon", seed)
    for a in sc.acts:
        pa = np.frombuffer(a.arrays["u_pa"], "f4").reshape(-1, 4)[: a.n]
        seq = [int(x) for x in pa[:, 0]]
        asked = int(a.p[0])
        assert 3 <= a.n <= 6 and 2 <= asked <= a.n and a.answer.endswith(f"fue el {seq[asked - 1] + 1}")
    pads = [e for e in tl.sfx() if e[1].startswith("pad")]
    assert len(pads) == sum(a.n for a in sc.acts)


# --------------------------------------------------------------------------- guion, subtitulos, zona segura y portada
@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("seed", SEEDS)
def test_script_fits_timeline(mode, seed):
    sc, tl = _make(mode, seed, SPEC_SHORT)
    segs = build_script(sc, tl)
    starts = [s.start for s in segs]
    assert starts == sorted(starts) and starts[0] < 1.0 and starts[-1] < SPEC_SHORT.duration - 1.5
    assert all(s.text.strip() for s in segs)
    assert segs[0].text == sc.hook and segs[-1].text == sc.cta


@pytest.mark.parametrize("mode", MODES)
def test_first_frame_has_hook_and_card_content_without_overlap(mode, tmp_path):
    from paradoja.subtitles import build_ass
    sc, tl = _make(mode, 7, SPEC_SHORT)
    assert tl.uniforms(0.0)["u_pop"] == pytest.approx(1.0)
    ass = build_ass(tmp_path / "s.ass", [], tl, SPEC_SHORT).read_text("utf-8")
    chips = [ln for ln in ass.splitlines() if ln.startswith("Dialogue: 0,0:00:00.00,") and ",Cap," in ln]
    assert len(chips) == 1 and sc.hook.upper().split()[0] in chips[0]
    if TYPES[sc.acts[0].type].scene_id == 10:
        bigs = [ln for ln in ass.splitlines() if ln.startswith("Dialogue: 0,0:00:00.00,") and ",Big," in ln]
        assert len(bigs) >= 1                                        # ningun reto de tarjeta sale vacio en portada


@pytest.mark.parametrize("mode", MODES)
def test_all_screen_elements_stay_inside_reels_safe_zone(mode, tmp_path):
    from paradoja.subtitles import build_ass
    sc, tl = _make(mode, 5, SPEC_SHORT)
    for a in sc.acts:
        assert all(TOP_SAFE <= it[5] <= BOTTOM_SAFE for it in a.items)
    assert HUD_Y - 12 >= TOP_SAFE and CAPTION_Y > HUD_Y
    ass = build_ass(tmp_path / "s.ass", [], tl, SPEC_SHORT).read_text("utf-8")
    for banned in ("COMENTA", "ENVÍASELO", "COMPARTE", "ETIQUETA"):
        assert banned not in ass


# --------------------------------------------------------------------------- bancos de contenido y metadata
def test_content_pools_are_large_clean_and_unique():
    from paradoja.acts import load_intruders, load_myths, load_riddles, load_trivia, load_words
    riddles = load_riddles()
    assert len(riddles) >= 120 and len({r["q"] for r in riddles}) == len(riddles)
    assert all(r["q"].strip() and r["a"].strip() and len(r["q"]) <= 115 and len(r["a"]) <= 45 for r in riddles)
    assert len(load_words()) >= 120 and len(load_intruders()) >= 50 and len(load_trivia()) >= 50 and len(load_myths()) >= 45


def test_spanish_numbers():
    assert [num_es(n) for n in (0, 10, 21, 38, 90, 99, 100, 101, 250, 999)] == [
        "cero", "diez", "veintiuno", "treinta y ocho", "noventa", "noventa y nueve", "cien", "ciento uno",
        "doscientos cincuenta", "novecientos noventa y nueve"]


@pytest.mark.parametrize("mode", MODES)
def test_slug_and_metadata_file(mode, tmp_path):
    sc, tl = _make(mode, 2024, SPEC_SHORT)
    slug = video_slug(sc)
    assert slug.startswith(MODE_SLUG[mode] + "_") and slug.endswith("_2024")
    assert slug == slug.lower() and " " not in slug and slug.isascii()
    path, title, _h = write_metadata(tmp_path / f"{slug}.txt", sc, tl, f"{slug}.mp4")
    text = path.read_text("utf-8-sig")
    for header in ("TIPO DE VIDEO:", "VARIABLES", "TÍTULO SUGERIDO:", "DESCRIPCIÓN (COPY):", "HASHTAGS:"):
        assert header in text
    tags = text.split("HASHTAGS:")[1].split()
    assert 3 <= len(tags) <= 5 and "#ParadojaInfinita" in tags and all(t.startswith("#") for t in tags)
    assert "👇" not in text and "ANTES DE PUBLICAR" not in text


def test_smart_choice_and_history_deduplication(tmp_path):
    sc_w, _ = _make("wordfill", 3, SPEC_SHORT)
    hist = [catalog.entry_for(sc_w, "x", "t")] * 5
    other, _ = _make("cups", 3, SPEC_SHORT)
    assert catalog.novelty(other, hist) > catalog.novelty(sc_w, hist)
    hist2, seen = [], set()
    for i in range(50):
        seed, mode = catalog.choose("random", hist2, SPEC_SHORT, tries=8)
        sc = build_scene(seed, mode, SPEC_SHORT)
        hist2.append(catalog.entry_for(sc, video_slug(sc), f"t{i}"))
        seen.add(mode)
    assert len(seen) >= 10


def test_shader_has_no_down_arrows_or_broken_magiceye_and_flips_y():
    src = (Path(__file__).parent.parent / "paradoja" / "shaders" / "scene.frag").read_text("utf-8")
    assert "magicScene" not in src and "flechas hacia abajo" not in src
    assert "q.y = -q.y" in src[src.index("float numSD"): src.index("vec3 background")]
    assert "p.y = -p.y" in src[src.index("float shapeSDi"): src.index("float shapeSD(vec2")]


def test_illusions_pool_matches_shader():
    from paradoja.texts_es import ILL_ASK, ILL_NAME, ILL_TEXT
    assert len(ILLUSIONS) == 8 == len(ILL_NAME) == len(ILL_ASK) == len(ILL_TEXT)
    kinds = {a.kind for seed in range(1, 80) for a in _make("illusion", seed, SPEC_LONG)[0].acts}
    assert kinds == set(range(8))


@pytest.mark.parametrize("keep", [False, True])
def test_cada_video_limpia_su_cache(tmp_path, monkeypatch, keep):
    from types import SimpleNamespace

    import main

    work = tmp_path / "slug" / "work"

    def falla(mode, seed, args, works):
        (work / "tts" / "qwen3").mkdir(parents=True)
        (work / "tts" / "qwen3" / "a.wav").write_bytes(b"x")
        works.append(work)
        raise RuntimeError("voz")

    monkeypatch.setattr(main, "_generate", falla)
    with pytest.raises(RuntimeError):
        main.generate("math", 1, SimpleNamespace(keep_work=keep))
    assert (tmp_path / "slug").exists() is keep
