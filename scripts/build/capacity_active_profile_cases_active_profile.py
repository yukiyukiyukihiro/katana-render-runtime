from __future__ import annotations
import os
from pathlib import Path
import tempfile
from cargo_capacity_guard import workspace_incremental_prefixes
from cargo_capacity_guard_active_profile_fixtures import (
    active_files, fixture, guard_call, identities, protect_outputs, size_bytes,
)
from cargo_capacity_guard_lock import ProfileLocks, evict_artifacts, retained_profile_paths
import capacity_active_profile_cases_active_profile_fixture


class ActiveProfileCases(capacity_active_profile_cases_active_profile_fixture.ActiveProfileFixture):
    def test_real_workspace_inactive_closure_keeps_active_profiles_and_15_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target, inactive, active, _, prefixes, _ = fixture(root)
            self.assertEqual(prefixes, ["consumer-", "helper-"])
            unmodified_warm_delta = self.assert_warm_release(root, active, "no-eviction-control")
            refs = protect_outputs(root, [inactive, active[1]])
            old_refs = identities(refs)
            artifact, links = self.real_workspace_closure(inactive)
            with ProfileLocks(target) as epoch:
                old_active = identities(active_files(active))
                before = size_bytes(target)
                baseline = (before - 2) // 2
                code, report = evict_artifacts(target, baseline * 2, before, False, refs, epoch,
                                               incremental_prefixes=["consumer-"],
                                               inactive_prefixes=prefixes, retained_profiles=active)
                self.assertEqual(code, 0, report)
                self.assertEqual(identities(active_files(active)), old_active)
            self.assertFalse(artifact.exists())
            self.assertTrue(all(not p.exists() for p in links))
            self.assertTrue(any("/incremental/helper-" in p for p in report["candidate_paths"]))
            self.assertTrue(all(p.startswith("inactive/debug/") for p in report["candidate_paths"]))
            self.assertLessEqual(size_bytes(target), baseline * 2)
            self.assertEqual(identities(refs), old_refs)
            warm_delta = self.assert_warm_release(root, active, "after-inactive-eviction")
            self.assertEqual(warm_delta, unmodified_warm_delta)
            self.assertEqual(identities(refs), old_refs)

    def test_real_retained_floor_above_fixed_threshold_blocks_child_without_cleanup(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target, inactive, active, baseline, _, _ = fixture(root)
            refs = protect_outputs(root, [inactive, active[1]])
            retained = [*active, inactive]
            # ファイルシステムのブロック丸めに左右されず、保持出力だけで上限を超える。
            with (inactive / "retained-floor.bin").open("xb") as retained_floor:
                retained_floor.write(os.urandom(baseline * 2 + 4096))
                retained_floor.flush()
                os.fsync(retained_floor.fileno())
            old = identities([*active_files(retained), *refs])
            self.assertGreater(size_bytes(target), baseline * 2)
            sentinel = root / "child-ran"
            code, report, state = guard_call(root, target, retained, refs, baseline, sentinel)
            self.assertEqual(code, 1, report)
            self.assertFalse(sentinel.exists())
            self.assertEqual(report["threshold_bytes"], baseline * 2)
            self.assertEqual(report["current_bytes"], report["post_clean_bytes"])
            self.assertEqual(report["finite_cleanup"]["deleted_files"], 0)
            self.assertIn("insufficient closed inactive", report["finite_cleanup"]["error"])
            self.assertEqual(identities([*active_files(retained), *refs]), old)
            self.assertEqual(state["baseline_bytes"], baseline)
            below_baseline = size_bytes(target)
            code, report, _ = guard_call(root, target, retained, refs, below_baseline, sentinel)
            self.assertEqual(code, 0, report)
            self.assertEqual(report["cleanup_status"], "not-needed")
            self.assertEqual(report["actual_removed_bytes"], 0)
            self.assertTrue(sentinel.exists())

    def test_real_active_cross_alias_and_unknown_alias_are_retained(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target, inactive, active, _, prefixes, _ = fixture(root)
            refs = protect_outputs(root, [inactive, active[1]])
            deps = list((inactive / "deps").glob("*.d"))
            self.assertGreaterEqual(len(deps), 2)
            active_alias = active[1] / "deps" / deps[0].name
            self.assertFalse(active_alias.exists())
            unknown_alias = root / "unmanaged-link"
            os.link(deps[0], active_alias)
            os.link(deps[1], unknown_alias)
            os.utime(deps[0], ns=(1, 1))
            os.utime(deps[1], ns=(2, 2))
            old = identities([*deps, active_alias, unknown_alias, *refs])
            with ProfileLocks(target) as epoch:
                old_active = identities(active_files(active))
                before = size_bytes(target)
                code, report = evict_artifacts(target, before - 1, before, False, refs, epoch,
                                               inactive_prefixes=prefixes, retained_profiles=active)
                self.assertEqual(code, 0, report)
                self.assertEqual(identities(active_files(active)), old_active)
            self.assertGreater(report["deleted_files"], 0)
            self.assertGreaterEqual(report["retained_unknown_alias_inodes"], 1)
            self.assertGreaterEqual(report["retained_active_closures"], 1)
            self.assertEqual(identities([*deps, active_alias, unknown_alias, *refs]), old)

    def test_metadata_scope_and_retained_path_validation_are_bounded(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target, _, active, _, prefixes, meta = fixture(root)
            outsider = dict(meta["packages"][0], id="outside", manifest_path=str(root.parent / "outside/Cargo.toml"))
            outsider["targets"] = [{"name": "not_owned", "kind": ["lib"]}]
            supplied = dict(meta, packages=[*meta["packages"], outsider],
                            workspace_members=[*meta["workspace_members"], "outside"])
            self.assertEqual(workspace_incremental_prefixes(root, supplied), prefixes)
            bad = ["relative/release", str(root / "release"), str(target / "active/build/../release")]
            old = identities(active_files(active))
            for value in bad:
                with self.subTest(value=value), self.assertRaises(RuntimeError):
                    retained_profile_paths(target, [value])
            (target / "alias").symlink_to(active[0].parent, target_is_directory=True)
            with self.assertRaisesRegex(RuntimeError, "kind or device boundary"):
                retained_profile_paths(target, [str(target / "alias/release")])
            self.assertEqual(identities(active_files(active)), old)
