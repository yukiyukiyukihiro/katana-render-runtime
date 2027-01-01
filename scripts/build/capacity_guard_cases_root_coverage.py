from __future__ import annotations
import capacity_swiftpm
import cargo_capacity_guard_lock
import json
import os
import subprocess
from unittest.mock import patch
from pathlib import Path
import cargo_capacity_guard as guard
import capacity_guard_cases_assert_root_fixture


class RootCoverageCases(capacity_guard_cases_assert_root_fixture.AssertRootFixture):
    def test_overcapacity_coverage_reports_retain_artifacts_and_fail_closed(self) -> None:
        for diagnostic in (False, True):
            with self.subTest(diagnostic=diagnostic), self.fixture(
                    "root", "test", collection=not diagnostic, diagnostic=diagnostic) as (root, args, environment):
                output = root / ("tmp/quality/root-coverage-detail.json" if diagnostic else
                                 "tmp/quality/standalone-performance-coverage/root.json")
                output.parent.mkdir(parents=True)
                if diagnostic:
                    environment.pop("LLVM_PROFILE_FILE_NAME")
                args.command = ["cargo", "llvm-cov", "report", "--workspace", "--profile", "krr-coverage",
                                "--locked", "--json", "--show-missing-lines", "--output-path", str(output)]
                if not diagnostic:
                    args.command = ["cargo", *guard._root_coverage_commands().report_arguments(root)]
                self.assert_overcapacity_report_retains_artifacts(root, args, environment)

    def test_retained_root_profile_allows_guarded_report_eviction(self) -> None:
        with self.fixture("root", "test", collection=True) as (root, args, environment):
            profile = root / "target/llvm-cov-target/krr-coverage"
            profile.mkdir(parents=True)
            args.retain_profile = [str(profile)]
            output = root / "tmp/quality/standalone-performance-coverage/root.json"
            output.parent.mkdir(parents=True)
            args.command = ["cargo", *guard._root_coverage_commands().report_arguments(root)]
            measured = {"metric_available": True, "baseline_bytes": 100, "current_bytes": 300,
                        "threshold_bytes": 200, "over_capacity": True}
            with patch('capacity_baseline.inspect', return_value=measured), \
                    patch('cargo_capacity_guard_lock.evict_artifacts', return_value=(0, {})) as evict, \
                    patch('capacity_swiftpm.size_bytes', return_value=100):
                self.assertEqual(self.execute(root, args, environment), 0)
            self.assertEqual(evict.call_args.kwargs["retained_profiles"], (profile,))
            self.assertEqual(evict.call_args.args[4], [str(root / "consumer")])

    def test_coverage_domains_clean_and_default_test_preserve_exit_and_state(self) -> None:
        for domain in ("root", "performance-baseline", "performance-candidate"):
            for action in ("clean", "test"):
                with self.subTest(domain=domain, action=action), self.fixture(domain, action) as (root, args, environment):
                    state = root / "tmp/.cargo-capacity-guard-v2.json"
                    before = state.read_bytes()
                    self.assertEqual(self.execute(root, args, environment, code=7), 7)
                    self.assertEqual(self.calls[-1], args.command)
                    self.assertEqual(state.read_bytes(), before)
                    evidence = json.loads(self.errors.getvalue())['coverage_tool_query']
                    self.assertEqual(bytes.fromhex(evidence['stdout_hex']), b"cargo-llvm-cov 0.9.4\n")
                    self.assertEqual(bytes.fromhex(evidence['stderr_hex']), b"tool-raw\n")

    def test_root_coverage_recovers_a_closed_profile_after_finite_eviction_shortfall(self) -> None:
        for action in ("clean", "nextest", "report"):
            for remaining_bytes in (150, 250):
                with self.subTest(action=action, remaining_bytes=remaining_bytes):
                    self._assert_root_coverage_recovers_closed_profile(action, remaining_bytes)

    def test_root_coverage_cleanup_tries_next_profile_after_protected_path(self) -> None:
        for protect_candidate in (False, True):
            with self.subTest(protect_candidate=protect_candidate), self.fixture() as (root, args, _):
                self._assert_root_cleanup_skips_protected_profiles(root, args, protect_candidate)

    def test_root_report_cleanup_stops_at_threshold_and_checks_aliases(self) -> None:
        with self.fixture("root", "test", collection=True) as (root, args, _environment):
            target = root / "target"
            selected = target / "llvm-cov-performance-baseline/krr-coverage"
            selected.mkdir(parents=True)
            artifact = selected / "output"
            reference = Path(args.protected_ref[0])
            os.link(reference, artifact)
            with patch.object(cargo_capacity_guard_lock, "busy_processes", return_value=[]), \
                    patch.object(capacity_swiftpm, "size_bytes", return_value=300), \
                    patch.object(subprocess, "run") as child:
                with self.assertRaisesRegex(RuntimeError, "protected consumer inode"):
                    guard._retire_root_coverage_siblings(root, target, ["cargo"], [str(reference)], (), 200)
                child.assert_not_called()
            self.assertEqual(artifact.stat().st_ino, reference.stat().st_ino)
            with patch.object(capacity_swiftpm, "size_bytes", return_value=200), \
                    patch.object(subprocess, "run") as child:
                self.assertEqual(
                    guard._retire_root_coverage_siblings(root, target, ["cargo"], [str(reference)], (), 200),
                    [],
                )
                child.assert_not_called()

    def test_root_report_cleanup_rejects_a_cargo_plan_outside_the_profile(self) -> None:
        with self.fixture("root", "test", collection=True) as (root, args, _environment):
            target = root / "target"
            selected = target / "llvm-cov-performance-baseline/krr-coverage"
            selected.mkdir(parents=True)
            reference = Path(args.protected_ref[0])
            plan = subprocess.CompletedProcess([], 0, stdout=f"{reference}\n{selected}\n")
            with patch.object(cargo_capacity_guard_lock, "busy_processes", return_value=[]), \
                    patch.object(capacity_swiftpm, "size_bytes", return_value=300), \
                    patch.object(subprocess, "run", return_value=plan) as child:
                with self.assertRaisesRegex(RuntimeError, "clean plan differs"):
                    guard._retire_root_coverage_siblings(root, target, ["cargo"], [str(reference)], (), 200)
                self.assertEqual(child.call_count, 1)
            self.assertTrue(selected.is_dir())
            self.assertTrue(reference.is_file())

    def test_root_profile_only_clean_is_exact_and_domain_scoped(self) -> None:
        with self.fixture(domain="root", action="clean") as (root, args, environment):
            args.command.append("--profraw-only")
            self.assertEqual(self.execute(root, args, environment), 0)
            self.assertEqual(self.calls[-1][-3:], ["clean", "--workspace", "--profraw-only"])

        cases = (
            ("performance-baseline", "clean", ["--profraw-only"]),
            ("performance-candidate", "clean", ["--profraw-only"]),
            ("root", "test", ["--profraw-only"]),
            ("root", "clean", ["--profraw-only", "--profraw-only"]),
            ("root", "clean", ["--profraw-only", "--profile", "krr-coverage"]),
        )
        for domain, action, suffix in cases:
            with self.subTest(domain=domain, action=action, suffix=suffix), \
                    self.fixture(domain=domain, action=action) as (root, args, environment):
                args.command.extend(suffix)
                with self.assertRaisesRegex(RuntimeError, "coverage|unknown|repeated"):
                    self.execute(root, args, environment)
                self.assert_no_worker()

    def test_coverage_collection_domains_require_fixed_report_without_thresholds(self) -> None:
        for domain in ("root", "performance-baseline", "performance-candidate"):
            with self.subTest(domain=domain), self.fixture(domain, "test", collection=True) as (root, args, environment):
                self.assertEqual(self.execute(root, args, environment, code=7), 7)
                self.assertEqual(self.calls[-1], args.command)
                self.assertNotIn("--fail-under-lines", args.command)
                self.assertNotIn("--fail-uncovered-lines", args.command)
