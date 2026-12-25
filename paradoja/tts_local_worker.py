"""Worker local de voz humana (Qwen3-TTS 1.7B CustomVoice en GPU CUDA + alineacion palabra a palabra con faster-whisper).

Se ejecuta desde `.venv_tts` (Python 3.12 + PyTorch CUDA) recibe un JSON de trabajos y escribe cada WAV + JSON de palabras.
Nunca envia tokens caducados de HuggingFace (`token=False`) y cachea el modelo para uso 100% offline.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ["HF_TOKEN"] = ""
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

import numpy as np
import soundfile as sf
import torch
from huggingface_hub import snapshot_download
from qwen_tts import Qwen3TTSModel

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"
WHISPER_MODEL = "Systran/faster-whisper-base"
DEFAULT_INSTRUCT = (
    "Voz cálida, natural, expresiva y ágil en español latino, "
    "como un presentador carismático de retos mentales y entretenimiento."
)


def _trim_silence(wav: np.ndarray, sr: int, thresh_db: float = -40.0, pad_s: float = 0.04) -> np.ndarray:
    """Recorta silencios largos al principio y al final conservando un margen natural."""
    arr = np.asarray(wav, dtype=np.float32)
    if arr.ndim > 1:
        arr = arr.mean(axis=1)
    peak = float(np.max(np.abs(arr))) if len(arr) else 0.0
    if peak < 1e-6:
        return arr
    thr = peak * (10.0 ** (thresh_db / 20.0))
    idx = np.flatnonzero(np.abs(arr) >= thr)
    if len(idx) == 0:
        return arr
    pad = int(pad_s * sr)
    i0 = max(0, int(idx[0]) - pad)
    i1 = min(len(arr), int(idx[-1]) + pad)
    trimmed = arr[i0:i1]
    # Normalizacion suave a -1.5 dBFS para volumen parejo entre clips
    tp = float(np.max(np.abs(trimmed)))
    if tp > 1e-6:
        trimmed = trimmed * (0.84 / tp)
    return trimmed


def _estimate_words(text: str, duration: float) -> list[dict]:
    toks = text.split()
    total = sum(max(1, len(t)) for t in toks) or 1
    words, t = [], 0.0
    for tok in toks:
        d = duration * max(1, len(tok)) / total
        words.append({"text": tok, "start": round(t, 3), "end": round(t + d, 3)})
        t += d
    return words


def _align_with_whisper(whisper_model, wav_path: Path, text: str, duration: float) -> list[dict]:
    """Obtiene tiempos exactos por palabra con faster-whisper; si no coincide la cuenta, usa estimacion limpia."""
    orig = text.split()
    if not orig or whisper_model is None:
        return _estimate_words(text, duration)
    try:
        segs, _ = whisper_model.transcribe(str(wav_path), language="es", word_timestamps=True, beam_size=1, vad_filter=False)
        found = []
        for seg in segs:
            for w in (seg.words or []):
                found.append((w.start, w.end, w.word.strip()))
        if not found:
            return _estimate_words(text, duration)
        if len(found) == len(orig):
            return [{"text": o, "start": round(max(0.0, s), 3), "end": round(min(duration, max(e, s + 0.04)), 3)}
                    for o, (s, e, _) in zip(orig, found)]
        # Si difiere el numero de tokens (p. ej. signos o compuestos), mapea proporcionalmente en la ventana real de voz
        t0 = max(0.0, found[0][0])
        t1 = min(duration, max(found[-1][1], t0 + 0.1))
        est = _estimate_words(text, max(0.1, t1 - t0))
        return [{"text": w["text"], "start": round(t0 + w["start"], 3), "end": round(t0 + w["end"], 3)} for w in est]
    except Exception:
        return _estimate_words(text, duration)


def _load_snapshot(repo_id: str) -> str:
    try:
        return snapshot_download(repo_id, token=False, local_files_only=True)
    except Exception:
        return snapshot_download(repo_id, token=False)


def main() -> int:
    if len(sys.argv) < 2:
        print("Uso: tts_local_worker.py <jobs.json>", file=sys.stderr)
        return 2
    payload = json.loads(Path(sys.argv[1]).read_text("utf-8"))
    jobs = payload.get("jobs", [])
    if not jobs:
        return 0

    speaker = payload.get("speaker") or "Aiden"
    instruct = payload.get("instruct") or DEFAULT_INSTRUCT
    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    dtype = torch.bfloat16 if device.startswith("cuda") else torch.float32

    local_dir = _load_snapshot(MODEL_ID)
    model = Qwen3TTSModel.from_pretrained(
        local_dir,
        device_map=device,
        dtype=dtype,
        attn_implementation="sdpa",
    )

    # Sintetizar en lotes de hasta 6 frases para mantener VRAM holgada en RTX 4060 (8 GB)
    batch_size = 6 if device.startswith("cuda") else 2
    for start in range(0, len(jobs), batch_size):
        chunk = jobs[start:start + batch_size]
        texts = [j["text"] for j in chunk]
        wavs, sr = model.generate_custom_voice(
            text=texts,
            language=["Spanish"] * len(texts),
            speaker=[speaker] * len(texts),
            instruct=[instruct] * len(texts),
        )
        for j, wav in zip(chunk, wavs):
            clean = _trim_silence(wav, sr)
            wav_path = Path(j["wav"])
            wav_path.parent.mkdir(parents=True, exist_ok=True)
            sf.write(str(wav_path), clean, sr)
            j["_dur"] = len(clean) / float(sr)

    # Liberar VRAM del TTS antes de cargar faster-whisper para alineacion exacta
    del model
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    whisper = None
    try:
        from faster_whisper import WhisperModel
        w_dir = _load_snapshot(WHISPER_MODEL)
        whisper = WhisperModel(w_dir, device="cuda" if torch.cuda.is_available() else "cpu",
                               compute_type="float16" if torch.cuda.is_available() else "int8")
    except Exception:
        whisper = None

    for j in jobs:
        wav_path = Path(j["wav"])
        meta_path = Path(j["meta"])
        words = _align_with_whisper(whisper, wav_path, j["text"], j["_dur"])
        meta_path.write_text(json.dumps(words, ensure_ascii=False), "utf-8")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
