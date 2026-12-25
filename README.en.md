# Paradoja Infinita

[![CI](https://github.com/yemsy26/Paradoja-Infinita/actions/workflows/ci.yml/badge.svg)](https://github.com/yemsy26/Paradoja-Infinita/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)
![Platform](https://img.shields.io/badge/tested%20on-Windows%2011-lightgrey.svg)

**Procedural generator of short vertical videos** (1080×1920, 60 fps, **28 s** by default or **63 s**) built on GLSL
shaders, a local GPU neural voice and NVENC hardware encoding. Made for word, visual and logic challenge channels on
Facebook Reels. All on-screen text and narration are in **Spanish**.

Every run starts from a **seed** that decides palette, shapes, structure, challenge type, script and audio, so each video
is structurally different and yet **reproducible**.

> Language: [Español](README.md) · English

## Features

- **GPU rendering** (headless OpenGL with [moderngl](https://github.com/moderngl/moderngl)), frames piped to FFmpeg.
- **NVENC encoding** (`h264_nvenc` / `hevc_nvenc`) with automatic `libx264` fallback.
- **Local voice** with Qwen3-TTS and `faster-whisper` word alignment, with automatic `edge-tts` fallback.
- **Procedural music and effects** generated with NumPy, ducked under the voice; optional tracks in `assets/music/`.
- **13 challenge types plus a mixed video**: `wordfill`, `intruder`, `trivia`, `myth`, `wordodd`, `riddle`, `math`,
  `sequence`, `stroop`, `cups`, `simon`, `sync`, `illusion`, `mix`.
- **Feed images** (`generador_imagenes.py`): 1080×1350 puzzles drawn with Pillow, with answers checked by code.
- **Autopilot** (`autopiloto.py`): generates and publishes to your Facebook page through the official Graph API.
- **Unique post text** per video, without engagement bait.
- **No cache build-up**: intermediate files are deleted after each video.

## Requirements

| Component | Requirement |
|---|---|
| OS | Windows 10/11 (tested on Windows 11). Linux/macOS not verified |
| Python | 3.10+ (tested with 3.14); 3.12 for the local voice |
| FFmpeg / FFprobe | Recent build on `PATH`, with `nvenc` for hardware encoding |
| GPU | OpenGL 3.3. NVIDIA RTX recommended; required (CUDA) for the local voice |
| Network | `edge` voice: every video. Local voice: first run only (model download). Autopilot: to publish |

## Installation

On Windows, run `iniciar.bat`: it checks Python and FFmpeg, creates `.venv`, installs dependencies and opens the menu.
Manual install:

```powershell
git clone https://github.com/yemsy26/Paradoja-Infinita.git
cd Paradoja-Infinita
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
winget install -e --id Gyan.FFmpeg
```

### Local GPU voice (optional)

```powershell
py -3.12 -m venv .venv_tts
.\.venv_tts\Scripts\python.exe -m pip install torch==2.11.0 torchaudio==2.11.0 --index-url https://download.pytorch.org/whl/cu128
.\.venv_tts\Scripts\python.exe -m pip install -r requirements-tts.txt
```

The first run downloads `Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice` (about 4.3 GB) and `Systran/faster-whisper-base` (about
140 MB) into your Hugging Face cache. Without `.venv_tts`, videos use `edge-tts`.

## Usage

```powershell
python main.py
```

```powershell
python main.py --mode random --tiempo corto --count 3
```

| Option | Description | Default |
|---|---|---|
| `--mode` | `random`, `mix` or a challenge key; skips the menu | menu |
| `--tiempo` | `corto` (28 s), `largo` (63 s) or seconds (18–65) | `corto` |
| `--duration` | Exact seconds; overrides `--tiempo` | — |
| `--tts` | `local` or `edge` | `local` |
| `--voice` | `Aiden`, `Vivian`, `Serena`, `Ryan`, `Dylan`, `Eric`, or an edge-tts voice | `Aiden` |
| `--count` | Number of videos | `1` |
| `--seed` | Same seed and format give the same video | most novel |
| `--codec` | `auto`, `h264_nvenc`, `hevc_nvenc`, `libx264` | `auto` |
| `--out` | Output folder | `output` |
| `--keep-work` | Keep voice, audio, subtitles and FFmpeg log | off |
| `--no-copy` | Do not copy the post text to the clipboard | copies |

Each video gets its own folder under `output/YYYY-MM-DD/` with the `.mp4`, a cover `_portada.jpg`, the text to paste
(`_publicar.txt`) and a `.txt` with the answers. Keep `output/historial.json` so challenges are not repeated.

## Feed images

```powershell
python generador_imagenes.py --modo aleatorio --count 5
```

Modes: `pemdas` (order of operations), `cubos` (hidden isometric cubes), `fracciones` (area fractions), `opciones`
(tricky multiple choice) and `aleatorio`. Output goes to `output_imagenes/`.

## Autopilot

Copy `.env.example` to `.env` and fill in `PAGE_ID` and `PAGE_ACCESS_TOKEN` (**never** commit it).

```powershell
python autopiloto.py --check
```

```powershell
python autopiloto.py
```

Schedules, daily limits, minimum interval and the optional AI label (`IA_ETIQUETA`, off by default) are explained in
[docs/AUTOPILOTO.md](docs/AUTOPILOTO.md). You are responsible for complying with Meta's policies.

## Disk usage and cache

Voice and intermediate audio are created inside each video's folder and deleted when it finishes, even if the render
fails (then only the FFmpeg log and subtitles remain).

| Item | Approximate size | Safe to delete? |
|---|---|---|
| Code and text | a few MB | No |
| `.venv` | 100 MB | Yes; recreated on install |
| `.venv_tts` (local voice) | 5 GB | Yes; videos switch to `edge-tts` |
| Models in the Hugging Face cache (outside the project) | 4.5 GB | Yes; downloaded again |
| `output/`, `output_imagenes/` | depends on use | It is your content |

## Development

```powershell
pip install -r requirements-dev.txt
python -m pytest
```

Tests need no GPU, FFmpeg or network. See [CONTRIBUTING.md](CONTRIBUTING.md) and
[docs/ARQUITECTURA.md](docs/ARQUITECTURA.md) (Spanish).

## Disclaimer

The software is provided as is (see [LICENSE](LICENSE)). The voice engines rely on third-party models and services
(Qwen3-TTS, faster-whisper, `edge-tts`): review their terms before commercial use. This project is not affiliated with
Meta, Microsoft, NVIDIA or FFmpeg.

## Author and license

Created and maintained by [yemsy26](https://github.com/yemsy26), its sole author.

© 2026 yemsy26. Released under the [MIT](LICENSE) license.
