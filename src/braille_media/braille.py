from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

try:
    import numpy as np
except Exception:  # pragma: no cover
    np = None

try:
    from PIL import Image, ImageDraw, ImageFont
except Exception:  # pragma: no cover
    Image = None
    ImageDraw = None
    ImageFont = None

VIDEO_EXTS = {
    ".mp4",
    ".mkv",
    ".webm",
    ".avi",
    ".mov",
    ".wmv",
    ".m4v",
    ".flv",
    ".mpg",
    ".mpeg",
}

ANSI_RESET = "\x1b[0m"


@dataclass
class RenderSettings:
    width: int = 120
    threshold: int = 150
    invert: bool = False
    aspect_ratio: float = 0.5


def is_video_path(path: str | Path) -> bool:
    return Path(path).suffix.lower() in VIDEO_EXTS


def _need_numpy() -> None:
    if np is None:
        raise RuntimeError("numpy is required. Install project dependencies first.")


def _need_pillow() -> None:
    if Image is None or ImageDraw is None or ImageFont is None:
        raise RuntimeError("Pillow is required. Install project dependencies first.")


def _target_dimensions(src_w: int, src_h: int, cols: int, aspect_ratio: float) -> tuple[int, int]:
    px_w = max(2, int(cols) * 2)
    px_h_float = (src_h / max(1, src_w)) * px_w * aspect_ratio
    px_h = max(4, int(round(px_h_float)))
    px_h -= px_h % 4
    if px_h < 4:
        px_h = 4
    return px_w, px_h


def normalize_gray_to_braille_grid(gray: np.ndarray, cols: int, aspect_ratio: float = 0.5) -> np.ndarray:
    _need_numpy()
    _need_pillow()
    if gray.ndim != 2:
        raise ValueError("gray frame must be 2D")

    src_h, src_w = gray.shape[:2]
    px_w, px_h = _target_dimensions(src_w, src_h, cols, aspect_ratio)

    # Nearest keeps strong edges for braille dots.
    pil = Image.fromarray(gray)
    resized = pil.resize((px_w, px_h), Image.Resampling.BILINEAR)
    return np.array(resized)


def gray_to_braille(gray: np.ndarray, settings: RenderSettings) -> str:
    _need_numpy()
    scaled = normalize_gray_to_braille_grid(gray, settings.width, settings.aspect_ratio)
    dots = scaled < int(settings.threshold)
    if settings.invert:
        dots = ~dots

    h, w = dots.shape
    lines: list[str] = []

    for y in range(0, h, 4):
        chars: list[str] = []
        for x in range(0, w, 2):
            block = dots[y : y + 4, x : x + 2]
            code = 0
            if block[0, 0]:
                code |= 0x01
            if block[1, 0]:
                code |= 0x02
            if block[2, 0]:
                code |= 0x04
            if block[0, 1]:
                code |= 0x08
            if block[1, 1]:
                code |= 0x10
            if block[2, 1]:
                code |= 0x20
            if block[3, 0]:
                code |= 0x40
            if block[3, 1]:
                code |= 0x80
            chars.append(chr(0x2800 + code) if code else " ")
        lines.append("".join(chars).rstrip())

    return "\n".join(lines)


def bgr_to_braille(frame_bgr: np.ndarray, settings: RenderSettings) -> str:
    _need_numpy()
    if frame_bgr.ndim != 3 or frame_bgr.shape[2] < 3:
        raise ValueError("frame must be BGR image")

    # BGR -> luminance
    b = frame_bgr[:, :, 0].astype(np.float32)
    g = frame_bgr[:, :, 1].astype(np.float32)
    r = frame_bgr[:, :, 2].astype(np.float32)
    gray = np.clip(0.0722 * b + 0.7152 * g + 0.2126 * r, 0, 255).astype(np.uint8)
    return gray_to_braille(gray, settings)


def bgr_to_ascii(
    frame_bgr: np.ndarray,
    cols: int,
    invert: bool = False,
    aspect_ratio: float = 0.5,
) -> str:
    _need_numpy()
    _need_pillow()
    if frame_bgr.ndim != 3 or frame_bgr.shape[2] < 3:
        raise ValueError("frame must be BGR image")

    # Light -> dense char (classic ASCII art)
    palette = " .,:;irsXA253hMHGS#9B&@"
    max_idx = len(palette) - 1

    b = frame_bgr[:, :, 0].astype(np.float32)
    g = frame_bgr[:, :, 1].astype(np.float32)
    r = frame_bgr[:, :, 2].astype(np.float32)
    gray = np.clip(0.0722 * b + 0.7152 * g + 0.2126 * r, 0, 255).astype(np.uint8)

    src_h, src_w = gray.shape[:2]
    out_w = max(20, int(cols))
    out_h_f = (src_h / max(1, src_w)) * out_w * aspect_ratio
    out_h = max(8, int(round(out_h_f)))

    pil = Image.fromarray(gray)
    scaled = np.array(pil.resize((out_w, out_h), Image.Resampling.BILINEAR))

    lines: list[str] = []
    for y in range(out_h):
        chars: list[str] = []
        for x in range(out_w):
            v = int(scaled[y, x])
            if invert:
                v = 255 - v
            idx = int(round((255 - v) * max_idx / 255.0))
            idx = max(0, min(max_idx, idx))
            chars.append(palette[idx])
        lines.append("".join(chars).rstrip())

    return "\n".join(lines)


