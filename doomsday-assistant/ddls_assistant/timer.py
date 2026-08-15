"""Gather countdown based on the last node duration the player recorded."""

from __future__ import annotations

import random
import time
from dataclasses import dataclass


def apply_variance(seconds: int, variance_pct: float) -> int:
    """Nudge a timer so repeats are not identical to the last millisecond."""
    if seconds <= 0:
        return 1
    pct = max(0.0, min(float(variance_pct), 15.0))
    if pct == 0:
        return seconds
    delta = seconds * (pct / 100.0)
    varied = seconds + random.uniform(-delta, delta)
    return max(1, int(round(varied)))


def format_hms(seconds: int) -> str:
    seconds = max(0, int(seconds))
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


@dataclass
class GatherTimer:
    duration_seconds: int = 2700
    variance_pct: float = 3.0
    remaining: float = 0.0
    running: bool = False
    last_started_at: float | None = None
    last_applied_duration: int = 0
    _anchor: float = 0.0
    _remaining_at_anchor: float = 0.0

    def configure(self, duration_seconds: int, variance_pct: float) -> None:
        self.duration_seconds = max(1, int(duration_seconds))
        self.variance_pct = float(variance_pct)

    def arm(self, apply_variance_now: bool = True) -> int:
        duration = (
            apply_variance(self.duration_seconds, self.variance_pct)
            if apply_variance_now
            else self.duration_seconds
        )
        self.last_applied_duration = duration
        self.remaining = float(duration)
        self.running = True
        self.last_started_at = time.time()
        self._anchor = self.last_started_at
        self._remaining_at_anchor = self.remaining
        return duration

    def pause(self) -> None:
        self._sync()
        self.running = False

    def resume(self) -> None:
        if self.remaining <= 0:
            return
        self.running = True
        self._anchor = time.time()
        self._remaining_at_anchor = self.remaining

    def cancel(self) -> None:
        self.running = False
        self.remaining = 0.0
        self.last_started_at = None
        self.last_applied_duration = 0

    def tick(self) -> float:
        self._sync()
        if self.remaining <= 0:
            self.remaining = 0.0
            self.running = False
        return self.remaining

    def expired(self) -> bool:
        return self.tick() <= 0 and self.last_started_at is not None and not self.running

    def snapshot(self) -> dict:
        remaining = int(self.tick())
        return {
            "running": self.running,
            "remaining_seconds": remaining,
            "display": format_hms(remaining),
            "duration_seconds": self.duration_seconds,
            "last_applied_duration": self.last_applied_duration,
            "armed": self.last_started_at is not None or self.running,
        }

    def _sync(self) -> None:
        if not self.running:
            return
        elapsed = time.time() - self._anchor
        self.remaining = max(0.0, self._remaining_at_anchor - elapsed)
