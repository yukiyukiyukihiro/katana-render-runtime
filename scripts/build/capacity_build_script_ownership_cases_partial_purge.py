from __future__ import annotations
from pathlib import Path
import tempfile
from cargo_capacity_guard import _selected_input_check
from cargo_capacity_guard_build_script_ownership import (
    build_script_ownership,
)
from cargo_capacity_guard_lock import ProfileLocks, evict_artifacts
import capacity_build_script_ownership_cases_build_script_ownership_fixture


class PartialPurgeCases(capacity_build_script_ownership_cases_build_script_ownership_fixture.BuildScriptOwnershipFixture):
    def test_partial_purge_fails_closed_without_changing_fingerprints_or_consumers(self) -> None:
        with tempfile.TemporaryDirectory() as value:
            root = Path(value).resolve()
            target, directory, metadata = self.fixture(root)
            reference = root / "consumer"
            reference.write_bytes(b"keep")
            original_check = _selected_input_check(root, metadata)
            armed = False

            def check() -> None:
                original_check()
                if armed and len(list(directory.iterdir())) != 3:
                    raise RuntimeError("injected interruption after the first owned unlink")

            proof = build_script_ownership(root, target, metadata, check)
            armed = True
            before = sum(path.stat().st_blocks * 512 for path in directory.iterdir())
            with ProfileLocks(target, proof.verify) as epoch:
                code, report = evict_artifacts(target, 0, before, False, [reference], epoch,
                                               retained_profiles=[proof.profile],
                                               selected_package_profiles=[proof.profile],
                                               build_script_ownership=proof)
            self.assertEqual(code, 1, report)
            self.assertEqual(report["deleted_files"], 1)
            self.assertEqual(report["invalidated_profiles"], [])
            self.assertEqual(reference.read_bytes(), b"keep")
            self.assertEqual(len(list(directory.iterdir())), 2)
            self.assertEqual(list((target / "debug/.fingerprint").iterdir()), [])
