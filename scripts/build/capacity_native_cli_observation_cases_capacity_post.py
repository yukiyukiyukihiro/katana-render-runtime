from __future__ import annotations
import os
import signal
import tempfile
import unittest
from pathlib import Path
from functools import partial
from unittest.mock import patch
import cargo_capacity_guard_native_cli_observation as observation
from cargo_capacity_guard import _object, inspect
from cargo_capacity_guard_state import REFERENCE_THRESHOLD_BYTES
from capacity_native_cli_observation_cases_support import Fixture


class CapacityPostCases(unittest.TestCase):
    def test_post_source_protection_and_capacity_failures(self) -> None:
        actions = {"source": "(root/'Cargo.lock').write_text('changed')",
                   "protection": "(root/'tmp/protected.bin').write_text('changed')",
                   "capacity": ""}
        for variation, action in actions.items():
            with self.subTest(variation=variation), tempfile.TemporaryDirectory() as directory:
                fixture = Fixture(Path(directory), action)
                with patch.dict(os.environ, fixture.full_environment, clear=True):
                    admission = observation.validate_request(fixture.root, fixture.command, os.environ)
                    report = inspect(fixture.root, fixture.target, fixture.state, 2, admission.state_sha256)
                    post = dict(report)
                    if variation == "capacity":
                        post["current_bytes"] = REFERENCE_THRESHOLD_BYTES + 1
                        post["over_capacity"] = True
                    code = observation.observe(admission, fixture.command, fixture.root, report, partial(dict, post))
                self.assertEqual(code, 1)
                output = observation.parse_json((fixture.attempt / "observation.json").read_bytes())
                self.assertEqual(output["status"], "failed")
                self.assertTrue(output["errors"])

    def test_descendant_does_not_claim_group_closure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            # WHY: 継承FDを閉じ、RTK終了後も残るdescendantを観測する。
            fixture = Fixture(
                Path(directory),
                "child=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'], "
                "stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); "
                "(attempt/'descendant.pid').write_text(str(child.pid))",
            )
            descendant: int | None = None
            try:
                code, output = fixture.run()
                descendant = int((fixture.attempt / "descendant.pid").read_text())
                os.kill(descendant, 0)
                self.assertEqual(code, 0, output["errors"])
                self.assertIs(output["externalGroupClosureRequired"], True)
                self.assertNotIn("groupClosed", output)
                self.assertNotIn("groupClosed", _object(output["ownedCargo"], "owned"))
            finally:
                if descendant is not None:
                    try:
                        os.kill(descendant, signal.SIGKILL)
                    except ProcessLookupError:
                        pass

    def test_capacity_policy_never_accepts_bool_or_unavailable_or_excess(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = Fixture(Path(directory))
            report = inspect(fixture.root, fixture.target, fixture.state, 2)
            observation.validate_capacity_report(report, fixture.target)
            cleaned = {**report, "current_bytes": 1024, "over_capacity": False,
                       "removed": ["finite artifact eviction"], "cleanup_status": "completed"}
            observation.validate_capacity_limit_report(cleaned, fixture.target)
            with self.assertRaisesRegex(RuntimeError, "without cleanup"):
                observation.validate_capacity_report(cleaned, fixture.target)
            for key, value in (("metric_version", True), ("baseline_bytes", None), ("current_bytes", True),
                               ("metric_available", False), ("over_capacity", True), ("factor", 3),
                               ("cleanup_status", "completed"), ("removed", ["something"])):
                with self.subTest(key=key):
                    changed = dict(report)
                    changed[key] = value
                    with self.assertRaises(RuntimeError):
                        observation.validate_capacity_report(changed, fixture.target)
