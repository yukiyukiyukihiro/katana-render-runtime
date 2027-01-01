from __future__ import annotations
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
from measure_cases_support import SCRIPT
from measure_cases_fixture import MeasureFixtureBase


class MeasureOutcomeTest(MeasureFixtureBase):
    def test_preserves_command_failure_and_does_not_use_shell(self) -> None:
        result, record = self.run_measure(
            [sys.executable, "-c", "import sys; sys.exit(7)"]
        )

        self.assertEqual(result.returncode, 7)
        self.assertEqual(record["exit_code"], 7)

        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / "marker"
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--output",
                    str(Path(directory) / "record.json"),
                    "--",
                    "printf",
                    f"$(touch {marker})",
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0)
            self.assertFalse(marker.exists())

    def test_converts_signal_return_code_after_recording_raw_value(self) -> None:
        result, record = self.run_measure(
            [
                sys.executable,
                "-c",
                "import os; os.kill(os.getpid(), __import__('signal').SIGTERM)",
            ]
        )

        self.assertEqual(result.returncode, 128 + signal.SIGTERM)
        self.assertEqual(record["exit_code"], -signal.SIGTERM)

    def test_records_check_id_and_declared_input_digest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "fixture.txt"
            input_path.write_text("before\n", encoding="utf-8")
            result, record = self.run_measure(
                [sys.executable, "-c", "pass"],
                "--check-id",
                "release-target",
                "--input",
                str(input_path),
            )

        self.assertEqual(result.returncode, 0)
        self.assertEqual(record["check_id"], "release-target")
        self.assertEqual(record["inputs"], [str(input_path.resolve())])
        self.assertEqual(len(record["input_digest"]), 64)

    def test_rejects_missing_declared_input_before_running_command(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "record.json"
            marker = Path(directory) / "marker"
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--output",
                    str(output),
                    "--input",
                    str(Path(directory) / "missing"),
                    "--",
                    sys.executable,
                    "-c",
                    f"open({str(marker)!r}, 'w', encoding='utf-8').write('ran')",
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertFalse(marker.exists())
            self.assertFalse(output.exists())
