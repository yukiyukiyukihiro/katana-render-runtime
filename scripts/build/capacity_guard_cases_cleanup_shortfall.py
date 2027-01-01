from __future__ import annotations
import argparse
import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from typing import Literal
import cargo_capacity_guard as guard
from cargo_capacity_guard import (
    JsonObject,
    run as run_guard,
)
import capacity_guard_cases_metadata_leaf_fixture


class CleanupShortfallCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    def test_over_capacity_cleanup_uses_baseline_goal_and_reports_shortfall(self) -> None:
        for post_clean, expected_status, expected_result, reached in (
            (100, "completed", 0, True),
            (150, "incomplete", 0, False),
        ):
            with self.subTest(post_clean=post_clean), tempfile.TemporaryDirectory() as directory:
                root, target, state, args = self.require_capacity_fixture(directory)
                protected = root / "protected.bin"
                protected.write_bytes(b"protected")
                args.protected_ref = [str(protected)]
                state.write_text(json.dumps({
                    "baseline_bytes": 100,
                    "metric": "unique-inode-allocated-bytes",
                    "metric_version": 1,
                    "target": str(target),
                }))
                state_before = state.read_bytes()
                output = io.StringIO()
                with patch('capacity_values._root', return_value=root), \
                     patch('capacity_swiftpm.size_bytes', side_effect=[300, post_clean]), \
                     patch('cargo_capacity_guard_lock.busy_processes', return_value=[]), \
                     patch('cargo_capacity_guard_lock.evict_artifacts', return_value=(0, {})) as evict, \
                     contextlib.redirect_stdout(output):
                    result = run_guard(args)
                report = json.loads(output.getvalue())
                self.assertEqual(result, expected_result, report)
                self.assertEqual(report["threshold_bytes"], 200)
                self.assertTrue(report["over_capacity"])
                self.assertEqual(report["cleanup_goal_bytes"], 100)
                self.assertIs(report["cleanup_goal_reached"], reached)
                self.assertEqual(report["remaining_over_capacity"], post_clean > 200)
                self.assertEqual(report["cleanup_status"], expected_status)
                self.assertEqual(evict.call_args.args[1], 100)
                self.assertIn(str(protected), evict.call_args.args[4])
                self.assertEqual(state.read_bytes(), state_before)
                self.assertEqual(protected.read_bytes(), b"protected")

    @unittest.skipIf(os.name == "nt", "POSIX real eviction caller fixture")
    def test_real_eviction_caller_retries_soft_shortfall_at_hardcap(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "target"
            retained = target / "llvm-cov-performance-baseline/krr-coverage"
            retained.mkdir(parents=True)
            (retained / "producer-output").write_bytes(b"r" * 16384)
            candidate = target / "debug/deps"
            candidate.mkdir(parents=True)
            fingerprint = target / "debug/.fingerprint/fixture-1111111111111111"
            fingerprint.mkdir(parents=True)
            for index in (1, 2):
                (candidate / f"libfixture-{index:016d}.rlib").write_bytes(b"c" * 8192)
            state = root / "tmp/.cargo-capacity-guard-v2.json"
            state.parent.mkdir(parents=True)
            state.write_text(json.dumps({
                "baseline_bytes": 8192, "metric": "unique-inode-allocated-bytes",
                "metric_version": 1, "target": str(target),
            }))
            args = argparse.Namespace(
                target=str(target), target_dir=None, state=str(state), factor=2.0,
                dry_run=False, print_json=True, protected_ref=[str(retained / "producer-output")], require_capacity=True,
                retain_profile=[str(retained)], command=[],
            )
            output = io.StringIO()
            with patch('capacity_values._root', return_value=root), \
                    contextlib.redirect_stdout(output):
                result = run_guard(args)
            report = json.loads(output.getvalue())
            self.assertEqual(result, 0, report)
            self.assertEqual(report["cleanup_attempts"][0]["exit_code"], 1, report)
            self.assertEqual(report["cleanup_attempts"][0]["eviction_details"]["deleted_files"], 0)
            self.assertEqual(report["cleanup_attempts"][0]["eviction_details"]["staged_paths"], [])
            self.assertEqual(report["cleanup_attempts"][0]["eviction_details"]["invalidated_profiles"], [])
            self.assertEqual(report["finite_cleanup"]["deleted_files"], 2)
            self.assertFalse((candidate / "libfixture-0000000000000001.rlib").exists())
            self.assertFalse((candidate / "libfixture-0000000000000002.rlib").exists())
            self.assertTrue((retained / "producer-output").exists())

    def test_incomplete_below_hardcap_predicate_rejects_unsafe_cleanup(self) -> None:
        report: JsonObject = {
            "cleanup_status": "incomplete", "cleanup_goal_reached": False, "clean_exitcode": 0,
            "metric_available": True, "current_bytes": 300, "threshold_bytes": 200, "post_clean_bytes": 150,
            "cleanup_goal_bytes": 100,
            "remaining_over_capacity": False,
            "cleanup_attempts": [{"exit_code": 0, "dry_run": False, "post_clean_bytes": 150}],
            "finite_cleanup": {},
        }
        self.assertTrue(guard._safe_incomplete_cleanup_below_hardcap(report))
        shortfall_attempts: list[JsonObject] = [
            {"exit_code": 1, "dry_run": False, "post_clean_bytes": 300,
             "pre_clean_bytes": 300, "maxsize_bytes": 100, "actual_removed_bytes": 0,
             "classification": "closed-inactive-shortfall", "no_mutation": True,
             "staged_paths": [], "invalidated_profiles": [],
             "output": "insufficient closed inactive artifact capacity; active profiles retained"},
            {"exit_code": 0, "dry_run": False, "post_clean_bytes": 150},
        ]
        shortfall = dict(report, cleanup_attempts=shortfall_attempts)
        self.assertTrue(guard._safe_incomplete_cleanup_below_hardcap(shortfall))
        for field, value in (
            ("clean_exitcode", 1), ("clean_exitcode", False), ("metric_available", False),
            ("post_clean_bytes", 201),
            ("post_clean_bytes", None), ("remaining_over_capacity", True),
            ("cleanup_attempts", [{"exit_code": False, "dry_run": False, "post_clean_bytes": 150}]),
            ("cleanup_attempts", [{"exit_code": 0, "dry_run": False, "post_clean_bytes": 149}]),
            ("finite_cleanup", {"error": "source drift"}),
            ("cleanup_attempts", [dict(shortfall_attempts[0], no_mutation=False), shortfall_attempts[1]]),
            ("cleanup_attempts", [dict(shortfall_attempts[0], post_clean_bytes=299), shortfall_attempts[1]]),
            ("cleanup_attempts", [dict(shortfall_attempts[0], classification="source-drift"), shortfall_attempts[1]]),
            ("cleanup_attempts", [shortfall_attempts[0], dict(shortfall_attempts[1], exit_code=1)]),
        ):
            with self.subTest(field=field, value=value):
                changed = dict(report, **{field: value})
                self.assertFalse(guard._safe_incomplete_cleanup_below_hardcap(changed))

    def test_incomplete_admission_mode_matrix(self) -> None:
        cases: tuple[tuple[Literal["root-check", "native", "retained", "library-alias",
                                  "library-alias-metadata-only", "library-alias-archives-only"], int, int,
                                  int | None, tuple[bool, bool] | None], ...] = (
            ("root-check", 0, 1, 100, None), ("native", 1, 0, 100, None),
            ("retained", 1, 0, 100, None), ("library-alias", 1, 0, 100, (False, False)),
            ("library-alias-metadata-only", 1, 0, 100, (True, False)),
            ("library-alias-archives-only", 1, 0, 100, (False, True)),
        )
        for mode, expected_result, expected_workers, expected_goal, expected_modes in cases:
            with self.subTest(mode=mode):
                result, workers, goal, protected, alias_modes, retained_paths = self._run_incomplete_admission_mode(mode)
                self.assertEqual(result, expected_result)
                self.assertEqual(workers, expected_workers)
                self.assertEqual(goal, expected_goal)
                self.assertEqual(protected, b"protected")
                self.assertEqual(alias_modes, expected_modes)
                self.assertEqual(len(retained_paths), 1)
                self.assertTrue(retained_paths[0].endswith("/target/debug"))
