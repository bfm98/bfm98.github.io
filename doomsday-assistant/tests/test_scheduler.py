import tempfile
import time
import unittest
from pathlib import Path

from ddls_assistant.clicker import HumanClicker, NullBackend
from ddls_assistant.config import ConfigStore
from ddls_assistant.scheduler import Scheduler
from ddls_assistant.sequences import GATHER, point_key


class SchedulerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = ConfigStore(Path(self.tmp.name) / "config.json")
        for step in GATHER.steps:
            if step.required:
                self.store.set_point(point_key("gather", step.id), 10, 20, jitter=0)
        self.clicker = HumanClicker(NullBackend())
        self.logs: list[str] = []
        self.sched = Scheduler(self.store, self.clicker, lambda level, msg: self.logs.append(msg))

    def tearDown(self) -> None:
        self.sched.emergency_stop()
        self.tmp.cleanup()

    def test_timer_enqueues_gather_when_enabled(self) -> None:
        self.store.update_settings(
            {
                "enabled_modules": {"gather": True},
                "gather": {"hours": 0, "minutes": 0, "seconds": 1, "auto_repeat": False},
                "timer_variance_pct": 0,
                "move_duration_ms": [20, 20],
                "step_delay_ms": [1, 1],
                "pre_click_delay_ms": [1, 1],
            }
        )
        self.sched.start_gather_timer()
        deadline = time.time() + 6
        while time.time() < deadline:
            if self.sched.gather_cycles >= 1:
                break
            time.sleep(0.1)
        self.assertGreaterEqual(self.sched.gather_cycles, 1)
        self.assertTrue(any("gather" in msg.lower() for msg in self.logs))

    def test_emergency_stop_clears_queue(self) -> None:
        self.sched.enqueue("rally")
        self.sched.emergency_stop()
        self.assertEqual(list(self.sched.queue), [])
        self.assertEqual(self.sched.status, "stopped")


if __name__ == "__main__":
    unittest.main()
