from __future__ import annotations
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch
import cargo_capacity_guard as guard
from cargo_capacity_guard_build_script_ownership import source_pin
import capacity_build_profile_cases_check_domain_fixture


class VersionPhysicalCases(capacity_build_profile_cases_check_domain_fixture.CheckDomainFixture):
    def test_same_version_physical_tool_replacement_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            original = Path(sys.executable).resolve()
            replacement = root / "tool"
            shutil.copy2(original, replacement)
            pin = source_pin(replacement)
            data = replacement.read_bytes()
            replacement.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
            self.assertNotEqual(source_pin(replacement), pin)
            with self.assertRaises(RuntimeError):
                guard._verify_check_domain_tool_pins((
                    (replacement, pin, "cargo 1.0"),
                    (replacement, pin, "rustc 1.0"),
                    (pin, "cargo-clippy 1.0"),
                    (pin, "clippy 1.0"), pin,
                ))

    def test_check_domain_rejects_empty_reference_environment_and_unsupported_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            environment = self.create_real_workspace(root)
            environment["CARGO_CAPACITY_PROTECTED_REFS"] = "[]"
            with patch.dict(os.environ, environment, clear=True):
                duplicate = subprocess.run(
                    [sys.executable, "-B", guard.__file__, "--check-domain", "root",
                     "--check-domain", "root"],
                    cwd=root, env=dict(environment, CARGO_CAPACITY_GUARD_ROOT=str(root)),
                    text=True, capture_output=True, timeout=30, check=False,
                )
                self.assertEqual(duplicate.returncode, 2, duplicate.stderr)
                self.assertIn("must be declared once", duplicate.stderr)
                empty_refs = self.run_guard_clippy(root, environment, "root")
                self.assertEqual(empty_refs.returncode, 2, empty_refs.stderr)
                self.assertIn("CARGO_CAPACITY_PROTECTED_REFS", empty_refs.stderr)
                environment.pop("CARGO_CAPACITY_PROTECTED_REFS")
                os.environ.pop("CARGO_CAPACITY_PROTECTED_REFS")
                for name, value in (("RUSTUP_TOOLCHAIN", "nightly"),
                                    ("CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUSTFLAGS", "-C opt-level=3"),
                                    ("RUSTFLAGS", "")):
                    with self.subTest(name=name):
                        invalid = dict(environment, **{name: value})
                        with self.assertRaises(RuntimeError):
                            guard.check_domain_selection(
                                root, root / "target", "root", self.command("root"), invalid,
                            )
                (root / ".cargo-home").mkdir(exist_ok=True)
                (root / ".cargo-home/config.toml").write_text(
                    '[build]\nrustflags = "-C opt-level=3"\n')
                with self.assertRaisesRegex(RuntimeError, "compiler or Cargo configuration"):
                    guard.check_domain_selection(
                        root, root / "target", "root", self.command("root"), environment,
                    )
