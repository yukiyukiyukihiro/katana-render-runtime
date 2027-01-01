from __future__ import annotations
import json
import subprocess
import tempfile
from unittest.mock import patch
from pathlib import Path
from cargo_capacity_guard import (
    selected_package_cleanup,
    _object,
    _array,
)
from cargo_capacity_guard_lock import (
    ProfileLocks,
    evict_artifacts,
)
from cargo_capacity_guard_build_script_ownership import BuildScriptOwnership
from cargo_capacity_guard_selected_cache_ownership import SelectedCacheOwnership
import capacity_guard_cases_metadata_leaf_fixture


class SelectedCacheCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    def test_selected_cache_capture_shares_nonrecursive_orphan_and_epoch_verifier(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            full = self.selected_metadata(root)
            initial = dict(full)
            initial["packages"] = [item for item in _array(full["packages"], "packages")
                                   if _object(item, "package")["id"] in _array(full["workspace_members"], "members")]
            target = root / "target"
            checks: list[str] = []
            cache = SelectedCacheOwnership(root, target, target / "debug", (), lambda: checks.append("cache"))
            scripts: list[BuildScriptOwnership] = []
            caches: list[SelectedCacheOwnership] = []
            result = subprocess.CompletedProcess([], 0, json.dumps(full), "")
            command = ["cargo", "build", "--locked", "-p", "kdr-linter", "--bin", "mathjax_consumer_facts"]
            with patch('subprocess.run', return_value=result), \
                    patch('cargo_capacity_guard_selected_cache_ownership.create_selected_cache_ownership', return_value=cache) as create:
                prefixes, verify = selected_package_cleanup(root, target, command, initial,
                                                            scripts.append, caches.append)
            self.assertTrue(prefixes)
            create.assert_called_once()
            self.assertEqual((len(scripts), len(caches)), (1, 1))
            self.assertIs(verify, scripts[0].verify)
            self.assertIs(verify, caches[0].verify)
            self.assertIsNot(verify, cache.verify)
            if verify is None:
                raise AssertionError("combined verifier is required")
            verify()
            self.assertEqual(checks, ["cache"])

    def test_selected_cache_cannot_bypass_shared_host_verifier(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "target"
            profile = target / "debug"
            profile.mkdir(parents=True)
            reference = root / "consumer"
            reference.write_bytes(b"retained")
            def check() -> None:
                return None
            orphan = BuildScriptOwnership(root, target, profile, (), check)
            cache = SelectedCacheOwnership(root, target, profile, (), lambda: None)
            with ProfileLocks(target, check) as epoch:
                code, report = evict_artifacts(target, 1, 2, True, [reference], epoch,
                                               retained_profiles=[profile], selected_package_profiles=[profile],
                                               build_script_ownership=orphan, selected_cache_ownership=cache)
            self.assertEqual(code, 1)
            self.assertEqual(report["deleted_files"], 0)
            self.assertIn("bound selected host", report["error"])
