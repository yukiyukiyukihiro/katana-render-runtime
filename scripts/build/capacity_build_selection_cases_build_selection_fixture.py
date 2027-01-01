from __future__ import annotations
import capacity_target
import cargo_capacity_guard_lock
import argparse
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import cargo_capacity_guard as guard


class BuildSelectionFixture(unittest.TestCase):
    root: Path

    home: Path

    environment: dict[str, str]

    def setUp(self) -> None:
        fixture_root = tempfile.TemporaryDirectory(prefix="cargo-capacity-guard-pure-")
        self.addCleanup(fixture_root.cleanup)
        test_root = Path(fixture_root.name) / self._testMethodName
        self.root = test_root / "workspace"
        self.home = test_root / "cargo-home"
        self.root.mkdir(parents=True, exist_ok=True)
        self.home.mkdir(parents=True, exist_ok=True)
        self.environment = {"CARGO_HOME": str(self.home)}

    def config(self, base: Path, text: str, name: str = "config.toml") -> Path:
        base.mkdir(parents=True, exist_ok=True)
        path = base / name
        path.write_text(text)
        return path

    def rejected(self) -> None:
        with self.assertRaises(RuntimeError):
            guard.validate_build_selection(self.root, self.environment)

    def assert_effects_blocked(self, expected: str, command: list[str] | None = None) -> None:
        args = argparse.Namespace(target=None, target_dir=None, retain_profile=[],
                                  retain_build_profile="debug", protected_ref=[],
                                  command=command or ["cargo", "build"])
        self.environment["CARGO_CAPACITY_GUARD_ROOT"] = str(self.root)
        with patch.dict(os.environ, self.environment, clear=True), \
                patch.object(capacity_target, "resolve_target", side_effect=AssertionError("metadata called")), \
                patch.object(cargo_capacity_guard_lock, "GuardLock", side_effect=AssertionError("guard lock called")), \
                patch.object(cargo_capacity_guard_lock, "ProfileLocks", side_effect=AssertionError("profile lock called")), \
                patch.object(cargo_capacity_guard_lock, "evict_artifacts", side_effect=AssertionError("cleanup called")), \
                patch.object(subprocess, "run", side_effect=AssertionError("child called")):
            with self.assertRaisesRegex(RuntimeError, expected):
                guard.run(args)

    def fake_cargo(self, directory: Path) -> Path:
        if os.name == "nt":
            self.skipTest("POSIX fake executable permission fixture")
        directory.mkdir(parents=True, exist_ok=True)
        cargo = directory / "cargo"
        cargo.write_text("fixture executable; never invoked\n")
        cargo.chmod(0o755)
        return cargo
