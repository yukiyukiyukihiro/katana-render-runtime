from __future__ import annotations
import tempfile
from pathlib import Path
from shear_cases_support import report
from shear_cases_fixture import ShearFixtureBase


class ShearOwnershipTest(ShearFixtureBase):
    def test_unlinked_src_test_fails_and_vendor_is_reported_separately(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            crate = root / "crates" / "runtime"
            (crate / "src").mkdir(parents=True)
            (crate / "Cargo.toml").write_text("[package]\nname = \"katana-render-runtime\"\n", encoding="utf-8")
            (crate / "src" / "orphan_tests.rs").write_text("#[test] fn orphan() {}\n", encoding="utf-8")
            vendor = crate / "vendor" / "private-v8" / "src" / "inspector_remote_object.rs"
            vendor.parent.mkdir(parents=True)
            vendor.write_text("// linked through a macro/path boundary\n", encoding="utf-8")
            result = self.gate.evaluate_report(
                root,
                report(
                    "2 unlinked files in `katana-render-runtime`\n"
                    "src/orphan_tests.rs\n"
                    "vendor/private-v8/src/inspector_remote_object.rs"
                ),
                {"katana-render-runtime": crate},
                tool_exit=1,
            )
            self.assertEqual(result["ownedTargetUnlinked"], [{"package": "katana-render-runtime", "path": "src/orphan_tests.rs"}])
            self.assertEqual(result["approvedVendorUnlinked"], [{"package": "katana-render-runtime", "path": "vendor/private-v8/src/inspector_remote_object.rs"}])
            self.assertEqual(result["status"], "fail")
            self.assertEqual(result["toolExit"], 1)

    def test_unknown_vendor_test_file_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            crate = root / "crate"
            crate.mkdir()
            (crate / "Cargo.toml").write_text("[package]\nname = \"katana-render-runtime\"\n", encoding="utf-8")
            orphan = crate / "vendor" / "svg-engine" / "new_test.rs"
            orphan.parent.mkdir(parents=True)
            orphan.write_text("#[test] fn orphan() {}\n", encoding="utf-8")
            with self.assertRaises(self.gate.GateError):
                self.gate.evaluate_report(
                    root,
                    report("1 unlinked file in `katana-render-runtime`\nvendor/svg-engine/new_test.rs"),
                    {"katana-render-runtime": crate},
                )

    def test_linked_report_has_no_unlinked_finding(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = self.gate.evaluate_report(
                Path(directory).resolve(),
                {"summary": {"errors": 0, "warnings": 0, "fixed": 0}, "findings": []},
                {},
                tool_exit=0,
            )
            self.assertEqual(result["ownedTargetUnlinked"], [])
            self.assertEqual(result["status"], "pass")

    def test_known_diagnostics_are_output_only(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            result = self.gate.evaluate_report(
                root,
                {
                    "summary": {"errors": 1, "warnings": 0, "fixed": 0},
                    "findings": [{
                        "code": "shear/unused_dependency",
                        "severity": "error",
                        "message": "unused dependency `example`",
                        "file": "Cargo.toml",
                        "location": {"offset": 0, "length": 7},
                        "help": "remove this dependency",
                        "fixable": True,
                    }],
                },
                {},
                tool_exit=1,
            )
            self.assertEqual(result["status"], "pass")
            self.assertEqual(len(result["otherFindings"]), 1)

    def test_unowned_nonvendor_path_fails_instead_of_being_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            crate = root / "crate"
            crate.mkdir()
            (crate / "Cargo.toml").write_text("[package]\nname = \"crate\"\n", encoding="utf-8")
            (crate / "assets").mkdir()
            (crate / "assets" / "orphan.rs").write_text("// unowned target\n", encoding="utf-8")
            result = self.gate.evaluate_report(
                root,
                report("1 unlinked file in `crate`\nassets/orphan.rs"),
                {"crate": crate},
            )
            self.assertEqual(result["outOfScopeUnlinked"], [{"package": "crate", "path": "assets/orphan.rs"}])
            self.assertEqual(result["status"], "fail")
