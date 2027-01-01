from __future__ import annotations
import os
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch
from run_locked_command import (
    _cargo_clean_target,
)
from locked_command_cases_fixture import LockedCommandFixtureBase


class LockedCommandProfileTest(LockedCommandFixtureBase):
    def test_profile_dev_clean_rejects_reserved_debug_reference_before_child(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            reserved = target / "debug/krr"
            reserved.parent.mkdir(parents=True)
            reserved.write_text("binary", encoding="utf-8")
            marker = root / "child-ran"
            rtk = self._fake_rtk(root, marker)
            status = self._run_clean_with_refs(
                root,
                [str(rtk), "proxy"],
                ["--profile", "dev"],
                root / "producer/lock",
                [reserved],
                str(rtk.parent),
            )
            self.assertEqual(status, 1)
            self.assertFalse(marker.exists())
            self.assertEqual(reserved.read_text(encoding="utf-8"), "binary")

    def test_profile_dev_exact_selectors_narrow_only_the_debug_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.mkdir()
            alternate = root / "alternate-target"
            with patch.dict(os.environ, {"CARGO_TARGET_DIR": str(target)}):
                for options in (["--profile", "dev"], ["--profile=dev"]):
                    command = ["--", "rtk", "proxy", "cargo", "clean", *options]
                    self.assertEqual(
                        _cargo_clean_target(command, root), (target / "debug").resolve()
                    )
                command = [
                    "--",
                    "rtk",
                    "proxy",
                    "cargo",
                    "clean",
                    "--target-dir",
                    str(alternate),
                    "--profile",
                    "dev",
                ]
                self.assertEqual(
                    _cargo_clean_target(command, root), (alternate / "debug").resolve()
                )
            linked_debug = target / "debug"
            linked_debug.symlink_to(root / "external-debug", target_is_directory=True)
            with patch.dict(os.environ, {"CARGO_TARGET_DIR": str(target)}):
                command = ["--", "rtk", "proxy", "cargo", "clean", "--profile", "dev"]
                self.assertEqual(_cargo_clean_target(command, root), target.resolve())

    def test_real_profile_dev_clean_preserves_reserved_coverage_reference(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "src").mkdir()
            (root / "Cargo.toml").write_text(
                '[package]\nname = "clean-scope-probe"\nversion = "0.1.0"\nedition = "2024"\n',
                encoding="utf-8",
            )
            (root / "src/main.rs").write_text("fn main() {}\n", encoding="utf-8")
            target = root / "target"
            subprocess.run(
                ["cargo", "check", "--offline", "--target-dir", str(target)],
                cwd=root,
                check=True,
                capture_output=True,
            )
            debug_marker = target / "debug/probe"
            coverage_marker = target / "llvm-cov-target/krr-coverage/probe"
            coverage_marker.parent.mkdir(parents=True)
            debug_marker.write_text("debug", encoding="utf-8")
            coverage_marker.write_text("coverage", encoding="utf-8")
            status = self._run_clean_with_refs(
                root,
                [],
                ["--profile", "dev"],
                root / "producer/lock",
                [coverage_marker],
            )
            self.assertEqual(status, 0)
            self.assertFalse(debug_marker.exists())
            self.assertEqual(coverage_marker.read_text(encoding="utf-8"), "coverage")

    def test_profile_dev_unrecognized_selectors_keep_whole_target_scope(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            options = [
                ["--profile", "dev", "--doc"],
                ["--profile=dev", "--target", "aarch64-apple-darwin"],
                ["--profile", "dev", "-p", "probe"],
                ["--profile", "release"],
            ]
            with patch.dict(os.environ, {"CARGO_TARGET_DIR": str(target)}):
                for extra in options:
                    with self.subTest(extra=extra):
                        command = ["--", "rtk", "proxy", "cargo", "clean", *extra]
                        self.assertEqual(
                            _cargo_clean_target(command, root), target.resolve()
                        )
