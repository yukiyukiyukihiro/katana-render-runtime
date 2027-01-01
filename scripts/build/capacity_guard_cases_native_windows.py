from __future__ import annotations
import argparse
import hashlib
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
from unittest.mock import patch
from pathlib import Path
from cargo_capacity_guard import (
    validate_build_executable,
    resolve_target,
    run as run_guard,
)
from cargo_capacity_guard_lock import (
    GuardLock,
)
from capacity_guard_cases_support import windows_lock_fixture
import capacity_guard_cases_metadata_leaf_fixture


class NativeWindowsCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    def test_library_alias_caller_is_exact_and_does_not_mutate_the_argv(self) -> None:
        from cargo_capacity_guard import library_alias_cargo_command
        build = ["cargo", "build", "-p", "katana-render-runtime-cli"]
        for prefix in ([], ["rtk"], ["/absolute/rtk", "proxy"]):
            words = prefix + build
            original = words.copy()
            self.assertEqual(library_alias_cargo_command(words), "cargo")
            self.assertEqual(words, original)
        for words in ([], ["fake", *build[1:]], build + ["--release"],
                      ["cargo", "clean", "-p", "katana-render-runtime-cli"],
                      ["cargo", "build", "-p", "kdr-linter"], ["rtk", "proxy", "proxy", *build]):
            with self.subTest(words=words), self.assertRaisesRegex(RuntimeError, "caller"):
                library_alias_cargo_command(words)

    def test_build_executable_explicit_child_environment_overrides_parent_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            parent = root / "parent-bin"
            child = root / "toolchain-bin"
            parent.mkdir()
            child.mkdir()
            for path in (parent / "cargo", child / "cargo"):
                path.write_text("#!/usr/bin/false\n")
                path.chmod(0o700)
            command = [str(child / "cargo"), "build", "-p", "katana-render-runtime-cli"]
            with patch.dict(os.environ, {"PATH": str(parent)}, clear=True):
                validate_build_executable(root, command, {"PATH": str(child)})
                with self.assertRaisesRegex(RuntimeError, "differs from metadata"):
                    validate_build_executable(root, command)
                with self.assertRaisesRegex(RuntimeError, "differs from metadata"):
                    validate_build_executable(root, command, {"PATH": str(parent)})

    def test_native_disabled_preserves_child_arguments_environment_exit_and_state(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "target"
            target.mkdir()
            state = root / "state.json"
            state.write_text(json.dumps({"metric": "unique-inode-allocated-bytes", "metric_version": 1,
                                         "baseline_bytes": 1, "factor": 2, "target": str(target)}))
            before = state.read_bytes()
            args = argparse.Namespace(target=str(target), target_dir=None, state=str(state), factor=2.0,
                                      dry_run=False, print_json=False, command=["cargo", "--version"])
            environment = {"PATH": "unchanged", "HOME": str(root), "CUSTOM_DISABLED": "preserved"}
            with patch.dict(os.environ, environment, clear=True), \
                    patch.dict(sys.modules, {"cargo_capacity_guard_native_cli_observation": None}), \
                    patch('capacity_values._root', return_value=root), \
                    patch('subprocess.run', return_value=subprocess.CompletedProcess(args.command, 17)) as child, \
                    contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(run_guard(args), 17)
            child.assert_called_once_with(args.command, cwd=root, env=environment, check=False)
            self.assertEqual(state.read_bytes(), before)
            self.assertFalse((root / "tmp/observation.json").exists())

    def test_opt_in_metadata_queries_keep_fixed_deadline_and_fail_before_build(self) -> None:
        for configured in (None, "target"):
            with self.subTest(configured=configured), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                (root / "Cargo.toml").write_text("metadata query fixture")
                target = root / "target"
                target.mkdir()
                value = None if configured is None else str(target)
                with patch('subprocess.run', side_effect=subprocess.TimeoutExpired("cargo metadata", 120)) as query:
                    with self.assertRaisesRegex(RuntimeError, "metadata deadline exceeded"):
                        resolve_target(root, value, metadata_timeout=120)
                query.assert_called_once()
                self.assertEqual(query.call_args.kwargs["timeout"], 120)
                self.assertEqual(query.call_args.args[0][1], "metadata")

    def test_native_invalid_request_rejects_before_any_cargo_probe(self) -> None:
        for variation in ("missing-path", "missing-sha", "unknown-fields", "old-schema", "duplicate-json", "invalid-utf8"):
            with self.subTest(variation=variation), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                request = root / "tmp" / ("a" * 64) / "request.json"
                request.parent.mkdir(parents=True)
                raw = {"unknown-fields": b'{"schema":"krr-native-cli-guard-request-v1","unknown":1}',
                       "old-schema": b'{"schema":"krr-native-cargo-observer-request-v2"}',
                       "duplicate-json": b'{"schema":"x","schema":"x"}', "invalid-utf8": b"\xff"}.get(variation, b"{}")
                request.write_bytes(raw)
                environment = {"KRR_NATIVE_CLI_GUARD_REQUEST": str(request),
                               "KRR_NATIVE_CLI_GUARD_REQUEST_SHA256": hashlib.sha256(raw).hexdigest()}
                if variation == "missing-path":
                    environment.pop("KRR_NATIVE_CLI_GUARD_REQUEST")
                if variation == "missing-sha":
                    environment.pop("KRR_NATIVE_CLI_GUARD_REQUEST_SHA256")
                args = argparse.Namespace(command=["cargo", "build", "-p", "katana-render-runtime-cli"])
                with patch.dict(os.environ, environment, clear=True), \
                        patch('capacity_values._root', return_value=root), \
                        patch('subprocess.run') as child:
                    with self.assertRaises(RuntimeError):
                        run_guard(args)
                child.assert_not_called()

    def test_windows_guard_lock_preserves_native_modes_and_fd_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            lock = GuardLock(Path(directory) / "guard.lock")
            events: list[tuple[int, int, int]] = []
            with windows_lock_fixture(events) as (_, handles, descriptors):
                with lock as entered:
                    self.assertIs(entered, lock)
                    self.assertFalse(handles[0].closed)
                    os.fstat(descriptors[0])
                self.assertEqual(events, [(descriptors[0], 1, 1), (descriptors[0], 3, 1)])
                self.assertTrue(handles[0].closed)
                self.assertIsNone(lock.handle)
                with self.assertRaises(OSError):
                    os.fstat(descriptors[0])

    def test_windows_guard_lock_rejects_invalid_api_and_closes_fd(self) -> None:
        for field, value in (("LK_LOCK", True), ("LK_NBLCK", "2"), ("LK_UNLCK", None), ("locking", object())):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as directory:
                lock = GuardLock(Path(directory) / "guard.lock")
                events: list[tuple[int, int, int]] = []
                with windows_lock_fixture(events) as (module, handles, descriptors), patch.object(module, field, value):
                    with self.assertRaisesRegex(RuntimeError, "file-lock API is unavailable"):
                        with lock:
                            self.fail("invalid Windows API admitted guard work")
                    self.assertFalse(events)
                    self.assertTrue(handles[0].closed)
                    self.assertIsNone(lock.handle)
                    with self.assertRaises(OSError):
                        os.fstat(descriptors[0])

    def test_windows_guard_lock_closes_fd_when_native_acquire_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            lock = GuardLock(Path(directory) / "guard.lock")
            events: list[tuple[int, int, int]] = []
            failure = OSError("native acquire failed")
            with windows_lock_fixture(events, failure) as (_, handles, descriptors):
                with self.assertRaises(OSError) as rejected:
                    with lock:
                        self.fail("failed native acquisition admitted guard work")
                self.assertIs(rejected.exception, failure)
                self.assertEqual(events, [(descriptors[0], 1, 1)])
                self.assertTrue(handles[0].closed)
                self.assertIsNone(lock.handle)
                with self.assertRaises(OSError):
                    os.fstat(descriptors[0])
