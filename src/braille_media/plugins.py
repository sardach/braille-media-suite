from __future__ import annotations

from dataclasses import dataclass
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import ModuleType
from typing import Any

from .config import plugin_dir


@dataclass
class PluginRecord:
    name: str
    path: Path
    module: ModuleType


class PluginManager:
    def __init__(self, extra_dir: str | None = None):
        self.paths = [plugin_dir()]
        if extra_dir:
            self.paths.append(Path(extra_dir))
        self.plugins: list[PluginRecord] = []

    def discover(self) -> list[PluginRecord]:
        self.plugins.clear()
        for base in self.paths:
            if not base.exists():
                continue
            for file in sorted(base.glob("*.py")):
                name = file.stem
                spec = spec_from_file_location(f"braille_plugin_{name}", file)
                if spec is None or spec.loader is None:
                    continue
                mod = module_from_spec(spec)
                spec.loader.exec_module(mod)
                self.plugins.append(PluginRecord(name=name, path=file, module=mod))
        return list(self.plugins)

    def fire(self, hook: str, **kwargs: Any) -> None:
        for p in self.plugins:
            fn = getattr(p.module, hook, None)
            if callable(fn):
                try:
                    fn(**kwargs)
                except Exception:
                    # Plugin failures are isolated.
                    continue


def write_example_plugin() -> Path:
    dst = plugin_dir() / "example_plugin.py"
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        dst.write_text(
            """\
def on_start(context):
    # called when play starts
    pass

def on_frame(context, frame_idx, text):
    # called for each rendered frame
    pass

def on_stop(context):
    # called when playback stops
    pass
""",
            encoding="utf-8",
        )
    return dst
