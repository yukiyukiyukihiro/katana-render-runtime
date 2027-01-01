from __future__ import annotations
import subprocess
from unittest.mock import patch
from pathlib import Path
import cargo_capacity_guard as guard
import capacity_guard_cases_assert_root_fixture


class CoverageCollectionCases(capacity_guard_cases_assert_root_fixture.AssertRootFixture):
    def test_coverage_collection_rejects_diagnostic_process_pool(self) -> None:
        with self.fixture(action="test", collection=True) as (root, args, environment):
            environment["LLVM_PROFILE_FILE_NAME"] = "krr-nextest-diagnostic-123e4567-e89b-42d3-a456-426614174000-%4m.profraw"
            with self.assertRaisesRegex(RuntimeError, "fixed .*LLVM|coverage directory/profile"):
                self.execute(root, args, environment)
            self.assert_no_worker()

    def test_coverage_diagnostic_rejects_symlink_config_and_unknown_tool(self) -> None:
        with self.fixture(diagnostic=True) as (root, args, environment):
            target = Path(environment["CARGO_TARGET_DIR"])
            command = args.command
            config = Path(command[-1])
            real = root / "diagnostic-real.toml"
            real.write_text("[nextest]\n")
            config.unlink()
            config.symlink_to(real)
            with patch('capacity_incremental.cargo_configuration_paths', return_value=[]), \
                    patch('capacity_build_profile.validate_build_selection'), \
                    self.assertRaisesRegex(RuntimeError, "regular non-symlink|contains a symlink"):
                guard.coverage_diagnostic_selection(root, target, command, environment)
            config.unlink()
            outside = root.parent / "diagnostic-outside.toml"
            outside.write_text("[nextest]\n")
            linked = root / "linked"
            linked.symlink_to(outside.parent, target_is_directory=True)
            command[-1] = str(linked / ".." / outside.name)
            with patch('capacity_incremental.cargo_configuration_paths', return_value=[]), \
                    patch('capacity_build_profile.validate_build_selection'), \
                    self.assertRaisesRegex(RuntimeError, "parent traversal"):
                guard.coverage_diagnostic_selection(root, target, command, environment)
            command[-1] = str(linked / outside.name)
            with patch('capacity_incremental.cargo_configuration_paths', return_value=[]), \
                    patch('capacity_build_profile.validate_build_selection'), \
                    self.assertRaisesRegex(RuntimeError, "inside the repository|contains a symlink"):
                guard.coverage_diagnostic_selection(root, target, command, environment)
            with patch('subprocess.run',
                       return_value=subprocess.CompletedProcess(command, 0,
                                                                 stdout=b"cargo-nextest 0.9.147 (bad)\n",
                                                                 stderr=b"")), \
                    self.assertRaisesRegex(RuntimeError, "0.9.148"):
                guard.nextest_tool_version(root, command)

            with patch('subprocess.run',
                       return_value=subprocess.CompletedProcess(command, 0,
                                                                 stdout=b"cargo-nextest 0.9.148 (cd1d6d546 2026-10-07)\nrelease\nhost\n",
                                                                 stderr=b"")):
                evidence = guard.nextest_tool_version(root, command)
                self.assertEqual(evidence["exit"], 0)

    def test_root_nextest_collection_requires_fixed_report_contract(self) -> None:
        with self.fixture(diagnostic=True) as (root, args, environment):
            target = Path(environment["CARGO_TARGET_DIR"])
            config = root / "scripts/release/nextest-local-user.toml"
            config.parent.mkdir(parents=True, exist_ok=True)
            config.write_text("[nextest]\n")
            other_config = root / "other-nextest.toml"
            other_config.write_text("[nextest]\n")
            output = root / "tmp/quality/standalone-performance-coverage/root.json"
            command = ["cargo", "llvm-cov", "nextest", "--workspace", "--all-targets", "--all-features",
                       "--locked", "--cargo-profile", "krr-coverage", "--no-fail-fast", "--retries", "0",
                       "--user-config-file", str(config), "--json", "--summary-only", "--output-path",
                       str(output)]
            environment["LLVM_PROFILE_FILE_NAME"] = "krr-nextest-%4m.profraw"
            with patch('capacity_incremental.cargo_configuration_paths', return_value=[]), \
                    patch('capacity_build_profile.validate_build_selection'):
                self.assertEqual(guard.coverage_selection(root, target, "root", command, environment,
                                                          collection=True),
                                 ("test", target / "llvm-cov-target"))
                for replacement in (("--no-report",), ("--filter-expr", "class"), ("-E", "class"),
                                    ("--cargo-profile", "dev"), ("--profile", "krr-coverage"),
                                    ("--test-threads=0",), ("--test-threads", "2"),
                                    ("--config",)):
                    with self.subTest(replacement=replacement), self.assertRaisesRegex(
                            RuntimeError, "fixed|contract|test threads"):
                        candidate = list(command)
                        if replacement[0] == "--no-report":
                            candidate[candidate.index("--json"):candidate.index("--output-path")] = ["--no-report"]
                        elif replacement[0] in ("--filter-expr", "-E"):
                            candidate.extend(replacement)
                        elif replacement[0] == "--profile":
                            candidate.extend(replacement)
                        elif replacement[0].startswith("--test-threads"):
                            candidate.extend(replacement)
                        elif replacement[0] == "--config":
                            candidate[candidate.index("--user-config-file") + 1] = str(other_config)
                        else:
                            index = candidate.index(replacement[0])
                            candidate[index:index + 2] = list(replacement)
                        guard.coverage_selection(root, target, "root", candidate, environment, collection=True)
