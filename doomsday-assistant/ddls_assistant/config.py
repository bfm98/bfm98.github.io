"""Profile and settings persistence."""

from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path
from typing import Any

from .sequences import SEQUENCES, SequenceStep, point_key


CONFIG_VERSION = 1
APP_DIR_NAME = "ddls-command"


def default_config_path() -> Path:
    override = os.environ.get("DDLS_CONFIG")
    if override:
        return Path(override)
    if os.name == "nt":
        root = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        root = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return root / APP_DIR_NAME / "config.json"


def default_settings() -> dict[str, Any]:
    return {
        "jitter_px": 6,
        "move_duration_ms": [180, 420],
        "step_delay_ms": [380, 920],
        "timer_variance_pct": 3,
        "donate_repeats": 10,
        "help_interval_sec": 180,
        "donate_interval_sec": 0,
        "pre_click_delay_ms": [40, 120],
        "always_on_top_hint": True,
        "gather": {
            "hours": 0,
            "minutes": 45,
            "seconds": 0,
            "auto_repeat": True,
        },
        "hotkeys": {
            "emergency_stop": "f8",
            "capture": "f2",
        },
        "enabled_modules": {
            "gather": False,
            "help": False,
            "donate": False,
            "rally": False,
        },
    }


def empty_profile(name: str = "Main layout") -> dict[str, Any]:
    return {
        "name": name,
        "screen": {"width": 0, "height": 0},
        "points": {},
    }


def default_config() -> dict[str, Any]:
    return {
        "version": CONFIG_VERSION,
        "disclaimer_accepted": False,
        "active_profile": "default",
        "profiles": {"default": empty_profile()},
        "settings": default_settings(),
        "activity": [],
    }


class ConfigStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_config_path()
        self.data = default_config()
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            self.save()
            return
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            backup = self.path.with_suffix(".json.bak")
            try:
                self.path.replace(backup)
            except OSError:
                pass
            self.data = default_config()
            self.save()
            return
        self.data = _merge(default_config(), loaded)
        self.data["version"] = CONFIG_VERSION

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def settings(self) -> dict[str, Any]:
        return self.data["settings"]

    def profile(self) -> dict[str, Any]:
        profiles = self.data["profiles"]
        key = self.data.get("active_profile") or "default"
        if key not in profiles:
            profiles[key] = empty_profile()
        return profiles[key]

    def get_point(self, key: str) -> dict[str, Any] | None:
        point = self.profile()["points"].get(key)
        return deepcopy(point) if point else None

    def set_point(self, key: str, x: int, y: int, jitter: int | None = None) -> dict[str, Any]:
        settings = self.settings()
        point = {
            "x": int(x),
            "y": int(y),
            "jitter": int(jitter if jitter is not None else settings["jitter_px"]),
            "calibrated": True,
        }
        self.profile()["points"][key] = point
        self.save()
        return deepcopy(point)

    def clear_point(self, key: str) -> None:
        self.profile()["points"].pop(key, None)
        self.save()

    def update_settings(self, patch: dict[str, Any]) -> dict[str, Any]:
        self.data["settings"] = _merge(self.settings(), patch)
        self.save()
        return deepcopy(self.settings())

    def gather_duration_seconds(self) -> int:
        g = self.settings()["gather"]
        hours = max(0, int(g.get("hours") or 0))
        minutes = max(0, int(g.get("minutes") or 0))
        seconds = max(0, int(g.get("seconds") or 0))
        total = hours * 3600 + minutes * 60 + seconds
        return max(total, 1)

    def public_state(self) -> dict[str, Any]:
        profile = self.profile()
        points = profile["points"]
        sequences = []
        for seq in SEQUENCES.values():
            steps = []
            for step in seq.steps:
                key = point_key(seq.id, step.id)
                point = points.get(key)
                steps.append(
                    {
                        "id": step.id,
                        "key": key,
                        "label": step.label,
                        "hint": step.hint,
                        "required": step.required,
                        "repeat_from_settings": step.repeat_from_settings,
                        "calibrated": bool(point and point.get("calibrated")),
                        "point": deepcopy(point) if point else None,
                    }
                )
            sequences.append(
                {
                    "id": seq.id,
                    "name": seq.name,
                    "summary": seq.summary,
                    "ready": sequence_ready(seq.steps, points, seq.id),
                    "steps": steps,
                }
            )
        return {
            "disclaimer_accepted": bool(self.data.get("disclaimer_accepted")),
            "active_profile": self.data["active_profile"],
            "profile": deepcopy(profile),
            "settings": deepcopy(self.settings()),
            "sequences": sequences,
        }


def sequence_ready(steps: tuple[SequenceStep, ...], points: dict[str, Any], sequence_id: str) -> bool:
    for step in steps:
        if not step.required:
            continue
        key = point_key(sequence_id, step.id)
        point = points.get(key)
        if not point or not point.get("calibrated"):
            return False
    if sequence_id == "help":
        hud = points.get(point_key("help", "help_hud"))
        help_all = points.get(point_key("help", "help_all"))
        if not ((hud and hud.get("calibrated")) or (help_all and help_all.get("calibrated"))):
            return False
    return True


def _merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    out = deepcopy(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = deepcopy(value)
    return out
