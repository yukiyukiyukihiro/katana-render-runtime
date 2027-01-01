from __future__ import annotations
import argparse
import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from collections.abc import Sequence
from cargo_capacity_guard import (
    run as run_guard,
)
from cargo_capacity_guard_lock import (
    EvictionReport,
    ProfileLocks,
    evict_artifacts,
)
from cargo_capacity_guard_build_script_ownership import BuildScriptOwnership
from cargo_capacity_guard_selected_cache_ownership import SelectedCacheOwnership
import capacity_guard_cases_metadata_leaf_fixture


class VerifiedBuildCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    @unittest.skipIf(os.name == "nt", "POSIX rustc session lock fixture")
    def test_verified_build_metadata_alone_authorizes_scoped_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target, profile, _fp, _artifact, old, _latest, working = self.retained_incremental_fixture(directory)
            release = target / "release"
            (release / "deps").mkdir(parents=True)
            (release / ".fingerprint/release-fixture-1111111111111111").mkdir(parents=True)
            (release / "deps/librelease-fixture-1111111111111111.rlib").write_bytes(b"other profile")
            available_files = [*old.iterdir(), working / "dep-graph.part.bin"]
            available = sum(path.stat().st_blocks * 512 for path in available_files)
            current = self.measured_size(target)
            baseline = max(1, current - available + 1)
            self.assertLess(baseline * 2, current)
            state = root / "state.json"
            state.write_text(json.dumps({
                "baseline_bytes": baseline, "factor": 2.0,
                "metric": "unique-inode-allocated-bytes", "metric_version": 1,
                "target": str(target),
            }))
            state_before = state.read_bytes()
            args = argparse.Namespace(
                target=str(target), target_dir=None, state=str(state), factor=2.0,
                dry_run=True, print_json=True, protected_ref=[],
                retain_profile=[str(release)], retain_build_profile="debug",
                coverage_domain=None, expected_state_sha256=None, command=["cargo", "build"],
            )

            def resolve_with_metadata(
                selected_root: Path, value: str | None = None,
                incremental_prefixes: list[str] | None = None,
                inactive_prefixes: list[str] | None = None,
                build_metadata: dict[str, object] | None = None,
            ) -> Path:
                if build_metadata is not None:
                    build_metadata.update({"target_directory": str(target), "build_directory": str(target)})
                if incremental_prefixes is not None:
                    incremental_prefixes.append("fixture-")
                return target

            authorized: list[tuple[Path, ...]] = []
            real_evict = evict_artifacts

            def record_authorization(
                selected_target: Path, threshold: int, current_bytes: int, dry_run: bool,
                protected_refs: Sequence[str | Path] = (), epoch: ProfileLocks | None = None,
                *, incremental_prefixes: Sequence[str] = (),
                inactive_prefixes: Sequence[str] = (),
                retained_profiles: Sequence[str | Path] = (),
                auxiliary_only_profiles: Sequence[str | Path] = (),
                unselected_incremental_prefixes: Sequence[str] = (),
                selected_package_profiles: Sequence[str | Path] = (),
                build_script_ownership: BuildScriptOwnership | None = None,
                selected_cache_ownership: SelectedCacheOwnership | None = None,
            ) -> tuple[int, EvictionReport]:
                self.assertIsNone(build_script_ownership)
                self.assertIsNone(selected_cache_ownership)
                authorized.append(tuple(Path(path) for path in auxiliary_only_profiles))
                return real_evict(
                    selected_target, threshold, current_bytes, dry_run, protected_refs, epoch,
                    incremental_prefixes=incremental_prefixes, inactive_prefixes=inactive_prefixes,
                    retained_profiles=retained_profiles, auxiliary_only_profiles=auxiliary_only_profiles,
                    unselected_incremental_prefixes=unselected_incremental_prefixes,
                    selected_package_profiles=selected_package_profiles,
                )

            output = io.StringIO()
            environment = os.environ.copy()
            environment.pop("CARGO_CAPACITY_PROTECTED_REFS", None)
            environment.pop("CARGO_CAPACITY_FACTOR", None)
            with patch('capacity_values._root', return_value=root), \
                    patch('capacity_target.resolve_target', side_effect=resolve_with_metadata), \
                    patch('cargo_capacity_guard_lock.busy_processes', return_value=[]), \
                    patch('cargo_capacity_guard_lock.evict_artifacts', side_effect=record_authorization), \
                    patch.dict(os.environ, environment, clear=True), \
                    contextlib.redirect_stdout(output):
                result = run_guard(args)
            report = json.loads(output.getvalue())
            self.assertEqual(result, 0, report)
            self.assertEqual(authorized, [(profile,)])
            self.assertEqual(state.read_bytes(), state_before)
            self.assertEqual(report["metric"], "unique-inode-allocated-bytes")
            self.assertEqual(report["metric_version"], 1)
            self.assertEqual(report["factor"], 2.0)
            self.assertEqual(report["threshold_bytes"], baseline * 2)
            self.assertEqual(report["finite_cleanup"]["invalidated_profiles"], [])
            self.assertTrue(report["finite_cleanup"]["candidate_paths"])
            self.assertTrue(all(path.startswith("debug/incremental/fixture-owner-123456/")
                                for path in report["finite_cleanup"]["candidate_paths"]))
            self.assertTrue((release / "deps/librelease-fixture-1111111111111111.rlib").exists())

    @unittest.skipIf(os.name == "nt", "POSIX rustc session lock fixture")
    def test_retained_profile_removes_only_closed_old_and_stale_working_sessions(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, profile, fp, artifact, old, latest, working = self.retained_incremental_fixture(directory)
            build = profile / "build/fixture/out/product.o"
            example = profile / "examples/fixture-example-1234567890abcdef"
            old_files = sorted(path for path in old.iterdir())
            working_file = working / "dep-graph.part.bin"
            candidate_files = [*old_files, working_file]
            available = sum(path.stat().st_blocks * 512 for path in candidate_files)
            fingerprint_before = self.file_tree_bytes(profile / ".fingerprint")
            preserved_before = {path: path.read_bytes() for path in (artifact, build, example)}
            current_bytes = available + 1
            code, preview = self.retained_incremental_evict(target, current_bytes, 1, dry_run=True)
            expected = {str(path.relative_to(target)) for path in candidate_files}
            self.assertEqual(code, 0, preview)
            self.assertEqual(set(preview["candidate_paths"]), expected)
            self.assertEqual(preview["invalidated_profiles"], [])
            self.assertTrue(all(path.exists() for path in [*candidate_files, artifact, build]))
            self.assertEqual(self.file_tree_bytes(profile / ".fingerprint"), fingerprint_before)

            code, report = self.retained_incremental_evict(target, current_bytes, 1)
            self.assertEqual(code, 0, report)
            self.assertEqual(report["deleted_files"], len(candidate_files))
            self.assertEqual(report.get("removed_incremental_sessions"), 2)
            self.assertEqual(report["invalidated_profiles"], [])
            self.assertFalse(old.exists())
            self.assertFalse(working.exists())
            self.assertTrue(latest.exists())
            self.assertTrue((latest.parent / f"s-{latest.name.split('-')[1]}-{latest.name.split('-')[2]}.lock").exists())
            self.assertTrue(all(path.read_bytes() == value for path, value in preserved_before.items()))
            self.assertEqual(self.file_tree_bytes(profile / ".fingerprint"), fingerprint_before)
