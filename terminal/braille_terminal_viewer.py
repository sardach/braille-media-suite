#!/usr/bin/env python3
"""Compatibility wrapper for legacy command path.

Use `braille-media play ...` for the full CLI.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from braille_media.cli import main  # noqa: E402


def _legacy_to_new(argv: list[str]) -> list[str]:
    # old invocation: braille_terminal_viewer.py <path> [opts]
    # new invocation: braille-media play <path> [opts]
    if not argv:
        return ["play", "--help"]

    known_sub = {"play", "convert", "export", "profile", "plugin", "doctor"}
    if argv[0] in known_sub:
        return argv

    return ["play", *argv]


if __name__ == "__main__":
    raise SystemExit(main(_legacy_to_new(sys.argv[1:])))