def normalize_bgr_to_braille_grid(frame_bgr: np.ndarray, cols: int, aspect_ratio: float = 0.5) -> np.ndarray:
    _need_numpy()
    _need_pillow()
    if frame_bgr.ndim != 3 or frame_bgr.shape[2] < 3:
        raise ValueError("frame must be BGR image")

    src_h, src_w = frame_bgr.shape[:2]
    px_w, px_h = _target_dimensions(src_w, src_h, cols, aspect_ratio)

    rgb = frame_bgr[:, :, :3][:, :, ::-1]
    pil = Image.fromarray(rgb, mode="RGB")
    resized = pil.resize((px_w, px_h), Image.Resampling.BILINEAR)
    return np.array(resized)


def _rgb_to_ansi256(r: int, g: int, b: int) -> int:
    # 6x6x6 color cube mapping (16-231)
    r6 = int(round((r / 255.0) * 5))
    g6 = int(round((g / 255.0) * 5))
    b6 = int(round((b / 255.0) * 5))
    return 16 + 36 * r6 + 6 * g6 + b6


def _ansi_fg(r: int, g: int, b: int, mode: str) -> str:
    if mode == "truecolor":
        return f"\x1b[38;2;{r};{g};{b}m"
    if mode == "ansi256":
        return f"\x1b[38;5;{_rgb_to_ansi256(r, g, b)}m"
    raise ValueError(f"unsupported color mode: {mode}")


def _ansi_fg_bg(fg: tuple[int, int, int], bg: tuple[int, int, int], mode: str) -> str:
    if mode == "truecolor":
        return (
            f"\x1b[38;2;{fg[0]};{fg[1]};{fg[2]}m"
            f"\x1b[48;2;{bg[0]};{bg[1]};{bg[2]}m"
        )
    if mode == "ansi256":
        return f"\x1b[38;5;{_rgb_to_ansi256(*fg)}m\x1b[48;5;{_rgb_to_ansi256(*bg)}m"
    raise ValueError(f"unsupported color mode: {mode}")


def bgr_to_ansi_braille(
    frame_bgr: np.ndarray,
    settings: RenderSettings,
    color_mode: str = "ansi256",
) -> str:
    _need_numpy()
    if color_mode not in {"ansi256", "truecolor"}:
        raise ValueError("color_mode must be 'ansi256' or 'truecolor'")

    rgb_scaled = normalize_bgr_to_braille_grid(frame_bgr, settings.width, settings.aspect_ratio)

    r = rgb_scaled[:, :, 0].astype(np.float32)
    g = rgb_scaled[:, :, 1].astype(np.float32)
    b = rgb_scaled[:, :, 2].astype(np.float32)
    gray = np.clip(0.2126 * r + 0.7152 * g + 0.0722 * b, 0, 255).astype(np.uint8)

    dots = gray < int(settings.threshold)
    if settings.invert:
        dots = ~dots

    h, w = dots.shape
    lines: list[str] = []

    for y in range(0, h, 4):
        parts: list[str] = []
        last_ansi = ""
        for x in range(0, w, 2):
            block = dots[y : y + 4, x : x + 2]
            code = 0
            if block[0, 0]:
                code |= 0x01
            if block[1, 0]:
                code |= 0x02
            if block[2, 0]:
                code |= 0x04
            if block[0, 1]:
                code |= 0x08
            if block[1, 1]:
                code |= 0x10
            if block[2, 1]:
                code |= 0x20
            if block[3, 0]:
                code |= 0x40
            if block[3, 1]:
                code |= 0x80

            if code == 0:
                if last_ansi:
                    parts.append(ANSI_RESET)
                    last_ansi = ""
                parts.append(" ")
                continue

            cell_rgb = rgb_scaled[y : y + 4, x : x + 2, :3]
            avg = cell_rgb.mean(axis=(0, 1))
            ansi = _ansi_fg(int(avg[0]), int(avg[1]), int(avg[2]), color_mode)
            if ansi != last_ansi:
                parts.append(ansi)
                last_ansi = ansi
            parts.append(chr(0x2800 + code))

        line = "".join(parts).rstrip()
        if last_ansi:
            line += ANSI_RESET
        lines.append(line)

    return "\n".join(lines)


