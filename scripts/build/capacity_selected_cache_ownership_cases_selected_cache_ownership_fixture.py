from __future__ import annotations
import os
from pathlib import Path
import tempfile
import unittest
from collections.abc import Callable
from unittest.mock import patch
from cargo_capacity_guard import _array, _object
from cargo_capacity_guard_build_script_ownership import BuildScriptOwnership, SourcePin, source_pin
from cargo_capacity_guard_lock import ProfileLocks, evict_artifacts
from cargo_capacity_guard_selected_cache_ownership import (
    SelectedCacheOwnership,
    create_selected_cache_ownership,
)


class SelectedCacheOwnershipFixture(unittest.TestCase):
    @staticmethod
    def fake_tool(tool: Path, version: str = "tool 1.97.1") -> Callable[..., tuple[Path, SourcePin, str]]:
        def query(executable: str, args: tuple[str, ...], *role: str | Path | None) -> tuple[Path, SourcePin, str]:
            return tool, source_pin(tool), version
        return query

    @staticmethod
    def packages(metadata: dict[str, object]) -> list[dict[str, object]]:
        return [_object(item, "package") for item in _array(metadata["packages"], "packages")]

    def fixture(self) -> tuple[Path, dict[str, object]]:
        directory = Path(tempfile.mkdtemp())
        root = (directory / "repo").resolve()
        (root / "crates/kdr-linter/src").mkdir(parents=True)
        (root / "crates/foreign/src").mkdir(parents=True)
        (root / "target/debug").mkdir(parents=True)
        (root / "Cargo.toml").write_text("[workspace]\nmembers=[]\n")
        (root / "Cargo.lock").write_text("lock\n")
        (root / "crates/kdr-linter/Cargo.toml").write_text("[package]\nname='kdr-linter'\n")
        (root / "crates/foreign/Cargo.toml").write_text("[package]\nname='foreign'\n")
        (root / "crates/kdr-linter/src/main.rs").write_text("fn main() {}\n")
        (root / "crates/foreign/src/lib.rs").write_text("pub fn f() {}\n")
        packages: list[dict[str, object]] = [
            {"id": "kdr", "name": "kdr-linter", "manifest_path": str(root / "crates/kdr-linter/Cargo.toml"),
             "targets": [{"name": "mathjax_consumer_facts", "kind": ["bin"], "src_path": str(root / "crates/kdr-linter/src/main.rs")}]},
            {"id": "foreign", "name": "foreign", "manifest_path": str(root / "crates/foreign/Cargo.toml"),
             "targets": [{"name": "foreign", "kind": ["lib"], "src_path": str(root / "crates/foreign/src/lib.rs")}]},
        ]
        metadata: dict[str, object] = {"target_directory": str(root / "target"), "build_directory": str(root / "target"),
                    "workspace_members": ["kdr", "foreign"], "packages": packages,
                    "resolve": {"nodes": [{"id": "kdr", "deps": []}, {"id": "foreign", "deps": []}]}}
        return root, metadata

    def library_test_cache_fixture(self) -> tuple[Path, dict[str, object], list[Path], list[Path], Path]:
        root, metadata = self.fixture()
        _object(_array(_object(metadata["resolve"], "resolve")["nodes"], "nodes")[0], "kdr")["deps"] = [{"pkg": "foreign"}]
        profile = root / "target/debug"
        (profile / "build").mkdir()
        fingerprint = profile / ".fingerprint/foreign-308913bb6327ec3c"
        fingerprint.mkdir(parents=True)
        (fingerprint / "test-lib-foreign.json").write_bytes(b"retained fingerprint")
        deps = profile / "deps"
        deps.mkdir()
        published = deps / "foreign-308913bb6327ec3c"
        published.write_bytes(b"retained test binary")
        owner = profile / "incremental/foreign-2hnmc5d50qhlg"
        owner.mkdir(parents=True)
        sessions = []
        for name in ["s-hn6xiarwn4-13w5ba9-en6yy2sj3e29md0s69q217swc",
                     "s-hn6xtgc7ia-180k07y-en6yy2sj3e29md0s69q217swc"]:
            session = owner / name
            session.mkdir()
            (owner / ("-".join(name.split("-")[:3]) + ".lock")).write_bytes(b"")
            for index in ("dep-graph.bin", "query-cache.bin", "work-products.bin"):
                (session / index).write_bytes(b"cache index")
            sessions.append(session)
        (sessions[0] / "thing.o").write_bytes(b"retained object")
        os.link(sessions[0] / "thing.o", sessions[1] / "thing.o")
        os.link(sessions[0] / "thing.o", deps / "foreign-308913bb6327ec3c.thing.rcgu.o")
        tool = root / "tool"
        tool.write_bytes(b"tool")
        with ProfileLocks(root / "target"):
            pass
        return root, metadata, sessions, [published], tool

    def independent_runtime_fixture(self) -> tuple[Path, dict[str, object], dict[str, object], Path]:
        root, metadata = self.fixture()
        package = root / "crates/katana-render-runtime"
        (package / "src").mkdir(parents=True)
        (package / "Cargo.toml").write_text("[package]\nname='katana-render-runtime'\n")
        (package / "src/lib.rs").write_text("pub fn runtime() {}\n")
        runtime: dict[str, object] = {
            "id": "runtime", "name": "katana-render-runtime", "manifest_path": str(package / "Cargo.toml"),
            "targets": [{"name": "katana_render_runtime", "kind": ["lib"], "src_path": str(package / "src/lib.rs")}],
        }
        _array(metadata["packages"], "packages").append(runtime)
        _array(metadata["workspace_members"], "members").append("runtime")
        _array(_object(metadata["resolve"], "resolve")["nodes"], "nodes").append({"id": "runtime", "deps": []})
        tool = root / "tool"
        tool.write_bytes(b"tool")
        return root, metadata, runtime, tool

    @staticmethod
    def cache_tree(target: Path) -> dict[str, tuple[int, int, int, bytes]]:
        return {str(path.relative_to(target)): (path.stat().st_dev, path.stat().st_ino,
                path.stat().st_nlink, path.read_bytes())
                for path in target.rglob("*") if path.is_file() and not path.is_symlink()}

    @staticmethod
    def cache_index_bytes(sessions: list[Path]) -> int:
        return sum((session / name).stat().st_blocks * 512
                   for session in sessions for name in ("dep-graph.bin", "query-cache.bin"))

    def evict_library_test_cache(
        self, root: Path, metadata: dict[str, object], protected: list[Path], tool: Path,
        needed: int, *, dry_run: bool = False,
    ) -> tuple[int, dict[str, object], SelectedCacheOwnership]:
        with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', self.fake_tool(tool)):
            proof = create_selected_cache_ownership(root, root / "target", metadata, lambda: None)
            files = {(value.st_dev, value.st_ino): value.st_blocks * 512
                     for path in (root / "target").rglob("*") if path.is_file()
                     for value in (path.stat(),)}
            current = sum(files.values())
            host = BuildScriptOwnership(root, proof.target, proof.profile, (), proof.verify)
            with ProfileLocks(proof.target, proof.verify) as epoch:
                code, report = evict_artifacts(proof.target, current - needed, current, dry_run,
                    protected, epoch, retained_profiles=(proof.profile,),
                    selected_package_profiles=(proof.profile,), build_script_ownership=host,
                    selected_cache_ownership=proof)
            return code, dict(report), proof
