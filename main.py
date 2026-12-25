"""Paradoja Infinita - generador procedural de videos de alta retencion para Facebook Reels.

Sin argumentos abre el menu interactivo.
Automatizacion:
  python main.py --mode random --tiempo corto --count 1   (28 s, crecimiento/retencion)
  python main.py --mode random --tiempo largo --count 1   (63 s, umbral de monetizacion)
  python main.py --mode wordfill --duration 32 --tts local --voice Vivian
"""
import argparse
import secrets
import shutil
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

from paradoja.audio import build_bed
from paradoja.catalog import append_history, choose, entry_for, load_history, pick_mode, recent_posts, recent_titles, stats
from paradoja.clipboard import copy_file_to_clipboard
from paradoja.config import DEFAULT_PRESET, DURATION_PRESETS, MAX_DURATION, MIN_DURATION, VideoSpec, resolve_duration
from paradoja.encoder import FfmpegEncoder, pick_codec
from paradoja.metadata import MODE_LABEL, video_slug, write_metadata
from paradoja.renderer import GpuRenderer
from paradoja.scene import MODES, TYPES, build_scene
from paradoja.script_es import build_script
from paradoja.style import install_font
from paradoja.subtitles import build_ass
from paradoja.timeline import Timeline
from paradoja.tts import DEFAULT_EDGE_VOICE, DEFAULT_LOCAL_VOICE, LOCAL_VOICES, local_tts_python, synthesize_all

ROOT = Path(__file__).parent

MENU = """
==================================================================
   PARADOJA INFINITA  -  generador de Reels de alta retencion
==================================================================
  Duracion: {dur_label:<28} | Voz: {voice_label}
------------------------------------------------------------------
  [1] Aleatorio inteligente   (RECOMENDADO) prioriza retos de mayor
                              retencion y evita repetir contenido
  [2] Video mixto             2-3 retos (corto) o 5-6 (largo)
  [3] Elegir un reto concreto ({n_types} retos curados)
  [4] Cambiar duracion        Corto 28s / Largo 63s / Personalizado
  [5] Cambiar voz             Local humana GPU ({local_voices}) o Edge
  [6] Estadisticas y ultimos videos
  [0] Salir
------------------------------------------------------------------"""


def _effective_duration(args) -> float:
    if getattr(args, "duration", None) is not None:
        return resolve_duration(args.duration)
    return resolve_duration(getattr(args, "tiempo", DEFAULT_PRESET))


def _effective_voice(args) -> str:
    if getattr(args, "voice", None):
        return args.voice
    return DEFAULT_LOCAL_VOICE if args.tts == "local" else DEFAULT_EDGE_VOICE


def clean_work(work: Path) -> None:
    """Borra la cache de voz y el audio intermedio. Si el render fallo, deja solo el log y los subtitulos."""
    shutil.rmtree(work / "tts", ignore_errors=True)
    (work / "bed.wav").unlink(missing_ok=True)
    for folder in (work, work.parent):  # no dejar carpetas vacias
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def generate(mode: str, seed: int, args) -> int:
    """Genera un video (y su .txt) en output/<fecha>/<slug>/ y lo registra en el historial. No deja cache."""
    works = []
    try:
        return _generate(mode, seed, args, works)
    finally:
        if not args.keep_work:
            for work in works:
                clean_work(work)


