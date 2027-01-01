from __future__ import annotations
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
from collections.abc import Callable
from typing import cast
from unittest.mock import patch
from cargo_capacity_guard import _array, _object
from cargo_capacity_guard_selected_cache_ownership import (
    binary_cache_members,
    create_selected_cache_ownership,
)
import capacity_selected_cache_ownership_cases_selected_cache_ownership_fixture


class BinaryCacheCases(capacity_selected_cache_ownership_cases_selected_cache_ownership_fixture.SelectedCacheOwnershipFixture):
    def test_library_and_binary_kinds_are_typed_and_custom_build_is_omitted(self) -> None:
        root, metadata = self.fixture()
        package = self.packages(metadata)[0]
        _array(package["targets"], "targets").extend([
            {"name": "foreign_bin", "kind": ["bin"], "src_path": str(root / "crates/kdr-linter/src/main.rs")},
            {"name": "foreign_test", "kind": ["test"], "src_path": str(root / "crates/kdr-linter/src/main.rs")},
            {"name": "foreign_build", "kind": ["custom-build"], "src_path": str(root / "crates/kdr-linter/src/main.rs")},
        ])
        tool = root / "tool"
        tool.write_bytes(b"tool")
        fake = self.fake_tool(tool)
        with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', fake):
            proof = create_selected_cache_ownership(root, root / "target", metadata, lambda: None)
        self.assertEqual({(owner.prefix, owner.kind) for owner in proof.owners},
                         {("mathjax_consumer_facts-", "binary"), ("foreign_bin-", "binary"), ("foreign_test-", "binary")})
        self.assertNotIn("foreign-", {owner.prefix for owner in proof.owners})

    def test_custom_build_namespace_collision_excludes_selected_target(self) -> None:
        root, metadata = self.fixture()
        _array(self.packages(metadata)[1]["targets"], "targets").append(
            {"name": "mathjax_consumer_facts", "kind": ["custom-build"],
             "src_path": str(root / "crates/foreign/src/lib.rs")})
        tool = root / "tool"
        tool.write_bytes(b"tool")
        fake = self.fake_tool(tool)
        with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', fake):
            proof = create_selected_cache_ownership(root, root / "target", metadata, lambda: None)
        self.assertNotIn("mathjax_consumer_facts-", {owner.prefix for owner in proof.owners})

    def test_same_package_same_class_target_namespace_is_ambiguous(self) -> None:
        root, metadata = self.fixture()
        host = self.packages(metadata)[0]
        _array(host["targets"], "targets").append(
            {"name": "mathjax_consumer_facts", "kind": ["test"],
             "src_path": str(root / "crates/kdr-linter/src/other.rs")})
        tool = root / "tool"
        tool.write_bytes(b"tool")
        with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', self.fake_tool(tool)):
            proof = create_selected_cache_ownership(root, root / "target", metadata, lambda: None)
        self.assertNotIn("mathjax_consumer_facts-", {owner.prefix for owner in proof.owners})

    def test_legal_numeric_external_example_is_inventory_only(self) -> None:
        root, metadata = self.fixture()
        package: dict[str, object] = {
            "id": "registry-clap", "name": "clap", "manifest_path": str(root / "external/Cargo.toml"),
            "targets": [{"name": "01_quick", "kind": ["example"],
                         "src_path": str(root / "external/examples/01_quick.rs")}],
        }
        _array(metadata["packages"], "packages").append(package)
        _array(_object(metadata["resolve"], "resolve")["nodes"], "nodes").append(
            {"id": "registry-clap", "deps": []})
        tool = root / "tool"
        tool.write_bytes(b"tool")
        with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', self.fake_tool(tool)):
            proof = create_selected_cache_ownership(root, root / "target", metadata, lambda: None)
        self.assertEqual({owner.prefix for owner in proof.owners}, {"mathjax_consumer_facts-"})

    def test_tool_selection_uses_owned_root_not_invoking_process_directory(self) -> None:
        root, metadata = self.fixture()
        tool = root / "tool"
        tool.write_bytes(b"tool")
        with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', side_effect=self.fake_tool(tool)) as query:
            proof = create_selected_cache_ownership(root, root / "target", metadata, lambda: None)
            proof.verify()
        self.assertTrue(query.call_args_list)
        self.assertTrue(all(call.args[3] == root for call in query.call_args_list))

    def test_binary_cache_rejects_rmeta_unknown_and_alias(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            for name in ("dep-graph.bin", "query-cache.bin", "work-products.bin", "thing.o"):
                (directory / name).write_bytes(b"cache")
            (directory / "metadata.rmeta").write_bytes(b"rmeta")
            (directory / "alias.o").symlink_to(directory / "thing.o")
            fd = os.open(directory, os.O_RDONLY)
            try:
                self.assertFalse(binary_cache_members(fd, ["dep-graph.bin", "query-cache.bin", "work-products.bin", "metadata.rmeta"]))
                self.assertFalse(binary_cache_members(fd, ["dep-graph.bin", "query-cache.bin", "work-products.bin", "alias.o"]))
                self.assertFalse(binary_cache_members(fd, ["dep-graph.bin", "query-cache.bin", "work-products.bin", "unknown.bin"]))
            finally:
                os.close(fd)

    def test_binary_cache_rejects_protected_index_flags_or_links(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            for name in ("dep-graph.bin", "query-cache.bin", "work-products.bin"):
                (directory / name).write_bytes(b"cache")
            fd = os.open(directory, os.O_RDONLY)
            original_stat = os.stat
            try:
                original = original_stat(directory / "query-cache.bin", follow_symlinks=False)
                fake = SimpleNamespace(st_mode=original.st_mode, st_nlink=2, st_flags=1)
                original_call = cast(Callable[..., object], original_stat)

                def stat_with_protected(path: str | Path, *args: object, **kwargs: object) -> object:
                    if path == "query-cache.bin" and kwargs.get("dir_fd") == fd:
                        return fake
                    return original_call(path, *args, **kwargs)
                with patch('os.stat', side_effect=stat_with_protected):
                    self.assertFalse(binary_cache_members(fd, ["dep-graph.bin", "query-cache.bin", "work-products.bin"]))
            finally:
                os.close(fd)

    def test_binary_cache_rejects_present_but_incomplete_graph(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            for name in ("dep-graph.bin", "work-products.bin"):
                (directory / name).write_bytes(b"cache")
            fd = os.open(directory, os.O_RDONLY)
            try:
                self.assertFalse(binary_cache_members(fd, ["dep-graph.bin", "work-products.bin"]))
            finally:
                os.close(fd)

    def test_binary_cache_members_accepts_full_and_graphless_residual(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            for name in ("dep-graph.bin", "query-cache.bin", "work-products.bin", "thing.o"):
                (directory / name).write_bytes(b"cache")
            fd = os.open(directory, os.O_RDONLY)
            try:
                self.assertTrue(binary_cache_members(fd, ["dep-graph.bin", "query-cache.bin", "work-products.bin", "thing.o"]))
                (directory / "dep-graph.bin").unlink()
                self.assertTrue(binary_cache_members(fd, ["query-cache.bin", "work-products.bin", "thing.o"]))
                (directory / "work-products.bin").unlink()
                self.assertFalse(binary_cache_members(fd, ["query-cache.bin", "thing.o"]))
            finally:
                os.close(fd)

    def test_alias_domain_adds_independent_runtime_without_changing_host_default(self) -> None:
        root, metadata, _runtime, tool = self.independent_runtime_fixture()
        with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', self.fake_tool(tool)):
            host = create_selected_cache_ownership(root, root / "target", metadata, lambda: None)
            alias = create_selected_cache_ownership(root, root / "target", metadata, lambda: None, library_alias=True)
            host.verify()
            alias.verify()
        self.assertEqual({owner.prefix for owner in host.owners}, {"mathjax_consumer_facts-"})
        self.assertEqual({(owner.prefix, owner.kind, owner.package_id) for owner in alias.owners},
                         {("mathjax_consumer_facts-", "binary", "kdr"), ("katana_render_runtime-", "library", "runtime")})
