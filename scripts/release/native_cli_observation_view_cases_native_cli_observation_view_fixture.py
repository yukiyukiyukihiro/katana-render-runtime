from __future__ import annotations
import json
import unittest
from native_cli_observation_view_cases_support import run_view_text


class NativeCliObservationViewFixture(unittest.TestCase):
    def assert_safe_cli_summary(self, evidence: object, secret: str) -> None:
        result, stdout, stderr = run_view_text(json.dumps(evidence))
        self.assertEqual((result, stderr), (0, ""))
        self.assertNotIn(secret, stdout)
        summary = json.loads(stdout)
        self.assertEqual(set(summary), {
            "actualExit", "pid", "startedNs", "endedNs", "stdout", "stderr",
        })
        self.assertEqual((summary["actualExit"], summary["pid"]), (0, 42))
        self.assertEqual((summary["startedNs"], summary["endedNs"]), ("100", "200"))

    def assert_cli_rejects_payload(
        self, payload: dict[str, object], secret: str
    ) -> None:
        result, stdout, stderr = run_view_text(json.dumps(payload))
        self.assertEqual((result, stdout), (2, ""))
        self.assertNotIn(secret, stdout + stderr)
        self.assertEqual(stderr, "invalid native CLI observation\n")
