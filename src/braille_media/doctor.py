from __future__ import annotations

import platform
import shutil
from dataclasses import dataclass


@dataclass
class Check:
    name: str
    ok: bool
    detail: str


def run_doctor() -> list[Check]:
    out: list[Check] = []

    out.append(Check("python", True, platform.python_version()))

    try:
        import numpy  # noqa: F401

        out.append(Check("numpy", True, "installed"))
    except Exception:
        out.append(Check("numpy", False, "missing"))

    try:
        import cv2  # noqa: F401

        out.append(Check("opencv", True, "installed"))
    except Exception:
        out.append(Check("opencv", False, "missing"))

    try:
        import PIL  # noqa: F401

        out.append(Check("pillow", True, "installed"))
    except Exception:
        out.append(Check("pillow", False, "missing"))

    for cmd in ("spd-say", "espeak", "say"):
        ok = shutil.which(cmd) is not None
        out.append(Check(f"tts:{cmd}", ok, "found" if ok else "not found"))

    return out