def bgr_to_ansi_blocks(
    frame_bgr: np.ndarray,
    cols: int,
    color_mode: str = "ansi256",
    aspect_ratio: float = 1.0,
) -> str:
    """Render full-color ANSI art using upper-half block chars (▀).

    Each terminal cell carries two vertical pixels:
    - foreground color: top pixel
    - background color: bottom pixel
    This gives a dense, high-detail representation for video in terminal.
    """
    _need_numpy()
    _need_pillow()
    if frame_bgr.ndim != 3 or frame_bgr.shape[2] < 3:
        raise ValueError("frame must be BGR image")
    if color_mode not in {"ansi256", "truecolor"}:
        raise ValueError("color_mode must be 'ansi256' or 'truecolor'")

    src_h, src_w = frame_bgr.shape[:2]
    px_w = max(2, int(cols))
    px_h_float = (src_h / max(1, src_w)) * px_w * float(aspect_ratio)
    px_h = max(2, int(round(px_h_float)))
    if px_h % 2 != 0:
        px_h += 1

    rgb = frame_bgr[:, :, :3][:, :, ::-1]
    pil = Image.fromarray(rgb, mode="RGB")
    scaled = np.array(pil.resize((px_w, px_h), Image.Resampling.BILINEAR))

    lines: list[str] = []
    for y in range(0, px_h, 2):
        parts: list[str] = []
        last = ""
        for x in range(px_w):
            top = scaled[y, x]
            bottom = scaled[y + 1, x]
            fg = (int(top[0]), int(top[1]), int(top[2]))
            bg = (int(bottom[0]), int(bottom[1]), int(bottom[2]))
            ansi = _ansi_fg_bg(fg, bg, color_mode)
            if ansi != last:
                parts.append(ansi)
                last = ansi
            parts.append("▀")

        line = "".join(parts)
        if last:
            line += ANSI_RESET
        lines.append(line)

    return "\n".join(lines)


def detect_default_braille_font() -> str | None:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansMono-Regular.ttf",
    ]
    for c in candidates:
        if Path(c).is_file():
            return c
    return None


def braille_text_to_image(
    text: str,
    invert: bool = False,
    point_size: int = 14,
    font_path: str | None = None,
    padding: int = 8,
) -> Image.Image:
    _need_pillow()
    bg = (0, 0, 0) if invert else (255, 255, 255)
    fg = (255, 255, 255) if invert else (0, 0, 0)

    font = None
    if font_path:
        try:
            font = ImageFont.truetype(font_path, point_size)
        except OSError:
            font = None
    if font is None:
        fallback = detect_default_braille_font()
        if fallback:
            font = ImageFont.truetype(fallback, point_size)
        else:
            font = ImageFont.load_default()

    lines = text.splitlines() or [""]
    probe = Image.new("RGB", (10, 10), color=bg)
    draw = ImageDraw.Draw(probe)

    max_w = 0
    line_h = 0
    for line in lines:
        bbox = draw.textbbox((0, 0), line or " ", font=font)
        max_w = max(max_w, bbox[2] - bbox[0])
        line_h = max(line_h, bbox[3] - bbox[1])

    line_h = max(line_h, point_size)
    width = max_w + padding * 2
    height = line_h * len(lines) + padding * 2

    out = Image.new("RGB", (max(width, 1), max(height, 1)), color=bg)
    d = ImageDraw.Draw(out)
    y = padding
    for line in lines:
        d.text((padding, y), line, font=font, fill=fg)
        y += line_h
    return out


def save_braille_png(text: str, output: Path, invert: bool = False, point_size: int = 14) -> None:
    img = braille_text_to_image(text, invert=invert, point_size=point_size)
    output.parent.mkdir(parents=True, exist_ok=True)
    img.save(output)


def save_braille_gif(
    frames: Iterable[str],
    output: Path,
    invert: bool = False,
    point_size: int = 14,
    duration_ms: int = 80,
) -> None:
    imgs = [braille_text_to_image(f, invert=invert, point_size=point_size) for f in frames]
    if not imgs:
        raise ValueError("no frames")

    output.parent.mkdir(parents=True, exist_ok=True)
    first, rest = imgs[0], imgs[1:]
    first.save(
        output,
        save_all=True,
        append_images=rest,
        duration=max(1, int(duration_ms)),
        loop=0,
        optimize=False,
    )
