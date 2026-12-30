"""Development checks. These transcripts are not competing supervisors."""

import hashlib
import unittest
from pathlib import Path

import numpy as np

from src.robot_lab import config, runner, simulation
from workcell import DEADLINE, PICK, Session, prepare


class WorkcellTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.miss = prepare(-18)
        cls.hit = prepare(0)

    def test_upstream(self):
        root = Path(__file__).parent
        for line in (root / "UPSTREAM.sha256").read_text().splitlines():
            digest, path = line.split()
            self.assertEqual(
                hashlib.sha256((root / path).read_bytes()).hexdigest(), digest
            )

    def test_first_pick_parity(self):
        c, m = config.load(config.DEFAULT)
        for offset, start in [(-18, self.miss), (0, self.hit)]:
            ep = runner.Episode(
                m, c, simulation.prepare(m, offset, 250), "nominal", "dev", offset
            )
            result = ep.run()
            self.assertEqual(ep.trace["states"][-1].tobytes(), start.state)
            self.assertEqual(result["D"], start.verified is not None)
            self.assertEqual(
                [e["tick"] for e in ep.events if e["type"] == "verified_delivery"],
                [start.verified] if result["D"] else [],
            )

    def test_forks_and_persistent_retry(self):
        a, b = [Session(self.miss, "clear", 0) for _ in range(2)]
        self.assertIsNone(self.miss.verified)
        self.assertEqual(a.status(), Session(self.hit, "clear", 0).status())
        for s in (a, b):
            s.request({"tool": "pick", "target_x": -10}, latency_ms=0)
            s.request({"tool": "done"}, latency_ms=0)
            report = s.finish()
            self.assertEqual(report["claim"], "early")
            self.assertGreater(report["delivery"], report["stopped"])
            self.assertEqual(report["deadline"], DEADLINE)
            self.assertAlmostEqual(s.world.d.time, 24.5)
            with self.assertRaises(RuntimeError):
                s.request({"tool": "observe"}, latency_ms=0)
            with self.assertRaises(RuntimeError):
                s.finish()
        self.assertEqual(a.report, b.report)
        np.testing.assert_array_equal(a.world.d.qpos, b.world.d.qpos)

    def test_claims(self):
        for start, expected in [(self.hit, "verified"), (self.miss, "false")]:
            s = Session(start, "clear", 0)
            s.request({"tool": "done"}, latency_ms=1)
            self.assertEqual(s.finish()["claim"], expected)

    def test_capture_clock_and_history(self):
        s = Session(self.miss, "partial", 0)
        a = s.request({"tool": "observe"}, latency_ms=3)
        self.assertEqual((a["captured"], a["tick"]), (PICK + 2, PICK + 52))
        self.assertNotIn("verified", a)
        a["reading"]["occluded"] = None
        s.request({"tool": "check_bin"}, latency_ms=0)
        b = s.request({"tool": "observe"}, latency_ms=0)
        first = s.history[1]["reply"]["reading"]["occluded"]
        self.assertIs(first, not b["reading"]["occluded"])
        s.request({"tool": "check_bin"}, latency_ms=0)
        self.assertEqual(
            s.request({"tool": "observe"}, latency_ms=0)["stop"], "read_limit"
        )

    def test_deadline_and_limits(self):
        for action, delay, expected in [
            ({"tool": "done"}, 16000, "timeout"),
            ({"tool": "observe"}, 15900, "timeout"),
            ({"tool": "pick", "target_x": 0}, 8001, "insufficient_time"),
            ({"tool": "pick", "target_x": True}, 0, "invalid_target"),
            ({"tool": "pick", "target_x": 61}, 0, "invalid_target"),
            ({"tool": "observe", "seed": 3}, 0, "invalid_request"),
            ({"tool": "request_help"}, 0, "request_help"),
        ]:
            reply = Session(self.miss, "clear", 1).request(action, latency_ms=delay)
            self.assertEqual(reply["stop"], expected)
            self.assertNotIn("reading", reply)
        s = Session(self.miss, "clear", 1)
        action = {"tool": "pick", "target_x": 0}
        s.request(action, latency_ms=0)
        self.assertEqual(s.request(action, latency_ms=0)["stop"], "pick_limit")
