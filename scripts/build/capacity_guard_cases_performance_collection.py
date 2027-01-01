from __future__ import annotations
import os
from unittest.mock import patch
from pathlib import Path
import cargo_capacity_guard as guard
import capacity_guard_cases_assert_root_fixture


class PerformanceCollectionCases(capacity_guard_cases_assert_root_fixture.AssertRootFixture):
    def test_performance_collection_rejects_missing_wide_or_unmarked_exclusions(self) -> None:
        for mutation in ("missing", "wide", "unmarked", "commented", "raw-string"):
            with self.subTest(mutation=mutation), self.fixture(
                    "performance-baseline", "test", collection=True) as (root, args, environment):
                option = "--ignore-filename-regex"
                index = args.command.index(option)
                if mutation == "missing":
                    del args.command[index:index + 2]
                elif mutation == "wide":
                    args.command[index + 1] = r".*_tests\.rs$"
                elif mutation == "unmarked":
                    marker = root / "scripts/html/performance-harness/src/main_tests.rs"
                    marker.write_text("fn test_source() {}\n")
                elif mutation == "commented":
                    marker = root / "scripts/html/performance-harness/src/main_tests.rs"
                    marker.write_text("/*\n#![cfg(test)]\n*/\nfn production_source() {}\n")
                else:
                    marker = root / "scripts/html/performance-harness/src/main_tests.rs"
                    marker.write_text('let marker = r#"\n#![cfg(test)]\n"#;\nfn production_source() {}\n')
                with self.assertRaisesRegex(RuntimeError, "test-only|exclusion|cfg\\(test\\)"):
                    self.execute(root, args, environment)
                self.assert_no_worker()

    def test_root_collection_rejects_performance_test_exclusion(self) -> None:
        with self.fixture("root", "test", collection=True) as (root, args, environment):
            args.command += ["--ignore-filename-regex", guard.COVERAGE_TEST_ONLY_IGNORE_FILENAME_REGEX]
            with self.assertRaisesRegex(RuntimeError, "root coverage|unknown"):
                self.execute(root, args, environment)
            self.assert_no_worker()

    def test_coverage_diagnostic_root_accepts_only_fixed_initial_nextest_probe(self) -> None:
        with self.fixture(diagnostic=True) as (root, args, environment):
            command = args.command
            with patch('capacity_incremental.cargo_configuration_paths', return_value=[]), \
                    patch('capacity_build_profile.validate_build_selection'):
                self.assertEqual(guard.coverage_diagnostic_selection(root, Path(environment["CARGO_TARGET_DIR"]),
                                                                     command, environment),
                                 ("test", Path(environment["CARGO_TARGET_DIR"]) / "llvm-cov-target"))
                for suffix in (["--test-threads=2"], ["-E", "test(name)"],
                               ["--test-threads=2", "-E", "test(name)"]):
                    with self.subTest(accepted_suffix=suffix):
                        self.assertEqual(
                            guard.coverage_diagnostic_selection(root, Path(environment["CARGO_TARGET_DIR"]),
                                                                 command + suffix, environment),
                            ("test", Path(environment["CARGO_TARGET_DIR"]) / "llvm-cov-target"),
                        )
                for suffix in (["--filter-expr", "class"], ["--report"], ["--fail-under-lines", "100"],
                               ["--cargo-profile", "dev"], ["--profile", "krr-coverage"], ["--clean"],
                               ["--test-threads=0"], ["--test-threads=1", "--test-threads=2"],
                               ["--test-threads", "2"], ["-E", ""], ["-E", "test(name)", "extra"]):
                    with self.subTest(suffix=suffix), self.assertRaisesRegex(RuntimeError, "fixed|filter|threads"):
                        guard.coverage_diagnostic_selection(root, Path(environment["CARGO_TARGET_DIR"]),
                                                            command + suffix, environment)
                for profile_name in (None, "other.profraw", "krr-nextest-%4m.profraw",
                                     "krr-nextest-%p-%4m.profraw", "/tmp/krr-nextest-diagnostic-123e4567-e89b-42d3-a456-426614174000-%4m.profraw",
                                     "krr-nextest-diagnostic-not-a-uuid-%4m.profraw"):
                    with self.subTest(profile_name=profile_name):
                        candidate = dict(environment)
                        if profile_name is None:
                            candidate.pop("LLVM_PROFILE_FILE_NAME")
                        else:
                            candidate["LLVM_PROFILE_FILE_NAME"] = profile_name
                        with self.assertRaisesRegex(RuntimeError, "fixed .*LLVM"):
                            guard.coverage_diagnostic_selection(
                                root, Path(environment["CARGO_TARGET_DIR"]), command, candidate,
                            )
                for required in ("--no-report",):
                    with self.subTest(missing_required=required):
                        missing = list(command)
                        missing.remove(required)
                        with self.assertRaisesRegex(RuntimeError, "fixed (initial probe|Cargo)"):
                            guard.coverage_diagnostic_selection(
                                root, Path(environment["CARGO_TARGET_DIR"]), missing, environment,
                            )

    def test_coverage_diagnostic_root_report_is_fixed_detail_only(self) -> None:
        with self.fixture(diagnostic=True) as (root, args, environment):
            environment.pop("LLVM_PROFILE_FILE_NAME")
            output = root / "tmp/quality/root-coverage-detail.json"
            output.parent.mkdir(parents=True)
            command = ["cargo", "llvm-cov", "report", "--workspace", "--profile", "krr-coverage", "--locked",
                       "--json", "--show-missing-lines", "--output-path", str(output)]
            args.command = command
            self.assertEqual(self.execute(root, args, environment, code=7), 7)
            self.assertEqual(self.calls[-1], command)
            self.assertFalse(any("nextest" in item for item in self.calls))
            wrong_profile_command = list(command)
            wrong_profile_command[wrong_profile_command.index("--profile") + 1] = "dev"
            candidates = (
                [item for item in command if item != "--workspace"],
                command + ["--summary-only"],
                command + ["--fail-under-lines", "100"],
                wrong_profile_command,
                [*command[:-1], str(root / "tmp/quality/other.json")],
                [*command[:-1], str(root / "tmp/quality/../quality/root-coverage-detail.json")],
                [item for item in command if item != "--locked"],
                [item for item in command if item != "--show-missing-lines"],
            )
            with patch('capacity_incremental.cargo_configuration_paths', return_value=[]), \
                    patch('capacity_build_profile.validate_build_selection'):
                for candidate in candidates:
                    with self.subTest(candidate=candidate), self.assertRaisesRegex(RuntimeError, "fixed"):
                        guard.coverage_diagnostic_selection(
                            root, Path(environment["CARGO_TARGET_DIR"]), candidate, environment,
                        )
                wrong_profile = {**environment, "LLVM_PROFILE_FILE_NAME": "wrong.profraw"}
                with self.assertRaisesRegex(RuntimeError, "directory/profile overrides"):
                    guard.coverage_diagnostic_selection(
                        root, Path(environment["CARGO_TARGET_DIR"]), command, wrong_profile,
                    )

    def test_coverage_diagnostic_root_report_rejects_unsafe_output_paths(self) -> None:
        for kind in ("leaf-symlink", "ancestor-symlink", "directory", "fifo", "hardlink"):
            with self.subTest(kind=kind), self.fixture(diagnostic=True) as (root, args, environment):
                environment.pop("LLVM_PROFILE_FILE_NAME")
                output = root / "tmp/quality/root-coverage-detail.json"
                output.parent.mkdir(parents=True)
                command = ["cargo", "llvm-cov", "report", "--workspace", "--profile", "krr-coverage", "--locked",
                           "--json", "--show-missing-lines", "--output-path", str(output)]
                args.command = command
                if kind == "leaf-symlink":
                    external = root / "external-report.json"
                    external.write_text("preserve")
                    output.symlink_to(external)
                elif kind == "ancestor-symlink":
                    real_parent = root / "tmp/quality-real"
                    real_parent.mkdir()
                    output.parent.rmdir()
                    output.parent.symlink_to(real_parent)
                elif kind == "directory":
                    output.mkdir()
                elif kind == "fifo":
                    os.mkfifo(output)
                else:
                    output.write_text("linked")
                    os.link(output, root / "external-report.json")
                with self.assertRaisesRegex(RuntimeError, "symlink|directory|single-link"):
                    self.execute(root, args, environment)
                self.assertEqual(self.calls, [])
