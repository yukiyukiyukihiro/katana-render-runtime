from __future__ import annotations
import os
import signal
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock
import runtime_script_junit_outputs as junit_outputs
import runtime_script_producer as producer
import runtime_script_recipe as recipe
import runtime_script_producer_cases_runtime_script_producer_fixture


class FailedCases(runtime_script_producer_cases_runtime_script_producer_fixture.RuntimeScriptProducerFixture):
    def test_failed_case_projection_is_bounded_and_omits_failure_text(self) -> None:
        data = b"""<testsuites><testsuite file=\"scripts/runtime-bundles/one_test.ts\">
          <testcase classname=\"Runtime\" name=\"producer\"><failure message=\"secret value\">assert(1)</failure></testcase>
        </testsuite></testsuites>"""
        projection = producer._failed_case_projection(
            data, ("scripts/runtime-bundles/one_test.ts",)
        )
        self.assertEqual(projection, "scripts/runtime-bundles/one_test.ts::producer")
        self.assertNotIn("secret value", projection or "")
        self.assertIsNone(producer._failed_case_projection(b"not xml", ("one.ts",)))

    def test_failed_later_group_uses_its_junit_path(self) -> None:
        with self._repo() as directory:
            repo = Path(directory).resolve()
            second = repo / "scripts/runtime-bundles/two_test.ts"
            second.write_text(
                'import { expect, test } from "bun:test";\n'
                'test("later", () => expect(1).toBe(2));\n',
                encoding="utf-8",
            )
            first_command = (
                "bun", "test", "--path-ignore-patterns", "tmp/**",
                "./scripts/runtime-bundles/one_test.ts",
            )
            second_command = (
                "bun", "test", "--path-ignore-patterns", "tmp/**",
                "./scripts/runtime-bundles/two_test.ts",
            )
            recipe_value = recipe.RuntimeScriptRecipe(
                "runtime-unused-script-regression-run", "a" * 64,
                (first_command, second_command),
            )
            second_report = b"""<testsuites><testsuite file="scripts/runtime-bundles/two_test.ts">
              <testcase name="later"><failure>hidden</failure></testcase>
            </testsuite></testsuites>"""
            original_read_output = junit_outputs.read_output

            def read_output(
                repo_path: Path,
                relative: str,
                producer_name: str,
                suffix: str,
                epoch: str | None = None,
            ) -> bytes:
                if relative.endswith("-group-002.xml"):
                    return second_report
                return original_read_output(
                    repo_path, relative, producer_name, suffix, epoch
                )

            with mock.patch.object(
                junit_outputs, "read_output", side_effect=read_output
            ), self.assertRaisesRegex(
                producer.RuntimeScriptProducerError,
                r"failed cases: scripts/runtime-bundles/two_test\.ts::later",
            ):
                producer.run_runtime_script(
                    repo, "runtime-unused-script-regression", "b" * 64, recipe_value
                )

    @unittest.skipUnless(os.name == "posix", "SIGTERM requires POSIX signal delivery")
    def test_sigterm_reaps_child_and_releases_profile_lease(self) -> None:
        with self._repo() as directory:
            repo = Path(directory).resolve()
            fixture = repo / "scripts/runtime-bundles/one_test.ts"
            fixture.write_text(
                'import { test } from "bun:test";\n'
                'test("wait", async () => {\n'
                '  process.on("SIGTERM", () => {});\n'
                '  await Bun.write("child-ready", String(process.pid));\n'
                '  setInterval(() => {}, 1000);\n'
                '  await new Promise(() => {});\n'
                '}, 60000);\n', encoding="utf-8"
            )
            script = (
                "from pathlib import Path\n"
                "import runtime_script_interrupt as interrupt\n"
                "import runtime_script_producer as producer\n"
                "import runtime_script_recipe as recipe\n"
                "import sys\n"
                "with interrupt.interruptible():\n"
                " producer.run_runtime_script(Path(sys.argv[1]), "
                "'runtime-unused-script-regression', 'b' * 64, "
                "recipe.RuntimeScriptRecipe('run', 'a' * 64, (("
                "'bun', 'test', '--path-ignore-patterns', 'tmp/**', "
                "'./scripts/runtime-bundles/one_test.ts'),)))\n"
            )
            child = subprocess.Popen(
                [sys.executable, "-c", script, str(repo)], cwd=Path(__file__).parent
            )
            try:
                marker = repo / "child-ready"
                deadline = time.monotonic() + 15
                while not marker.exists() and child.poll() is None and time.monotonic() < deadline:
                    time.sleep(0.01)
                self.assertTrue(marker.exists(), "Bun child did not start")
                bun_pid = int(marker.read_text())
                child.send_signal(signal.SIGTERM)
                self.assertEqual(child.wait(timeout=15), 128 + signal.SIGTERM)
                lease = repo / "tmp/quality/runtime-script-results/.runtime-unused-script-regression.lease"
                self.assertFalse(lease.exists())
                exits = list((lease.parent / "raw").glob("run-*/group-001-exit.txt"))
                self.assertEqual(len(exits), 1)
                self.assertEqual(int(exits[0].read_text()), -signal.SIGKILL)
                with self.assertRaises(ProcessLookupError):
                    os.kill(bun_pid, 0)
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()
