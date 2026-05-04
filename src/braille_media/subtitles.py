from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re


@dataclass
class Cue:
    start_sec: float
    end_sec: float
    text: str


TIME_RE_SRT = re.compile(
    r"(?P<h>\d{2}):(?P<m>\d{2}):(?P<s>\d{2}),(?P<ms>\d{3})"
)
TIME_RE_VTT = re.compile(
    r"(?:(?P<h>\d{2}):)?(?P<m>\d{2}):(?P<s>\d{2})\.(?P<ms>\d{3})"
)


def _to_sec(h: int, m: int, s: int, ms: int) -> float:
    return h * 3600 + m * 60 + s + ms / 1000.0


def _parse_time(token: str) -> float:
    m = TIME_RE_SRT.fullmatch(token.strip())
    if m:
        return _to_sec(int(m["h"]), int(m["m"]), int(m["s"]), int(m["ms"]))
    m = TIME_RE_VTT.fullmatch(token.strip())
    if m:
        h = int(m["h"] or "0")
        return _to_sec(h, int(m["m"]), int(m["s"]), int(m["ms"]))
    raise ValueError(f"invalid subtitle time: {token}")


def parse_srt_or_vtt(path: str | Path) -> list[Cue]:
    p = Path(path)
    text = p.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    if text.startswith("WEBVTT"):
        text = "\n".join(text.splitlines()[1:]).lstrip("\n")

    chunks = [c.strip() for c in text.split("\n\n") if c.strip()]
    out: list[Cue] = []

    for ch in chunks:
        lines = ch.splitlines()
        if not lines:
            continue

        time_line_idx = 0
        if "-->" not in lines[0] and len(lines) > 1:
            time_line_idx = 1
        if "-->" not in lines[time_line_idx]:
            continue

        tline = lines[time_line_idx]
        left, right = [s.strip() for s in tline.split("-->", 1)]
        start = _parse_time(left.split()[0])
        end = _parse_time(right.split()[0])
        body = "\n".join(lines[time_line_idx + 1 :]).strip()
        if body:
            out.append(Cue(start_sec=start, end_sec=end, text=body))

    out.sort(key=lambda c: c.start_sec)
    return out


def cue_at(cues: list[Cue], t_sec: float) -> Cue | None:
    for c in cues:
        if c.start_sec <= t_sec <= c.end_sec:
            return c
    return None
