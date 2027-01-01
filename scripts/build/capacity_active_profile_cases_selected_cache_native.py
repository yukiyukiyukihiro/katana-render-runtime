from __future__ import annotations
import os
from pathlib import Path
import tempfile
import subprocess
from dataclasses import replace
from cargo_capacity_guard import _selected_input_check
from cargo_capacity_guard_build_script_ownership import BuildScriptOwnership, build_script_ownership
from cargo_capacity_guard_active_profile_fixtures import (
    cargo_env, cargo_messages, identities, real_cargo, size_bytes,
)
from cargo_capacity_guard_lock import ProfileLocks, evict_artifacts
from cargo_capacity_guard_selected_cache_ownership import SelectedCacheOwnership, create_selected_cache_ownership
import capacity_active_profile_cases_selected_cache_native_fixture


class SelectedCacheNativeCases(capacity_active_profile_cases_selected_cache_native_fixture.SelectedCacheNativeFixture):
    def test_native_protected_or_unknown_alias_latest_index_refuses_all_deletion(self) -> None:
        for boundary in ("protected", "unknown-alias"):
            with self.subTest(boundary=boundary), tempfile.TemporaryDirectory() as value:
                root = Path(value).resolve()
                target, refs, metadata = self.prepared(root)
                profile = target / "debug"
                indexes = [p for p in (profile / "incremental").rglob("*")
                           if p.name in {"dep-graph.bin", "query-cache.bin"}]
                self.assertEqual(len(indexes), 4)
                selected = indexes[0]
                if boundary == "protected":
                    refs[-1] = selected
                else:
                    os.link(selected, root / "unknown-index-alias")
                old_indexes, old_refs = identities(indexes), identities(refs)
                input_check = _selected_input_check(root, metadata)
                original_orphan = build_script_ownership(root, target, metadata, input_check)
                original_cache = create_selected_cache_ownership(root, target, metadata, input_check)

                def verify(orphan: BuildScriptOwnership = original_orphan,
                           cache: SelectedCacheOwnership = original_cache) -> None:
                    orphan.verify()
                    cache.verify()

                before = size_bytes(target)
                available = sum(p.stat().st_blocks * 512 for p in indexes)
                with ProfileLocks(target, verify) as epoch:
                    code, report = evict_artifacts(
                        target, before - available, before, False, refs, epoch,
                        retained_profiles=[profile], selected_package_profiles=[profile],
                        build_script_ownership=replace(original_orphan, verify=verify),
                        selected_cache_ownership=replace(original_cache, verify=verify),
                    )
                self.assertEqual(code, 1, report)
                self.assertEqual(report["deleted_files"], 0)
                self.assertEqual(report["invalidated_profiles"], [])
                self.assertEqual(identities(indexes), old_indexes)
                self.assertEqual(identities(refs), old_refs)
                self.assertIn("insufficient closed inactive", report["error"])

    def test_native_latest_two_indexes_only_preserve_warm_skip_and_changed_source_rebuild(self) -> None:
        with tempfile.TemporaryDirectory() as value:
            root = Path(value).resolve()
            target, refs, metadata = self.prepared(root)
            profile = target / "debug"
            indexes = [p for p in (profile / "incremental").rglob("*")
                       if p.name in {"dep-graph.bin", "query-cache.bin"}]
            self.assertEqual(len(indexes), 4, "actual library and binary index pairs required")
            held = [p for p in profile.rglob("*") if p.is_file() and p not in indexes
                    and (p.suffix in {".o", ".rmeta", ".rlib", ".d"}
                         or p.name in {"work-products.bin", "mathjax_consumer_facts"}
                         or p.is_relative_to(profile / ".fingerprint"))]
            old_held, old_refs = identities(held), identities(refs)
            input_check = _selected_input_check(root, metadata)
            original_orphan = build_script_ownership(root, target, metadata, input_check)
            original_cache = create_selected_cache_ownership(root, target, metadata, input_check)

            def verify() -> None:
                original_orphan.verify()
                original_cache.verify()

            orphan = replace(original_orphan, verify=verify)
            cache = replace(original_cache, verify=verify)
            before = size_bytes(target)
            available = sum(p.stat().st_blocks * 512 for p in indexes)
            with ProfileLocks(target, verify) as epoch:
                code, preview = evict_artifacts(target, before - available, before, True, refs, epoch,
                                                retained_profiles=[profile], selected_package_profiles=[profile],
                                                build_script_ownership=orphan, selected_cache_ownership=cache)
                self.assertEqual(code, 0, preview)
                self.assertEqual(set(preview["candidate_paths"]), {str(p.relative_to(target)) for p in indexes})
                self.assertEqual(preview["deleted_files"], 0)
                code, report = evict_artifacts(target, before - available, before, False, refs, epoch,
                                               retained_profiles=[profile], selected_package_profiles=[profile],
                                               build_script_ownership=orphan, selected_cache_ownership=cache)
                self.assertEqual(code, 0, report)
                self.assertEqual(report["deleted_files"], 4)
                self.assertEqual(report["invalidated_profiles"], [])
            self.assertTrue(all(not p.exists() for p in indexes))
            self.assertEqual(identities(held), old_held)
            self.assertEqual(identities(refs), old_refs)
            self.assertEqual(before - size_bytes(target), available)
            build = ["build", "--offline", "--locked", "-p", "kdr-linter", "--bin", "mathjax_consumer_facts",
                     "--message-format=json"]
            warm = [r for r in cargo_messages(real_cargo(root, build, cargo_env(target)))
                    if r.get("reason") == "compiler-artifact"]
            self.assertTrue(warm)
            self.assertTrue(all(r["fresh"] is True for r in warm), warm)
            # Cargoのfreshな出力配置でinodeだけが変わる場合も、成果物の内容は維持する。
            self.assertEqual([(r[0], r[1], r[3], r[4]) for r in identities(held)],
                             [(r[0], r[1], r[3], r[4]) for r in old_held])
            self.assertEqual([(r[0], r[1], r[3], r[4]) for r in identities(refs)],
                             [(r[0], r[1], r[3], r[4]) for r in old_refs])
            (root / "crates/kdr-linter/src/lib.rs").write_text('pub fn value() -> u32 { 9 }\n')
            with self.assertRaisesRegex(RuntimeError, "source inputs changed"):
                cache.verify()
            rebuilt = [r for r in cargo_messages(real_cargo(root, build, cargo_env(target)))
                       if r.get("reason") == "compiler-artifact"]
            self.assertTrue(any(r["fresh"] is False for r in rebuilt), rebuilt)
            executed = subprocess.run([str(profile / "mathjax_consumer_facts")], cwd=root,
                                      text=True, capture_output=True, check=False, timeout=10)
            self.assertEqual((executed.returncode, executed.stdout.strip()), (0, "9"))
