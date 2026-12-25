"""Sintesis de voz: motor LOCAL humano en GPU (Qwen3-TTS via .venv_tts) con respaldo edge-tts y cache por frase."""
import asyncio
import hashlib
import json
import os
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .script_es import Segment

ROOT = Path(__file__).resolve().parent.parent
LOCAL_VOICES = ("Aiden", "Vivian", "Serena", "Ryan", "Dylan", "Eric")
DEFAULT_LOCAL_VOICE = "Aiden"
DEFAULT_EDGE_VOICE = "es-MX-JorgeNeural"
DEFAULT_INSTRUCT = (
    "Voz cálida, natural, expresiva y ágil en español latino, "
    "como un presentador carismático de retos mentales y entretenimiento."
)

MAX_LOCAL_TEMPO = 1.22  # tope natural sin distorsion para evitar que dos frases se solapen
MAX_EDGE_RATE = 15      # limite prudente tambien en respaldo edge-tts


@dataclass
class Word:
    text: str
    start: float   # relativo al clip
    end: float


@dataclass
class Clip:
    path: Path
    start: float   # absoluto en el video
    duration: float
    words: list
    text: str


def local_tts_python(root: Path = ROOT) -> Path | None:
    """Devuelve el Python de `.venv_tts` (Python 3.12 + CUDA + Qwen3-TTS) si existe."""
    for rel in ((".venv_tts", "Scripts", "python.exe"), (".venv_tts", "bin", "python")):
        cand = root.joinpath(*rel)
        if cand.is_file():
            return cand
    return None


def _probe_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def _estimate_words(text: str, duration: float) -> list:
    toks = text.split()
    total = sum(max(1, len(t)) for t in toks) or 1
    words, t = [], 0.0
    for tok in toks:
        d = duration * max(1, len(tok)) / total
        words.append(Word(tok, t, t + d))
        t += d
    return words


def _gentle_fit(src: Path, words: list, dur: float, slot: float, cache: Path) -> tuple:
    """Ajusta un clip local al hueco sin distorsion (atempo <= 1.22x) y recorte suave si aun rebasa."""
    if dur <= slot or slot <= 0.4:
        return src, words, dur
    factor = min(MAX_LOCAL_TEMPO, (dur / slot) * 1.02)
    need_trim = (dur / max(1.0, factor)) > slot + 0.04
    tag = f"t{int(round(factor * 100))}" + (f"_c{int(round(slot * 100))}" if need_trim else "")
    dst = cache / f"{src.stem}_{tag}.wav"
    if not dst.exists():
        flt = []
        if factor > 1.02:
            flt.append(f"atempo={factor:.4f}")
        if need_trim:
            fade_s = max(0.0, slot - 0.12)
            flt.append(f"atrim=0:{slot:.3f},afade=t=out:st={fade_s:.3f}:d=0.12")
        if not flt:
            return src, words, dur
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(src), "-filter:a", ",".join(flt), str(dst)],
            check=True, capture_output=True,
        )
    scaled_words = [Word(w.text, w.start / factor, min(w.end / factor, slot))
                    for w in words if (w.start / factor) < slot - 0.04]
    return dst, scaled_words, min(_probe_duration(dst), slot)


