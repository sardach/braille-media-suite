from __future__ import annotations

import os
import shutil
import subprocess
import threading
from dataclasses import dataclass


@dataclass
class AudioPrefs:
    enabled: bool = True
    rate: float = 1.0
    voice: str = ""


class AudioEngine:
    """Best-effort TTS engine with local backends."""

    def __init__(self, prefs: AudioPrefs):
        self.prefs = prefs
        self._pyttsx = None
        self._backend = None
        self._lock = threading.Lock()
        self._init_backend()

    def _init_backend(self) -> None:
        if not self.prefs.enabled:
            return

        if shutil.which("spd-say"):
            self._backend = "spd-say"
            return
        if shutil.which("espeak"):
            self._backend = "espeak"
            return
        if shutil.which("say"):
            self._backend = "say"
            return

        # pyttsx3 can spam ALSA/JACK errors in headless/no-audio environments.
        # Keep it opt-in via env var.
        allow_pyttsx3 = os.environ.get("BRAILLE_MEDIA_ENABLE_PYTTSX3", "").strip().lower()
        if allow_pyttsx3 in {"1", "true", "yes", "on"}:
            try:
                import pyttsx3

                eng = pyttsx3.init()
                rate = eng.getProperty("rate")
                eng.setProperty("rate", int(rate * self.prefs.rate))
                if self.prefs.voice:
                    eng.setProperty("voice", self.prefs.voice)
                self._pyttsx = eng
                self._backend = "pyttsx3"
                return
            except Exception:
                pass

    @property
    def backend(self) -> str:
        return self._backend or "none"

    def speak(self, text: str) -> None:
        if not text or not self.prefs.enabled or not self._backend:
            return
        with self._lock:
            if self._backend == "pyttsx3":
                assert self._pyttsx is not None
                self._pyttsx.say(text)
                self._pyttsx.runAndWait()
                return
            if self._backend == "spd-say":
                subprocess.run(
                    ["spd-say", text],
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return
            if self._backend == "espeak":
                subprocess.run(
                    ["espeak", text],
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return
            if self._backend == "say":
                subprocess.run(
                    ["say", text],
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return

    def cue(self, event: str) -> None:
        if not self.prefs.enabled:
            return
        mapping = {
            "start": "Playback started",
            "stop": "Playback stopped",
            "error": "Error",
            "export_done": "Export finished",
        }
        msg = mapping.get(event)
        if msg:
            self.speak(msg)


@dataclass
class VideoAudioPrefs:
    enabled: bool = True
    backend: str = "auto"  # auto|ffplay|mpv
    volume: int = 100       # 0..100
    debug: bool = False


class ExternalVideoAudioPlayer:
    """Play original video audio track in parallel using local CLI backends."""

    def __init__(self, media_path: str, prefs: VideoAudioPrefs):
        self.media_path = media_path
        self.prefs = prefs
        self._proc: subprocess.Popen | None = None
        self._backend = self._pick_backend()

    def _pick_backend(self) -> str | None:
        if not self.prefs.enabled:
            return None
        if self.prefs.backend in {"ffplay", "mpv"}:
            return self.prefs.backend if shutil.which(self.prefs.backend) else None
        if shutil.which("ffplay"):
            return "ffplay"
        if shutil.which("mpv"):
            return "mpv"
        return None

    @property
    def backend(self) -> str:
        return self._backend or "none"

    def _spawn(self) -> None:
        if not self._backend:
            return

        vol = max(0, min(100, int(self.prefs.volume)))
        if self._backend == "ffplay":
            cmd = [
                "ffplay",
                "-nodisp",
                "-autoexit",
                "-loglevel",
                "quiet",
                "-volume",
                str(vol),
                self.media_path,
            ]
        else:
            # mpv volume range is 0..100 by default.
            cmd = [
                "mpv",
                "--no-video",
                "--really-quiet",
                f"--volume={vol}",
                self.media_path,
            ]

        out = None if self.prefs.debug else subprocess.DEVNULL
        err = None if self.prefs.debug else subprocess.DEVNULL
        self._proc = subprocess.Popen(cmd, stdout=out, stderr=err)

    def start(self) -> None:
        if self._proc and self._proc.poll() is None:
            return
        self._spawn()

    def stop(self) -> None:
        if not self._proc:
            return
        if self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=1.5)
            except Exception:
                self._proc.kill()
        self._proc = None

    def restart(self) -> None:
        self.stop()
        self.start()
