"""Cama sonora procedural moderna (base ritmica tipo quiz + SFX limpios + ducking automatico con la voz), sin copyright."""
import math
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 48000
MUSIC_DIR = Path(__file__).resolve().parent.parent / "assets" / "music"

# Progresiones de acordes (frecuencias raiz en Hz, acordes de 3 notas tipo quiz/curiosidad moderna)
_PROGRESSIONS = (
    ((220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (196.0, 246.94, 293.66), (164.81, 196.0, 246.94)),  # Am-F-G-Em
    ((261.63, 329.63, 392.0), (196.0, 246.94, 293.66), (220.0, 261.63, 329.63), (174.61, 220.0, 261.63)),   # C-G-Am-F
    ((293.66, 349.23, 440.0), (233.08, 293.66, 349.23), (261.63, 329.63, 392.0), (220.0, 261.63, 329.63)),  # Dm-Bb-C-Am
    ((246.94, 293.66, 369.99), (196.0, 246.94, 293.66), (293.66, 369.99, 440.0), (220.0, 277.18, 329.63)),  # Bm-G-D-A
)
_PAD_FREQS = (523.25, 659.25, 783.99, 1046.50)  # C5, E5, G5, C6 para Simon musical


def _env(n: int, decay: float) -> np.ndarray:
    return np.exp(-np.arange(n) / SR * decay)


def _pluck(freq: float, dur: float, amp: float = 0.25) -> np.ndarray:
    """Nota tipo marimba / synth pluck suave (calida y limpia)."""
    n = max(1, int(dur * SR))
    t = np.arange(n) / SR
    attack = np.minimum(1.0, t / 0.008)
    body = (
        np.sin(2 * np.pi * freq * t)
        + 0.35 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 14.0)
        + 0.12 * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t * 24.0)
    )
    return amp * attack * body * np.exp(-t * 5.8)


def _sfx(kind: str, rng: np.random.Generator) -> np.ndarray:
    if kind == "tick":
        # woodblock / reloj limpio y tenso
        n = int(0.075 * SR)
        t = np.arange(n) / SR
        f = 920.0 + 180.0 * np.exp(-t * 90.0)
        sig = (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * f * 2.3 * t)) * _env(n, 48.0)
        return 0.34 * sig
    if kind == "ding":
        # acorde brillante de acierto / revelacion (C6 + E6 + G6 escalonado ligeramente)
        n = int(0.95 * SR)
        t = np.arange(n) / SR
        sig = np.zeros(n)
        for idx, f in enumerate((523.25 * 2, 659.25 * 2, 783.99 * 2)):
            off = int(idx * 0.035 * SR)
            m = n - off
            tt = np.arange(m) / SR
            att = np.minimum(1.0, tt / 0.005)
            sig[off:] += att * (np.sin(2 * np.pi * f * tt) + 0.25 * np.sin(4 * np.pi * f * tt)) * np.exp(-tt * 4.5)
        return 0.22 * sig
    if kind == "pop":
        n = int(0.09 * SR)
        t = np.arange(n) / SR
        f = 420.0 + 480.0 * (1.0 - np.exp(-t * 45.0))
        return 0.28 * np.sin(2 * np.pi * f * t) * np.minimum(1.0, t / 0.004) * _env(n, 38.0)
    if kind == "slide":
        n = int(0.18 * SR)
        noise = np.convolve(rng.standard_normal(n), np.ones(22) / 22, mode="same")
        env = np.sin(np.linspace(0, np.pi, n)) ** 1.6
        return 0.28 * noise * env
    if kind.startswith("pad") and len(kind) == 4 and kind[3].isdigit():
        idx = int(kind[3]) % 4
        return _pluck(_PAD_FREQS[idx], 0.42, amp=0.38)
    if kind == "chime":
        n = int(1.3 * SR)
        t = np.arange(n) / SR
        att = np.minimum(1.0, t / 0.01)
        sig = sum(np.sin(2 * np.pi * f * t) for f in (523.25, 659.25, 783.99, 1046.5))
        return 0.14 * att * sig * _env(n, 3.2)
    # whoosh moderno filtrado
    n = int(0.38 * SR)
    noise = np.convolve(rng.standard_normal(n), np.ones(30) / 30, mode="same")
    t = np.linspace(0, 1, n)
    sweep = np.sin(2 * np.pi * (160 + 280 * t) * (np.arange(n) / SR)) * 0.14
    return (0.48 * noise + sweep) * (np.sin(np.pi * t) ** 1.8)


