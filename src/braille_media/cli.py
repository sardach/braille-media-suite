from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import time
from dataclasses import asdict

from .audio import AudioEngine, AudioPrefs, ExternalVideoAudioPlayer, VideoAudioPrefs
from .braille import (
    RenderSettings,
    bgr_to_ascii,
    bgr_to_ansi_blocks,
    bgr_to_ansi_braille,
    bgr_to_braille,
    is_video_path,
    save_braille_gif,
    save_braille_png,
)
from .config import AppConfig, Profile, config_path, load_config, save_config
from .doctor import run_doctor
from .plugins import PluginManager, write_example_plugin
from .subtitles import cue_at, parse_srt_or_vtt


def ensure_cv2(ffmpeg_read_attempts: int | None = None, opencv_log_level: str = "error"):
    if ffmpeg_read_attempts is not None and ffmpeg_read_attempts > 0:
        os.environ["OPENCV_FFMPEG_READ_ATTEMPTS"] = str(int(ffmpeg_read_attempts))
    ffmpeg_lvl = {
        "silent": "0",
        "error": "16",
        "warning": "24",
        "info": "32",
        "debug": "48",
    }
    os.environ["OPENCV_FFMPEG_LOGLEVEL"] = ffmpeg_lvl.get(opencv_log_level, "16")

    try:
        import cv2
    except Exception as exc:
        print("Missing OpenCV. Install with: pip install -r requirements.txt", file=sys.stderr)
        raise SystemExit(2) from exc

    lvl_map = {
        "silent": cv2.utils.logging.LOG_LEVEL_SILENT,
        "error": cv2.utils.logging.LOG_LEVEL_ERROR,
        "warning": cv2.utils.logging.LOG_LEVEL_WARNING,
        "info": cv2.utils.logging.LOG_LEVEL_INFO,
        "debug": cv2.utils.logging.LOG_LEVEL_DEBUG,
    }
    try:
        cv2.utils.logging.setLogLevel(lvl_map.get(opencv_log_level, cv2.utils.logging.LOG_LEVEL_ERROR))
    except Exception:
        pass

    return cv2


def make_settings(args: argparse.Namespace, profile: Profile) -> RenderSettings:
    width = args.width if args.width is not None else profile.width
    threshold = args.threshold if args.threshold is not None else profile.threshold
    invert = args.invert if args.invert is not None else profile.invert
    return RenderSettings(width=max(20, int(width)), threshold=max(0, min(255, int(threshold))), invert=bool(invert))


def detect_terminal_braille_cols(fallback: int = 120) -> int:
    cols = shutil.get_terminal_size((fallback, 40)).columns
    # Leave margin to avoid wrapping artifacts on right edge.
    return max(40, min(500, cols - 2))


