from __future__ import annotations
import capacity_baseline
import capacity_build_profile
import capacity_coverage_storage
import capacity_nextest
import capacity_swiftpm
import cargo_capacity_guard_lock
import argparse
import json
import subprocess
from unittest.mock import patch
from pathlib import Path
import cargo_capacity_guard as guard
import capacity_guard_cases_coverage_fixture


class AssertRootFixture(capacity_guard_cases_coverage_fixture.CoverageFixture):
    def _assert_root_coverage_recovers_closed_profile(self, action: str, remaining_bytes: int) -> None:
        with self.fixture("root", "test", collection=True) as (root, args, environment):
            target = root / "target"
            retained = target / "llvm-cov-target/krr-coverage"
            retained.mkdir(parents=True)
            artifact = retained / "coverage-profile"
            artifact.write_bytes(b"root evidence")
            args.retain_profile = [str(retained)]
            output = root / "tmp/quality/standalone-performance-coverage"
            output.mkdir(parents=True)
            if action == "clean":
                args.coverage_collection_domain = None
                args.coverage_domain = "root"
                args.command = ["cargo", *guard._root_coverage_commands().clean_arguments()]
            elif action == "report":
                args.command = ["cargo", *guard._root_coverage_commands().report_arguments(root)]
            else:
                configuration = root / "scripts/release/nextest-local-user.toml"
                configuration.parent.mkdir(parents=True)
                configuration.write_text("[nextest]\n")
                args.command = ["cargo", *guard._root_coverage_commands().nextest_arguments(root, "1", None)]
                environment["NEXTEST_STATE_DIR"] = str(target / "nextest-root-state")
                environment["LLVM_PROFILE_FILE_NAME"] = "krr-nextest-retry-123e4567-e89b-42d3-a456-426614174000-%4m.profraw"
            measured = {"metric_available": True, "baseline_bytes": 100, "current_bytes": 300,
                        "threshold_bytes": 200, "over_capacity": True}
            failure = {"error": "insufficient closed inactive artifact capacity; active profiles retained",
                       "deleted_files": 0, "staged_paths": [], "invalidated_profiles": []}
            admitted = remaining_bytes <= measured["threshold_bytes"]
            with patch.object(capacity_baseline, "inspect", return_value=measured), \
                    patch.object(cargo_capacity_guard_lock, "evict_artifacts", return_value=(1, failure)), \
                    patch.object(capacity_swiftpm, "size_bytes", side_effect=[300, 300, 300, remaining_bytes, remaining_bytes]), \
                    patch.object(capacity_build_profile, "validate_build_executable"), \
                    patch.object(capacity_nextest, "nextest_tool_version"), \
                    patch.object(capacity_coverage_storage, "_retire_root_coverage_siblings",
                                 return_value=["llvm-cov-performance-candidate/krr-coverage"]) as retire:
                self.assertEqual(self.execute(root, args, environment), 0 if admitted else 1)
            retire.assert_called_once_with(root, target, ["cargo"], args.protected_ref, (retained,), 200)
            report = json.loads(self.output.getvalue())
            self.assertEqual(report["post_clean_bytes"], remaining_bytes)
            self.assertEqual(report["removed"], ["llvm-cov-performance-candidate/krr-coverage"])
            self.assertEqual(args.command in self.calls, admitted)
            self.assertEqual(artifact.read_bytes(), b"root evidence")

    def _assert_root_cleanup_skips_protected_profiles(
        self, root: Path, args: argparse.Namespace, protect_candidate: bool,
    ) -> None:
        target = root / "target"
        baseline = target / "llvm-cov-performance-baseline/krr-coverage"
        candidate = target / "llvm-cov-performance-candidate/krr-coverage"
        reference = baseline / "consumer"
        next_reference = candidate / "consumer"
        for path in (reference, next_reference):
            path.parent.mkdir(parents=True)
            path.write_bytes(b"consumer")
        protected = [*args.protected_ref, str(reference)]
        if protect_candidate:
            protected.append(str(next_reference))
        stamp = reference.stat()

        def cargo(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
            self.assertIn(str(candidate.parent), command)
            if "--dry-run" in command:
                return subprocess.CompletedProcess(command, 0, stdout=f"{next_reference}\n{candidate}\n")
            next_reference.unlink()
            candidate.rmdir()
            return subprocess.CompletedProcess(command, 0)

        with patch.object(cargo_capacity_guard_lock, "busy_processes", return_value=[]), \
                patch.object(capacity_swiftpm, "size_bytes", side_effect=lambda _: 300 if candidate.exists() else 150), \
                patch.object(subprocess, "run", side_effect=cargo) as child:
            removed = guard._retire_root_coverage_siblings(root, target, ["cargo"], protected, (), 200)
        self.assertEqual(removed, [] if protect_candidate else [str(candidate.relative_to(target))])
        self.assertEqual(child.call_count, 0 if protect_candidate else 2)
        self.assertEqual(reference.stat(), stamp)
        self.assertEqual(next_reference.exists(), protect_candidate)