def _generate(mode: str, seed: int, args, works: list) -> int:
    mode = pick_mode(mode, seed)
    spec = VideoSpec(duration=_effective_duration(args))
    scene = build_scene(seed, mode, spec)
    tl = Timeline(spec, scene)
    slug = video_slug(scene)
    folder = args.out / date.today().isoformat() / slug
    out = folder / f"{slug}.mp4"
    work = folder / "work"
    work.mkdir(parents=True, exist_ok=True)
    works.append(work)
    t0 = time.perf_counter()

    voice = _effective_voice(args)
    engine = args.tts
    print(f"\nFormato: {MODE_LABEL[mode]} | duracion: {spec.duration:.0f}s ({spec.preset_name}) | semilla: {seed} | paleta: {scene.palette.name}")
    if scene.acts:
        print("  Retos: " + ", ".join(TYPES[a.type].menu for a in scene.acts))
    print(f"[1/4] Voz ({'LOCAL Qwen3-TTS GPU: ' + voice if engine == 'local' else 'edge-tts: ' + voice})...")
    clips = synthesize_all(build_script(scene, tl), voice, work.resolve() / "tts", spec.duration, engine=engine)

    print("[2/4] Musica ritmica + SFX + subtitulos...")
    voice_spans = [(c.start, c.start + c.duration) for c in clips]
    bed = build_bed(work / "bed.wav", spec.duration, tl.sfx(), seed, loop=False, voice_spans=voice_spans)
    build_ass(work / "subs.ass", clips, tl, spec, font=install_font(work))

    print("[3/4] Render GPU + codificacion...")
    codec = pick_codec(args.codec)
    renderer = GpuRenderer(spec, scene)
    print(f"  GPU de render: {renderer.gpu_name} | codec: {codec}")
    if "nvidia" not in renderer.gpu_name.lower():
        print("  AVISO: OpenGL no usa la RTX 4060 (ver README, 'Forzar la RTX'). Funciona, pero mas lento.")
    enc = FfmpegEncoder(spec, codec, clips, bed, "subs.ass", out, work)
    try:
        for frame in renderer.frames(tl):
            enc.write(frame)
    finally:
        rc = enc.close()
    if rc != 0:
        print(f"FFmpeg fallo (codigo {rc}). Log: {work / 'ffmpeg.log'}")
        return rc

    # Portada tomada en t=0.25 s: gancho amarillo + primer reto ya visibles y nitidos desde el inicio
    cover = out.with_name(f"{slug}_portada.jpg")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "0.25", "-i", str(out), "-frames:v", "1", "-q:v", "2", str(cover)],
                   capture_output=True)

    history = load_history(args.out)
    meta, title, digest = write_metadata(out.with_suffix(".txt"), scene, tl, out.name, recent_titles(history),
                                         recent_posts(history))
    append_history(args.out, entry_for(scene, slug, title, digest))

    print("[4/4] Verificando...")
    info = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=codec_name,width,height,r_frame_rate:format=duration", "-of", "default=nw=1", str(out)],
        capture_output=True, text=True).stdout.split()
    print("  " + " | ".join(info))
    if not args.keep_work:
        shutil.rmtree(work, ignore_errors=True)
    post_file = meta.with_name(f"{meta.stem}_publicar.txt")
    copied = (not getattr(args, "no_copy", False)) and copy_file_to_clipboard(post_file)
    print(f"Listo en {time.perf_counter() - t0:.1f}s -> {out}\n  Metadata -> {meta}"
          + (f"\n  Portada  -> {cover}" if cover.exists() else "")
          + f"\n  Publicar -> {post_file}"
          + ("\n  El texto para publicar ya esta en el portapapeles: pegalo (Ctrl+V) en la publicacion." if copied else ""))
    return 0


def next_target(mode: str, seed, args) -> tuple:
    if seed is not None:
        return seed, pick_mode(mode, seed)
    if mode in ("random", "mix"):
        avoid = tuple(m for m in (getattr(args, "evitar", "") or "").split(",") if m)
        return choose(mode, load_history(args.out), VideoSpec(duration=_effective_duration(args)), avoid=avoid)
    return secrets.randbits(32), mode


def ask(prompt: str) -> str:
    try:
        return input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return "0"


def ask_count(default: int = 1) -> int:
    raw = ask(f"Cantidad de videos [{default}]: ") or str(default)
    return int(raw) if raw.isdigit() and int(raw) >= 1 else 0


def concrete_menu() -> str:
    order = []
    print("\n--- Elegir un reto concreto " + "-" * 38)
    for cat in dict.fromkeys(t.category for t in TYPES.values()):
        print(f"  {cat.upper()}")
        for t in TYPES.values():
            if t.category == cat:
                order.append(t.name)
                print(f"    [{len(order):>2}] {t.menu:<20} {t.desc}")
    print("    [ 0] Volver")
    raw = ask("Elige un reto: ")
    return order[int(raw) - 1] if raw.isdigit() and 1 <= int(raw) <= len(order) else ""


def duration_menu(args) -> None:
    print(f"\n--- Duracion del video ({MIN_DURATION:g} a {MAX_DURATION:g} s) ---")
    print(f"  [1] Corto  ({DURATION_PRESETS['corto']:.0f} s)  - Crecimiento / alta retencion en Reels (RECOMENDADO)")
    print(f"  [2] Largo  ({DURATION_PRESETS['largo']:.0f} s)  - Umbral >60 s para monetizacion una vez activa")
    print("  [3] Personalizado   - Escribe los segundos exactos (ej. 22, 35, 45, 63)")
    c = ask("Elige opcion [1-3]: ")
    if c == "1":
        args.tiempo, args.duration = "corto", None
    elif c == "2":
        args.tiempo, args.duration = "largo", None
    elif c == "3":
        raw = ask(f"Segundos ({MIN_DURATION:g}-{MAX_DURATION:g}): ")
        try:
            val = resolve_duration(raw)
            VideoSpec(duration=val)
            args.duration = val
        except ValueError as e:
            print(f"Valor no valido: {e}")