def resolve_color_mode(requested: str) -> str:
    if requested in {"off", "ansi256", "truecolor"}:
        return requested

    if os.environ.get("NO_COLOR") is not None:
        return "off"
    if not sys.stdout.isatty():
        return "off"

    term = os.environ.get("TERM", "").lower()
    if not term or term == "dumb":
        return "off"

    color_term = os.environ.get("COLORTERM", "").lower()
    if "truecolor" in color_term or "24bit" in color_term:
        return "truecolor"

    if "256color" in term:
        return "ansi256"
    return "ansi256"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="braille-media", description="Braille Media Suite CLI")
    p.add_argument("--profile", default=None, help="Profile name from config")

    sub = p.add_subparsers(dest="cmd", required=True)

    play = sub.add_parser("play", help="Play image or video as braille")
    play.add_argument("path")
    play.add_argument("--mode", choices=["auto", "image", "video"], default="auto")
    play.add_argument(
        "--render-mode",
        choices=["braille", "ansi-blocks", "ascii"],
        default="braille",
        help="Terminal renderer: braille, ANSI blocks, or ASCII art",
    )
    play.add_argument("--width", type=int)
    play.add_argument("--threshold", type=int)
    play.add_argument("--invert", dest="invert", action="store_true")
    play.add_argument("--no-invert", dest="invert", action="store_false")
    play.set_defaults(invert=None)
    play.add_argument("--fps", type=float)
    play.add_argument("--loop", action="store_true")
    play.add_argument("--no-clear", action="store_true")
    play.add_argument(
        "--fit-terminal",
        dest="fit_terminal",
        action="store_true",
        default=True,
        help="Auto-fit width to terminal columns (default on)",
    )
    play.add_argument(
        "--no-fit-terminal",
        dest="fit_terminal",
        action="store_false",
        help="Disable terminal auto-fit and use profile/default width",
    )
    play.add_argument(
        "--speak",
        action="store_true",
        help="Enable TTS speech for status/subtitle cues (opt-in)",
    )
    play.add_argument(
        "--color",
        choices=["auto", "off", "ansi256", "truecolor"],
        default="auto",
        help="ANSI color mode for braille output (default: auto)",
    )
    play.add_argument(
        "--no-color",
        action="store_const",
        const="off",
        dest="color",
        help="Disable ANSI colors",
    )
    play.add_argument("--subtitle", help="SRT/VTT subtitle file for speech follow")
    play.add_argument("--mute", action="store_true", help="Disable original video audio playback")
    play.add_argument(
        "--audio-backend",
        choices=["auto", "ffplay", "mpv"],
        default="auto",
        help="Backend for video audio playback",
    )
    play.add_argument(
        "--audio-volume",
        type=int,
        default=100,
        help="Video audio volume (0..100)",
    )
    play.add_argument(
        "--audio-debug",
        action="store_true",
        help="Do not silence external audio backend logs",
    )
    play.add_argument(
        "--ffmpeg-read-attempts",
        type=int,
        default=16384,
        help="OpenCV FFmpeg read attempts for multi-stream/corrupt media",
    )
    play.add_argument(
        "--max-read-failures",
        type=int,
        default=240,
        help="Consecutive frame-read failures tolerated before restart/stop",
    )
    play.add_argument(
        "--seek-on-fail-ms",
        type=float,
        default=120.0,
        help="Milliseconds to skip forward on each decode failure",
    )
    play.add_argument(
        "--max-reopen-attempts",
        type=int,
        default=8,
        help="How many times to reopen decoder before giving up",
    )
    play.add_argument(
        "--opencv-log-level",
        choices=["silent", "error", "warning", "info", "debug"],
        default="error",
        help="OpenCV log verbosity",
    )

    conv = sub.add_parser("convert", help="Convert one image/video frame to braille txt")
    conv.add_argument("path")
    conv.add_argument("--out", required=True)
    conv.add_argument("--width", type=int)
    conv.add_argument("--threshold", type=int)
    conv.add_argument("--invert", dest="invert", action="store_true")
    conv.add_argument("--no-invert", dest="invert", action="store_false")
    conv.set_defaults(invert=None)
    conv.add_argument("--time", type=float, default=0.0, help="video timestamp in seconds")

    exp = sub.add_parser("export", help="Export braille artifacts")
    exp.add_argument("path")
    exp.add_argument("--out-dir", required=True)
    exp.add_argument("--png", action="store_true")
    exp.add_argument("--gif", action="store_true")
    exp.add_argument("--width", type=int)
    exp.add_argument("--threshold", type=int)
    exp.add_argument("--invert", dest="invert", action="store_true")
    exp.add_argument("--no-invert", dest="invert", action="store_false")
    exp.set_defaults(invert=None)
    exp.add_argument("--fps", type=float, default=12.0)
    exp.add_argument("--seconds", type=float, default=3.0)
    exp.add_argument("--point-size", type=int, default=14)

    prof = sub.add_parser("profile", help="Manage profiles")
    prof_sub = prof.add_subparsers(dest="profile_cmd", required=True)
    prof_sub.add_parser("list")

    prof_show = prof_sub.add_parser("show")
    prof_show.add_argument("name", nargs="?", default=None)

    prof_default = prof_sub.add_parser("set-default")
    prof_default.add_argument("name")

    prof_save = prof_sub.add_parser("save")
    prof_save.add_argument("name")
    prof_save.add_argument("--width", type=int, required=True)
    prof_save.add_argument("--threshold", type=int, required=True)
    prof_save.add_argument("--invert", action="store_true")
    prof_save.add_argument("--fps", type=float, default=24.0)
    prof_save.add_argument("--tts-enabled", action="store_true")
    prof_save.add_argument("--tts-rate", type=float, default=1.0)
    prof_save.add_argument("--tts-voice", default="")

    plug = sub.add_parser("plugin", help="Manage plugins")
    plug_sub = plug.add_subparsers(dest="plugin_cmd", required=True)
    plug_sub.add_parser("list")
    plug_sub.add_parser("init-example")

    sub.add_parser("doctor", help="Run environment diagnostics")

    return p.parse_args(argv)


