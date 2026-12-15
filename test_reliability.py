import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch
from reliability import atomic_json, health, malformed_allowed, retry_collect

class ReliabilityTests(unittest.TestCase):
    def test_malformed_limit(self):
        self.assertTrue(malformed_allowed(100000, 1))
        self.assertFalse(malformed_allowed(100000, 2))
        self.assertTrue(malformed_allowed(500000, 5))
        self.assertFalse(malformed_allowed(1000000, 6))
        self.assertFalse(malformed_allowed(99999, 0))

    @patch("reliability.time.sleep")
    def test_retries(self, sleep):
        calls = []
        def collect():
            calls.append(1)
            if len(calls) < 3:
                raise OSError("temporary")
            return 42
        self.assertEqual(retry_collect(collect), 42)
        self.assertEqual(len(calls), 3)

    @patch("reliability.time.sleep")
    def test_failure_propagates(self, sleep):
        def fail():
            raise ValueError("invalid")
        with self.assertRaises(ValueError):
            retry_collect(fail)
        self.assertEqual(sleep.call_count, 2)

    def test_atomic_and_age(self):
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "data.json"
            old = json.dumps({"schema": 1, "stamp": 100})
            atomic_json(p, old)
            with self.assertRaises(ValueError):
                atomic_json(p, json.dumps({"schema": 1, "stamp": 99}))
            self.assertEqual(p.read_text(), old)
            with self.assertRaises(ValueError):
                atomic_json(p, "invalid")
            self.assertEqual(p.read_text(), old)
            self.assertEqual(health(p, 900, 1000), (900, True))
            self.assertEqual(health(p, 900, 1001), (901, False))
            self.assertEqual(health(p, 900, 0), (-100, False))
            atomic_json(p, json.dumps({"schema": 1, "stamp": 101}))
            self.assertEqual(health(p, 900, 101), (0, True))
