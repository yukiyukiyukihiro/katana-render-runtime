from __future__ import annotations
import json
import os
import unittest
from pathlib import Path
from collections.abc import Callable
from cargo_capacity_guard import (
    size_bytes,
)
from cargo_capacity_guard_lock import (
    EvictionReport,
    ProfileLocks,
    evict_artifacts,
)
from cargo_capacity_guard_library_alias_ownership import LibraryAliasOwnership


class FixtureAliasFixture(unittest.TestCase):
    def artifact_fixture(self, directory: str) -> tuple[Path, Path, Path, Path]:
        target = Path(directory).resolve() / "target"
        profile = target / "debug"
        (profile / "deps").mkdir(parents=True)
        fp = profile / ".fingerprint/fixture-1111111111111111"
        fp.mkdir(parents=True)
        (fp / "lib-fixture").write_bytes(b"old-hash")
        artifact = profile / "deps/libfixture-2222222222222222.rlib"
        artifact.write_bytes(b"x" * 8192)
        (profile / "app").write_bytes(b"current-app")
        return target, profile, fp, artifact

    def library_alias_fixture(
        self, directory: str, verify: Callable[[], None],
    ) -> tuple[Path, Path, LibraryAliasOwnership, list[Path], tuple[Path, ...]]:
        target, profile, _fp, artifact = self.artifact_fixture(directory)
        owner = profile / "incremental" / "fixture-abc"
        session = owner / ("s-0000000001-0000001-" + "a" * 25)
        session.mkdir(parents=True)
        (owner / "s-0000000001-0000001.lock").write_bytes(b"")
        metadata = session / "metadata.rmeta"
        metadata.write_bytes(b"owned metadata" * 1024)
        for name in ("dep-graph.bin", "query-cache.bin", "work-products.bin"):
            (session / name).write_bytes((name.encode() + b"-") * 1024)
        anchor = profile / "deps" / "libfixture-0123456789abcdef.rmeta"
        os.link(metadata, anchor)
        proof = LibraryAliasOwnership(
            target.parent, target, frozenset({metadata}), frozenset({anchor}), verify,
        )
        protected = [profile / "app", artifact]
        selected = (metadata, anchor, session / "dep-graph.bin", session / "query-cache.bin")
        return target, profile, proof, protected, selected

    def measured_size(self, target: Path) -> int:
        value = size_bytes(target)
        if value is None:
            raise AssertionError("fixture target must have an available allocated-byte measurement")
        return value

    def library_alias_evict(
        self, target: Path, profile: Path, proof: LibraryAliasOwnership, protected: list[Path],
        *, dry_run: bool = False, epoch: ProfileLocks | None = None, required_extra_bytes: int = 0,
    ) -> tuple[int, EvictionReport]:
        session = next(path for path in (profile / "incremental" / "fixture-abc").iterdir() if path.is_dir())
        paths = [session / "metadata.rmeta", profile / "deps" / "libfixture-0123456789abcdef.rmeta",
                 session / "dep-graph.bin", session / "query-cache.bin"]
        inodes: set[tuple[int, int]] = set()
        needed = 0
        for path in paths:
            value = path.stat()
            key = value.st_dev, value.st_ino
            if key not in inodes:
                inodes.add(key)
                needed += value.st_blocks * 512
        current = self.measured_size(target)
        if epoch is None:
            with ProfileLocks(target, proof.verify) as held:
                return self.library_alias_evict(
                    target, profile, proof, protected, dry_run=dry_run, epoch=held,
                    required_extra_bytes=required_extra_bytes,
                )
        return evict_artifacts(
            target, current - needed - required_extra_bytes, current, dry_run, protected, epoch,
            retained_profiles=[profile], selected_package_profiles=[profile],
            library_alias_ownership=proof,
        )

    def evict_fixture(
        self, target: Path, protected: tuple[Path, ...] | list[Path] = (), dry_run: bool = False,
    ) -> tuple[int, EvictionReport]:
        with ProfileLocks(target) as epoch:
            current_bytes = self.measured_size(target)
            return evict_artifacts(target, 1, current_bytes, dry_run,
                                   [target / "debug/app", *protected], epoch)

    @staticmethod
    def swiftpm_alias_fixture(
        target: Path,
        package: str,
        link_text: str = "out/Products/Release",
        wrong_kind: bool = False,
        wrong_output: bool = False,
        coverage_subtarget: str | None = None,
    ) -> tuple[Path, Path]:
        cargo_root = target / coverage_subtarget if coverage_subtarget is not None else target
        build = cargo_root / "debug" / "build" / f"{package}-0123456789abcdef"
        swift_root = build / "out" / "swift-build"
        product = swift_root / "out" / "Products" / "Release"
        product.parent.mkdir(parents=True)
        if wrong_kind:
            product.write_bytes(b"not a directory")
        else:
            product.mkdir()
            (product / "libBridge.a").write_bytes(b"swift library")
        alias = swift_root / "release"
        alias.symlink_to(link_text, target_is_directory=True)
        marker = swift_root / ".buildSystem_release"
        marker.write_bytes(b"swiftbuild")
        (swift_root / "manifest.pif").write_bytes(b"pif")
        (swift_root / "workspace-state.json").write_text(json.dumps({
            "version": 7,
            "object": {"artifacts": [], "dependencies": [], "prebuilts": []},
        }))
        library = {"apple-cf": "AppleCFBridge", "coretext-rs": "CoreTextBridge"}.get(
            package, "AppleCFBridge",
        )
        canonical_alias = alias.parent.resolve() / alias.name
        output = [f"cargo:rustc-link-search=native={canonical_alias}", f"cargo:rustc-link-lib=static={library}"]
        if wrong_output:
            output[0] = f"cargo:rustc-link-search=native={swift_root}"
        (build / "output").write_text("\n".join(output) + "\n")
        return alias, product

    @staticmethod
    def file_tree_identity_bytes(root: Path) -> dict[str, tuple[int, int, int, bytes]]:
        return {
            path.relative_to(root).as_posix(): (
                path.stat().st_dev, path.stat().st_ino, path.stat().st_size, path.read_bytes(),
            )
            for path in sorted(root.rglob("*")) if path.is_file() and path.name != ".cargo-lock"
        }
