from __future__ import annotations
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from cargo_capacity_guard import (
    record_cleanup_result,
)
from cargo_capacity_guard_lock import (
    ProfileLocks,
    _metadata_at,
    evict_artifacts,
)
import capacity_guard_cases_metadata_leaf_fixture


class IncrementalProtectedCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    @unittest.skipIf(os.name == 'nt', 'POSIX native no-follow eviction fixture')
    def test_incremental_protected_and_outside_alias_cache_are_retained(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _, _, _, cache, obj = self.incremental_fixture(directory)
            outside = Path(directory).resolve() / 'outside-cache-alias'
            os.link(obj, outside)
            code, report = self.incremental_evict(target, [cache])
            self.assertEqual(code, 0, report)
            self.assertTrue(cache.exists())
            self.assertTrue(obj.exists())
            self.assertEqual(obj.read_bytes(), outside.read_bytes())
            self.assertEqual(report['retained_protected_inodes'], 1)
            self.assertEqual(report['retained_unknown_alias_inodes'], 1)

    @unittest.skipIf(os.name == 'nt', 'POSIX native no-follow eviction fixture')
    def test_incremental_and_deps_aliases_are_counted_once(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _, _, artifact, cache, obj = self.incremental_fixture(directory)
            obj.unlink()
            os.link(artifact, obj)
            expected = artifact.stat().st_blocks * 512 + sum(p.stat().st_blocks * 512 for p in cache.parent.glob('*.bin'))
            code, preview = self.incremental_evict(target, dry_run=True)
            self.assertEqual(code, 0, preview)
            self.assertEqual(preview['estimated_candidate_bytes'], expected)
            code, report = self.incremental_evict(target)
            self.assertEqual(code, 0, report)
            self.assertEqual(report['deleted_files'], 5)
            self.assertFalse(artifact.exists())
            self.assertFalse(obj.exists())

    @unittest.skipIf(os.name == 'nt', 'POSIX native no-follow eviction fixture')
    def test_incremental_symlink_mutation_refuses_operations(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _, fp, _, cache, _ = self.incremental_fixture(directory)
            referent = Path(directory).resolve() / 'referent'
            referent.write_bytes(b'retain-referent')
            backup = Path(directory).resolve() / 'saved-cache'
            calls = 0
            def mutate(descriptor: int, name: str, device: int) -> os.stat_result:
                nonlocal calls
                if name == cache.name:
                    calls += 1
                    if calls == 2:
                        cache.rename(backup)
                        cache.symlink_to(referent)
                return _metadata_at(descriptor, name, device)
            with patch('cargo_capacity_guard_lock_paths._metadata_at', side_effect=mutate):
                code, report = self.incremental_evict(target)
            self.assertEqual(code, 1, report)
            self.assertTrue(fp.exists())
            self.assertEqual(report['staged_paths'], [])
            self.assertEqual(report['deleted_files'], 0)
            self.assertEqual(referent.read_bytes(), b'retain-referent')

    @unittest.skipIf(os.name == 'nt', 'POSIX native no-follow eviction fixture')
    def test_incremental_post_threshold_shortfall_remains_incomplete(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _, _, _, cache, obj = self.incremental_fixture(directory)
            before = self.measured_size(target)
            code, report = self.incremental_evict(target, [cache, obj])
            status = {'current_bytes': before, 'threshold_bytes': 1}
            record_cleanup_result(status, target, code, 'finite incremental eviction', False)
            self.assertTrue(status['remaining_over_capacity'])
            self.assertEqual(status['cleanup_status'], 'incomplete')

    @unittest.skipIf(os.name == 'nt', 'POSIX native no-follow eviction fixture')
    def test_incremental_object_low_budget_includes_three_indexes_and_stages_them_first(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _, fp, artifact, cache, obj = self.incremental_fixture(directory)
            os.utime(obj, ns=(1, 1))
            indexes = sorted(cache.parent.glob('*.bin'))
            expected = sum(p.stat().st_blocks * 512 for p in [obj, *indexes])
            with ProfileLocks(target) as epoch:
                current = self.measured_size(target)
                code, preview = evict_artifacts(target, current - 1,
                    current, True, [target / 'debug/app'], epoch,
                    incremental_prefixes=['fixture-'])
            self.assertEqual(code, 0, preview)
            self.assertEqual(set(preview['candidate_paths']),
                             {str(p.relative_to(target)) for p in [obj, *indexes]})
            self.assertEqual(preview['estimated_candidate_bytes'], expected)
            with ProfileLocks(target) as epoch:
                current = self.measured_size(target)
                code, actual = evict_artifacts(target, current - 1,
                    current, False, [target / 'debug/app'], epoch,
                    incremental_prefixes=['fixture-'])
            self.assertEqual(code, 0, actual)
            self.assertEqual(set(actual['staged_paths'][:3]),
                             {str(p.relative_to(target)) for p in indexes})
            self.assertEqual(actual['staged_paths'][3], str(obj.relative_to(target)))
            self.assertTrue(artifact.exists())
            self.assertFalse(fp.exists())

    @unittest.skipIf(os.name == 'nt', 'POSIX native no-follow eviction fixture')
    def test_incremental_protected_or_outside_alias_index_keeps_session_objects(self) -> None:
        for protected_index in [True, False]:
            with self.subTest(protected_index=protected_index), tempfile.TemporaryDirectory() as directory:
                target, _, _, _, cache, obj = self.incremental_fixture(directory)
                index = cache.parent / 'work-products.bin'
                protected = [index] if protected_index else []
                if not protected_index:
                    os.link(index, Path(directory).resolve() / 'outside-index')
                code, report = self.incremental_evict(target, protected)
                self.assertEqual(code, 0, report)
                self.assertTrue(obj.exists())
                self.assertTrue(all(p.exists() for p in cache.parent.glob('*.bin')))
                self.assertFalse(any('/incremental/' in p for p in report['candidate_paths']))

    @unittest.skipIf(os.name == 'nt', 'POSIX native no-follow eviction fixture')
    def test_incremental_missing_index_or_unknown_session_is_retained(self) -> None:
        for unknown in [False, True]:
            with self.subTest(unknown=unknown), tempfile.TemporaryDirectory() as directory:
                target, _, _, _, cache, obj = self.incremental_fixture(directory)
                if unknown:
                    renamed = cache.parent.with_name('unknown-session')
                    cache.parent.rename(renamed)
                    obj = renamed / obj.name
                else:
                    (cache.parent / 'work-products.bin').unlink()
                code, report = self.incremental_evict(target)
                self.assertEqual(code, 0, report)
                self.assertTrue(obj.exists())
                self.assertFalse(any('/incremental/' in p for p in report['candidate_paths']))