def get_profile(cfg: AppConfig, selected: str | None) -> Profile:
    name = selected or cfg.default_profile
    return cfg.profiles.get(name, cfg.profiles["default"])


def path_mode(path: str, requested: str) -> str:
    if requested != "auto":
        return requested
    return "video" if is_video_path(path) else "image"


def render_frame(
    cv2,
    frame,
    settings: RenderSettings,
    color_mode: str = "off",
    render_mode: str = "braille",
) -> str:
    if render_mode == "ascii":
        return bgr_to_ascii(
            frame,
            cols=settings.width,
            invert=settings.invert,
            aspect_ratio=settings.aspect_ratio,
        )
    if render_mode == "ansi-blocks":
        cm = color_mode
        if cm == "off":
            cm = "ansi256"
        return bgr_to_ansi_blocks(frame, cols=settings.width, color_mode=cm)
    if color_mode in {"ansi256", "truecolor"}:
        return bgr_to_ansi_braille(frame, settings, color_mode=color_mode)
    return bgr_to_braille(frame, settings)


def cmd_play(args: argparse.Namespace, cfg: AppConfig) -> int:
    cv2 = ensure_cv2(
        ffmpeg_read_attempts=args.ffmpeg_read_attempts,
        opencv_log_level=args.opencv_log_level,
    )
    if not os.path.exists(args.path):
        print(f"Missing path: {args.path}", file=sys.stderr)
        return 1

    profile = get_profile(cfg, args.profile)
    settings = make_settings(args, profile)
    if args.width is None and args.fit_terminal:
        settings.width = detect_terminal_braille_cols(settings.width)
    mode = path_mode(args.path, args.mode)
    color_mode = resolve_color_mode(args.color)

    prefs = AudioPrefs(enabled=bool(args.speak), rate=profile.tts_rate, voice=profile.tts_voice)
    audio = AudioEngine(prefs)

    plugins = PluginManager()
    plugins.discover()

    subtitles = []
    if args.subtitle:
        subtitles = parse_srt_or_vtt(args.subtitle)

    clear = not args.no_clear
    video_audio: ExternalVideoAudioPlayer | None = None
    if clear:
        sys.stdout.write("\x1b[2J\x1b[H\x1b[?25l")
        sys.stdout.flush()

    context = {
        "mode": mode,
        "path": args.path,
        "settings": asdict(settings),
    }
    plugins.fire("on_start", context=context)
    audio.cue("start")

    last_subtitle = None

    try:
        if mode == "image":
            frame = cv2.imread(args.path, cv2.IMREAD_COLOR)
            if frame is None:
                print(f"Unable to load image: {args.path}", file=sys.stderr)
                return 1
            txt = render_frame(
                cv2,
                frame,
                settings,
                color_mode=color_mode,
                render_mode=args.render_mode,
            )
            if clear:
                sys.stdout.write("\x1b[H")
            sys.stdout.write(txt + "\n")
            sys.stdout.flush()
            plugins.fire("on_frame", context=context, frame_idx=0, text=txt)
            return 0

        cap = cv2.VideoCapture(args.path)
        if not cap.isOpened():
            print(f"Unable to open video: {args.path}", file=sys.stderr)
            return 1

        if not args.mute:
            video_audio = ExternalVideoAudioPlayer(
                args.path,
                VideoAudioPrefs(
                    enabled=True,
                    backend=args.audio_backend,
                    volume=args.audio_volume,
                    debug=args.audio_debug,
                ),
            )
            video_audio.start()

        native_fps = cap.get(cv2.CAP_PROP_FPS)
        if native_fps <= 1:
            native_fps = 24.0
        target_fps = args.fps if args.fps else profile.fps if profile.fps else native_fps
        frame_interval = 1.0 / max(1.0, float(target_fps))
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        duration_ms = (frame_count / native_fps) * 1000.0 if frame_count > 0 and native_fps > 0 else 0.0
        max_failures = max(1, int(args.max_read_failures))
        seek_on_fail_ms = max(1.0, float(args.seek_on_fail_ms))
        max_reopen_attempts = max(0, int(args.max_reopen_attempts))

        idx = 0
        read_failures = 0
        reopen_attempts = 0
        last_good_ms = 0.0
        while True:
            t0 = time.perf_counter()
            ok, frame = cap.read()
            if not ok:
                read_failures += 1
                pos_ms = float(cap.get(cv2.CAP_PROP_POS_MSEC) or 0.0)
                near_end = duration_ms > 0 and pos_ms >= max(0.0, duration_ms - 250.0)

                if near_end and args.loop:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    if video_audio:
                        video_audio.restart()
                    idx = 0
                    last_good_ms = 0.0
                    read_failures = 0
                    continue
                if near_end and not args.loop and read_failures >= 3:
                    break

                recover_ms = max(0.0, last_good_ms + seek_on_fail_ms * read_failures)
                if duration_ms > 0:
                    recover_ms = min(recover_ms, max(0.0, duration_ms - 1.0))
                cap.set(cv2.CAP_PROP_POS_MSEC, recover_ms)

                if read_failures >= max_failures:
                    if reopen_attempts < max_reopen_attempts:
                        reopen_attempts += 1
                        cap.release()
                        cap = cv2.VideoCapture(args.path)
                        if cap.isOpened():
                            if duration_ms > 0:
                                cap.set(cv2.CAP_PROP_POS_MSEC, min(last_good_ms + seek_on_fail_ms, max(0.0, duration_ms - 1.0)))
                            else:
                                cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, last_good_ms + seek_on_fail_ms))
                            read_failures = 0
                            continue
                        # if reopen fails, continue to fallback logic below
                    if args.loop:
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        if video_audio:
                            video_audio.restart()
                        idx = 0
                        last_good_ms = 0.0
                        read_failures = 0
                        continue
                    break

                # Transient decode error: skip and keep going.
                time.sleep(min(frame_interval, 0.01))
                continue

            read_failures = 0
            reopen_attempts = 0
            pos_now = float(cap.get(cv2.CAP_PROP_POS_MSEC) or 0.0)
            if pos_now > 0:
                last_good_ms = pos_now

            txt = render_frame(
                cv2,
                frame,
                settings,
                color_mode=color_mode,
                render_mode=args.render_mode,
            )
            if clear:
                sys.stdout.write("\x1b[H")
            sys.stdout.write(txt + "\n")
            sys.stdout.flush()
            plugins.fire("on_frame", context=context, frame_idx=idx, text=txt)

            if subtitles:
                now_s = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
                cue = cue_at(subtitles, now_s)
                if cue and cue.text != last_subtitle:
                    last_subtitle = cue.text
                    audio.speak(cue.text)

            idx += 1
            elapsed = time.perf_counter() - t0
            wait = frame_interval - elapsed
            if wait > 0:
                time.sleep(wait)

        cap.release()
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        plugins.fire("on_stop", context=context)
        audio.cue("stop")
        if video_audio:
            video_audio.stop()
        if clear:
            sys.stdout.write("\x1b[0m\x1b[?25h\n")
            sys.stdout.flush()


