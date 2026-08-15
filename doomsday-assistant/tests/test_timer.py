import unittest

from ddls_assistant.timer import GatherTimer, apply_variance, format_hms


class TimerTests(unittest.TestCase):
    def test_format_hms(self) -> None:
        self.assertEqual(format_hms(0), "00:00:00")
        self.assertEqual(format_hms(3723), "01:02:03")

    def test_variance_stays_in_band(self) -> None:
        for _ in range(50):
            value = apply_variance(1000, 5)
            self.assertGreaterEqual(value, 950)
            self.assertLessEqual(value, 1050)

    def test_zero_variance_is_exact(self) -> None:
        self.assertEqual(apply_variance(120, 0), 120)

    def test_arm_and_expire(self) -> None:
        timer = GatherTimer()
        timer.configure(2, 0)
        applied = timer.arm(apply_variance_now=False)
        self.assertEqual(applied, 2)
        self.assertTrue(timer.running)
        snap = timer.snapshot()
        self.assertEqual(snap["display"].count(":"), 2)
        timer.cancel()
        self.assertFalse(timer.running)
        self.assertEqual(timer.remaining, 0)

    def test_pause_freeze(self) -> None:
        timer = GatherTimer()
        timer.configure(30, 0)
        timer.arm(False)
        timer.pause()
        left = timer.remaining
        timer.tick()
        self.assertEqual(timer.remaining, left)


if __name__ == "__main__":
    unittest.main()
