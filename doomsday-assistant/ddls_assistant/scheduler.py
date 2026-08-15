"""Background job runner for calibrated click sequences."""

from __future__ import annotations

import random
import threading
import time
from collections import deque
from typing import Any, Callable

from .clicker import HumanClicker
from .config import ConfigStore, sequence_ready
from .sequences import SEQUENCES, Sequence, SequenceStep, point_key
from .timer import GatherTimer, format_hms


LogFn = Callable[[str, str], None]


class Scheduler:
    def __init__(self, store: ConfigStore, clicker: HumanClicker, log: LogFn) -> None:
        self.store = store
        self.clicker = clicker
        self.log = log
        self.timer = GatherTimer()
        self._lock = threading.RLock()
        self._click_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.status = "idle"
        self.current_job: str | None = None
        self.last_error: str | None = None
        self.queue: deque[str] = deque()
        self.help_due_at = 0.0
        self.donate_due_at = 0.0
        self.gather_cycles = 0
        self.help_cycles = 0
        self.donate_cycles = 0
        self.rally_cycles = 0
        self.busy = False
        self._sync_timer_settings()

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            enabled = self.store.settings()["enabled_modules"]
            return {
                "status": self.status,
                "current_job": self.current_job,
                "busy": self.busy,
                "last_error": self.last_error,
                "queue": list(self.queue),
                "enabled_modules": dict(enabled),
                "gather_timer": self.timer.snapshot(),
                "counts": {
                    "gather": self.gather_cycles,
                    "help": self.help_cycles,
                    "donate": self.donate_cycles,
                    "rally": self.rally_cycles,
                },
            }

    def start(self) -> None:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop.clear()
            self.clicker.reset()
            self.status = "armed"
            self.last_error = None
            self._thread = threading.Thread(target=self._loop, name="ddls-scheduler", daemon=True)
            self._thread.start()
            self.log("info", "Console armed. Emergency stop is F8.")

    def emergency_stop(self) -> None:
        self.clicker.stop()
        self._stop.set()
        with self._lock:
            self.queue.clear()
            self.timer.pause()
            self.busy = False
            self.current_job = None
            self.status = "stopped"
        self.log("warn", "Emergency stop. All clicks halted.")

    def enqueue(self, job: str, front: bool = False) -> None:
        if job not in SEQUENCES:
            raise ValueError(f"Unknown job: {job}")
        with self._lock:
            if job in self.queue:
                return
            if front:
                self.queue.appendleft(job)
            else:
                self.queue.append(job)
            self.status = "queued" if not self.busy else self.status
        self.log("info", f"{SEQUENCES[job].name} queued.")

    def start_gather_timer(self) -> dict[str, Any]:
        self._sync_timer_settings()
        self.start()
        duration = self.timer.arm(apply_variance_now=True)
        self.log(
            "info",
            f"Gather timer set to {format_hms(duration)} from the last node duration.",
        )
        return self.timer.snapshot()

    def cancel_gather_timer(self) -> None:
        self.timer.cancel()
        self.log("info", "Gather timer cleared.")

    def _sync_timer_settings(self) -> None:
        settings = self.store.settings()
        self.timer.configure(
            self.store.gather_duration_seconds(),
            settings.get("timer_variance_pct", 0),
        )

    def _loop(self) -> None:
        last_help = 0.0
        last_donate = 0.0
        while not self._stop.is_set():
            settings = self.store.settings()
            enabled = settings["enabled_modules"]
            now = time.time()

            if enabled.get("gather") and self.timer.running:
                remaining = self.timer.tick()
                if remaining <= 0:
                    self.enqueue("gather")
                    self.timer.cancel()

            help_every = int(settings.get("help_interval_sec") or 0)
            if enabled.get("help") and help_every > 0 and now - last_help >= help_every:
                self.enqueue("help")
                last_help = now

            donate_every = int(settings.get("donate_interval_sec") or 0)
            if enabled.get("donate") and donate_every > 0 and now - last_donate >= donate_every:
                self.enqueue("donate")
                last_donate = now

            job = None
            with self._lock:
                if not self.busy and self.queue:
                    job = self.queue.popleft()
                    self.busy = True
                    self.current_job = job
                    self.status = f"running:{job}"

            if job:
                try:
                    self._run_job(job)
                except InterruptedError:
                    self.log("warn", "Sequence interrupted.")
                    break
                except Exception as exc:  # noqa: BLE001 — surface to the console log
                    self.last_error = str(exc)
                    self.log("error", f"{job} failed: {exc}")
                finally:
                    with self._lock:
                        self.busy = False
                        self.current_job = None
                        if not self._stop.is_set():
                            self.status = "armed" if not self.queue else "queued"
            else:
                if self.status.startswith("running"):
                    pass
                elif self.timer.running:
                    self.status = "waiting:gather"
                elif self._stop.is_set():
                    self.status = "stopped"
                else:
                    self.status = "armed"
                time.sleep(0.2)

        with self._lock:
            self.busy = False
            self.current_job = None
            if self.status != "stopped":
                self.status = "stopped"

    def _run_job(self, job: str) -> None:
        seq = SEQUENCES[job]
        points = self.store.profile()["points"]
        if not sequence_ready(seq.steps, points, seq.id):
            raise RuntimeError(f"{seq.name} is missing required calibration points.")
        self.log("info", f"Starting {seq.name.lower()} sequence.")
        with self._click_lock:
            self._execute(seq, points)
        if job == "gather":
            self.gather_cycles += 1
            if self.store.settings()["gather"].get("auto_repeat") and self.store.settings()[
                "enabled_modules"
            ].get("gather"):
                snapshot = self.start_gather_timer()
                self.log("info", f"Next gather when the timer hits 00:00:00 ({snapshot['display']}).")
        elif job == "help":
            self.help_cycles += 1
        elif job == "donate":
            self.donate_cycles += 1
        elif job == "rally":
            self.rally_cycles += 1
        self.log("info", f"{seq.name} sequence finished.")

    def _execute(self, seq: Sequence, points: dict[str, Any]) -> None:
        settings = self.store.settings()
        move = tuple(settings["move_duration_ms"])
        pre = tuple(settings["pre_click_delay_ms"])
        step_delay = tuple(settings["step_delay_ms"])
        default_jitter = int(settings["jitter_px"])

        for step in seq.steps:
            if self.clicker.stopped or self._stop.is_set():
                raise InterruptedError("Emergency stop")
            key = point_key(seq.id, step.id)
            point = points.get(key)
            if not point or not point.get("calibrated"):
                if step.required:
                    raise RuntimeError(f"Missing calibration for {step.label}.")
                continue
            repeats = 1
            if step.repeat_from_settings:
                repeats = max(1, int(settings.get(step.repeat_from_settings) or 1))
            jitter = int(point.get("jitter") or default_jitter)
            for i in range(repeats):
                x, y = int(point["x"]), int(point["y"])
                self.clicker.click_point(
                    x,
                    y,
                    jitter=jitter,
                    move_duration_ms=move,
                    pre_click_delay_ms=pre,
                )
                if repeats > 1:
                    self.log("info", f"{step.label} {i + 1}/{repeats}")
                delay = random.uniform(step_delay[0], step_delay[1]) / 1000.0
                self.clicker.sleep(delay)