def voice_menu(args) -> None:
    has_local = local_tts_python() is not None
    print("\n--- Motor y voz ---")
    print(f"  Local GPU disponible: {'SI (.venv_tts Qwen3-TTS)' if has_local else 'NO'}")
    for idx, v in enumerate(LOCAL_VOICES, start=1):
        tag = " (RECOMENDADA)" if v in ("Aiden", "Vivian") else ""
        print(f"  [{idx}] Local GPU - {v}{tag}")
    print(f"  [{len(LOCAL_VOICES) + 1}] Edge-TTS online ({DEFAULT_EDGE_VOICE})")
    c = ask(f"Elige voz [1-{len(LOCAL_VOICES) + 1}]: ")
    if c.isdigit():
        k = int(c)
        if 1 <= k <= len(LOCAL_VOICES):
            args.tts, args.voice = "local", LOCAL_VOICES[k - 1]
        elif k == len(LOCAL_VOICES) + 1:
            args.tts, args.voice = "edge", DEFAULT_EDGE_VOICE


def interactive(args) -> int:
    while True:
        dur = _effective_duration(args)
        preset = VideoSpec(duration=dur).preset_name
        dur_label = f"{preset.upper()} ({dur:.0f}s)"
        voice_label = f"{'LOCAL ' if args.tts == 'local' else 'EDGE '}{_effective_voice(args)}"
        print(MENU.format(n_types=len(TYPES), dur_label=dur_label, voice_label=voice_label,
                          local_voices="/".join(LOCAL_VOICES[:3])))
        choice = ask("Elige una opcion [0-6]: ")
        if choice == "0":
            print("Hasta luego.")
            return 0
        if choice == "4":
            duration_menu(args)
            continue
        if choice == "5":
            voice_menu(args)
            continue
        if choice == "6":
            print("\n" + "\n".join(stats(load_history(args.out))))
            continue
        if choice not in ("1", "2", "3"):
            print("Opcion no valida.")
            continue

        mode, seed_raw = {"1": "random", "2": "mix"}.get(choice), ""
        if choice == "3":
            mode = concrete_menu()
            if not mode:
                continue
            seed_raw = ask("Semilla (Enter = aleatoria): ")
            if seed_raw and not seed_raw.lstrip("-").isdigit():
                print("Semilla no valida.")
                continue
        count = ask_count()
        if not count:
            print("Cantidad no valida.")
            continue
        for i in range(count):
            seed, fmt = next_target(mode, int(seed_raw) + i if seed_raw else None, args)
            try:
                generate(fmt, seed, args)
            except Exception as e:
                print(f"ERROR: {e}")
                break
        print()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=[*MODES, "random"], help="salta el menu y genera directamente")
    ap.add_argument("--count", type=int, default=1, help="videos a generar con --mode")
    ap.add_argument("--seed", type=int, default=None, help="semilla (por defecto: la mas novedosa segun el historial)")
    ap.add_argument("--tiempo", default=DEFAULT_PRESET,
                    help="preset o segundos: 'corto' (28s crecimiento), 'largo' (63s monetizacion) o numero 18-65")
    ap.add_argument("--duration", type=float, default=None, help="segundos exactos (18-65); sustituye a --tiempo")
    ap.add_argument("--tts", default="local", choices=["local", "edge"],
                    help="motor de voz: 'local' (Qwen3-TTS GPU, por defecto) o 'edge' (respaldo)")
    ap.add_argument("--voice", default=None,
                    help="voz: Aiden/Vivian/Serena/Ryan (local) o es-MX-JorgeNeural (edge)")
    ap.add_argument("--codec", default="auto", choices=["auto", "h264_nvenc", "hevc_nvenc", "libx264"])
    ap.add_argument("--out", type=Path, default=ROOT / "output")
    ap.add_argument("--keep-work", action="store_true", help="conserva audio/subtitulos/log intermedios")
    ap.add_argument("--no-copy", action="store_true", help="no copiar el texto de publicacion al portapapeles")
    ap.add_argument("--evitar", default="", metavar="FORMATO,FORMATO",
                    help="con --mode random, formatos que no se repiten si hay otros")
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if not args.mode:
        return interactive(args)
    rc = 0
    for i in range(args.count):
        seed, fmt = next_target(args.mode, (args.seed + i) if args.seed is not None else None, args)
        rc = generate(fmt, seed, args) or rc
    return rc


if __name__ == "__main__":
    sys.exit(main())
