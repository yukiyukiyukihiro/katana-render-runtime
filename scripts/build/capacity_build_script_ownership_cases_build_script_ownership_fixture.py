from __future__ import annotations
import os
from pathlib import Path
import unittest
from cargo_capacity_guard import JsonObject, _selected_input_check
from cargo_capacity_guard_build_script_ownership import (
    BuildScriptOwnership, build_script_ownership, orphan_build_scripts,
)


class BuildScriptOwnershipFixture(unittest.TestCase):
    def fixture(self, root: Path) -> tuple[Path, Path, JsonObject]:
        target = root / "target"
        directory = target / "debug/build/worker-0123456789abcdef"
        directory.mkdir(parents=True)
        (target / "debug/.fingerprint").mkdir()
        for package in ("kdr-linter", "worker"):
            base = root / "crates" / package
            base.mkdir(parents=True)
            (base / "Cargo.toml").write_text(f'[package]\nname="{package}"\nversion="0.1.0"\n')
            (base / "build.rs").write_text("fn main() {}\n")
        (root / "Cargo.toml").write_text('[workspace]\nmembers=["crates/*"]\n')
        (root / "Cargo.lock").write_text("version = 4\n")
        binary = directory / "build_script_build-0123456789abcdef"
        binary.write_bytes(b"compiled script" * 2048)
        (directory / "build-script-build").write_bytes(binary.read_bytes())
        dep = binary.with_suffix(".d")
        source = root / "crates/worker/build.rs"
        dep.write_text(f"{dep}: {source}\n\n{binary}: {source}\n\n{source}:\n")
        metadata: JsonObject = {
            "target_directory": str(target), "build_directory": str(target),
            "workspace_members": ["host", "worker"],
            "packages": [
                {"id": "host", "name": "kdr-linter", "manifest_path": str(root / "crates/kdr-linter/Cargo.toml"),
                 "targets": [{"name": "mathjax_consumer_facts", "kind": ["bin"]}]},
                {"id": "worker", "name": "worker", "manifest_path": str(root / "crates/worker/Cargo.toml"),
                 "targets": [{"name": "worker", "kind": ["lib"]},
                             {"name": "build-script-build", "kind": ["custom-build"], "src_path": str(source)}]},
            ],
            "resolve": {"nodes": [{"id": "host", "deps": []}, {"id": "worker", "deps": []}]},
        }
        return target, directory, metadata

    def proof(self, root: Path, target: Path, metadata: JsonObject) -> BuildScriptOwnership:
        return build_script_ownership(root, target, metadata, _selected_input_check(root, metadata))

    def candidates(self, proof: BuildScriptOwnership, protected: set[tuple[int, int]] | None = None) -> int:
        profile_fd = os.open(proof.profile, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        build_fd = os.open("build", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=profile_fd)
        try:
            return len(orphan_build_scripts(proof, profile_fd, build_fd, proof.target.stat().st_dev,
                                           set() if protected is None else protected))
        finally:
            os.close(build_fd)
            os.close(profile_fd)
