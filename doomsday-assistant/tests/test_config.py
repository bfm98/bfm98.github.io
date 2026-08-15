import tempfile
import unittest
from pathlib import Path

from ddls_assistant.config import ConfigStore, sequence_ready
from ddls_assistant.sequences import HELP, GATHER, point_key


class ConfigTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "config.json"
        self.store = ConfigStore(self.path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_round_trip_point(self) -> None:
        key = point_key("gather", "search_button")
        self.store.set_point(key, 100, 200, jitter=4)
        loaded = ConfigStore(self.path)
        point = loaded.get_point(key)
        self.assertEqual(point["x"], 100)
        self.assertEqual(point["y"], 200)
        self.assertTrue(point["calibrated"])

    def test_gather_duration(self) -> None:
        self.store.update_settings({"gather": {"hours": 1, "minutes": 2, "seconds": 3}})
        self.assertEqual(self.store.gather_duration_seconds(), 3723)

    def test_gather_not_ready_until_required_points_exist(self) -> None:
        points = {}
        self.assertFalse(sequence_ready(GATHER.steps, points, "gather"))
        for step in GATHER.steps:
            if step.required:
                points[point_key("gather", step.id)] = {"x": 1, "y": 1, "calibrated": True}
        self.assertTrue(sequence_ready(GATHER.steps, points, "gather"))

    def test_help_ready_with_hud_only(self) -> None:
        points = {point_key("help", "help_hud"): {"x": 10, "y": 10, "calibrated": True}}
        self.assertTrue(sequence_ready(HELP.steps, points, "help"))

    def test_help_not_ready_with_no_help_control(self) -> None:
        points = {point_key("help", "alliance_button"): {"x": 1, "y": 1, "calibrated": True}}
        self.assertFalse(sequence_ready(HELP.steps, points, "help"))

    def test_settings_merge_keeps_defaults(self) -> None:
        self.store.update_settings({"jitter_px": 9})
        self.assertEqual(self.store.settings()["jitter_px"], 9)
        self.assertIn("gather", self.store.settings())


if __name__ == "__main__":
    unittest.main()