def cmd_convert(args: argparse.Namespace, cfg: AppConfig) -> int:
    cv2 = ensure_cv2()
    if not os.path.exists(args.path):
        print(f"Missing path: {args.path}", file=sys.stderr)
        return 1

    profile = get_profile(cfg, args.profile)
    settings = make_settings(args, profile)

    if is_video_path(args.path):
        cap = cv2.VideoCapture(args.path)
        if not cap.isOpened():
            print(f"Unable to open video: {args.path}", file=sys.stderr)
            return 1
        cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, float(args.time)) * 1000.0)
        ok, frame = cap.read()
        cap.release()
        if not ok:
            print("Could not read frame at requested timestamp", file=sys.stderr)
            return 1
    else:
        frame = cv2.imread(args.path, cv2.IMREAD_COLOR)
        if frame is None:
            print(f"Unable to load image: {args.path}", file=sys.stderr)
            return 1

    txt = render_frame(cv2, frame, settings)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(txt + "\n", encoding="utf-8")
    print(out)
    return 0


def cmd_export(args: argparse.Namespace, cfg: AppConfig) -> int:
    cv2 = ensure_cv2()
    if not (args.png or args.gif):
        print("Select at least one export type: --png and/or --gif", file=sys.stderr)
        return 2

    profile = get_profile(cfg, args.profile)
    settings = make_settings(args, profile)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    stem = Path(args.path).name

    frames: list[str] = []
    if is_video_path(args.path):
        cap = cv2.VideoCapture(args.path)
        if not cap.isOpened():
            print(f"Unable to open video: {args.path}", file=sys.stderr)
            return 1

        total = max(1, int(max(0.1, args.seconds) * max(1.0, args.fps)))
        src_fps = cap.get(cv2.CAP_PROP_FPS)
        if src_fps <= 1:
            src_fps = 24.0
        step = max(1, int(round(src_fps / max(1.0, args.fps))))

        i = 0
        while i < total:
            ok, frame = cap.read()
            if not ok:
                break
            txt = render_frame(cv2, frame, settings)
            frames.append(txt)
            i += 1
            for _ in range(step - 1):
                if not cap.read()[0]:
                    break
        cap.release()
    else:
        frame = cv2.imread(args.path, cv2.IMREAD_COLOR)
        if frame is None:
            print(f"Unable to load image: {args.path}", file=sys.stderr)
            return 1
        frames = [render_frame(cv2, frame, settings)]

    if not frames:
        print("No frames rendered for export", file=sys.stderr)
        return 1

    if args.png:
        png_out = out_dir / f"{stem}.braille.png"
        save_braille_png(frames[0], png_out, invert=settings.invert, point_size=args.point_size)
        print(f"PNG: {png_out}")

    if args.gif:
        gif_out = out_dir / f"{stem}.braille.gif"
        duration = int(1000 / max(1.0, args.fps))
        save_braille_gif(frames, gif_out, invert=settings.invert, point_size=args.point_size, duration_ms=duration)
        print(f"GIF: {gif_out}")

    return 0


