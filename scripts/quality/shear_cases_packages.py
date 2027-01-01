from __future__ import annotations
import json
from cargo_shear_packages import _package_roots
import tempfile
from pathlib import Path
from shear_cases_support import metadata, report
from shear_cases_fixture import ShearFixtureBase


class ShearPackagesTest(ShearFixtureBase):
    def test_multiple_packages_are_aggregated_against_their_own_roots(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            first = root / "first"
            second = root / "second"
            for crate, name in ((first, "first"), (second, "second")):
                (crate / "src").mkdir(parents=True)
                (crate / "Cargo.toml").write_text(
                    f"[package]\nname = \"{name}\"\n", encoding="utf-8"
                )
                (crate / "src" / "orphan.rs").write_text("#[test] fn orphan() {}\n", encoding="utf-8")
            result = self.gate.evaluate_report(
                root,
                {
                    "summary": {"errors": 0, "warnings": 2, "fixed": 0},
                    "findings": [
                        {
                            "code": "shear/unlinked_files",
                            "severity": "warning",
                            "message": "1 unlinked file in `first`\nsrc/orphan.rs",
                            "help": "delete this file",
                            "fixable": False,
                        },
                        {
                            "code": "shear/unlinked_files",
                            "severity": "warning",
                            "message": "1 unlinked file in `second`\nsrc/orphan.rs",
                            "help": "delete this file",
                            "fixable": False,
                        },
                    ],
                },
                {"first": first, "second": second},
                tool_exit=1,
            )
            self.assertEqual(
                result["ownedTargetUnlinked"],
                [
                    {"package": "first", "path": "src/orphan.rs"},
                    {"package": "second", "path": "src/orphan.rs"},
                ],
            )
            self.assertEqual(result["status"], "fail")

    def test_unknown_schema_code_count_and_path_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            crate = root / "crate"
            crate.mkdir()
            (crate / "Cargo.toml").write_text("[package]\nname = \"crate\"\n", encoding="utf-8")
            cases = [
                report("1 unlinked file in `fixture`\nsrc/missing.rs"),
                report("2 unlinked files in `fixture`\nsrc/a.rs"),
                report("1 unlinked file in `fixture`\n../outside.rs"),
            ]
            for payload in cases:
                with self.subTest(payload=json.dumps(payload)):
                    with self.assertRaises(self.gate.GateError):
                        self.gate.evaluate_report(root, payload, {"fixture": crate})
            with self.assertRaises(self.gate.GateError):
                self.gate.evaluate_report(root, {"summary": {}, "findings": []}, {})
            with self.assertRaises(self.gate.GateError):
                self.gate.evaluate_report(root, report("0 unlinked files in `fixture`"), {}, tool_exit=2)
            mismatched = report("1 unlinked file in `fixture`\nsrc/missing.rs")
            mismatched["summary"] = {"errors": 0, "warnings": 0, "fixed": 0}
            with self.assertRaises(self.gate.GateError):
                self.gate.evaluate_report(root, mismatched, {})
            with self.assertRaises(self.gate.GateError):
                self.gate.evaluate_report(
                    root,
                    {"summary": {"errors": 0, "warnings": 0, "fixed": 0}, "findings": [{
                        "code": "shear/new_diagnostic",
                        "severity": "warning",
                        "message": "unknown",
                        "fixable": False,
                    }]},
                    {},
                )
            with self.assertRaises(self.gate.GateError):
                self.gate.evaluate_report(
                    root,
                    {"summary": {"errors": 0, "warnings": 0, "fixed": 0}, "findings": [{
                        "code": "shear/unused_dependency",
                        "severity": "info",
                        "message": "unexpected severity",
                        "fixable": False,
                    }]},
                    {},
                )

    def test_two_packages_resolve_paths_against_their_own_crate_roots(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            first = root / "first"
            second = root / "second"
            for crate, name in ((first, "first"), (second, "second")):
                (crate / "tests").mkdir(parents=True)
                (crate / "Cargo.toml").write_text(
                    f"[package]\nname = \"{name}\"\n", encoding="utf-8"
                )
                (crate / "tests" / "orphan.rs").write_text("#[test] fn orphan() {}\n", encoding="utf-8")
            packages = {"first": first, "second": second}
            resolved = _package_roots(root, metadata(("first", first), ("second", second)))
            self.assertEqual(resolved, packages)
            for name in packages:
                result = self.gate.evaluate_report(
                    root,
                    report(f"1 unlinked file in `{name}`\ntests/orphan.rs"),
                    packages,
                )
                self.assertEqual(result["ownedTargetUnlinked"], [{"package": name, "path": "tests/orphan.rs"}])
