"""Local HTTP console for the Doomsday assistant."""

from __future__ import annotations

import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .clicker import HumanClicker, create_backend
from .config import ConfigStore
from .scheduler import Scheduler
from .sequences import SEQUENCES

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_ACTIVITY = 200


class AppState:
    def __init__(self, store: ConfigStore | None = None, clicker: HumanClicker | None = None) -> None:
        self.store = store or ConfigStore()
        self.activity: list[dict[str, Any]] = []
        self._log_lock = threading.Lock()
        self.clicker = clicker or HumanClicker(create_backend())
        self.scheduler = Scheduler(self.store, self.clicker, self.log)
        self.capturing_key: str | None = None
        self._hotkeys_started = False

    def log(self, level: str, message: str) -> None:
        import time

        entry = {"ts": time.time(), "level": level, "message": message}
        with self._log_lock:
            self.activity.append(entry)
            if len(self.activity) > MAX_ACTIVITY:
                del self.activity[: len(self.activity) - MAX_ACTIVITY]

    def public(self) -> dict[str, Any]:
        state = self.store.public_state()
        state["runtime"] = self.scheduler.snapshot()
        with self._log_lock:
            state["activity"] = list(self.activity[-80:])
        state["capturing_key"] = self.capturing_key
        state["mouse"] = list(self.clicker.current_position())
        return state

    def start_hotkeys(self) -> None:
        if self._hotkeys_started:
            return
        try:
            from pynput import keyboard
        except Exception:
            self.log("warn", "Global hotkeys unavailable (pynput not loaded). Use the Stop button.")
            return

        def on_press(key: Any) -> None:
            name = _key_name(key)
            settings = self.store.settings()["hotkeys"]
            if name == settings.get("emergency_stop", "f8"):
                self.scheduler.emergency_stop()
            elif name == settings.get("capture", "f2") and self.capturing_key:
                self._capture_now(self.capturing_key)

        listener = keyboard.Listener(on_press=on_press)
        listener.daemon = True
        listener.start()
        self._hotkeys_started = True
        self.log("info", "Hotkeys ready — F2 capture, F8 emergency stop.")

    def _capture_now(self, key: str) -> dict[str, Any]:
        x, y = self.clicker.current_position()
        point = self.store.set_point(key, x, y)
        self.capturing_key = None
        self.log("info", f"Calibrated {key} at {x}, {y}.")
        return point


def _key_name(key: Any) -> str:
    name = getattr(key, "name", None)
    if name:
        return str(name).lower()
    char = getattr(key, "char", None)
    return str(char).lower() if char else ""


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, state: AppState, *args: Any, **kwargs: Any) -> None:
        self.state = state
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        return

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/api/state":
            self._json(200, self.state.public())
            return
        if parsed.path in ("/", "/index.html"):
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self._json(400, {"error": "Invalid JSON"})
            return
        try:
            result = self._dispatch(parsed.path, payload)
        except ValueError as exc:
            self._json(400, {"error": str(exc)})
            return
        except RuntimeError as exc:
            self._json(409, {"error": str(exc)})
            return
        except Exception as exc:  # noqa: BLE001
            self._json(500, {"error": str(exc)})
            return
        self._json(200, result)

    def _dispatch(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        state = self.state
        store = state.store
        sched = state.scheduler

        if path == "/api/disclaimer":
            store.data["disclaimer_accepted"] = bool(payload.get("accepted"))
            store.save()
            return {"ok": True}

        if path == "/api/settings":
            store.update_settings(payload)
            sched._sync_timer_settings()
            return {"settings": store.settings()}

        if path == "/api/modules":
            enabled = store.settings()["enabled_modules"]
            for key in ("gather", "help", "donate", "rally"):
                if key in payload:
                    enabled[key] = bool(payload[key])
            store.save()
            if any(enabled.values()):
                sched.start()
            return {"enabled_modules": enabled}

        if path == "/api/arm":
            sched.start()
            return {"ok": True, "runtime": sched.snapshot()}

        if path == "/api/stop":
            sched.emergency_stop()
            return {"ok": True, "runtime": sched.snapshot()}

        if path == "/api/run":
            job = str(payload.get("job") or "")
            if job not in SEQUENCES:
                raise ValueError("Unknown job")
            sched.start()
            sched.enqueue(job)
            return {"ok": True}

        if path == "/api/gather/timer":
            action = payload.get("action")
            if action == "start":
                if "hours" in payload or "minutes" in payload or "seconds" in payload:
                    gather = store.settings()["gather"]
                    for key in ("hours", "minutes", "seconds"):
                        if key in payload:
                            gather[key] = int(payload[key])
                    if "auto_repeat" in payload:
                        gather["auto_repeat"] = bool(payload["auto_repeat"])
                    store.save()
                return {"timer": sched.start_gather_timer()}
            if action == "cancel":
                sched.cancel_gather_timer()
                return {"timer": sched.timer.snapshot()}
            if action == "pause":
                sched.timer.pause()
                return {"timer": sched.timer.snapshot()}
            if action == "resume":
                sched.timer.resume()
                return {"timer": sched.timer.snapshot()}
            raise ValueError("Unknown timer action")

        if path == "/api/calibrate/start":
            key = str(payload.get("key") or "")
            if not key:
                raise ValueError("Missing calibration key")
            state.capturing_key = key
            state.log("info", f"Hover {key.replace('.', ' → ')} and press F2, or wait for capture.")
            return {"capturing_key": key}

        if path == "/api/calibrate/capture":
            key = str(payload.get("key") or state.capturing_key or "")
            if not key:
                raise ValueError("No point is waiting for capture")
            point = state._capture_now(key)
            return {"point": point, "key": key}

        if path == "/api/calibrate/clear":
            key = str(payload.get("key") or "")
            store.clear_point(key)
            return {"ok": True}

        if path == "/api/test-click":
            key = str(payload.get("key") or "")
            point = store.get_point(key)
            if not point:
                raise ValueError("Point is not calibrated")
            sched.start()
            state.clicker.reset()
            state.clicker.click_point(
                int(point["x"]),
                int(point["y"]),
                jitter=int(point.get("jitter") or store.settings()["jitter_px"]),
                move_duration_ms=tuple(store.settings()["move_duration_ms"]),
                pre_click_delay_ms=tuple(store.settings()["pre_click_delay_ms"]),
            )
            return {"ok": True, "at": [point["x"], point["y"]]}

        raise ValueError(f"Unknown endpoint {path}")

    def _json(self, code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def make_server(host: str, port: int, state: AppState | None = None) -> tuple[ThreadingHTTPServer, AppState]:
    state = state or AppState()
    handler = partial(Handler, state)
    httpd = ThreadingHTTPServer((host, port), handler)
    return httpd, state


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    httpd, state = make_server(host, port)
    state.start_hotkeys()
    state.log("info", f"Command console at http://{host}:{port}")
    print(f"DDLS Command Console  →  http://{host}:{port}")
    print("Press Ctrl+C to exit. F8 emergency-stops clicks while running.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        state.scheduler.emergency_stop()
        httpd.shutdown()
