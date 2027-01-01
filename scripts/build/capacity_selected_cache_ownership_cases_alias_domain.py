from __future__ import annotations
import os
import stat
import unittest
from typing import cast
from unittest.mock import patch
from cargo_capacity_guard import _array, _object
from cargo_capacity_guard_test_flags import native_file_flags
from cargo_capacity_guard_selected_cache_ownership import (
    create_selected_cache_ownership,
)
import capacity_selected_cache_ownership_cases_selected_cache_ownership_fixture


class AliasDomainCases(capacity_selected_cache_ownership_cases_selected_cache_ownership_fixture.SelectedCacheOwnershipFixture):
    def test_alias_domain_requires_exact_canonical_runtime_root(self) -> None:
        for mutation in ("missing", "nonmember", "wrong-name", "wrong-manifest", "duplicate", "source-escape"):
            with self.subTest(mutation=mutation):
                root, metadata, runtime, tool = self.independent_runtime_fixture()
                if mutation == "missing":
                    _array(metadata["packages"], "packages").remove(runtime)
                elif mutation == "nonmember":
                    _array(metadata["workspace_members"], "members").remove("runtime")
                elif mutation == "wrong-name":
                    runtime["name"] = "another-runtime"
                elif mutation == "wrong-manifest":
                    runtime["manifest_path"] = str(root / "crates/foreign/Cargo.toml")
                elif mutation == "duplicate":
                    duplicate = {**runtime, "id": "runtime-copy"}
                    _array(metadata["packages"], "packages").append(duplicate)
                    _array(metadata["workspace_members"], "members").append("runtime-copy")
                    _array(_object(metadata["resolve"], "resolve")["nodes"], "nodes").append({"id": "runtime-copy", "deps": []})
                else:
                    _object(_array(runtime["targets"], "targets")[0], "target")["src_path"] = str(root / "crates/foreign/src/lib.rs")
                with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', self.fake_tool(tool)):
                    with self.assertRaises(RuntimeError):
                        create_selected_cache_ownership(root, root / "target", metadata, lambda: None, library_alias=True)

    def test_alias_domain_keeps_ambiguous_namespace_excluded(self) -> None:
        root, metadata, _runtime, tool = self.independent_runtime_fixture()
        foreign = _object(_array(self.packages(metadata)[1]["targets"], "targets")[0], "target")
        foreign["name"] = "katana_render_runtime"
        with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', self.fake_tool(tool)):
            proof = create_selected_cache_ownership(root, root / "target", metadata, lambda: None, library_alias=True)
        self.assertEqual({owner.prefix for owner in proof.owners}, {"mathjax_consumer_facts-"})

    def test_alias_domain_runtime_inputs_and_tools_recheck(self) -> None:
        for mutation in ("source", "manifest", "tool", "environment"):
            with self.subTest(mutation=mutation):
                root, metadata, _runtime, tool = self.independent_runtime_fixture()
                with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', self.fake_tool(tool)):
                    proof = create_selected_cache_ownership(root, root / "target", metadata, lambda: None, library_alias=True)
                    if mutation in ("source", "manifest"):
                        (root / "crates/katana-render-runtime" / ("src/lib.rs" if mutation == "source" else "Cargo.toml")).write_bytes(b"changed")
                    elif mutation == "tool":
                        tool.write_bytes(b"changed tool")
                    with patch.dict(os.environ, {"KRR_ALIAS_CACHE_TEST_DRIFT": "1"} if mutation == "environment" else {}):
                        with self.assertRaisesRegex(RuntimeError, "source|tool|environment"):
                            proof.verify()

    @unittest.skipIf(os.name == "nt", "POSIX library test-mode optional cache")
    def test_library_target_test_cache_preserves_objects_and_workproducts(self) -> None:
        for dry_run in (True, False):
            with self.subTest(dry_run=dry_run):
                root, metadata, sessions, protected, tool = self.library_test_cache_fixture()
                before = self.cache_tree(root / "target")
                needed = self.cache_index_bytes(sessions)
                code, report, proof = self.evict_library_test_cache(root, metadata, protected, tool, needed, dry_run=dry_run)
                self.assertEqual(code, 0, report)
                self.assertEqual(next(owner.kind for owner in proof.owners if owner.prefix == "foreign-"), "library")
                wanted = {str((session / name).relative_to(root / "target"))
                          for session in sessions for name in ("dep-graph.bin", "query-cache.bin")}
                self.assertEqual(set(cast(list[str], report["candidate_paths"])), wanted)
                self.assertEqual(report["invalidated_profiles"], [])
                self.assertEqual(report["estimated_candidate_bytes"], needed)
                self.assertEqual(report["deleted_files"], 0 if dry_run else 4)
                self.assertEqual(self.cache_tree(root / "target"), before if dry_run else
                    {name: value for name, value in before.items() if name not in wanted})

    @unittest.skipIf(os.name == "nt", "POSIX library test-mode optional cache")
    def test_library_target_test_cache_requires_finite_owned_session(self) -> None:
        for mutation in ("unknown-owner", "unknown-member", "partial-graph", "missing-work-products",
                         "index-alias", "index-symlink", "object-symlink", "protected-index", "missing-lock", "binary-mixed"):
            with self.subTest(mutation=mutation):
                root, metadata, sessions, protected, tool = self.library_test_cache_fixture()
                needed = self.cache_index_bytes(sessions)
                if mutation == "unknown-owner":
                    sessions[0].parent.rename(sessions[0].parent.with_name("unowned-2hnmc5d50qhlg"))
                elif mutation == "binary-mixed":
                    _object(_array(self.packages(metadata)[1]["targets"], "targets")[0], "target")["kind"] = ["bin"]
                    for session in sessions:
                        (session / "metadata.rmeta").write_bytes(b"mixed library metadata")
                else:
                    for session in sessions:
                        if mutation == "unknown-member":
                            (session / "unknown.bin").write_bytes(b"unknown")
                        elif mutation in ("partial-graph", "missing-work-products"):
                            (session / ("query-cache.bin" if mutation == "partial-graph" else "work-products.bin")).unlink()
                        elif mutation == "index-alias":
                            os.link(session / "query-cache.bin", root / (session.name + "-alias"))
                        elif mutation in ("index-symlink", "object-symlink"):
                            file = session / ("query-cache.bin" if mutation == "index-symlink" else "thing.o")
                            file.unlink()
                            file.symlink_to(protected[0])
                        elif mutation == "protected-index":
                            protected.append(session / "query-cache.bin")
                        elif mutation == "missing-lock":
                            (session.parent / ("-".join(session.name.split("-")[:3]) + ".lock")).unlink()
                before = self.cache_tree(root / "target")
                code, report, _proof = self.evict_library_test_cache(root, metadata, protected, tool, needed)
                self.assertEqual(code, 1, report)
                self.assertEqual(report["deleted_files"], 0)
                self.assertEqual(self.cache_tree(root / "target"), before)

    @unittest.skipUnless(hasattr(os, "chflags"), "BSD cache flags")
    def test_library_target_test_cache_preserves_flagged_indices(self) -> None:
        root, metadata, sessions, protected, tool = self.library_test_cache_fixture()
        needed = self.cache_index_bytes(sessions)
        indices = [session / "query-cache.bin" for session in sessions]
        before = self.cache_tree(root / "target")
        with native_file_flags(indices, stat.UF_NODUMP):
            code, report, _proof = self.evict_library_test_cache(root, metadata, protected, tool, needed)
            self.assertEqual(code, 1, report)
            self.assertEqual(report["deleted_files"], 0)
            self.assertEqual(self.cache_tree(root / "target"), before)