def _load_external_music(n: int, seed: int) -> np.ndarray | None:
    """Si el usuario coloca pistas sin copyright en assets/music/, carga una al azar y la ajusta a `n` muestras."""
    if not MUSIC_DIR.is_dir():
        return None
    tracks = sorted(p for p in MUSIC_DIR.iterdir() if p.suffix.lower() in (".wav", ".mp3", ".ogg", ".m4a"))
    if not tracks:
        return None
    pick = tracks[seed % len(tracks)]
    cmd = ["ffmpeg", "-v", "error", "-stream_loop", "-1", "-i", str(pick), "-t", f"{n / SR:.3f}",
           "-ar", str(SR), "-ac", "2", "-f", "f32le", "pipe:1"]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0 or not proc.stdout:
        return None
    arr = np.frombuffer(proc.stdout, dtype="<f4").reshape(-1, 2)
    out = np.zeros((n, 2), dtype=np.float64)
    m = min(n, len(arr))
    out[:m] = arr[:m] * 0.16
    return out


def _procedural_groove(n: int, rng: np.random.Generator) -> np.ndarray:
    """Base ritmica tipo concurso / entretenimiento (marimba + bajo suave + shaker ligero)."""
    out = np.zeros((n, 2), dtype=np.float64)
    bpm = float(rng.choice((112, 116, 120, 124)))
    beat = 60.0 / bpm
    step = beat / 2.0  # corcheas
    prog = _PROGRESSIONS[int(rng.integers(0, len(_PROGRESSIONS)))]
    pattern = (0, 2, 1, 2, 0, 2, 1, 0)  # arpegio curioso y constante

    n_steps = int(math.ceil((n / SR) / step))
    for s in range(n_steps):
        pos = int(s * step * SR)
        if pos >= n:
            break
        bar = (s // 8) % len(prog)
        chord = prog[bar]
        note_f = chord[pattern[s % 8]]

        # Arpegio marimba suave (alternando ligera apertura estereo)
        pl = _pluck(note_f, min(step * 1.4, 0.45), amp=0.055 if s % 2 == 0 else 0.036)
        end = min(n, pos + len(pl))
        pan = 0.42 if s % 2 == 0 else 0.58
        out[pos:end, 0] += pl[: end - pos] * (1.0 - pan * 0.35)
        out[pos:end, 1] += pl[: end - pos] * (0.65 + pan * 0.35)

        # Pulso de bajo en tiempo 1 y 5 de cada compas
        if s % 4 == 0:
            bf = chord[0] * 0.5
            bl = int(min(beat * 0.85, 0.55) * SR)
            tt = np.arange(bl) / SR
            bass = 0.065 * np.sin(2 * np.pi * bf * tt) * np.minimum(1.0, tt / 0.015) * np.exp(-tt * 4.2)
            eb = min(n, pos + bl)
            out[pos:eb, 0] += bass[: eb - pos]
            out[pos:eb, 1] += bass[: eb - pos]

        # Micro-shaker / pulso suave en contratiempos
        if s % 2 == 1:
            sl = int(0.032 * SR)
            sh = rng.standard_normal(sl)
            sh = sh - np.convolve(sh, np.ones(4) / 4, mode="same")  # pasa-altos rapido
            sh *= 0.016 * np.exp(-np.arange(sl) / SR * 95.0)
            es = min(n, pos + sl)
            out[pos:es, 0] += sh[: es - pos]
            out[pos:es, 1] += sh[: es - pos]

    # Colchon armonico muy tenue para cohesión
    t = np.arange(n) / SR
    root = prog[0][0] * 0.5
    pad = 0.014 * (np.sin(2 * np.pi * root * t) + 0.5 * np.sin(2 * np.pi * root * 1.5 * t))
    out[:, 0] += pad
    out[:, 1] += pad
    return out


def _duck_envelope(n: int, voice_spans: list) -> np.ndarray:
    """Atenua la musica suavemente (~-6.5 dB) mientras suena la narracion para que la voz destaque con nitidez."""
    if not voice_spans:
        return np.ones(n, dtype=np.float64)
    target = np.ones(n, dtype=np.float64)
    pad = int(0.10 * SR)
    for start, end in voice_spans:
        i0 = max(0, int(start * SR) - pad)
        i1 = min(n, int(end * SR) + pad)
        if i1 > i0:
            target[i0:i1] = 0.46
    # Suavizado con ventana movil de ~90 ms (sin clicks)
    win = int(0.09 * SR)
    kernel = np.ones(win, dtype=np.float64) / win
    return np.convolve(target, kernel, mode="same")


def build_bed(path: Path, duration: float, sfx_events: list, seed: int, loop: bool = False,
              voice_spans: list | None = None) -> Path:
    rng = np.random.default_rng(seed)
    n = int(duration * SR)
    t = np.arange(n) / SR

    music = _load_external_music(n, seed)
    if music is None:
        music = _procedural_groove(n, rng)
    music *= _duck_envelope(n, voice_spans or [])[:, None]

    out = music.copy()
    for when, kind in sfx_events:
        s = _sfx(kind, rng)
        i = int(when * SR)
        j = min(n, i + len(s))
        if j > i:
            out[i:j] += s[: j - i, None] * 0.65

    if not loop:
        out *= np.clip((duration - t) / 0.8, 0, 1)[:, None]
    peak = float(np.abs(out).max())
    if peak > 0.82:
        out *= 0.82 / peak
    pcm = (out * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return path
