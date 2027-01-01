from __future__ import annotations
import contextlib
import os
import tempfile
import unittest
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
from capacity_guard_cases_support import incremental_session_lock_holder
import capacity_guard_cases_metadata_leaf_fixture


class OutputsSelectedCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    @unittest.skipIf(os.name == "nt", "POSIX rustc session lock fixture")
    def test_selected_package_latest_whole_session_and_retained_outputs(self) -> None:
        for mutation in ("positive", "dry-run", "metadata", "outside-alias", "protected", "protected-lock",
                         "shared-lock", "duplicate-prefix", "unknown-owner", "input-drift", "input-drift-late"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as directory:
                target, profile, _fp, _artifact, old, latest, working = self.retained_incremental_fixture(directory)
                owner = old.parent
                renamed = owner.with_name("unselected-0000000000001")
                owner.rename(renamed)
                old, latest, working = (renamed / path.name for path in (old, latest, working))
                root = Path(directory).resolve()
                metadata = self.selected_metadata(root)
                selected_owner = renamed.with_name("mathjax_consumer_facts-0000000000002")
                selected_owner.mkdir()
                for session in (old, latest, working):
                    selected_session = selected_owner / session.name
                    selected_session.mkdir()
                    for path in session.iterdir():
                        (selected_session / path.name).write_bytes(path.read_bytes())
                protected = [target / "debug/app", _artifact, profile / "examples/fixture-example-1234567890abcdef"]
                for index in range(34):
                    reference = root / "frozen" / str(index)
                    reference.parent.mkdir(exist_ok=True)
                    reference.write_bytes(f"immutable consumer {index}".encode())
                    protected.append(reference)
                self.assertEqual(len(protected), 37)
                protected_before = [(path, path.stat().st_ino, path.read_bytes()) for path in protected]
                before = self.file_tree_bytes(target)
                prefixes = selected_package_incremental_prefixes(root, metadata)
                self.assertEqual(prefixes, ["unselected-"])
                verify = _selected_input_check(root, metadata)
                verify()
                needed = sum(path.stat().st_blocks * 512 for path in latest.iterdir())
                lock_path = latest.parent / ("-".join(latest.name.split("-")[:3]) + ".lock")
                if mutation == "metadata":
                    (latest / "metadata.rmeta").write_bytes(b"retain whole session")
                elif mutation == "outside-alias":
                    os.link(latest / "dep-graph.bin", profile / "deps/alias-1111111111111111.rmeta")
                elif mutation == "protected":
                    protected.append(latest / "query-cache.bin")
                elif mutation == "protected-lock":
                    protected.append(lock_path)
                elif mutation == "duplicate-prefix":
                    (latest.parent / ("-".join(latest.name.split("-")[:3]) + "-unknown")).write_bytes(b"ambiguous")
                elif mutation == "unknown-owner":
                    unknown = renamed.with_name("unselected-malformed")
                    renamed.rename(unknown)
                    old, latest, working = (unknown / path.name for path in (old, latest, working))
                elif mutation == "input-drift":
                    (root / "crates/runtime/Cargo.toml").write_text('[dependencies]\nnew = "1"\n')
                # 最新 session だけで到達できる境界を使い、部分削除を成功扱いしない。
                old_bytes = sum(path.stat().st_blocks * 512 for path in old.iterdir())
                current = self.measured_size(target)
                verification_count = 0
                def verify_during_cleanup(
                    selected_mutation: str = mutation, selected_root: Path = root,
                    selected_verify: Callable[[], None] = verify,
                ) -> None:
                    nonlocal verification_count
                    verification_count += 1
                    if selected_mutation == "input-drift-late" and verification_count == 2:
                        (selected_root / "Cargo.lock").write_text('# changed after selection\n')
                    selected_verify()
                with contextlib.ExitStack() as stack:
                    if mutation == "shared-lock":
                        child_stdout = stack.enter_context(incremental_session_lock_holder(lock_path, "shared"))
                        self.assertEqual(child_stdout.readline().strip(), "ready")
                    epoch = stack.enter_context(ProfileLocks(target, verify_during_cleanup))
                    code, report = evict_artifacts(
                        target, current - old_bytes - needed, current, mutation == "dry-run", protected, epoch,
                        retained_profiles=[profile], unselected_incremental_prefixes=prefixes,
                        selected_package_profiles=[profile],
                    )
                self.assertEqual(report["invalidated_profiles"], [])
                for path, inode, data in protected_before:
                    self.assertEqual(path.stat().st_ino, inode)
                    self.assertEqual(path.read_bytes(), data)
                if mutation == "dry-run":
                    self.assertEqual(code, 0, report)
                    self.assertEqual(report["deleted_files"], 0)
                    self.assertEqual({name: data for name, data in self.file_tree_bytes(target).items()
                                      if not name.endswith(".cargo-lock")}, before)
                elif mutation == "positive":
                    self.assertEqual(code, 0, report)
                    self.assertFalse(latest.exists())
                    self.assertFalse(old.exists())
                    self.assertTrue(working.exists())
                    self.assertEqual(self.file_tree_bytes(selected_owner), {
                        name.removeprefix(str(selected_owner.relative_to(target)) + "/"): data
                        for name, data in before.items()
                        if name.startswith(str(selected_owner.relative_to(target)) + "/")
                    })
                    after = self.file_tree_bytes(target)
                    for name, data in before.items():
                        if not name.startswith("debug/incremental/") and not name.endswith(".cargo-lock"):
                            self.assertEqual(after[name], data)
                elif mutation == "metadata":
                    self.assertEqual(code, 0, report)
                    self.assertTrue(latest.is_dir())
                    self.assertEqual((latest / "metadata.rmeta").read_bytes(), b"retain whole session")
                    self.assertTrue(lock_path.exists())
                    self.assertFalse(any((latest / name).exists() for name in (
                        "dep-graph.bin", "query-cache.bin", "work-products.bin",
                    )))
                else:
                    self.assertEqual(code, 1, report)
                    self.assertEqual(report["deleted_files"], 0)
                    self.assertTrue(latest.exists())
                    self.assertTrue(old.exists())

    @unittest.skipIf(os.name == "nt", "POSIX metadata cache leaf fixture")
    def test_nonselected_metadata_cache_leaves_preserve_all_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root, target, sessions, protected = self.metadata_leaf_fixture(directory)
            leaves = [session / name for session in sessions
                      for name in ("dep-graph.bin", "query-cache.bin", "work-products.bin")]
            available = sum(path.stat().st_blocks * 512 for path in leaves)
            before = self.file_tree_identity_bytes(root)
            code, preview = self.metadata_leaf_evict(root, target, protected, available, True)
            self.assertEqual(code, 0, preview)
            self.assertEqual(set(preview["candidate_paths"]), {str(path.relative_to(target)) for path in leaves})
            self.assertEqual(self.file_tree_identity_bytes(target), {
                name.removeprefix("target/"): value for name, value in before.items() if name.startswith("target/")
            })
            code, report = self.metadata_leaf_evict(root, target, protected, available)
            self.assertEqual(code, 0, report)
            self.assertEqual(report["invalidated_profiles"], [])
            self.assertEqual(report.get("trimmed_incremental_sessions"), 2)
            self.assertTrue(all(session.is_dir() for session in sessions))
            removed = {str(path.relative_to(root)) for path in leaves}
            after = self.file_tree_identity_bytes(root)
            for name, value in before.items():
                if name not in removed:
                    self.assertEqual(after[name], value, name)
            self.assertFalse(any(path.exists() for path in leaves))
