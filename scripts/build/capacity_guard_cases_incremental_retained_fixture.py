from __future__ import annotations
import time
from pathlib import Path
from cargo_capacity_guard_lock import (
    EvictionReport,
    ProfileLocks,
    evict_artifacts,
)
import capacity_guard_cases_incremental_run_fixture


class IncrementalRetainedFixture(capacity_guard_cases_incremental_run_fixture.IncrementalRunFixture):
    def retained_incremental_fixture(
        self, directory: str,
    ) -> tuple[Path, Path, Path, Path, Path, Path, Path]:
        target, profile, fp, artifact = self.artifact_fixture(directory)
        owner = profile / "incremental/fixture-owner-123456"
        owner.mkdir(parents=True)
        now_micros = time.time_ns() // 1000
        old_stamp = self.rust_base36(now_micros - 30_000_000, 10)
        latest_stamp = self.rust_base36(now_micros - 1_000_000, 10)
        working_stamp = self.rust_base36(now_micros - 20_000_000, 10)
        old_random = "0000001"
        latest_random = "0000002"
        working_random = "0000003"
        svh = "a" * 25
        old = owner / f"s-{old_stamp}-{old_random}-{svh}"
        latest = owner / f"s-{latest_stamp}-{latest_random}-{svh}"
        working = owner / f"s-{working_stamp}-{working_random}-working"
        for session, names in (
            (old, ("dep-graph.bin", "query-cache.bin", "work-products.bin", "product.o")),
            (latest, ("dep-graph.bin", "query-cache.bin", "work-products.bin")),
            (working, ("dep-graph.part.bin",)),
        ):
            session.mkdir()
            for name in names:
                (session / name).write_bytes((name.encode() + b"-") * 4096)
            (owner / f"s-{session.name.split('-')[1]}-{session.name.split('-')[2]}.lock").write_bytes(b"")
        build = profile / "build/fixture/out/product.o"
        build.parent.mkdir(parents=True)
        build.write_bytes(b"preserve build output")
        example = profile / "examples/fixture-example-1234567890abcdef"
        example.parent.mkdir(parents=True)
        example.write_bytes(b"preserve example output")
        return target, profile, fp, artifact, old, latest, working

    @staticmethod
    def file_tree_bytes(root: Path) -> dict[str, bytes]:
        return {path.relative_to(root).as_posix(): path.read_bytes()
                for path in sorted(root.rglob("*")) if path.is_file()}

    def retained_incremental_evict(
        self, target: Path, current_bytes: int, threshold: int, dry_run: bool = False,
        protected_refs: list[Path] | None = None,
    ) -> tuple[int, EvictionReport]:
        profile = target / "debug"
        with ProfileLocks(target) as epoch:
            return evict_artifacts(
                target, threshold, current_bytes, dry_run,
                ([target / "debug/app"] if protected_refs is None else protected_refs), epoch,
                incremental_prefixes=["fixture-"], retained_profiles=[profile],
            )

    def auxiliary_incremental_evict(
        self, target: Path, current_bytes: int, threshold: int, dry_run: bool = False,
        profiles: list[Path] | None = None, auxiliary_profiles: list[Path] | None = None,
    ) -> tuple[int, EvictionReport]:
        verified = [target / "debug"] if auxiliary_profiles is None else auxiliary_profiles
        retained = verified if profiles is None else profiles
        with ProfileLocks(target) as epoch:
            return evict_artifacts(
                target, threshold, current_bytes, dry_run, [], epoch,
                incremental_prefixes=["fixture-"], inactive_prefixes=["other-"],
                retained_profiles=retained, auxiliary_only_profiles=verified,
            )

    @staticmethod
    def selected_metadata(root: Path) -> dict[str, object]:
        packages = []
        for identity, name, target in (("selected", "kdr-linter", "mathjax_consumer_facts"),
                                       ("unselected", "runtime", "unselected"),
                                       ("external", "external", "external")):
            manifest = root / ("crates/kdr-linter/Cargo.toml" if identity == "selected"
                               else f"crates/{name}/Cargo.toml")
            manifest.parent.mkdir(parents=True, exist_ok=True)
            manifest.write_text('[package]\nname = "' + name + '"\n')
            packages.append({"id": identity, "name": name, "manifest_path": str(manifest),
                             "targets": [{"name": target, "kind": ["bin"]}]})
        (root / "Cargo.toml").write_text('[workspace]\n')
        (root / "Cargo.lock").write_text('# locked\n')
        return {"packages": packages, "workspace_members": ["selected", "unselected"],
                "target_directory": str(root / "target"), "build_directory": str(root / "target"),
                "resolve": {"nodes": [{"id": "selected", "deps": [{"pkg": "external"}]},
                                      {"id": "unselected", "deps": []},
                                      {"id": "external", "deps": []}]}}
