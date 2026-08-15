"""OS-level mouse movement with light jitter — no game-memory access."""

from __future__ import annotations

import math
import random
import time
from typing import Protocol


class MouseBackend(Protocol):
    def position(self) -> tuple[int, int]: ...
    def move(self, x: int, y: int) -> None: ...
    def click(self) -> None: ...


class PynputBackend:
    def __init__(self) -> None:
        from pynput.mouse import Button, Controller

        self._mouse = Controller()
        self._button = Button.left

    def position(self) -> tuple[int, int]:
        x, y = self._mouse.position
        return int(x), int(y)

    def move(self, x: int, y: int) -> None:
        self._mouse.position = (int(x), int(y))

    def click(self) -> None:
        self._mouse.click(self._button, 1)


class NullBackend:
    def __init__(self) -> None:
        self._pos = (0, 0)
        self.clicks: list[tuple[int, int]] = []

    def position(self) -> tuple[int, int]:
        return self._pos

    def move(self, x: int, y: int) -> None:
        self._pos = (int(x), int(y))

    def click(self) -> None:
        self.clicks.append(self._pos)


def create_backend(force_null: bool = False) -> MouseBackend:
    if force_null:
        return NullBackend()
    try:
        return PynputBackend()
    except Exception:
        return NullBackend()


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def jittered_point(x: int, y: int, radius: int) -> tuple[int, int]:
    radius = max(0, int(radius))
    if radius == 0:
        return int(x), int(y)
    angle = random.uniform(0, math.tau)
    dist = radius * math.sqrt(random.random())
    nx = int(round(x + math.cos(angle) * dist))
    ny = int(round(y + math.sin(angle) * dist))
    if math.hypot(nx - x, ny - y) > radius:
        nx, ny = int(x), int(y)
    return nx, ny


class HumanClicker:
    def __init__(self, backend: MouseBackend | None = None) -> None:
        self.backend = backend or create_backend()
        self.stopped = False

    def current_position(self) -> tuple[int, int]:
        return self.backend.position()

    def stop(self) -> None:
        self.stopped = True

    def reset(self) -> None:
        self.stopped = False

    def sleep(self, seconds: float) -> None:
        end = time.time() + max(0.0, seconds)
        while time.time() < end:
            if self.stopped:
                raise InterruptedError("Emergency stop")
            time.sleep(min(0.05, end - time.time()))

    def move_to(self, x: int, y: int, duration: float) -> None:
        start_x, start_y = self.backend.position()
        distance = math.hypot(x - start_x, y - start_y)
        duration = max(0.05, float(duration))
        steps = max(8, int(duration * 70), int(distance / 18))
        # Slight arc so the cursor does not travel in a perfect line.
        mid_bias = random.uniform(-0.18, 0.18)
        for i in range(1, steps + 1):
            if self.stopped:
                raise InterruptedError("Emergency stop")
            t = ease_in_out(i / steps)
            nx = start_x + (x - start_x) * t
            ny = start_y + (y - start_y) * t
            perp_x = -(y - start_y)
            perp_y = x - start_x
            length = math.hypot(perp_x, perp_y) or 1.0
            arc = math.sin(t * math.pi) * mid_bias * min(40.0, distance * 0.12)
            nx += (perp_x / length) * arc
            ny += (perp_y / length) * arc
            self.backend.move(int(round(nx)), int(round(ny)))
            time.sleep(duration / steps)

    def click_point(
        self,
        x: int,
        y: int,
        jitter: int = 6,
        move_duration_ms: tuple[int, int] = (180, 420),
        pre_click_delay_ms: tuple[int, int] = (40, 120),
    ) -> tuple[int, int]:
        if self.stopped:
            raise InterruptedError("Emergency stop")
        tx, ty = jittered_point(x, y, jitter)
        duration = random.uniform(move_duration_ms[0], move_duration_ms[1]) / 1000.0
        self.move_to(tx, ty, duration)
        self.sleep(random.uniform(pre_click_delay_ms[0], pre_click_delay_ms[1]) / 1000.0)
        if self.stopped:
            raise InterruptedError("Emergency stop")
        self.backend.click()
        return tx, ty
