from __future__ import annotations
import json
import sys
from measure_cases_support import is_measure_record
from measure_cases_fixture import MeasureFixtureBase


class MeasureMetadataTest(MeasureFixtureBase):
    def test_measure_record_requires_dirty_at_start_and_accepts_null(self) -> None:
        record = {
            "started_at": "2026-10-12T00:00:00Z",
            "ended_at": "2026-10-12T00:00:01Z",
            "duration_seconds": 1.0,
            "exit_code": 0,
            "check_id": "adhoc",
            "invocation_count": 1,
            "command": ["true"],
            "inputs": [],
            "input_digest": "0" * 64,
            "head_at_start": "unknown",
            "head_at_end": "unknown",
            "cwd": "/tmp",
            "dirty_at_start": None,
            "os": "test-os",
            "arch": "test-arch",
        }
        parsed: object = json.loads(json.dumps(record))
        self.assertTrue(is_measure_record(parsed))

        missing_dirty_at_start = dict(record)
        del missing_dirty_at_start["dirty_at_start"]
        self.assertFalse(is_measure_record(missing_dirty_at_start))

    def test_records_metadata_and_success(self) -> None:
        result, record = self.run_measure([sys.executable, "-c", "pass"])

        self.assertEqual(result.returncode, 0)
        self.assertEqual(record["exit_code"], 0)
        self.assertGreaterEqual(record["duration_seconds"], 0)
        self.assertEqual(record["command"][-1], "pass")
        self.assertEqual(record["check_id"], "adhoc")
        self.assertEqual(record["invocation_count"], 1)
        self.assertEqual(record["inputs"], [])
        self.assertEqual(len(record["input_digest"]), 64)
        for key in (
            "started_at",
            "ended_at",
            "head_at_start",
            "head_at_end",
            "os",
            "arch",
        ):
            self.assertTrue(record[key])
        self.assertTrue(record["cwd"])
        self.assertIsNotNone(record["dirty_at_start"])

    def test_inherits_child_output(self) -> None:
        result, _ = self.run_measure(
            [
                sys.executable,
                "-c",
                "import sys; print('stdout marker'); print('stderr marker', file=sys.stderr)",
            ]
        )

        self.assertEqual(result.returncode, 0)
        self.assertIn("stdout marker", result.stdout)
        self.assertIn("stderr marker", result.stderr)
