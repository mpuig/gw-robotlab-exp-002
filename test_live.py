"""Offline guard checks. No API key or network required."""

import json
import sqlite3
import unittest

from live_dev import LIMIT, ledger, payload, reserve


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.db = ledger(":memory:")
        self.addCleanup(self.db.close)
        self.body = payload({"initial": {}, "actions": []})

    def test_unanswered_call_stays_reserved(self):
        maximum = reserve(self.db, "one", self.body)
        with self.assertRaises(sqlite3.IntegrityError):
            reserve(self.db, "one", self.body)
        self.assertEqual(
            self.db.execute("SELECT reserved,cost FROM spend").fetchone(),
            (maximum, None),
        )

    def test_check_before_send(self):
        with self.assertRaises(RuntimeError):
            for i in range(100):
                reserve(self.db, str(i), self.body)
        total = self.db.execute("SELECT SUM(reserved) FROM spend").fetchone()[0]
        self.assertTrue(0 < total <= LIMIT)
        with self.assertRaises(ValueError):
            reserve(self.db, "large", b"x" * 6001)

    def test_text_request_only(self):
        request = json.loads(self.body)
        self.assertFalse(request["store"])
        self.assertEqual(request["service_tier"], "default")
        self.assertNotIn("tools", request)
        self.assertEqual(json.loads(request["input"]), {"initial": {}, "actions": []})
