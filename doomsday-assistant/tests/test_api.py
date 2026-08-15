import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, urlopen

from ddls_assistant.clicker import HumanClicker, NullBackend
from ddls_assistant.config import ConfigStore
from ddls_assistant.sequences import point_key
from ddls_assistant.server import AppState, make_server


class ApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        store = ConfigStore(Path(self.tmp.name) / "config.json")
        self.state = AppState(store=store, clicker=HumanClicker(NullBackend()))
        self.httpd, _ = make_server("127.0.0.1", 0, self.state)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def _json(self, path: str, payload: dict | None = None) -> dict:
        url = f"http://127.0.0.1:{self.port}{path}"
        if payload is None:
            with urlopen(url) as resp:
                return json.loads(resp.read().decode())
        data = json.dumps(payload).encode()
        req = Request(url, data=data, headers={"Content-Type": "application/json"})
        with urlopen(req) as resp:
            return json.loads(resp.read().decode())

    def test_state_and_static(self) -> None:
        state = self._json("/api/state")
        self.assertIn("sequences", state)
        self.assertEqual(len(state["sequences"]), 4)
        with urlopen(f"http://127.0.0.1:{self.port}/") as resp:
            html = resp.read().decode()
        self.assertIn("DDLS Command", html)

    def test_calibrate_and_timer(self) -> None:
        key = point_key("gather", "gather_action")
        captured = self._json("/api/calibrate/capture", {"key": key})
        self.assertIn("point", captured)
        timer = self._json(
            "/api/gather/timer",
            {"action": "start", "hours": 0, "minutes": 1, "seconds": 0},
        )
        self.assertTrue(timer["timer"]["running"])
        self.assertGreater(timer["timer"]["remaining_seconds"], 0)

    def test_unknown_job(self) -> None:
        from urllib.error import HTTPError

        with self.assertRaises(HTTPError):
            self._json("/api/run", {"job": "nope"})


if __name__ == "__main__":
    unittest.main()
