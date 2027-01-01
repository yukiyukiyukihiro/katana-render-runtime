from __future__ import annotations
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch
from locked_command_cases_fixture import LockedCommandFixtureBase


class LockedCommandPackageTest(LockedCommandFixtureBase):
    def test_disjoint_package_clean_uses_original_argv_after_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            debug = root / "target/debug"
            debug.mkdir(parents=True)
            (debug / "krr").write_text("reserved", encoding="utf-8")
            artifact = debug / "package-artifact"
            artifact.write_text("package", encoding="utf-8")
            status, calls = self._planned_package_clean(root, [artifact])
            self.assertEqual(status, 0)
            self.assertEqual(len(calls), 2)
            self.assertIn("--dry-run", calls[0])
            self.assertIn("--verbose", calls[0])
            actual = [word for word in calls[0] if word not in ("--dry-run", "--verbose")]
            self.assertEqual(calls[1], actual)
            self.assertEqual(calls[1][-6:], ["--profile", "dev", "-p", "katana-render-runtime",
                                             "-p", "katana-render-runtime-assets"])

    def test_package_clean_rejects_unsafe_or_incomplete_plan(self) -> None:
        for case in ("reference", "ancestor", "hardlink", "outside", "failed", "empty",
                     "symlink", "missing", "relative"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                debug = root / "target/debug"
                debug.mkdir(parents=True)
                reference = debug / "krr"
                reference.write_text("reserved", encoding="utf-8")
                artifact = debug / "package-artifact"
                artifact.write_text("package", encoding="utf-8")
                selected = {"reference": reference, "ancestor": debug,
                            "outside": root / "outside", "failed": artifact,
                            "empty": artifact, "hardlink": debug / "hardlink",
                            "symlink": debug / "symlink", "missing": debug / "missing",
                            "relative": Path("relative-path")}[case]
                if case == "hardlink":
                    os.link(reference, selected)
                elif case == "symlink":
                    selected.symlink_to(artifact)
                elif case == "outside":
                    selected.write_text("outside", encoding="utf-8")
                status, calls = self._planned_package_clean(root, [] if case == "empty" else [selected],
                                                            exit_code=1 if case == "failed" else 0)
                self.assertEqual(status, 1)
                self.assertFalse(any("--dry-run" not in command for command in calls))
                self.assertEqual(reference.read_text(encoding="utf-8"), "reserved")

    def test_package_clean_rejects_unknown_package_without_running_clean(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            debug = root / "target/debug"
            debug.mkdir(parents=True)
            (debug / "krr").write_text("reserved", encoding="utf-8")
            artifact = debug / "artifact"
            artifact.write_text("package", encoding="utf-8")
            status, calls = self._planned_package_clean(root, [artifact], options=[
                "--profile", "dev", "-p", "unknown-package",
            ])
            self.assertEqual(status, 1)
            self.assertFalse(any("--dry-run" not in command for command in calls))

    def test_protected_clean_without_references_preserves_relative_target_dir(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            marker = root / "child-ran"
            rtk = self._fake_rtk(root, marker)
            with patch.dict(os.environ, {"PATH": str(rtk.parent), "CARGO_TARGET_DIR": "relative-target"}):
                os.environ.pop("CARGO_CAPACITY_PROTECTED_REFS", None)
                status = self._run_protected_clean(root, rtk, root / "producer/lock")
            self.assertEqual(status, 0)
            self.assertTrue(marker.exists())

    def test_protected_clean_rejects_target_reference_before_child(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.mkdir()
            reserved = target / "debug/krr"
            reserved.parent.mkdir()
            reserved.write_text("binary", encoding="utf-8")
            marker = root / "child-ran"
            rtk = self._fake_rtk(root, marker)
            with patch.dict(os.environ, {
                "PATH": str(rtk.parent),
                "CARGO_TARGET_DIR": str(target),
                "CARGO_CAPACITY_PROTECTED_REFS": json.dumps([str(reserved)]),
            }):
                status = self._run_protected_clean(root, rtk, root / "producer/lock")
            self.assertEqual(status, 1)
            self.assertFalse(marker.exists())
            self.assertEqual(reserved.read_text(encoding="utf-8"), "binary")

    def test_protected_clean_allows_reference_outside_target(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.mkdir()
            external = root / "reserved/krr"
            external.parent.mkdir()
            external.write_text("binary", encoding="utf-8")
            marker = root / "child-ran"
            rtk = self._fake_rtk(root, marker)
            with patch.dict(os.environ, {
                "PATH": str(rtk.parent),
                "CARGO_TARGET_DIR": str(target),
                "CARGO_CAPACITY_PROTECTED_REFS": json.dumps([str(external)]),
            }):
                status = self._run_protected_clean(root, rtk, root / "producer/lock")
            self.assertEqual(status, 0)
            self.assertTrue(marker.exists())
            self.assertEqual(external.read_text(encoding="utf-8"), "binary")