# --------------------------------------------------------------------------- Motor 1: Local humano (Qwen3-TTS GPU)
def _synthesize_local(segments: list[Segment], voice: str, cache_dir: Path, end_time: float,
                      instruct: str = DEFAULT_INSTRUCT) -> list[Clip]:
    py = local_tts_python()
    if py is None:
        raise RuntimeError("No se encontró el entorno local .venv_tts.")

    speaker = voice if voice in LOCAL_VOICES else DEFAULT_LOCAL_VOICE
    loc_cache = cache_dir / "qwen3"
    loc_cache.mkdir(parents=True, exist_ok=True)

    # Deduplicar frases para sintetizar solo lo que no esta en cache
    pending, entries = [], {}
    for seg in segments:
        key = hashlib.sha1(f"qwen3|{speaker}|{instruct}|{seg.text}".encode("utf-8")).hexdigest()[:16]
        wav, meta = loc_cache / f"{key}.wav", loc_cache / f"{key}.json"
        entries[seg.text] = (wav, meta)
        if not (wav.exists() and meta.exists()):
            if all(j["wav"] != str(wav) for j in pending):
                pending.append({"text": seg.text, "wav": str(wav), "meta": str(meta)})

    if pending:
        with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
            json.dump({"speaker": speaker, "instruct": instruct, "jobs": pending}, tf, ensure_ascii=False)
            job_file = Path(tf.name)
        try:
            env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "HF_TOKEN": ""}
            worker = Path(__file__).with_name("tts_local_worker.py")
            proc = subprocess.run([str(py), str(worker), str(job_file)], capture_output=True, text=True, env=env)
            if proc.returncode != 0:
                tail = "\n".join((proc.stderr or proc.stdout).strip().splitlines()[-8:])
                raise RuntimeError(f"Error en voz local Qwen3-TTS:\n{tail}")
        finally:
            job_file.unlink(missing_ok=True)

    clips = []
    for i, seg in enumerate(segments):
        wav, meta = entries[seg.text]
        dur = _probe_duration(wav)
        raw_words = json.loads(meta.read_text("utf-8")) if meta.exists() else []
        words = [Word(**w) for w in raw_words] if raw_words else _estimate_words(seg.text, dur)
        slot = (segments[i + 1].start if i + 1 < len(segments) else end_time) - seg.start - 0.10
        wav, words, dur = _gentle_fit(wav, words, dur, slot, loc_cache)
        clips.append(Clip(wav, seg.start, dur, words, seg.text))
    return clips


# --------------------------------------------------------------------------- Motor 2: Respaldo online (edge-tts)
async def _edge_synth(text: str, voice: str, rate: int, cache: Path) -> tuple:
    import edge_tts

    key = hashlib.sha1(f"{voice}|{rate}|{text}".encode()).hexdigest()[:16]
    mp3, meta = cache / f"{key}.mp3", cache / f"{key}.json"
    if mp3.exists() and meta.exists():
        return mp3, [Word(**w) for w in json.loads(meta.read_text("utf-8"))]

    for attempt in range(4):
        try:
            comm = edge_tts.Communicate(text, voice, rate=f"{rate:+d}%", boundary="WordBoundary")
            words = []
            with mp3.open("wb") as f:
                async for ch in comm.stream():
                    if ch["type"] == "audio":
                        f.write(ch["data"])
                    elif ch["type"] == "WordBoundary":
                        s = ch["offset"] / 1e7
                        words.append(Word(ch["text"], s, s + ch["duration"] / 1e7))
            break
        except Exception:
            if attempt == 3:
                raise
            await asyncio.sleep(1.5 * (attempt + 1))
    if not words:
        words = _estimate_words(text, _probe_duration(mp3))
    meta.write_text(json.dumps([w.__dict__ for w in words]), "utf-8")
    return mp3, words


async def _edge_build(segments: list, voice: str, cache: Path, end_time: float) -> list:
    sem = asyncio.Semaphore(4)
    inflight = {}

    async def get(text, rate):
        k = (text, rate)
        if k not in inflight:
            async def run():
                async with sem:
                    return await _edge_synth(text, voice, rate, cache)
            inflight[k] = asyncio.ensure_future(run())
        return await inflight[k]

    def effective(mp3, words):
        return min(_probe_duration(mp3), words[-1].end + 0.20)

    async def one(i, seg):
        slot = (segments[i + 1].start if i + 1 < len(segments) else end_time) - seg.start - 0.12
        mp3, words = await get(seg.text, 0)
        dur = effective(mp3, words)
        rate = 0
        while dur > slot and rate < MAX_EDGE_RATE:
            rate = min(MAX_EDGE_RATE, rate + int((dur / slot - 1) * 100) + 4)
            mp3, words = await get(seg.text, rate)
            dur = effective(mp3, words)
        return Clip(mp3, seg.start, dur, words, seg.text)

    return await asyncio.gather(*(one(i, s) for i, s in enumerate(segments)))


def synthesize_all(segments: list[Segment], voice: str, cache_dir: Path, end_time: float,
                   engine: str = "local") -> list:
    """Genera los clips de voz. Por defecto usa voz LOCAL humana en GPU (.venv_tts); respalda en edge si se solicita."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    if engine == "local":
        if local_tts_python() is not None:
            return _synthesize_local(segments, voice, cache_dir, end_time)
        print("  aviso: .venv_tts no encontrado; usando respaldo edge-tts.")
    edge_voice = voice if "-" in voice else DEFAULT_EDGE_VOICE
    return asyncio.run(_edge_build(segments, edge_voice, cache_dir, end_time))
