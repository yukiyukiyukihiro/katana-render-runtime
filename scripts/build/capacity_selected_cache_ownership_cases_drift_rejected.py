from __future__ import annotations
import os
from pathlib import Path
import stat
import subprocess
import tempfile
from unittest.mock import patch
from cargo_capacity_guard import _array, _object
from cargo_capacity_guard_selected_cache_ownership import (
    _tool_pin,
    create_selected_cache_ownership,
)
import capacity_selected_cache_ownership_cases_selected_cache_ownership_fixture


class DriftRejectedCases(capacity_selected_cache_ownership_cases_selected_cache_ownership_fixture.SelectedCacheOwnershipFixture):
    def test_owner_is_typed_and_pins_manifest_and_source(self) -> None:
        root, metadata = self.fixture()
        tool = root / "tool"
        tool.write_bytes(b"tool")
        fake = self.fake_tool(tool)
        with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', fake):
            proof = create_selected_cache_ownership(root, root / "target", metadata, lambda: None)
            self.assertEqual([(owner.prefix, owner.kind, owner.package_id) for owner in proof.owners], [("mathjax_consumer_facts-", "binary", "kdr")])
            proof.verify()

    def test_ambiguous_namespace_is_omitted_and_unknown_kind_fails(self) -> None:
        root, metadata = self.fixture()
        _array(self.packages(metadata)[0]["targets"], "targets").append({"name": "foreign", "kind": ["bin"], "src_path": str(root / "crates/kdr-linter/src/main.rs")})
        tool = root / "tool"
        tool.write_bytes(b"tool")
        fake = self.fake_tool(tool)
        with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', fake):
            proof = create_selected_cache_ownership(root, root / "target", metadata, lambda: None)
        self.assertEqual([(owner.prefix, owner.package_id) for owner in proof.owners], [("mathjax_consumer_facts-", "kdr")])
        _object(_array(self.packages(metadata)[1]["targets"], "targets")[0], "target")["kind"] = ["mystery"]
        with self.assertRaisesRegex(RuntimeError, "unknown"):
            create_selected_cache_ownership(root, root / "target", metadata, lambda: None)

    def test_source_or_environment_drift_is_rejected(self) -> None:
        root, metadata = self.fixture()
        tool = root / "tool"
        tool.write_bytes(b"tool")
        fake = self.fake_tool(tool)
        with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', fake):
            proof = create_selected_cache_ownership(root, root / "target", metadata, lambda: None)
        (root / "crates/kdr-linter/src/main.rs").write_text("fn main() { changed(); }\n")
        with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', fake):
            with self.assertRaisesRegex(RuntimeError, "source"):
                proof.verify()

    def test_manifest_drift_is_rejected(self) -> None:
        root, metadata = self.fixture()
        tool = root / "tool"
        tool.write_bytes(b"tool")
        fake = self.fake_tool(tool)
        with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', fake):
            proof = create_selected_cache_ownership(root, root / "target", metadata, lambda: None)
            (root / "crates/kdr-linter/Cargo.toml").write_text("[package]\nname='changed'\n")
            with self.assertRaisesRegex(RuntimeError, "source"):
                proof.verify()

    def test_environment_drift_is_rejected_independently(self) -> None:
        root, metadata = self.fixture()
        tool = root / "tool"
        tool.write_bytes(b"tool")
        fake = self.fake_tool(tool)
        with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', fake):
            proof = create_selected_cache_ownership(root, root / "target", metadata, lambda: None)
            with patch.dict(os.environ, {"KRR_SELECTED_CACHE_TEST_DRIFT": "1"}):
                with self.assertRaisesRegex(RuntimeError, "environment"):
                    proof.verify()

    def test_tool_executable_drift_is_rejected_independently(self) -> None:
        root, metadata = self.fixture()
        tool = root / "tool"
        tool.write_bytes(b"tool")
        fake = self.fake_tool(tool)
        with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', fake):
            proof = create_selected_cache_ownership(root, root / "target", metadata, lambda: None)
            tool.write_bytes(b"changed executable")
            with self.assertRaisesRegex(RuntimeError, "tool"):
                proof.verify()

    def test_tool_version_drift_is_rejected_independently(self) -> None:
        root, metadata = self.fixture()
        tool = root / "tool"
        tool.write_bytes(b"tool")
        initial = self.fake_tool(tool)
        with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', initial):
            proof = create_selected_cache_ownership(root, root / "target", metadata, lambda: None)
        changed = self.fake_tool(tool, "tool 1.98.0")
        with patch('cargo_capacity_guard_selected_cache_binary._tool_pin', changed):
            with self.assertRaisesRegex(RuntimeError, "version"):
                proof.verify()

    def test_tool_pin_preserves_symlink_invocation_and_detects_retarget(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            first = directory / "cargo-real-a"
            second = directory / "cargo-real-b"
            for path, body in ((first, "cargo 1.97.1\n"), (second, "cargo 1.97.1\nchanged\n")):
                path.write_text(f"#!/bin/sh\nprintf '%s' '{body}'\n")
                path.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
            alias = directory / "cargo"
            alias.symlink_to(first.name)
            pinned = _tool_pin(str(alias), ("-Vv",), "cargo")
            self.assertEqual(pinned[0], alias)
            self.assertEqual(pinned[1].path, first.resolve())
            alias.unlink()
            alias.symlink_to(second.name)
            retargeted = _tool_pin(str(alias), ("-Vv",), "cargo")
            self.assertNotEqual(pinned, retargeted)
            self.assertEqual(retargeted[1].path, second.resolve())

    def test_tool_pin_rejects_timeout_oserror_and_stderr_only_version(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            tool = Path(temporary) / "rustc"
            tool.write_text("tool")
            with patch('subprocess.run',
                       side_effect=subprocess.TimeoutExpired("rustc", 10)):
                with self.assertRaisesRegex(RuntimeError, "unavailable"):
                    _tool_pin(str(tool), ("-vV",), "rustc")
            with patch('subprocess.run',
                       side_effect=OSError("exec failed")):
                with self.assertRaisesRegex(RuntimeError, "unavailable"):
                    _tool_pin(str(tool), ("-vV",), "rustc")
            result = subprocess.CompletedProcess([str(tool)], 0, stdout="", stderr="rustc 1.97.1")
            with patch('subprocess.run', return_value=result):
                with self.assertRaisesRegex(RuntimeError, "unexpected identity"):
                    _tool_pin(str(tool), ("-vV",), "rustc")

    def test_duplicate_package_and_resolve_metadata_fail_closed(self) -> None:
        root, metadata = self.fixture()
        packages = self.packages(metadata)
        packages.append(dict(packages[1]))
        metadata["packages"] = packages
        with self.assertRaisesRegex(RuntimeError, "duplicate"):
            create_selected_cache_ownership(root, root / "target", metadata, lambda: None)
        root, metadata = self.fixture()
        resolve = _object(metadata["resolve"], "resolve")
        nodes = _array(resolve["nodes"], "nodes")
        nodes.append(dict(_object(nodes[1], "node")))
        with self.assertRaisesRegex(RuntimeError, "duplicate"):
            create_selected_cache_ownership(root, root / "target", metadata, lambda: None)
