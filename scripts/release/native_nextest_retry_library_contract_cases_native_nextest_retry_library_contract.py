from __future__ import annotations
import shutil
import native_nextest_coverage_commands as coverage_commands
import native_nextest_retry_artifacts as retry_artifacts
import native_nextest_retry_library_contract_cases_archive_functions_fixture


class NativeNextestRetryLibraryContractCases(native_nextest_retry_library_contract_cases_archive_functions_fixture.ArchiveFunctionsFixture):
    def test_full_uuid_retry_skips_passed_case_and_merges_retained_profiles(self) -> None:
        self._require_tools()
        lock_bytes = (self.root / "Cargo.lock").read_bytes()
        first_run_id, first_snapshot, first_profiles = self._run_initial_failed_attempt()

        retry = self._run(self._nextest_arguments(first_run_id), "retry")
        self.assertEqual(retry.returncode, 0, retry.stdout + retry.stderr)
        retry_run_id = self._run_id(retry)
        self.assertNotEqual(retry_run_id, first_run_id)
        self.assertFalse(retry_artifacts.verify_snapshot(self.root, first_snapshot))
        retry_snapshot = retry_artifacts.snapshot(self.root, retry_run_id)
        self.assertTrue(retry_artifacts.verify_snapshot(self.root, retry_snapshot))
        self._assert_fixture_counts("1", "2")
        retained_profiles = self._profile_files()
        self.assertTrue(set(first_profiles).issubset(retained_profiles))
        self.assertTrue(set(retained_profiles) - set(first_profiles))
        self.assertTrue(all(retained_profiles[path] == data for path, data in first_profiles.items()))
        self.assertEqual((self.root / "Cargo.lock").read_bytes(), lock_bytes)
        self._assert_report_contains_coverage()

    def test_profraw_only_clean_preserves_build_and_excludes_old_passed_coverage(self) -> None:
        self._require_tools()
        lock_bytes = (self.root / "Cargo.lock").read_bytes()
        first_run_id, _, first_profiles = self._run_initial_failed_attempt()
        first_report = self._coverage_report("before-profraw-clean")
        self.assertGreater(self._passed_only_function_count(first_report), 0)
        retained_profdata = self._profile_data_hashes()
        self.assertTrue(retained_profdata, "initial report did not retain LLVM profdata")
        compiled_artifacts = self._compiled_test_hashes()
        self.assertTrue(compiled_artifacts, "fixture test binary was not built")

        clean = self._run(coverage_commands.clean_arguments(), "profraw-only-clean")
        self.assertEqual(clean.returncode, 0, clean.stdout + clean.stderr)
        self.assertFalse(self._profile_files(), "profraw-only clean retained raw profiles")
        self.assertEqual(self._profile_data_hashes(), retained_profdata)
        self.assertEqual(self._compiled_test_hashes(), compiled_artifacts)

        retry = self._run(self._nextest_arguments(first_run_id), "retry-after-profraw-clean")
        self.assertEqual(retry.returncode, 0, retry.stdout + retry.stderr)
        retry_run_id = self._run_id(retry)
        self.assertNotEqual(retry_run_id, first_run_id)
        self._assert_fixture_counts("1", "2")
        new_profiles = self._profile_files()
        self.assertTrue(new_profiles, "failed-only retry did not write fresh profiles")
        self.assertTrue(set(first_profiles).isdisjoint(new_profiles))
        self.assertEqual(self._compiled_test_hashes(), compiled_artifacts)

        after_retry = self._coverage_report("after-profraw-clean-retry")
        self.assertEqual(self._passed_only_function_count(after_retry), 0)
        repeated = self._coverage_report("repeated-after-profraw-clean-retry")
        self.assertEqual(after_retry.get("data"), repeated.get("data"))
        self.assertEqual((self.root / "Cargo.lock").read_bytes(), lock_bytes)

    def test_archive_report_excludes_same_length_stale_binary_and_keeps_cli(self) -> None:
        self._require_tools()
        old = self._run([*self._nextest_arguments(None), "-E", "none()"], "compile-stale")
        self.assertEqual(old.returncode, 4, old.stderr)
        binaries = {digest: self.cov_target / name
                    for name, digest in self._compiled_test_hashes().items()}
        self.assertEqual(len(binaries), 1)
        stale = next(iter(binaries.values()))
        saved = self.root / f"native_nextest_retry_fixture-abcdef1234500000{stale.suffix}"
        shutil.copy2(stale, saved)
        archive = self._archive_fixture_with_cli()
        self._run_and_retry_archive(archive)
        shutil.copy2(saved, stale.with_name(saved.name))
        direct = self._coverage_report("direct-object-selection")
        selected = self._coverage_report("archive-object-selection", archive)
        self._assert_archive_object_selection(direct, selected)
