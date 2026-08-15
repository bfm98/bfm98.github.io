import math
import unittest

from ddls_assistant.clicker import HumanClicker, NullBackend, jittered_point


class ClickerTests(unittest.TestCase):
    def test_jitter_stays_inside_radius(self) -> None:
        for _ in range(80):
            x, y = jittered_point(100, 100, 8)
            self.assertLessEqual(math.hypot(x - 100, y - 100), 8 + 1e-6)

    def test_zero_jitter_is_exact(self) -> None:
        self.assertEqual(jittered_point(50, 60, 0), (50, 60))

    def test_click_records_on_null_backend(self) -> None:
        backend = NullBackend()
        clicker = HumanClicker(backend)
        clicker.click_point(
            200,
            150,
            jitter=0,
            move_duration_ms=(50, 50),
            pre_click_delay_ms=(1, 1),
        )
        self.assertEqual(backend.clicks, [(200, 150)])

    def test_stop_interrupts(self) -> None:
        clicker = HumanClicker(NullBackend())
        clicker.stop()
        with self.assertRaises(InterruptedError):
            clicker.click_point(1, 1, jitter=0, move_duration_ms=(10, 10), pre_click_delay_ms=(1, 1))


if __name__ == "__main__":
    unittest.main()
