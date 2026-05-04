from __future__ import annotations

import unittest

import numpy as np

from braille_media.braille import ANSI_RESET, RenderSettings, bgr_to_ansi_blocks, bgr_to_ansi_braille


class BrailleAnsiColorTests(unittest.TestCase):
    def test_ansi256_render_contains_escape_and_reset(self) -> None:
        # Solid red in BGR
        frame = np.zeros((4, 2, 3), dtype=np.uint8)
        frame[:, :, 2] = 255

        txt = bgr_to_ansi_braille(
            frame,
            RenderSettings(width=1, threshold=200, invert=False),
            color_mode="ansi256",
        )

        self.assertIn("\x1b[38;5;", txt)
        self.assertIn(ANSI_RESET, txt)
        self.assertIn("⣿", txt)

    def test_truecolor_render_contains_escape_and_reset(self) -> None:
        frame = np.zeros((4, 2, 3), dtype=np.uint8)
        frame[:, :, 1] = 255  # green in BGR

        txt = bgr_to_ansi_braille(
            frame,
            RenderSettings(width=1, threshold=200, invert=False),
            color_mode="truecolor",
        )

        self.assertIn("\x1b[38;2;", txt)
        self.assertIn(ANSI_RESET, txt)

    def test_invalid_color_mode_raises(self) -> None:
        frame = np.zeros((4, 2, 3), dtype=np.uint8)
        with self.assertRaises(ValueError):
            bgr_to_ansi_braille(frame, RenderSettings(width=1), color_mode="bad")

    def test_ansi_blocks_contains_fg_bg_sequences(self) -> None:
        frame = np.zeros((8, 8, 3), dtype=np.uint8)
        frame[:4, :, 2] = 255  # red top half
        frame[4:, :, 1] = 255  # green bottom half
        txt = bgr_to_ansi_blocks(frame, cols=8, color_mode="ansi256")
        self.assertIn("\x1b[38;5;", txt)
        self.assertIn("\x1b[48;5;", txt)
        self.assertIn("▀", txt)
        self.assertIn(ANSI_RESET, txt)


if __name__ == "__main__":
    unittest.main()
