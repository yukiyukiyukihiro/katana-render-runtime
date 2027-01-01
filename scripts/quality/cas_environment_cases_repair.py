from __future__ import annotations
import os
import stat
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from moon_probe_inputs import ROOT
from runtime_script_moon_cas import (
    RuntimeScriptCasDiagnostic,
    _runtime_cas_probe_acceptance,
    _runtime_cas_repair_input_mode,
    _runtime_cas_restore_entries,
    _runtime_cas_files_match_snapshot,
    _runtime_cas_snapshot_files,
)


class CasEnvironmentRepairTest(unittest.TestCase):
    def test_probe_acceptance_separates_repair_and_corrupt_hydration(self) -> None:
        cases = (
            (
                "controlled-repair",
                {"exit": 1, "sameAction": True},
                True,
                True,
                "controlled_failed_closed",
            ),
            (
                "explicit-corrupt-hydration",
                {
                    "exit": 0,
                    "sameAction": True,
                    "classification": "corrupt_blob_hydrated",
                    "hydrationReported": True,
                    "corruptBytesMatch": True,
                },
                False,
                True,
                "corrupt_blob_hydrated",
            ),
            (
                "unknown-nonzero",
                {"exit": 1, "sameAction": False},
                True,
                True,
                None,
            ),
            (
                "corrupt-without-hydration",
                {
                    "exit": 0,
                    "sameAction": True,
                    "classification": "corrupt_blob_hydrated",
                    "hydrationReported": False,
                    "corruptBytesMatch": True,
                },
                False,
                True,
                None,
            ),
        )
        for name, result, outputs_absent, logs_unchanged, expected in cases:
            with self.subTest(name=name):
                self.assertEqual(
                    _runtime_cas_probe_acceptance(result, outputs_absent, logs_unchanged),
                    expected,
                )

    def test_repair_input_mode_preserves_explicit_corruption(self) -> None:
        cases = (
            (
                {"classification": "corrupt_blob_hydrated"},
                False,
                "preserve-corrupt-output",
            ),
            (
                {"probeAcceptance": "controlled_failed_closed"},
                True,
                "missing-output",
            ),
            ({"classification": "nonzero_unclassified"}, True, "unclassified"),
        )
        for result, outputs_absent, expected in cases:
            with self.subTest(result=result):
                self.assertEqual(
                    _runtime_cas_repair_input_mode(result, outputs_absent), expected
                )

    def test_restore_entries_attempts_all_outputs_after_one_failure(self) -> None:
        with TemporaryDirectory(dir=ROOT / "tmp/quality") as directory:
            root = Path(directory)
            good = root / "good.json"
            bad = root / "bad.json"
            target = root / "target.json"
            good.write_bytes(b"old-good")
            target.write_bytes(b"target")
            bad.symlink_to(target)
            with self.assertRaisesRegex(RuntimeError, "runtime CAS restore errors"):
                _runtime_cas_restore_entries(
                    {bad: (b"old-bad", 0o600), good: (b"new-good", 0o640)}
                )
            self.assertEqual(good.read_bytes(), b"new-good")
            self.assertEqual(stat.S_IMODE(good.stat().st_mode), 0o640)

    def test_seed_snapshot_is_distinct_from_initial_output_and_rejects_cache_mutation(
        self,
    ) -> None:
        with TemporaryDirectory(dir=ROOT / "tmp/quality") as directory:
            path = Path(directory) / "receipt.json"
            path.write_bytes(b"initial")
            initial = _runtime_cas_snapshot_files((path,))
            path.write_bytes(b"seeded")
            seeded = _runtime_cas_snapshot_files((path,))
            self.assertNotEqual(initial[path][0], seeded[path][0])
            self.assertFalse(_runtime_cas_files_match_snapshot(initial))
            self.assertTrue(_runtime_cas_files_match_snapshot(seeded))
            path.write_bytes(b"cache-mutated")
            self.assertFalse(_runtime_cas_files_match_snapshot(seeded))

    def test_restore_blob_restores_saved_mode_through_owned_fd(self) -> None:
        with TemporaryDirectory(dir=ROOT / "tmp/quality") as directory:
            path = Path(directory) / "blob"
            path.write_bytes(b"original")
            path.chmod(0o640)
            descriptor = os.open(path, os.O_RDWR)
            try:
                os.ftruncate(descriptor, 0)
                os.write(descriptor, b"corrupt")
                os.fchmod(descriptor, 0o600)
                diagnostic = RuntimeScriptCasDiagnostic.__new__(RuntimeScriptCasDiagnostic)
                diagnostic.blob_path = path
                diagnostic.blob_bytes = b"original"
                diagnostic.blob_mode = 0o640
                diagnostic.blob_fd = descriptor
                self.assertTrue(diagnostic._restore_blob())
                self.assertEqual(path.read_bytes(), b"original")
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o640)
            finally:
                os.close(descriptor)
