from __future__ import annotations
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from collections.abc import Callable
from cargo_capacity_guard import (
    selected_package_incremental_prefixes,
    _selected_input_check,
)
from cargo_capacity_guard_lock import (
    ProfileLocks,
    evict_artifacts,
)
import capacity_guard_cases_metadata_leaf_fixture


class ActualRustcCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    @unittest.skipIf(os.name == "nt", "POSIX metadata cache leaf fixture")
    def test_metadata_cache_leaf_preserved_output_changes_block_unlink(self) -> None:
        for mutation in ("metadata", "input", "namespace", "lock", "metadata-alias"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as directory:
                root, target, sessions, protected = self.metadata_leaf_fixture(directory)
                metadata = self.selected_metadata(root)
                verify = _selected_input_check(root, metadata)
                needed = sum((session / name).stat().st_blocks * 512 for session in sessions
                             for name in ("dep-graph.bin", "query-cache.bin", "work-products.bin"))
                count = 0
                def change_metadata(
                    selected: str = mutation, selected_root: Path = root, selected_session: Path = sessions[-1],
                    selected_verify: Callable[[], None] = verify,
                ) -> None:
                    nonlocal count
                    count += 1
                    # leafごとのfull hashに依存せず、pre-stage境界で拒否する。
                    if count == 1:
                        if selected == "input":
                            (selected_root / "Cargo.lock").write_text("changed\n")
                        elif selected == "namespace":
                            (selected_session / "unknown.bin").write_bytes(b"keep")
                        elif selected == "lock":
                            lock = selected_session.parent / ("-".join(selected_session.name.split("-")[:3]) + ".lock")
                            lock.unlink()
                            lock.write_bytes(b"replacement")
                        elif selected == "metadata-alias":
                            os.link(selected_session / "metadata.rmeta", selected_root / "new-metadata-alias")
                        else:
                            (selected_session / "metadata.rmeta").write_bytes(b"changed by another writer")
                    selected_verify()
                with ProfileLocks(target, change_metadata) as epoch:
                    current = self.measured_size(target)
                    code, report = evict_artifacts(
                        target, current - needed, current, False, protected, epoch,
                        retained_profiles=[target / "debug"], selected_package_profiles=[target / "debug"],
                        unselected_incremental_prefixes=selected_package_incremental_prefixes(root, metadata),
                    )
                self.assertEqual(code, 1, report)
                self.assertEqual(report["deleted_files"], 0)
                self.assertTrue(report.get("error"), report)

    @unittest.skipIf(os.name == "nt", "POSIX metadata cache leaf fixture")
    def test_metadata_cache_leaf_source_drift_after_first_unlink_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root, target, sessions, protected = self.metadata_leaf_fixture(directory)
            leaves = [session / name for session in sessions
                      for name in ("dep-graph.bin", "query-cache.bin", "work-products.bin")]
            needed = sum(path.stat().st_blocks * 512 for path in leaves)
            original_unlink = os.unlink
            unlink_count = 0

            def mutate_after_first_unlink(name: str, *, dir_fd: int | None = None) -> None:
                nonlocal unlink_count
                original_unlink(name, dir_fd=dir_fd)
                unlink_count += 1
                if unlink_count == 1:
                    (root / "Cargo.lock").write_text("changed during purge\n")

            with patch('os.unlink', side_effect=mutate_after_first_unlink):
                code, report = self.metadata_leaf_evict(root, target, protected, needed)
            self.assertEqual(code, 1, report)
            self.assertIn("selected metadata inputs changed", report.get("error", ""))
            self.assertGreater(report["deleted_files"], 0)
            self.assertLessEqual(report["deleted_files"], len(leaves))
            self.assertTrue(unlink_count >= report["deleted_files"])
            self.assertTrue(all(path.exists() for path in protected))

    @unittest.skipIf(os.name == "nt", "POSIX metadata cache leaf fixture")
    def test_metadata_cache_leaf_full_input_checks_are_boundary_bounded(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root, target, sessions, protected = self.metadata_leaf_fixture(directory)
            leaves = [session / name for session in sessions
                      for name in ("dep-graph.bin", "query-cache.bin", "work-products.bin")]
            needed = sum(path.stat().st_blocks * 512 for path in leaves)
            metadata = self.selected_metadata(root)
            checks = 0

            def full_input_check() -> None:
                nonlocal checks
                checks += 1
                _selected_input_check(root, metadata)()

            with ProfileLocks(target, full_input_check) as epoch:
                current = self.measured_size(target)
                code, report = evict_artifacts(
                    target, current - needed, current, False, protected, epoch,
                    retained_profiles=[target / "debug"], selected_package_profiles=[target / "debug"],
                    unselected_incremental_prefixes=selected_package_incremental_prefixes(root, metadata),
                )
            self.assertEqual(code, 0, report)
            self.assertEqual(report["deleted_files"], len(leaves))
            # 5つの固定transaction境界は6件のleaf候補数に比例しない。
            self.assertEqual(checks, 5)

    @unittest.skipIf(os.name == "nt", "POSIX actual rustc incremental fixture")
    def test_actual_rustc_rebuilds_after_metadata_cache_leaf_trim(self) -> None:
        rustc = shutil.which("rustc")
        if rustc is None:
            self.skipTest("rustc unavailable")
        with tempfile.TemporaryDirectory() as directory:
            target, profile, _fp, artifact = self.artifact_fixture(directory)
            root = Path(directory).resolve()
            source = root / "fixture.rs"
            source.write_text("pub fn value() -> u32 { 7 }\n")
            output = profile / "deps/libunselected-5555555555555555.rmeta"
            command = [rustc, "--crate-name", "unselected", "--crate-type", "lib", "--emit=metadata",
                       "-C", f"incremental={profile / 'incremental'}", "-o", str(output), str(source)]
            subprocess.run(command, check=True, capture_output=True, text=True)
            caches = list((profile / "incremental").glob("unselected-*/*/metadata.rmeta"))
            self.assertEqual(len(caches), 1)
            metadata = caches[0]
            self.assertEqual(metadata.stat().st_ino, output.stat().st_ino)
            leaves = [metadata.parent / name for name in ("dep-graph.bin", "query-cache.bin", "work-products.bin")]
            needed = sum(path.stat().st_blocks * 512 for path in leaves)
            before = self.file_tree_identity_bytes(target)
            code, report = self.metadata_leaf_evict(root, target, [artifact, output], needed)
            self.assertEqual(code, 0, report)
            removed = {str(path.relative_to(target)) for path in leaves}
            self.assertEqual(self.file_tree_identity_bytes(target), {
                name: value for name, value in before.items() if name not in removed
            })
            subprocess.run(command, check=True, capture_output=True, text=True)
            consumer = root / "consumer.rs"
            consumer.write_text("pub fn check() -> u32 { unselected::value() }\n")
            subprocess.run([rustc, "--crate-type", "lib", "--emit=metadata", "--extern", f"unselected={output}",
                            "-o", str(root / "consumer.rmeta"), str(consumer)],
                           check=True, capture_output=True, text=True)
