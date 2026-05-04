from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import os

try:
    import tomllib  # py311+
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None


APP_NAME = "braille-media"


@dataclass
class Profile:
    width: int = 120
    threshold: int = 150
    invert: bool = False
    fps: float = 24.0
    tts_enabled: bool = False
    tts_rate: float = 1.0
    tts_voice: str = ""


@dataclass
class AppConfig:
    default_profile: str = "default"
    telemetry_opt_in: bool = False
    profiles: dict[str, Profile] = field(default_factory=lambda: {"default": Profile()})


def config_dir() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / APP_NAME
    return Path.home() / ".config" / APP_NAME


def config_path() -> Path:
    return config_dir() / "config.toml"


def plugin_dir() -> Path:
    return config_dir() / "plugins"


def _profile_from_dict(d: dict) -> Profile:
    return Profile(
        width=max(20, int(d.get("width", 120))),
        threshold=max(0, min(255, int(d.get("threshold", 150)))),
        invert=bool(d.get("invert", False)),
        fps=max(1.0, float(d.get("fps", 24.0))),
        tts_enabled=bool(d.get("tts_enabled", False)),
        tts_rate=max(0.5, min(2.0, float(d.get("tts_rate", 1.0)))),
        tts_voice=str(d.get("tts_voice", "")),
    )


def load_config() -> AppConfig:
    path = config_path()
    if not path.exists() or tomllib is None:
        return AppConfig()

    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    profiles_raw = raw.get("profiles", {})
    profiles: dict[str, Profile] = {}
    for name, pdata in profiles_raw.items():
        if isinstance(pdata, dict):
            profiles[name] = _profile_from_dict(pdata)

    if "default" not in profiles:
        profiles["default"] = Profile()

    default_profile = str(raw.get("default_profile", "default"))
    if default_profile not in profiles:
        default_profile = "default"

    return AppConfig(
        default_profile=default_profile,
        telemetry_opt_in=bool(raw.get("telemetry_opt_in", False)),
        profiles=profiles,
    )


def save_config(cfg: AppConfig) -> Path:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    lines = []
    lines.append(f'default_profile = "{cfg.default_profile}"')
    lines.append(f"telemetry_opt_in = {'true' if cfg.telemetry_opt_in else 'false'}")
    lines.append("")

    for name, p in cfg.profiles.items():
        lines.append(f"[profiles.{name}]")
        lines.append(f"width = {p.width}")
        lines.append(f"threshold = {p.threshold}")
        lines.append(f"invert = {'true' if p.invert else 'false'}")
        lines.append(f"fps = {p.fps}")
        lines.append(f"tts_enabled = {'true' if p.tts_enabled else 'false'}")
        lines.append(f"tts_rate = {p.tts_rate}")
        lines.append(f'tts_voice = "{p.tts_voice}"')
        lines.append("")

    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return path
