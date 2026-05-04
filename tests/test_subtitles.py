from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from braille_media.subtitles import cue_at, parse_srt_or_vtt


class SubtitleTests(unittest.TestCase):
    def test_parse_srt(self) -> None:
        srt = """1
00:00:00,000 --> 00:00:01,200
Hola

2
00:00:01,300 --> 00:00:02,000
Mundo
"""
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "a.srt"
            p.write_text(srt, encoding="utf-8")
            cues = parse_srt_or_vtt(p)

        self.assertEqual(len(cues), 2)
        self.assertEqual(cues[0].text, "Hola")
        self.assertEqual(cues[1].text, "Mundo")
        self.assertIsNotNone(cue_at(cues, 1.35))

    def test_parse_vtt(self) -> None:
        vtt = """WEBVTT

00:00:00.000 --> 00:00:02.000
Linea 1
"""
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "a.vtt"
            p.write_text(vtt, encoding="utf-8")
            cues = parse_srt_or_vtt(p)

        self.assertEqual(len(cues), 1)
        self.assertEqual(cues[0].text, "Linea 1")


if __name__ == "__main__":
    unittest.main()
