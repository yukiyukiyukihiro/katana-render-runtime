from __future__ import annotations
import json
from pathlib import Path
import native_coverage_local_anchor as anchor
import runtime_script_producer as producer
import runtime_script_producer_cases_runtime_script_producer_fixture


class RunProfileCases(runtime_script_producer_cases_runtime_script_producer_fixture.RuntimeScriptProducerFixture):
    def test_same_profile_lease_rejects_second_run(self) -> None:
        with self._repo() as directory:
            repo = Path(directory).resolve()
            lease = repo / "tmp/quality/runtime-script-results/.runtime-unused-script-regression.lease"
            lease.parent.mkdir(parents=True)
            lease.parent.chmod(0o700)
            lease.write_bytes(b"held\n")
            with self.assertRaisesRegex(producer.RuntimeScriptProducerError, "already running"):
                producer.run_runtime_script(
                    repo,
                    "runtime-unused-script-regression",
                    "b" * 64,
                    self._recipe(),
                )

    def test_failed_fresh_run_invalidates_previous_receipt_and_keeps_raw_logs(self) -> None:
        with self._repo() as directory:
            repo = Path(directory).resolve()
            first = producer.run_runtime_script(
                repo,
                "runtime-unused-script-regression",
                "b" * 64,
                self._recipe(),
            )
            receipt_path = repo / first.receipt_path
            previous_receipt = receipt_path.read_bytes()
            fixture = repo / "scripts/runtime-bundles/one_test.ts"
            fixture.write_text(
                'import { expect, test } from "bun:test";\n'
                'test("producer", () => expect(1).toBe(2));\n',
                encoding="utf-8",
            )
            with self.assertRaises(producer.RuntimeScriptProducerError) as raised:
                producer.run_runtime_script(
                    repo,
                    "runtime-unused-script-regression",
                    "b" * 64,
                    self._recipe(),
                )
            self.assertIn("Bun producer failed with exit 1", str(raised.exception))
            self.assertIn(
                "scripts/runtime-bundles/one_test.ts::producer", str(raised.exception)
            )
            self.assertNotIn("expect(1).toBe(2)", str(raised.exception))
            self.assertFalse(
                anchor.verify(
                    repo,
                    first.producer,
                    first.identity_sha256,
                    first.epoch,
                    previous_receipt,
                )
            )
            raw_runs = sorted((repo / "tmp/quality/runtime-script-results/raw").glob("run-*"))
            failed_raw = next(
                run
                for run in raw_runs
                if (run / "group-001-exit.txt").read_text() == "1\n"
            )
            self.assertEqual((failed_raw / "group-001-exit.txt").read_text(), "1\n")
            self.assertTrue((failed_raw / "group-001-stdout.log").is_file())
            self.assertTrue((failed_raw / "group-001-stderr.log").is_file())
            command = json.loads((failed_raw / "group-001-command.json").read_text())["argv"]
            self.assertEqual(command[-2], "--reporter-outfile")
