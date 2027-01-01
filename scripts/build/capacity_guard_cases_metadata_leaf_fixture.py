from __future__ import annotations
import argparse
import contextlib
import io
import json
import os
import subprocess
import tempfile
from unittest.mock import patch
from pathlib import Path
from collections.abc import Callable
from cargo_capacity_guard import (
    JsonObject,
    selected_package_incremental_prefixes,
    _selected_input_check,
    run as run_guard,
)
from cargo_capacity_guard_lock import (
    EvictionReport,
    ProfileLocks,
    evict_artifacts,
)
from cargo_capacity_guard_build_script_ownership import BuildScriptOwnership
from cargo_capacity_guard_selected_cache_ownership import SelectedCacheOwnership
import capacity_guard_cases_incremental_retained_fixture


class MetadataLeafFixture(capacity_guard_cases_incremental_retained_fixture.IncrementalRetainedFixture):
    def _guard_ownership_capture_case(self, protected: bool, captures: int) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            full = self.selected_metadata(root)
            target = root / "target"
            profile = target / "debug"
            profile.mkdir(parents=True)
            reference = profile / "consumer.bin"
            reference.write_bytes(b"protected consumer" * 1024)
            state = root / "state.json"
            state.write_text(json.dumps({"metric": "unique-inode-allocated-bytes", "metric_version": 1,
                                         "baseline_bytes": 1, "target": str(target), "factor": 2}))
            state_before, reference_before = state.read_bytes(), reference.read_bytes()
            events: list[str] = []
            def check() -> None:
                events.append("input-verify")
            proof = BuildScriptOwnership(root, target, profile, (), check)
            def select(selected_root: Path, selected_target: Path, command: list[str], metadata: JsonObject,
                       capture: Callable[[BuildScriptOwnership], None] | None = None,
                       cache_capture: Callable[[SelectedCacheOwnership], None] | None = None,
                       ) -> tuple[list[str], Callable[[], None] | None]:
                self.assertEqual((selected_root, selected_target), (root, target))
                self.assertEqual(capture is not None, protected)
                self.assertEqual(cache_capture is not None, protected)
                for _ in range(captures):
                    if capture is None:
                        raise AssertionError("proof capture unavailable")
                    capture(proof)
                return [], proof.verify if captures else None
            def evict(*arguments: object, **keywords: object) -> tuple[int, dict[str, object]]:
                epoch = arguments[5]
                self.assertIsInstance(epoch, ProfileLocks)
                if not isinstance(epoch, ProfileLocks):
                    raise AssertionError("native lock epoch unavailable")
                self.assertTrue(epoch.handles)
                self.assertTrue(all(not handle.closed for handle in epoch.handles))
                self.assertIs(keywords["build_script_ownership"], proof if captures else None)
                self.assertIs(epoch.input_check, proof.verify if captures else None)
                self.assertEqual(keywords["selected_package_profiles"], (profile,) if captures else ())
                events.append("eviction-enter")
                epoch.verify()
                events.append("eviction-return")
                return 0, {"scope": "pure caller unit; no eviction performed"}
            args = argparse.Namespace(target=str(target), target_dir=None, state=str(state), factor=2.0,
                                      dry_run=True, print_json=True, retain_build_profile="debug", retain_profile=[],
                                      protected_ref=[str(reference)] if protected else [],
                                      command=["cargo", "build", "--locked", "-p", "kdr-linter", "--bin", "mathjax_consumer_facts"])
            result = subprocess.CompletedProcess(args.command, 0, json.dumps(full), "")
            test_environment = os.environ.copy()
            test_environment.pop("CARGO_CAPACITY_PROTECTED_REFS", None)
            with patch('capacity_values._root', return_value=root), \
                    patch('subprocess.run', return_value=result), \
                    patch('capacity_build_profile.current_build_profiles', return_value=(profile,)), \
                    patch('capacity_cleanup_policy.selected_package_cleanup', side_effect=select), \
                    patch('cargo_capacity_guard_lock.busy_processes', return_value=[]), \
                    patch('cargo_capacity_guard_lock.evict_artifacts', side_effect=evict) as eviction, \
                    patch.dict(os.environ, test_environment, clear=True), \
                    contextlib.redirect_stdout(io.StringIO()):
                if captures > 1:
                    with self.assertRaisesRegex(RuntimeError, "capture is ambiguous"):
                        run_guard(args)
                    eviction.assert_not_called()
                    self.assertFalse((root / "tmp/.cargo-capacity-guard.lock").exists())
                else:
                    self.assertEqual(run_guard(args), 0)
                    eviction.assert_called_once()
            self.assertEqual(state.read_bytes(), state_before)
            self.assertEqual(reference.read_bytes(), reference_before)
            self.assertEqual(events, ["eviction-enter", "input-verify", "eviction-return", "input-verify"] if captures == 1
                             else [] if captures > 1 else ["eviction-enter", "eviction-return"])

    def metadata_leaf_fixture(self, directory: str) -> tuple[Path, Path, list[Path], list[Path]]:
        target, profile, _fp, artifact, old, latest, _working = self.retained_incremental_fixture(directory)
        owner = old.parent.with_name("unselected-0000000000001")
        old.parent.rename(owner)
        sessions = [owner / old.name, owner / latest.name]
        for index, session in enumerate(sessions):
            metadata = session / "metadata.rmeta"
            metadata.write_bytes(b"published metadata" * 1024)
            os.link(metadata, profile / "deps" / f"libunselected-{index:016x}.rmeta")
        root = Path(directory).resolve()
        selected = owner.with_name("mathjax_consumer_facts-0000000000002")
        selected.mkdir()
        for session in sessions:
            copy = selected / session.name
            copy.mkdir()
            for path in session.iterdir():
                (copy / path.name).write_bytes(path.read_bytes())
        protected = [target / "debug/app", artifact, profile / "examples/fixture-example-1234567890abcdef"]
        for index in range(34):
            copy = root / "frozen" / str(index)
            copy.parent.mkdir(exist_ok=True)
            copy.write_bytes(f"protected copy {index}".encode())
            protected.append(copy)
        return root, target, sessions, protected

    def metadata_leaf_evict(
        self, root: Path, target: Path, protected: list[Path], needed: int, dry_run: bool = False,
    ) -> tuple[int, EvictionReport]:
        metadata = self.selected_metadata(root)
        with ProfileLocks(target, _selected_input_check(root, metadata)) as epoch:
            current = self.measured_size(target)
            return evict_artifacts(
                target, current - needed, current, dry_run, protected, epoch,
                retained_profiles=[target / "debug"], selected_package_profiles=[target / "debug"],
                unselected_incremental_prefixes=selected_package_incremental_prefixes(root, metadata),
            )
