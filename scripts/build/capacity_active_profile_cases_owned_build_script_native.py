from __future__ import annotations
from pathlib import Path
import shutil
import tempfile
import subprocess
from cargo_capacity_guard import _selected_input_check
from cargo_capacity_guard_build_script_ownership import build_script_ownership
from cargo_capacity_guard_active_profile_fixtures import (
    active_files, cargo_env, cargo_messages, identities, real_cargo, size_bytes,
)
from cargo_capacity_guard_lock import ProfileLocks, evict_artifacts
import capacity_active_profile_cases_owned_build_script_native_fixture


class OwnedBuildScriptNativeCases(capacity_active_profile_cases_owned_build_script_native_fixture.OwnedBuildScriptNativeFixture):
    def test_real_orphan_script_closure_keeps_40_consumers_and_regenerates_missing_unit(self) -> None:
        with tempfile.TemporaryDirectory() as value:
            root = Path(value).resolve()
            target, orphan, refs, metadata = self.prepared(root)
            profile = target / "debug"
            # この成功例は他の所有者と共有されない閉じた出力を用意する。
            for path in orphan.iterdir():
                if path.stat().st_nlink > 1:
                    copied = path.with_suffix(".isolated")
                    shutil.copy2(path, copied)
                    copied.replace(path)
            proof = build_script_ownership(root, target, metadata, _selected_input_check(root, metadata))
            old_refs = identities(refs)
            fingerprint_files = active_files([profile / ".fingerprint"])
            fingerprints_before = identities(fingerprint_files)
            outputs = [path for path in (profile / "build").rglob("*")
                       if path.is_file() and not path.is_relative_to(orphan)]
            outputs_before = identities(outputs)
            orphan_files = sorted(orphan.iterdir())
            self.assertEqual(len(orphan_files), 3)
            available = sum(path.stat().st_blocks * 512 for path in orphan_files)
            before = size_bytes(target)
            with ProfileLocks(target, proof.verify) as epoch:
                code, preview = evict_artifacts(target, before - available, before, True, refs, epoch,
                                                retained_profiles=[profile], selected_package_profiles=[profile],
                                                build_script_ownership=proof)
                self.assertEqual(code, 0, preview)
                self.assertEqual(preview["deleted_files"], 0)
                self.assertEqual(preview["estimated_candidate_bytes"], available)
                self.assertEqual(identities(refs), old_refs)
                code, report = evict_artifacts(target, before - available, before, False, refs, epoch,
                                               retained_profiles=[profile], selected_package_profiles=[profile],
                                               build_script_ownership=proof)
                self.assertEqual(code, 0, report)
                self.assertEqual(report["deleted_files"], 3)
                self.assertEqual(report["invalidated_profiles"], [])
            self.assertFalse(list(orphan.iterdir()))
            self.assertEqual(before - size_bytes(target), available)
            self.assertEqual(identities(refs), old_refs)
            self.assertEqual(identities(fingerprint_files), fingerprints_before)
            self.assertEqual(identities(outputs), outputs_before)
            selected = cargo_messages(real_cargo(root, ["build", "--offline", "--locked", "-p", "kdr-linter",
                                                        "--bin", "mathjax_consumer_facts", "--message-format=json"],
                                                  cargo_env(target)))
            artifacts = [row for row in selected if row.get("reason") == "compiler-artifact"]
            self.assertTrue(artifacts)
            self.assertTrue(all(row["fresh"] for row in artifacts), artifacts)
            regenerated = cargo_messages(real_cargo(root, ["build", "--offline", "--locked", "-p", "worker",
                                                           "--message-format=json"], cargo_env(target)))
            self.assertTrue(any(row.get("reason") == "compiler-artifact" and row["fresh"] is False
                                for row in regenerated), regenerated)
            self.assertTrue((orphan / "build-script-build").is_file())
            completed = subprocess.run([str(profile / "worker_probe")], cwd=root, text=True,
                                       capture_output=True, check=False, timeout=10)
            self.assertEqual((completed.returncode, completed.stdout.strip()), (0, "7"))
