from __future__ import annotations
import json
from unittest.mock import patch
from pathlib import Path
import cargo_capacity_guard as guard
import capacity_guard_cases_assert_root_fixture


class RootFixedCases(capacity_guard_cases_assert_root_fixture.AssertRootFixture):
    def test_root_nextest_retry_and_report_require_fixed_q19_contracts(self) -> None:
        run_uuid = "123e4567-e89b-42d3-a456-426614174000"
        attempt_uuid = "223e4567-e89b-42d3-a456-426614174000"
        with self.fixture(diagnostic=True) as (root, args, environment):
            target = Path(environment["CARGO_TARGET_DIR"])
            config = root / "scripts/release/nextest-local-user.toml"
            config.parent.mkdir(parents=True, exist_ok=True)
            config.write_text("[nextest]\n")
            retry = ["cargo", "llvm-cov", "nextest", "--workspace", "--all-targets", "--all-features",
                     "--locked", "--cargo-profile", "krr-coverage", "--no-report",
                     "--no-fail-fast", "--retries", "0", "--user-config-file", str(config),
                     "--test-threads=2", "-R", run_uuid]
            environment["LLVM_PROFILE_FILE_NAME"] = f"krr-nextest-retry-{attempt_uuid}-%4m.profraw"
            with patch('capacity_incremental.cargo_configuration_paths', return_value=[]), \
                    patch('capacity_build_profile.validate_build_selection'):
                self.assertEqual(guard.coverage_selection(root, target, "root", retry, environment,
                                                          collection=True), ("test", target / "llvm-cov-target"))
                self.assertEqual(guard.coverage_selection(root, target, "root", retry[:-2], environment,
                                                          collection=True), ("test", target / "llvm-cov-target"))
                mutations: tuple[tuple[str, str | None], ...] = (
                    ("--no-report", None), ("--no-clean", None), ("--filter-expr", "class"),
                    ("-E", "class"), ("--latest", None), ("-R", "not-a-uuid"),
                    ("--test-threads=0", None), ("--profile", "krr-coverage"),
                )
                for mutation in mutations:
                    with self.subTest(mutation=mutation), self.assertRaisesRegex(RuntimeError, "fixed|UUID|threads"):
                        candidate = list(retry)
                        if mutation[0] == "--no-report":
                            candidate.remove(mutation[0])
                        elif mutation[0] == "--no-clean":
                            candidate.insert(candidate.index("--no-report") + 1, mutation[0])
                        elif mutation[0] == "-R":
                            candidate[-1] = mutation[1] or ""
                        elif mutation[0].startswith("--test-threads"):
                            thread_index = next(index for index, value in enumerate(candidate)
                                                if value.startswith("--test-threads="))
                            candidate[thread_index] = mutation[0]
                        else:
                            candidate.append(mutation[0])
                            if mutation[1] is not None:
                                candidate.append(mutation[1])
                        guard.coverage_selection(root, target, "root", candidate, environment, collection=True)

                report = ["cargo", *guard._root_coverage_commands().report_arguments(root)]
                report_environment = {key: value for key, value in environment.items()
                                      if key != "LLVM_PROFILE_FILE_NAME"}
                self.assertEqual(guard.coverage_selection(root, target, "root", report,
                                                          report_environment, collection=True),
                                 ("report", target / "llvm-cov-target"))
                report_mutations: tuple[tuple[str, str | None], ...] = (("--workspace", None), ("--profile", "dev"), ("--no-clean", None),
                                 ("--output-path", str(root / "tmp/quality/other.json")),
                                 ("--json", None), ("--summary-only", None),
                                 ("--show-missing-lines", None), ("--ignore-filename-regex", ".*"))
                for mutation in report_mutations:
                    with self.subTest(report_mutation=mutation), self.assertRaisesRegex(RuntimeError, "fixed"):
                        candidate = list(report)
                        if mutation[0] in {"--profile", "--output-path", "--ignore-filename-regex"}:
                            index = candidate.index(mutation[0])
                            candidate[index + 1] = mutation[1] or ""
                        elif mutation[0] in {"--json", "--show-missing-lines", "--workspace"}:
                            candidate.remove(mutation[0])
                        else:
                            candidate.append(mutation[0])
                        guard.coverage_selection(root, target, "root", candidate,
                                                 report_environment, collection=True)

    def test_root_test_only_scope_keeps_adjacent_validators_measured(self) -> None:
        with self.fixture("root", "test", collection=True) as (root, _, _):
            commands = guard._root_coverage_commands()
            guard._validate_root_test_only_scope(root, commands.ROOT_TEST_ONLY_SHA256)
            directory = root / "crates/kdr-linter/src/bin/mathjax_consumer_facts"
            pattern = commands.root_coverage_ignore_regex(root)
            for test_file, implementation in (
                ("macho_noso_tests_private.rs", "macho_noso.rs"),
                ("ast_linter_materialization_test_support.rs", "materializer.rs"),
                ("v8_route_test_support.rs", "v8_route.rs"),
            ):
                with self.subTest(test_file=test_file):
                    self.assertRegex(str(directory / test_file), pattern)
                    self.assertNotRegex(str(directory / implementation), pattern)
                    self.assertNotRegex(str(root / test_file), pattern)

    def test_root_test_only_scope_rejects_modified_fixture_even_with_cfg_test(self) -> None:
        with self.fixture("root", "test", collection=True) as (root, _, _):
            commands = guard._root_coverage_commands()
            directory = root / "crates/kdr-linter/src/bin/mathjax_consumer_facts"
            test_file = directory / "macho_noso_tests_private.rs"
            original = test_file.read_bytes()
            test_file.write_bytes(original + b"\n// changed fixture\n")
            with self.assertRaisesRegex(RuntimeError, "differs from its fixed content"):
                guard._validate_root_test_only_scope(root, commands.ROOT_TEST_ONLY_SHA256)

    def test_coverage_collection_rejects_thresholds_clean_and_unfixed_output(self) -> None:
        for profile in (None, "dev", "krr-coverage-extra"):
            with self.subTest(profile=profile), self.fixture("performance-baseline", "test", collection=True) as (root, args, environment):
                profile_index = args.command.index("--profile")
                if profile is None:
                    del args.command[profile_index:profile_index + 2]
                else:
                    args.command[profile_index + 1] = profile
                with self.assertRaisesRegex(RuntimeError, "profile"):
                    self.execute(root, args, environment)
                self.assert_no_worker()
        with self.fixture("root", "test", collection=True) as (root, args, environment):
            args.command += ["--fail-under-lines", "100"]
            with self.assertRaisesRegex(RuntimeError, "threshold"):
                self.execute(root, args, environment)
            self.assert_no_worker()
        with self.fixture("root", "clean", collection=True) as (root, args, environment):
            with self.assertRaisesRegex(RuntimeError, "test command"):
                self.execute(root, args, environment)
            self.assert_no_worker()
        with self.fixture("root", "test", collection=True) as (root, args, environment):
            args.command[args.command.index("--output-path") + 1] = str(root / "tmp/unknown.json")
            with self.assertRaisesRegex(RuntimeError, "report"):
                self.execute(root, args, environment)
            self.assert_no_worker()

    def test_coverage_child_admits_incomplete_cleanup_below_fixed_hardcap(self) -> None:
        with self.fixture() as (root, args, environment):
            with patch('capacity_swiftpm.size_bytes', side_effect=[33_554_433, 33_000_000, 33_000_000]), \
                    patch('cargo_capacity_guard_lock.evict_artifacts', return_value=(0, {})) as evict:
                result = self.execute(root, args, environment)
            self.assertEqual(result, 0)
            report = json.loads(self.output.getvalue())
            self.assertEqual(report["cleanup_status"], "incomplete")
            self.assertFalse(report["cleanup_goal_reached"])
            self.assertFalse(report["remaining_over_capacity"])
            self.assertEqual(evict.call_args.args[1], 16_777_216)
            self.assertEqual(self.calls[-1], args.command)
