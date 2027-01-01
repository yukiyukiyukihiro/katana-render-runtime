from __future__ import annotations
import argparse
import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from collections.abc import Callable, Iterator
import cargo_capacity_guard as guard
from cargo_capacity_guard import (
    run as run_guard,
)


class CoverageFixture(unittest.TestCase):
    @contextlib.contextmanager
    def fixture(self, domain: str = "performance-baseline", action: str = "clean",
                collection: bool = False, diagnostic: bool = False,
                ) -> Iterator[tuple[Path, argparse.Namespace, dict[str, str]]]:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "target"
            target.mkdir()
            (root / "Cargo.toml").write_text('[workspace]\n')
            manifest = root / "scripts/html/performance-harness/Cargo.toml"
            manifest.parent.mkdir(parents=True)
            manifest.write_text('[workspace]\n')
            if domain != "root":
                test_source = root / "scripts/html/performance-harness/src/main_tests.rs"
                test_source.parent.mkdir(parents=True)
                test_source.write_text("#![cfg(test)]\n")
            if domain == "root" or diagnostic:
                scope = guard._root_coverage_commands()
                repository = Path(guard.__file__).resolve().parents[2]
                for relative in scope.ROOT_TEST_ONLY_SHA256:
                    destination = root / relative
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes((repository / relative).read_bytes())
                    destination.chmod(0o644)
                subprocess.run(["git", "init", "-q"], cwd=root, check=True)
                subprocess.run(["git", "add", "--", *scope.ROOT_TEST_ONLY_SHA256],
                               cwd=root, check=True)
            state = root / "tmp/.cargo-capacity-guard-v2.json"
            state.parent.mkdir()
            state.write_text(json.dumps({"baseline_bytes": 16777216, "factor": 2.0,
                                         "target": str(target), "metric": "unique-inode-allocated-bytes",
                                         "metric_version": 1}))
            reference = root / "consumer"
            reference.write_bytes(b"admitted-consumer")
            command = ["cargo", "llvm-cov"]
            config: Path | None = None
            if diagnostic:
                config = root / "scripts/nextest-diagnostic.toml"
                config.parent.mkdir(parents=True, exist_ok=True)
                config.write_text("[nextest]\n")
                command += ["nextest", "--workspace", "--all-targets", "--all-features", "--locked",
                            "--cargo-profile", "krr-coverage", "--no-report", "--no-fail-fast", "--retries", "0", "--user-config-file",
                            str(config)]
            if action == "clean" and not diagnostic:
                command.append("clean")
            if domain != "root" and not diagnostic:
                command += ["--manifest-path", "scripts/html/performance-harness/Cargo.toml", "--locked"]
            if not diagnostic:
                command.append("--workspace")
            if action == "test" and not diagnostic:
                command += ["--all-targets", "--summary-only"]
                if collection:
                    command += ["--json", "--output-path",
                                str(root / "tmp/quality/standalone-performance-coverage" /
                                    f"{domain.removeprefix('performance-')}.json")]
                    if domain != "root":
                        command += ["--profile", "krr-coverage", "--ignore-filename-regex",
                                    guard.COVERAGE_TEST_ONLY_IGNORE_FILENAME_REGEX]
                else:
                    command += ["--fail-under-lines", "100", "--fail-uncovered-lines", "0"]
                command += (["--all-features", "--locked"] if domain == "root" else
                            ["--no-default-features", "--features", domain.removeprefix("performance-")])
            args = argparse.Namespace(target=str(target), target_dir=None, state=None, factor=2.0,
                                      dry_run=False, print_json=True, command=command,
                                      coverage_domain=None if collection or diagnostic else domain,
                                      coverage_collection_domain=domain if collection and not diagnostic else None,
                                      coverage_diagnostic_domain=domain if diagnostic else None,
                                      expected_state_sha256=None, protected_ref=[str(reference)])
            environment = {"CARGO_TARGET_DIR": str(target), "CARGO_LLVM_COV_TARGET_DIR": str(target / (
                "llvm-cov-target" if domain == "root" or diagnostic else f"llvm-cov-{domain}"))}
            if diagnostic:
                environment["LLVM_PROFILE_FILE_NAME"] = "krr-nextest-diagnostic-123e4567-e89b-42d3-a456-426614174000-%4m.profraw"
            self.calls: list[list[str]] = []
            self.output = io.StringIO()
            self.errors = io.StringIO()
            yield root, args, environment

    def execute(self, root: Path, args: argparse.Namespace, environment: dict[str, str],
                version: bytes = b"cargo-llvm-cov 0.9.4\n", code: int = 0,
                configuration: Path | None = None, worker: Callable[[], None] | None = None) -> int:
        def child(command: list[str], **options: object) -> subprocess.CompletedProcess[bytes]:
            self.calls.append(command)
            if command[-1] == "--version":
                self.assertEqual(options.get("timeout"), 30)
                return subprocess.CompletedProcess(command, 0, stdout=version, stderr=b"tool-raw\n")
            if worker is not None:
                worker()
            return subprocess.CompletedProcess(command, code)
        with patch('capacity_values._root', return_value=root), \
                patch('capacity_target.resolve_target', return_value=root / "target"), \
                patch('capacity_incremental.cargo_configuration_paths', return_value=[] if configuration is None else [configuration]), \
                patch('cargo_capacity_guard_lock.busy_processes', return_value=[]), \
                patch('capacity_root_coverage._validate_root_test_only_scope'), \
                patch('subprocess.run', side_effect=child), \
                patch.dict(os.environ, environment, clear=True), \
                contextlib.redirect_stdout(self.output), contextlib.redirect_stderr(self.errors):
            return run_guard(args)

    def assert_no_worker(self) -> None:
        self.assertFalse(any(command[-1] != "--version" for command in self.calls))

    def assert_overcapacity_report_retains_artifacts(self, root: Path, args: argparse.Namespace,
                                                     environment: dict[str, str]) -> None:
        artifact = root / "target/llvm-cov-target/krr-coverage/deps/mathjax_consumer_facts-1234567890abcdef"
        artifact.parent.mkdir(parents=True)
        artifact.write_bytes(b"coverage object")
        measured = {"metric_available": True, "baseline_bytes": 100, "current_bytes": 300,
                    "threshold_bytes": 200, "over_capacity": True}
        with patch('capacity_baseline.inspect', return_value=measured), \
                patch('cargo_capacity_guard_lock.evict_artifacts') as evict:
            result = self.execute(root, args, environment)
        report = json.loads(self.output.getvalue())
        self.assertEqual(result, 1)
        self.assertEqual(report["clean_skipped"], "coverage-artifacts-retained")
        self.assertEqual(report["cleanup_status"], "skipped")
        self.assertTrue(report["remaining_over_capacity"])
        self.assertEqual(artifact.read_bytes(), b"coverage object")
        evict.assert_not_called()
        self.assert_no_worker()
