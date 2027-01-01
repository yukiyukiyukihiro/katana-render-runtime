from __future__ import annotations
import json
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import local_review_windows_job as job_runner
from windows_job_cases_support import LOCK_PROBE_PROGRAM, LOCK_RELEASE_PROGRAM, _FakeJob, _FakeProcess, review_programs


from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from windows_job_cases_support import _Event


class WindowsJobRunnerUnitTest(unittest.TestCase):
    def run_fake(self, process: _FakeProcess, job: _FakeJob) -> tuple[int, list[_Event]]:
        events = process.events

        def popen(args: list[str], **kwargs: object) -> _FakeProcess:
            events.append(("launch", args, kwargs))
            return process

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            diagnostic = root / "stderr.log"
            result = job_runner.run_review_process(
                ["codex", "exec"], root, {}, "fixed prompt", diagnostic, 17,
                job_factory=lambda: job, popen_factory=popen,
            )
        return result, events

    def test_embedded_windows_python_programs_compile(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            descendant, reviewer = review_programs(Path(temporary))
        for program in (descendant, reviewer, LOCK_PROBE_PROGRAM, LOCK_RELEASE_PROGRAM):
            compile(program, "<windows integration -c>", "exec")

    def test_assigns_launcher_before_sending_review_request_then_reaps_job(self) -> None:
        events: list[_Event] = []
        process = _FakeProcess(events, [(None, None), (None, None)])
        result, events = self.run_fake(process, _FakeJob(events))

        self.assertEqual(result, 0)
        names = [event if isinstance(event, str) else event[0] for event in events]
        self.assertLess(names.index("launch"), names.index("assign"))
        self.assertLess(names.index("assign"), names.index("communicate"))
        self.assertLess(names.index("communicate"), names.index("terminate"))
        self.assertLess(names.index("terminate"), names.index("empty"))
        self.assertLess(names.index("handle-close"), names.index("empty"))
        self.assertLess(names.index("empty"), names.index("close"))
        launch = next(event for event in events if isinstance(event, tuple) and event[0] == "launch")
        assert len(launch) == 3 and isinstance(launch[2], dict)
        self.assertEqual(launch[2]["stdin"], subprocess.PIPE)
        payload = next(event[1] for event in events if isinstance(event, tuple) and event[0] == "communicate")
        assert isinstance(payload, str)
        self.assertEqual(json.loads(payload), {"arguments": ["codex", "exec"], "prompt": "fixed prompt"})

    def test_timeout_terminates_job_before_reaping_launcher(self) -> None:
        events: list[_Event] = []
        timeout = subprocess.TimeoutExpired("launcher", 17)
        process = _FakeProcess(events, [timeout, (None, None)])
        job = _FakeJob(events)
        with self.assertRaises(subprocess.TimeoutExpired):
            self.run_fake(process, job)

        names = [event if isinstance(event, str) else event[0] for event in events]
        self.assertEqual(names.count("communicate"), 2)
        self.assertLess(names.index("terminate"), max(i for i, name in enumerate(names) if name == "communicate"))
        self.assertLess(names.index("handle-close"), names.index("empty"))
        self.assertLess(names.index("empty"), names.index("close"))

    def test_job_initialization_failure_does_not_start_launcher(self) -> None:
        events: list[_Event] = []
        process = _FakeProcess(events, [(None, None), (None, None)])

        def fail_job() -> _FakeJob:
            raise RuntimeError("job creation failed")

        def popen(args: list[str], **kwargs: object) -> _FakeProcess:
            events.append("launch")
            return process

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaisesRegex(RuntimeError, "job creation failed"):
                job_runner.run_review_process(
                    ["codex"], root, {}, "prompt", root / "stderr.log", 1,
                    job_factory=fail_job, popen_factory=popen,
                )
        self.assertNotIn("launch", events)

    def test_terminate_failure_closes_job_before_reaping_launcher(self) -> None:
        events: list[_Event] = []
        process = _FakeProcess(events, [(None, None), (None, None)])
        job = _FakeJob(events)

        def fail_terminate() -> None:
            events.append("terminate")
            raise OSError("terminate failed")

        original_close = job.close

        def close_and_kill() -> None:
            original_close()
            process.returncode = -9

        with patch.object(job, "terminate", fail_terminate), patch.object(job, "close", close_and_kill), \
                self.assertRaisesRegex(OSError, "terminate failed"):
            self.run_fake(process, job)

        names = [event if isinstance(event, str) else event[0] for event in events]
        self.assertLess(names.index("terminate"), names.index("close"))
        self.assertLess(names.index("close"), max(i for i, name in enumerate(names) if name == "communicate"))
        self.assertNotIn("empty", names)
        self.assertIn("handle-close", names)

    def test_assignment_failure_kills_unassigned_launcher_without_sending_payload(self) -> None:
        events: list[_Event] = []
        process = _FakeProcess(events, [(None, None), (None, None)])
        job = _FakeJob(events, RuntimeError("assignment failed"))
        with self.assertRaisesRegex(RuntimeError, "assignment failed"):
            self.run_fake(process, job)

        names = [event if isinstance(event, str) else event[0] for event in events]
        self.assertIn("kill", names)
        self.assertEqual(names.count("communicate"), 1)
        communicate = next(event for event in events if isinstance(event, tuple) and event[0] == "communicate")
        self.assertIsNone(communicate[1])
        self.assertNotIn("payload", str(events))
        self.assertIn("close", names)
        self.assertLess(names.index("handle-close"), names.index("empty"))

    def test_noninteger_launcher_exit_code_rejects_and_cleans_job(self) -> None:
        for code in (None, True, "0", object()):
            with self.subTest(code=code):
                events: list[_Event] = []
                process = _FakeProcess(events, [(None, None), (None, None)], code)
                with self.assertRaisesRegex(TypeError, "launcher exit code"):
                    self.run_fake(process, _FakeJob(events))
                self.assertEqual(events[-3:], ["handle-close", "empty", "close"])

    def test_launcher_rejects_invalid_request_without_starting_review(self) -> None:
        requests = ("[", "null", "{}", '{"arguments":"codex","prompt":"p"}',
                    '{"arguments":[1],"prompt":"p"}', '{"arguments":["codex"],"prompt":1}')
        for request in requests:
            with self.subTest(request=request), patch.object(sys, "stdin", io.StringIO(request)), \
                    patch("local_review_windows_job.subprocess.run") as launch:
                self.assertEqual(job_runner._launcher(), 2)
                launch.assert_not_called()

    def test_launcher_preserves_arguments_utf8_prompt_and_exit_code(self) -> None:
        args = ["codex", "exec"]
        request = json.dumps({"arguments": args, "prompt": "日本語 review"})
        with patch.object(sys, "stdin", io.StringIO(request)), \
                patch("local_review_windows_job.subprocess.run", return_value=subprocess.CompletedProcess(args, 7)) as launch:
            self.assertEqual(job_runner._launcher(), 7)
            launch.assert_called_once_with(
                args, input="日本語 review", text=True, encoding="utf-8", stdout=subprocess.DEVNULL,
            )
