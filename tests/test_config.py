from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from braille_media.config import AppConfig, Profile, config_dir, load_config, save_config


class ConfigTests(unittest.TestCase):
    def test_save_and_load_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            with patch.dict("os.environ", {"XDG_CONFIG_HOME": td}, clear=False):
                cfg = AppConfig(
                    default_profile="studio",
                    telemetry_opt_in=True,
                    profiles={
                        "default": Profile(),
                        "studio": Profile(width=140, threshold=130, invert=True, fps=30.0),
                    },
                )
                save_path = save_config(cfg)
                self.assertTrue(Path(save_path).exists())

                loaded = load_config()
                self.assertEqual(loaded.default_profile, "studio")
                self.assertTrue(loaded.telemetry_opt_in)
                self.assertIn("studio", loaded.profiles)
                self.assertEqual(loaded.profiles["studio"].width, 140)
                self.assertEqual(config_dir(), Path(td) / "braille-media")


if __name__ == "__main__":
    unittest.main()