def cmd_profile(args: argparse.Namespace, cfg: AppConfig) -> int:
    if args.profile_cmd == "list":
        for name in sorted(cfg.profiles):
            marker = "*" if name == cfg.default_profile else " "
            print(f"{marker} {name}")
        return 0

    if args.profile_cmd == "show":
        name = args.name or cfg.default_profile
        prof = cfg.profiles.get(name)
        if prof is None:
            print(f"Unknown profile: {name}", file=sys.stderr)
            return 1
        print(json.dumps(asdict(prof), indent=2, ensure_ascii=False))
        return 0

    if args.profile_cmd == "set-default":
        if args.name not in cfg.profiles:
            print(f"Unknown profile: {args.name}", file=sys.stderr)
            return 1
        cfg.default_profile = args.name
        path = save_config(cfg)
        print(path)
        return 0

    if args.profile_cmd == "save":
        cfg.profiles[args.name] = Profile(
            width=max(20, args.width),
            threshold=max(0, min(255, args.threshold)),
            invert=bool(args.invert),
            fps=max(1.0, args.fps),
            tts_enabled=bool(args.tts_enabled),
            tts_rate=max(0.5, min(2.0, args.tts_rate)),
            tts_voice=args.tts_voice,
        )
        path = save_config(cfg)
        print(path)
        return 0

    return 2


def cmd_plugin(args: argparse.Namespace) -> int:
    if args.plugin_cmd == "list":
        pm = PluginManager()
        items = pm.discover()
        if not items:
            print("No plugins found")
            return 0
        for p in items:
            print(f"{p.name}\t{p.path}")
        return 0

    if args.plugin_cmd == "init-example":
        p = write_example_plugin()
        print(p)
        return 0

    return 2


def cmd_doctor() -> int:
    checks = run_doctor()
    failed = False
    for c in checks:
        status = "OK" if c.ok else "FAIL"
        print(f"[{status}] {c.name}: {c.detail}")
        if not c.ok and c.name in {"opencv", "numpy", "pillow"}:
            failed = True
    print(f"Config file: {config_path()}")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cfg = load_config()

    if args.cmd == "play":
        return cmd_play(args, cfg)
    if args.cmd == "convert":
        return cmd_convert(args, cfg)
    if args.cmd == "export":
        return cmd_export(args, cfg)
    if args.cmd == "profile":
        return cmd_profile(args, cfg)
    if args.cmd == "plugin":
        return cmd_plugin(args)
    if args.cmd == "doctor":
        return cmd_doctor()

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
