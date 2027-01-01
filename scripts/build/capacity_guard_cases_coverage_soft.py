from __future__ import annotations
import json
from unittest.mock import patch
from cargo_capacity_guard_lock import (
    EvictionReport,
)
import capacity_guard_cases_assert_root_fixture


class CoverageSoftCases(capacity_guard_cases_assert_root_fixture.AssertRootFixture):
    def test_coverage_soft_goal_shortfall_retries_once_at_hardcap(self) -> None:
        message = "insufficient closed inactive artifact capacity; active profiles retained"
        with self.fixture() as (root, args, environment):
            failure_details: EvictionReport = {
                "error": message, "candidate_paths": [], "staged_paths": [], "invalidated_profiles": [],
                "retained_unknown_alias_inodes": 0, "retained_protected_inodes": 0,
                "estimated_candidate_bytes": 0, "deleted_files": 0, "retained_unknown_entries": 0,
                "retained_unknown_alias_diagnostics": [],
            }
            with patch('capacity_swiftpm.size_bytes', side_effect=[33_554_433, 33_554_433, 33_554_433, 30_000_000, 30_000_000]), \
                    patch('cargo_capacity_guard_lock.evict_artifacts', side_effect=[(1, failure_details), (0, {})]) as evict:
                result = self.execute(root, args, environment)
            report = json.loads(self.output.getvalue())
            self.assertEqual(result, 0, report)
            self.assertEqual(evict.call_count, 2)
            self.assertEqual(evict.call_args_list[0].args[1], 16_777_216)
            self.assertEqual(evict.call_args_list[1].args[1], 33_554_432)
            self.assertEqual(report["cleanup_goal_bytes"], 16_777_216)
            self.assertFalse(report["cleanup_goal_reached"])
            self.assertFalse(report["remaining_over_capacity"])
            self.assertEqual(report["cleanup_status"], "incomplete")
            self.assertEqual(len(report["cleanup_attempts"]), 2)
            self.assertEqual(report["cleanup_attempts"][0]["exit_code"], 1)
            self.assertEqual(report["cleanup_attempts"][0]["classification"], "closed-inactive-shortfall")
            self.assertTrue(report["cleanup_attempts"][0]["no_mutation"])
            self.assertEqual(report["cleanup_attempts"][0]["staged_paths"], [])
            self.assertEqual(report["cleanup_attempts"][0]["invalidated_profiles"], [])
            self.assertIn(message, report["cleanup_attempts"][0]["output"])

    def test_coverage_soft_goal_shortfall_does_not_retry_other_errors_or_hardcap(self) -> None:
        message = "insufficient closed inactive artifact capacity; active profiles retained"
        for errors, expected_calls in (([(1, {"error": "source drift"})], 1),
                                       ([(1, {"error": message, "deleted_files": 0,
                                              "staged_paths": [], "invalidated_profiles": []}),
                                         (1, {"error": message, "deleted_files": 0,
                                              "staged_paths": [], "invalidated_profiles": []})], 2)):
            with self.subTest(errors=errors), self.fixture() as (root, args, environment):
                with patch('capacity_swiftpm.size_bytes', side_effect=[33_554_433] * 8), \
                        patch('cargo_capacity_guard_lock.evict_artifacts', side_effect=errors) as evict:
                    result = self.execute(root, args, environment)
                self.assertEqual(result, 1)
                self.assertEqual(evict.call_count, expected_calls)

    def test_coverage_fresh_ci_empty_consumer_closure_is_recorded_exactly(self) -> None:
        for declared in (False, True):
            with self.subTest(declared=declared), self.fixture() as (root, args, environment):
                args.protected_ref = []
                if declared:
                    environment['CARGO_CAPACITY_PROTECTED_REFS'] = '[]'
                self.assertEqual(self.execute(root, args, environment), 0)
                self.assertEqual(json.loads(self.output.getvalue())['coverage_inputs']['protected_references'], [])

    def test_coverage_wrappers_jobs_threads_and_fixed_json_report(self) -> None:
        for prefix in (["rtk", "cargo"], ["rtk", "proxy", "cargo"], ["/usr/local/bin/cargo"]):
            with self.subTest(prefix=prefix), self.fixture(action="test") as (root, args, environment):
                args.command = [*prefix, *args.command[1:], "--json", "--output-path",
                                str(root / "tmp/quality/standalone-performance-coverage/baseline.json"),
                                "-j", "2", "--", "--test-threads=1"]
                self.assertEqual(self.execute(root, args, environment), 0)

    def test_coverage_unknown_dispatch_and_options_never_execute_worker(self) -> None:
        extra = [["--no-clean"], ["--no-run"], ["--no-report"], ["--profraw-only"],
                 ["--target-dir", "elsewhere"], ["--config", "foo"], ["--profile", "other"],
                 ["--all-features"], ["--workspace"], ["--jobs", "0"], ["--", "--test-threads=0"]]
        for words in extra:
            with self.subTest(words=words), self.fixture(action="test") as (root, args, environment):
                args.command += words
                with self.assertRaises(RuntimeError):
                    self.execute(root, args, environment)
                self.assertEqual(self.calls, [])
        with self.fixture() as (root, args, environment):
            args.command = ["cargo", "+nightly", *args.command[1:]]
            with self.assertRaises(RuntimeError):
                self.execute(root, args, environment)
            self.assertEqual(self.calls, [])

    def test_coverage_wrong_manifest_features_threshold_report_or_missing_arm_rejects(self) -> None:
        replacements = [("--manifest-path", "Cargo.toml"), ("--features", "candidate"),
                        ("--fail-under-lines", "99"), ("--fail-uncovered-lines", "1")]
        for option, value in replacements:
            with self.subTest(option=option), self.fixture(action="test") as (root, args, environment):
                args.command[args.command.index(option) + 1] = value
                with self.assertRaises(RuntimeError):
                    self.execute(root, args, environment)
                self.assertEqual(self.calls, [])
        for suffix in (["--json", "--output-path", "/tmp/unknown.json"], []):
            with self.subTest(suffix=suffix), self.fixture(action="test") as (root, args, environment):
                args.command += suffix
                if not suffix:
                    args.command.remove("--no-default-features")
                with self.assertRaises(RuntimeError):
                    self.execute(root, args, environment)
                self.assertEqual(self.calls, [])

    def test_coverage_target_build_and_profile_environment_overrides_reject(self) -> None:
        overrides = {"CARGO_TARGET_DIR": "/tmp/other", "CARGO_LLVM_COV_TARGET_DIR": "/tmp/other",
                     "CARGO_LLVM_COV_BUILD_DIR": "/tmp/other", "CARGO_BUILD_BUILD_DIR": "/tmp/other",
                     "LLVM_PROFILE_FILE_NAME": "other.profraw", "CARGO_CAPACITY_FACTOR": "3"}
        for name, value in overrides.items():
            with self.subTest(name=name), self.fixture() as (root, args, environment):
                environment[name] = value
                with self.assertRaises(RuntimeError):
                    self.execute(root, args, environment)
                self.assert_no_worker()
        with self.fixture() as (root, args, environment):
            environment["LLVM_PROFILE_FILE_NAME"] = "krr-nextest-%4m.profraw"
            with self.assertRaises(RuntimeError):
                self.execute(root, args, environment)
            self.assert_no_worker()

    def test_coverage_unknown_build_configuration_rejects_before_worker(self) -> None:
        for contents in ('[build]\nbuild-dir="elsewhere"\n', '[env]\nCARGO_LLVM_COV_TARGET_DIR="elsewhere"\n',
                         '[build]\ntarget="other"\n'):
            with self.subTest(contents=contents), self.fixture() as (root, args, environment):
                config = root / "config.toml"
                config.write_text(contents)
                with self.assertRaises(RuntimeError):
                    self.execute(root, args, environment, configuration=config)
                self.assertEqual(self.calls, [])

    def test_coverage_manifest_and_configuration_symlinks_refuse_before_queries(self) -> None:
        for kind in ("manifest", "configuration"):
            with self.subTest(kind=kind), self.fixture() as (root, args, environment):
                path = (root / "scripts/html/performance-harness/Cargo.toml" if kind == "manifest"
                        else root / "config.toml")
                if not path.exists():
                    path.write_text('[build]\n')
                saved = path.with_suffix('.saved')
                path.rename(saved)
                path.symlink_to(saved)
                with self.assertRaisesRegex(RuntimeError, "symlink"):
                    self.execute(root, args, environment, configuration=path if kind == "configuration" else None)
                self.assertEqual(self.calls, [])
