from __future__ import annotations
from pathlib import Path
from typing import cast
from native_nextest_retry_library_contract_cases_support import FIXTURE_SOURCE, REPO
import native_nextest_retry_library_contract_cases_process_fixture


class ArchiveFunctionsFixture(native_nextest_retry_library_contract_cases_process_fixture.ProcessFixture):
    def _matching_functions(
        self, functions: list[object], source_path: str, function_name: str,
    ) -> list[dict[str, object]]:
        matches: list[dict[str, object]] = []
        for function_value in functions:
            if not isinstance(function_value, dict):
                continue
            function = cast(dict[str, object], function_value)
            name, filenames = function.get("name"), function.get("filenames")
            if (isinstance(name, str) and function_name in name
                    and isinstance(filenames, list) and source_path in filenames):
                matches.append(function)
        return matches

    def _reported_functions(
        self, data: list[object], source_path: str, function_name: str,
    ) -> list[dict[str, object]]:
        reported: list[dict[str, object]] = []
        for unit_value in data:
            if not isinstance(unit_value, dict):
                continue
            unit = cast(dict[str, object], unit_value)
            functions = unit.get("functions")
            if not isinstance(functions, list):
                continue
            reported.extend(self._matching_functions(functions, source_path, function_name))
        return reported

    def _passed_only_function_count(self, report: dict[str, object]) -> int:
        data = report.get("data")
        if not isinstance(data, list):
            self.fail("llvm-cov export has no data array")
        source_path = str(self.root / "src/lib.rs")
        functions = self._reported_functions(data, source_path, "covered_only_by_passed_case")
        self.assertEqual(len(functions), 1, functions)
        count = functions[0].get("count")
        self.assertIsInstance(count, int)
        if not isinstance(count, int):
            self.fail("passed-only function has no integer execution count")
        return count

    def _assert_report_contains_coverage(self) -> None:
        report = self._coverage_report("retained-coverage")
        self.assertGreater(self._passed_only_function_count(report), 0)

    def _archive_fixture_with_cli(self) -> Path:
        source = self.root / "src/lib.rs"
        current = FIXTURE_SOURCE.replace("covered_only_by_passed_case", "current_only_by_passed_case")
        self.assertEqual(len(current.splitlines()), len(FIXTURE_SOURCE.splitlines()))
        source.write_text(current, encoding="utf-8")
        (self.root / "src/main.rs").write_text(
            'fn main() { println!("archived CLI"); }\n', encoding="utf-8",
        )
        tests = self.root / "tests"
        tests.mkdir()
        (tests / "cli.rs").write_text('''\
#[test]
fn executes_cli() {
    let result = std::process::Command::new(env!("CARGO_BIN_EXE_native-nextest-retry-fixture"))
        .output().unwrap();
    assert!(result.status.success());
    assert_eq!(result.stdout, b"archived CLI\\n");
}
''', encoding="utf-8")
        archive = self.root / "current.tar.zst"
        result = self._run([
            "llvm-cov", "nextest-archive", "--workspace", "--all-targets", "--all-features",
            "--locked", "--cargo-profile", "krr-coverage", "--archive-file", str(archive),
        ], "archive-current")
        self.assertEqual(result.returncode, 0, result.stderr)
        return archive

    def _run_and_retry_archive(self, archive: Path) -> None:
        arguments = [
            "llvm-cov", "nextest", "--archive-file", str(archive), "--no-report",
            "--user-config-file", str(REPO / "scripts/release/nextest-local-user.toml"),
            "--no-fail-fast", "--retries", "0", "--test-threads=1",
        ]
        first = self._run(arguments, "archive-first")
        self.assertEqual(first.returncode, 100, first.stdout + first.stderr)
        original_profiles = self._profile_files()
        self.assertTrue(original_profiles)
        retry = self._run([*arguments, "--extract-overwrite", "-R", self._run_id(first)], "archive-retry")
        self.assertEqual(retry.returncode, 0, retry.stdout + retry.stderr)
        self._assert_fixture_counts("1", "2")
        profiles = self._profile_files()
        self.assertTrue(original_profiles.keys() < profiles.keys())
        self.assertEqual({key: profiles[key] for key in original_profiles}, original_profiles)

    def _assert_archive_object_selection(
        self, direct: dict[str, object], selected: dict[str, object],
    ) -> None:
        direct_data = direct.get("data")
        selected_data = selected.get("data")
        if not isinstance(direct_data, list) or not isinstance(selected_data, list):
            self.fail("llvm-cov export has no data array")
        source = str(self.root / "src/lib.rs")
        stale_name = "covered_only_by_passed_case"
        stale = self._reported_functions(direct_data, source, stale_name)
        self.assertEqual([function["count"] for function in stale], [0])
        self.assertFalse(self._reported_functions(selected_data, source, stale_name))
        for filename, function_name in (
            ("lib.rs", "current_only_by_passed_case"), ("main.rs", "main"),
        ):
            covered = self._reported_functions(
                selected_data, str(self.root / "src" / filename), function_name,
            )
            self.assertIn(1, [function["count"] for function in covered])
