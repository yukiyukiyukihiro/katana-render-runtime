"""Windows 限定検査の経路と検査引数の契約。"""

from __future__ import annotations

from contextlib import nullcontext
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import os_limited_fix_windows as windows
import cargo_capacity_guard as guard
import os_limited_fix_check as check


class WindowsCoverageCommandTest(unittest.TestCase):
    def test_every_cargo_command_requires_its_own_admission(self) -> None:
        root = Path.cwd().resolve()
        target = root / "target"
        output = root / "tmp"
        env = {"CARGO_TARGET_DIR": str(target), "CARGO_LLVM_COV_TARGET_DIR": str(target / "llvm-cov-target")}
        with patch.dict(os.environ, {"TEST_THREADS": "1"}), \
                patch.object(windows, "admitted", return_value=nullcontext()) as admission, \
                patch.object(guard, "coverage_tool_version") as llvm, \
                patch.object(guard, "nextest_tool_version") as nextest, \
                patch.object(windows, "run", return_value="observed") as run:
            self.assertEqual(windows.collect(root, output, env, "test(=a::b)"), "observed")
        self.assertEqual(admission.call_args_list, [call(root), call(root)])
        self.assertEqual(run.call_args_list[:2], [call("just", "plantuml-install", run_dir=output),
                                                 call("just", "runtime-bundle-check", run_dir=output)])
        clean, test = run.call_args_list[2:]
        self.assertEqual(clean.args, ("just", "--command", "cargo", "llvm-cov", "clean",
                                     "--workspace", "--profraw-only"))
        self.assertEqual(test.args[:5], ("just", "--command", "cargo", "llvm-cov", "nextest"))
        self.assertEqual(test.args[-3:], ("--test-threads=1", "-E", "test(=a::b)"))
        self.assertEqual(llvm.call_args_list, [call(root, list(clean.args[2:])), call(root, list(test.args[2:]))])
        nextest.assert_called_once_with(root, list(test.args[2:]))

    def test_incomplete_measurement_prevents_cargo_launch(self) -> None:
        with patch.dict(os.environ, {"TEST_THREADS": "1"}), \
                patch.object(windows, "admitted", side_effect=RuntimeError("capacity")), \
                patch.object(windows, "run") as run, self.assertRaisesRegex(RuntimeError, "capacity"):
            windows.collect(Path.cwd(), Path.cwd(), {}, "test(=a::b)")
        self.assertEqual(run.call_count, 2)

    def test_both_systems_require_the_requested_catalog_and_report(self) -> None:
        root = Path.cwd()
        case = "tests::a"
        passed = f"PASS [0.15s] (1/1) test_binary {case}\n"
        for system in ("Windows", "Darwin"):
            with self.subTest(system=system), patch.dict(os.environ, {"KRR_OS_FIX_RUST_CASES": '["tests::a"]'}), \
                    patch("platform.system", return_value=system), \
                    patch.object(check, "run", return_value=passed) as run, \
                    patch.object(windows, "collect", return_value=passed) as collect:
                self.assertEqual(check.rust_report(root, root), root / "rust.lcov")
                self.assertEqual(collect.call_count, int(system == "Windows"))
                self.assertIn("report", run.call_args.args)
                self.assertEqual(run.call_args_list[0].args, ("just", "fmt-check"))
                self.assertEqual(run.call_args_list[1].args, ("just", "ast-lint"))
