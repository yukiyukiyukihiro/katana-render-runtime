"""Contract tests for OS-limited result catalogs."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).parent))

import os_limited_fix_catalog as catalog


class OsLimitedFixCatalogContractTest(unittest.TestCase):
    def test_verify_rust_cases_requires_the_exact_nextest_pass_catalog(self) -> None:
        cases = ["crate::module::case_a", "crate::module::case_b"]
        observed = (
            "\x1b[32mPASS [ 0.12s] (1/2) test_binary crate::module::case_a\n"
            "PASS [1.00s] (2/2) test_binary crate::module::case_b\n"
        )
        catalog.verify_rust_cases(observed, cases)
        with self.assertRaisesRegex(ValueError, "PASS catalog"):
            catalog.verify_rust_cases(observed.replace("case_b", "case_c"), cases)

    def test_verify_python_cases_requires_each_requested_case_to_pass(self) -> None:
        cases = ["module.TestCase.test_a", "module.TestCase.test_b"]
        observed = (
            "test_a (module.TestCase.test_a) ... ok\n"
            "test_b (module.TestCase.test_b) ... ok\n"
            "Ran 2 tests in 0.001s\n\nOK\n"
        )
        catalog.verify_python_cases(observed, cases)
        for status in ("skipped", "expected failure", "unexpected success", "FAIL", "ERROR"):
            with self.subTest(status=status), self.assertRaisesRegex(ValueError, "exact passing"):
                catalog.verify_python_cases(
                    observed.replace("... ok", f"... {status}", 1), cases
                )
        with self.assertRaisesRegex(ValueError, "executed test count"):
            catalog.verify_python_cases(observed.replace("Ran 2", "Ran 0"), cases)
        with self.assertRaisesRegex(ValueError, "complete with an exact passing result"):
            catalog.verify_python_cases(observed.replace("OK", "FAILED"), cases)

    def test_python_case_catalog_matches_an_actual_verbose_unittest_run(self) -> None:
        cases = [
            "scripts.hooks.os_limited_fix_check_test.OsLimitedFixCheckContractTest"
            ".test_selected_requires_a_nonempty_unique_exact_case_list",
            "scripts.hooks.os_limited_fix_check_test.OsLimitedFixCheckContractTest"
            ".test_changed_languages_rejects_an_unsupported_product_scope",
        ]
        result = subprocess.run(
            [sys.executable, "-m", "unittest", "-v", *cases],
            cwd=Path.cwd(),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        catalog.verify_python_cases(result.stdout + result.stderr, cases)

    def test_verify_bun_tests_rejects_zero_or_non_passing_results(self) -> None:
        catalog.verify_bun_tests("2 pass\n0 fail\n0 skip\n0 todo\n")
        for label in ("fail", "skip", "todo"):
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, "non-passing"):
                counts = {name: (1 if name == label else 0) for name in ("fail", "skip", "todo")}
                catalog.verify_bun_tests(
                    "2 pass\n"
                    f"{counts['fail']} fail\n{counts['skip']} skip\n{counts['todo']} todo\n"
                )
        with self.assertRaisesRegex(ValueError, "passing test"):
            catalog.verify_bun_tests("0 pass\n0 fail\n0 skip\n0 todo\n")
