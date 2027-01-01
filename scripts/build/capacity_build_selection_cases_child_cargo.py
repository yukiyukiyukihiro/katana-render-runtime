from __future__ import annotations
import os
from unittest.mock import patch
import cargo_capacity_guard as guard
import capacity_build_selection_cases_build_selection_fixture


class ChildCargoCases(capacity_build_selection_cases_build_selection_fixture.BuildSelectionFixture):
    def test_metadata_child_executable_matches_with_existing_prefixes(self) -> None:
        cargo = self.fake_cargo(self.root / "bin")
        with patch.dict(os.environ, {"PATH": str(cargo.parent), "RUSTUP_TOOLCHAIN": "same-env"}, clear=True):
            for prefix in (["cargo"], ["rtk", "cargo"], ["rtk", "proxy", "cargo"], [str(cargo)]):
                guard.validate_build_executable(self.root, [*prefix, "build"])

    def test_alternative_absolute_cargo_is_rejected(self) -> None:
        expected = self.fake_cargo(self.root / "bin")
        other = self.fake_cargo(self.root / "other")
        with patch.dict(os.environ, {"PATH": str(expected.parent)}, clear=True), self.assertRaises(RuntimeError):
            guard.validate_build_executable(self.root, [str(other), "build"])

    def test_missing_cargo_resolution_is_rejected(self) -> None:
        with patch.dict(os.environ, {"PATH": str(self.root / "absent")}, clear=True), self.assertRaises(RuntimeError):
            guard.validate_build_executable(self.root, ["cargo", "build"])

    def test_relative_path_entries_bind_child_root(self) -> None:
        cargo = self.fake_cargo(self.root / "bin")
        with patch.dict(os.environ, {"PATH": "bin"}, clear=True):
            guard.validate_build_executable(self.root, [str(cargo), "build"])
            guard.validate_build_executable(self.root, ["bin/cargo", "build"])

    def test_dot_relative_executable_binds_child_root(self) -> None:
        cargo = self.fake_cargo(self.root / "bin")
        with patch.dict(os.environ, {"PATH": "bin"}, clear=True):
            guard.validate_build_executable(self.root, ["./bin/cargo", "build"])
        self.fake_cargo(self.root)
        with patch.dict(os.environ, {"PATH": str(cargo.parent)}, clear=True), self.assertRaises(RuntimeError):
            guard.validate_build_executable(self.root, ["./cargo", "build"])

    def test_dot_relative_executable_matching_path_cargo_is_admitted(self) -> None:
        self.fake_cargo(self.root / "bin")
        with patch.dict(os.environ, {"PATH": "bin"}, clear=True):
            guard.validate_build_executable(self.root, ["./bin/cargo", "build"])

    def test_alternative_cargo_rejected_before_metadata_locks_cleanup_or_child(self) -> None:
        expected = self.fake_cargo(self.root / "bin")
        other = self.fake_cargo(self.root / "other")
        self.environment["PATH"] = str(expected.parent)
        self.assert_effects_blocked("Cargo executable differs from metadata", [str(other), "build"])
