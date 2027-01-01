from __future__ import annotations
from capacity_guard_cases_fixture_alias_fixture import FixtureAliasFixture
import hashlib
import contextlib
import io
import json
import os
import subprocess
import unittest
from unittest.mock import patch
from pathlib import Path
import cargo_capacity_guard as guard
import capacity_guard_cases_assert_root_fixture


class CoverageToolCases(capacity_guard_cases_assert_root_fixture.AssertRootFixture):
    def test_coverage_invalid_or_missing_baseline_and_noncanonical_state_reject(self) -> None:
        for kind in ("missing", "empty", "other-state", "metric"):
            with self.subTest(kind=kind), self.fixture() as (root, args, environment):
                state = root / "tmp/.cargo-capacity-guard-v2.json"
                if kind == "missing":
                    state.unlink()
                elif kind == "empty":
                    state.write_text('{}')
                elif kind == "other-state":
                    args.state = str(root / "arm-state.json")
                else:
                    state.write_text(json.dumps({"baseline_bytes": 1, "target": str(root / "target")}))
                with self.assertRaises(RuntimeError):
                    self.execute(root, args, environment)
                self.assert_no_worker()

    def test_coverage_scalar_expected_state_environment_binds_and_rejects_conflict(self) -> None:
        for kind in ("environment", "same-cli", "invalid", "conflict", "mismatch"):
            with self.subTest(kind=kind), self.fixture() as (root, args, environment):
                state = root / "tmp/.cargo-capacity-guard-v2.json"
                checksum = hashlib.sha256(state.read_bytes()).hexdigest()
                environment["CARGO_CAPACITY_EXPECTED_STATE_SHA256"] = checksum
                if kind == "same-cli":
                    args.expected_state_sha256 = checksum
                elif kind == "invalid":
                    environment["CARGO_CAPACITY_EXPECTED_STATE_SHA256"] = "invalid"
                elif kind == "conflict":
                    args.expected_state_sha256 = "0" * 64
                elif kind == "mismatch":
                    state.write_text('{}')
                if kind in {"environment", "same-cli"}:
                    self.assertEqual(self.execute(root, args, environment), 0)
                else:
                    with self.assertRaises(RuntimeError):
                        self.execute(root, args, environment)
                    self.assert_no_worker()

    def test_coverage_unknown_tool_version_refuses_and_keeps_raw_query(self) -> None:
        with self.fixture() as (root, args, environment):
            with self.assertRaisesRegex(RuntimeError, "0.9.4"):
                self.execute(root, args, environment, version=b"cargo-llvm-cov 0.9.2\n")
            self.assert_no_worker()
            evidence = json.loads(self.errors.getvalue())['coverage_tool_query']
            self.assertEqual(bytes.fromhex(evidence['stdout_hex']), b"cargo-llvm-cov 0.9.2\n")

    def test_coverage_tool_query_timeout_failure_keeps_partial_raw(self) -> None:
        from cargo_capacity_guard import coverage_tool_version
        command = ["cargo", "llvm-cov", "clean", "--workspace"]
        error = subprocess.TimeoutExpired(command, 30, output=b"partial-out", stderr=b"partial-err")
        with patch('subprocess.run', side_effect=error), \
                contextlib.redirect_stderr(io.StringIO()) as output:
            with self.assertRaisesRegex(RuntimeError, "timed out"):
                coverage_tool_version(Path.cwd(), command)
        evidence = json.loads(output.getvalue())['coverage_tool_query']
        self.assertEqual(evidence['failure'], "timeout")
        self.assertEqual(bytes.fromhex(evidence['stdout_hex']), b"partial-out")
        self.assertEqual(bytes.fromhex(evidence['stderr_hex']), b"partial-err")

    def test_coverage_tool_query_nonzero_or_unavailable_keeps_failure_evidence(self) -> None:
        from cargo_capacity_guard import coverage_tool_version
        command = ["cargo", "llvm-cov", "clean", "--workspace"]
        failures: list[object] = [OSError('query missing'), subprocess.CompletedProcess(
            command, 9, stdout=b'failed-out', stderr=b'failed-err')]
        for failure in failures:
            with self.subTest(failure=failure), patch('subprocess.run') as query, \
                    contextlib.redirect_stderr(io.StringIO()) as output:
                if isinstance(failure, OSError):
                    query.side_effect = failure
                else:
                    query.return_value = failure
                with self.assertRaises(RuntimeError):
                    coverage_tool_version(Path.cwd(), command)
            evidence = json.loads(output.getvalue())['coverage_tool_query']
            if isinstance(failure, OSError):
                self.assertEqual(evidence['failure'], 'query missing')
            else:
                self.assertEqual(evidence['exit'], 9)
                self.assertEqual(bytes.fromhex(evidence['stderr_hex']), b'failed-err')

    def test_coverage_official_shared_footprints_protect_hardlink_consumers_on_both_actions(self) -> None:
        for action in ("clean", "test"):
            for suffix in ("llvm-cov-performance-baseline/debug", "llvm-cov/html", "llvm-cov/text",
                           "ui", "tests/trybuild", "tests/target"):
                with self.subTest(action=action, suffix=suffix), self.fixture(action=action) as (root, args, environment):
                    directory = root / "target" / suffix
                    directory.mkdir(parents=True)
                    alias = directory / "alias"
                    os.link(args.protected_ref[0], alias)
                    with self.assertRaisesRegex(RuntimeError, "inode"):
                        self.execute(root, args, environment)
                    self.assert_no_worker()
                    self.assertEqual(alias.read_bytes(), b"admitted-consumer")

    def test_coverage_missing_symlink_and_unknown_protected_entries_refuse(self) -> None:
        for kind in ("missing", "symlink", "directory", "protected-path", "footprint-symlink"):
            with self.subTest(kind=kind), self.fixture() as (root, args, environment):
                reference = Path(args.protected_ref[0])
                if kind == "missing":
                    reference.unlink()
                elif kind == "directory":
                    args.protected_ref = [str(root)]
                elif kind == "symlink":
                    alias = root / "alias"
                    alias.symlink_to(reference)
                    args.protected_ref = [str(alias)]
                elif kind == "protected-path":
                    directory = Path(environment['CARGO_LLVM_COV_TARGET_DIR'])
                    directory.mkdir()
                    destination = directory / 'protected'
                    reference.rename(destination)
                    args.protected_ref = [str(destination)]
                else:
                    Path(environment['CARGO_LLVM_COV_TARGET_DIR']).symlink_to(root, target_is_directory=True)
                with self.assertRaises((RuntimeError, OSError)):
                    self.execute(root, args, environment)
                self.assert_no_worker()

    @unittest.skipIf(os.name == "nt", "POSIX SwiftPM alias fixture")
    def test_coverage_preflight_admits_only_fixed_swiftpm_aliases_as_leaf_entries(self) -> None:
        from cargo_capacity_guard import coverage_cleanup_preflight
        for coverage in sorted(guard.SWIFTPM_COVERAGE_TARGETS):
            for package in ("apple-cf", "coretext-rs"):
                with self.subTest(coverage=coverage, package=package), self.fixture() as (root, _args, environment):
                    target = root / "target"
                    alias, product = FixtureAliasFixture.swiftpm_alias_fixture(
                        target, package, coverage_subtarget=coverage,
                    )
                    selected = target / coverage
                    coverage_cleanup_preflight(root, target, selected, [str(root / "consumer")])
                    self.assertTrue(alias.is_symlink())
                    self.assertTrue((product / "libBridge.a").is_file())
                    self.assertEqual(environment["CARGO_TARGET_DIR"], str(target))
