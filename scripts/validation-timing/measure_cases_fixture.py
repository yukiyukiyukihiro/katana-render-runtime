from __future__ import annotations
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from measure_cases_support import MeasureRecord, SCRIPT, is_measure_record


class MeasureFixtureBase(unittest.TestCase):
    def run_measure(
        self,
        command: list[str],
        *options: str,
    ) -> tuple[subprocess.CompletedProcess[str], MeasureRecord]:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "record.json"
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--output",
                    str(output),
                    *options,
                    "--",
                    *command,
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            record: object = json.loads(output.read_text(encoding="utf-8"))
            if not is_measure_record(record):
                raise AssertionError("measurement output does not match the record schema")
        return result, record
