from __future__ import annotations
import contextlib
import os
import stat
import tempfile
import unittest
from unittest.mock import patch
from cargo_capacity_guard_test_flags import native_file_flags
from capacity_guard_cases_support import incremental_session_lock_holder
import capacity_guard_cases_metadata_leaf_fixture


class MetadataCacheCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    @unittest.skipIf(os.name == "nt", "POSIX metadata cache leaf fixture")
    def test_metadata_cache_leaf_unsafe_sessions_are_retained(self) -> None:
        for mutation in ("selected", "unknown-owner", "unknown-session", "unknown-member", "outside-alias",
                         "published-alias", "protected-leaf", "protected-lock", "missing-lock", "ambiguous-lock",
                         "metadata-symlink", "missing-index", "shared-lock", "insufficient"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as directory:
                root, target, sessions, protected = self.metadata_leaf_fixture(directory)
                latest = sessions[-1]
                graph = latest / "dep-graph.bin"
                needed = sum((session / name).stat().st_blocks * 512 for session in sessions
                             for name in ("dep-graph.bin", "query-cache.bin", "work-products.bin"))
                lock = latest.parent / ("-".join(latest.name.split("-")[:3]) + ".lock")
                if mutation in ("selected", "unknown-owner"):
                    latest.parent.rename(latest.parent.with_name(
                        "mathjax_consumer_facts-0000000000003" if mutation == "selected" else "unselected-malformed",
                    ))
                elif mutation == "unknown-session":
                    latest.rename(latest.with_name("unknown-session"))
                elif mutation == "unknown-member":
                    (latest / "unknown.bin").write_bytes(b"keep")
                elif mutation in ("outside-alias", "published-alias"):
                    alias = (root / "unmanaged-cache-link" if mutation == "outside-alias"
                             else target / "debug/deps/libpublished-4444444444444444.rmeta")
                    os.link(graph, alias)
                elif mutation == "protected-leaf":
                    protected.append(graph)
                elif mutation == "protected-lock":
                    protected.append(lock)
                elif mutation == "missing-lock":
                    lock.unlink()
                elif mutation == "ambiguous-lock":
                    (latest.parent / (lock.stem + "-unknown")).write_bytes(b"keep")
                elif mutation == "metadata-symlink":
                    metadata = latest / "metadata.rmeta"
                    metadata.unlink()
                    metadata.symlink_to(target / "debug/deps/libunselected-0000000000000001.rmeta")
                elif mutation == "missing-index":
                    (latest / "query-cache.bin").unlink()
                elif mutation == "insufficient":
                    needed += 1
                before = self.file_tree_identity_bytes(target)
                with contextlib.ExitStack() as stack:
                    if mutation == "shared-lock":
                        stdout = stack.enter_context(incremental_session_lock_holder(lock, "shared"))
                        self.assertEqual(stdout.readline().strip(), "ready")
                    code, report = self.metadata_leaf_evict(root, target, protected, needed)
                self.assertEqual(code, 1, report)
                self.assertEqual(report["deleted_files"], 0)
                self.assertEqual(self.file_tree_identity_bytes(target), before)

    @unittest.skipUnless(hasattr(os, "chflags"), "native BSD immutable flag fixture")
    def test_metadata_cache_leaf_immutable_files_are_retained(self) -> None:
        for kind in ("leaf", "directory", "lock", "metadata", "protected"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                root, target, sessions, protected = self.metadata_leaf_fixture(directory)
                session = sessions[-1]
                flagged = (session if kind == "directory" else protected[-1] if kind == "protected"
                           else session.parent / ("-".join(session.name.split("-")[:3]) + ".lock") if kind == "lock"
                           else session / ("metadata.rmeta" if kind == "metadata" else "query-cache.bin"))
                needed = sum((item / name).stat().st_blocks * 512 for item in sessions
                             for name in ("dep-graph.bin", "query-cache.bin", "work-products.bin"))
                with native_file_flags((flagged,), stat.UF_IMMUTABLE):
                    before = self.file_tree_identity_bytes(target)
                    code, report = self.metadata_leaf_evict(root, target, protected, needed)
                    self.assertEqual(code, 0 if kind in ("metadata", "protected") else 1, report)
                    self.assertEqual(getattr(flagged.stat(), "st_flags", None), stat.UF_IMMUTABLE)
                    if kind not in ("metadata", "protected"):
                        self.assertEqual(report["deleted_files"], 0)
                        self.assertEqual(self.file_tree_identity_bytes(target), before)

    @unittest.skipIf(os.name == "nt", "POSIX metadata cache leaf fixture")
    def test_metadata_cache_leaf_interruption_is_graph_first_and_retryable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root, target, sessions, protected = self.metadata_leaf_fixture(directory)
            leaves = [session / name for session in sessions
                      for name in ("dep-graph.bin", "query-cache.bin", "work-products.bin")]
            needed = sum(path.stat().st_blocks * 512 for path in leaves)
            before = self.file_tree_identity_bytes(target)
            original_unlink = os.unlink
            attempts: list[str] = []
            def interrupt(name: str, *, dir_fd: int | None = None) -> None:
                attempts.append(name)
                if len(attempts) == 2:
                    raise OSError("interrupted after first graph")
                original_unlink(name, dir_fd=dir_fd)
            with patch('os.unlink', side_effect=interrupt):
                code, report = self.metadata_leaf_evict(root, target, protected, needed)
            self.assertEqual(code, 1, report)
            self.assertEqual(attempts, ["dep-graph.bin", "dep-graph.bin"])
            self.assertEqual(report["deleted_files"], 1)
            removed = {str(path.relative_to(target)) for path in leaves if not path.exists()}
            self.assertEqual(len(removed), 1)
            after = self.file_tree_identity_bytes(target)
            self.assertEqual(after, {name: value for name, value in before.items() if name not in removed})
            remaining = [path for path in leaves if path.exists()]
            needed = sum(path.stat().st_blocks * 512 for path in remaining)
            code, report = self.metadata_leaf_evict(root, target, protected, needed)
            self.assertEqual(code, 0, report)
            self.assertEqual(report["deleted_files"], 5)
            self.assertEqual(report.get("trimmed_incremental_sessions"), 2)
            self.assertTrue(all(session.is_dir() for session in sessions))
