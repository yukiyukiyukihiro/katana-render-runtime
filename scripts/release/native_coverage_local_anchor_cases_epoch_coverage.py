from __future__ import annotations
import os
import stat
from collections.abc import Callable
from pathlib import Path
import native_coverage_local_anchor as anchor
import runtime_script_profiles as profiles
import native_coverage_local_anchor_cases_native_coverage_local_anchor_fixture


class EpochCoverageCases(native_coverage_local_anchor_cases_native_coverage_local_anchor_fixture.NativeCoverageLocalAnchorFixture):
    def test_private_anchor_epoch_is_stable_then_rotates(self) -> None:
        first = anchor.prepare(self.root, "root", "a" * 64)
        self.assertIsNotNone(first)
        self.assertEqual(anchor.prepare(self.root, "root", "a" * 64), first)
        self.assertTrue(
            anchor.commit(self.root, "root", "a" * 64, first or "", b"receipt")
        )
        self.assertTrue(
            anchor.verify(self.root, "root", "a" * 64, first or "", b"receipt")
        )
        anchor.invalidate(self.root, "root", "a" * 64, first or "")
        second = anchor.prepare(self.root, "root", "a" * 64)
        self.assertNotEqual(first, second)
        anchor_path = self.root / ".git" / anchor.DIRECTORY_NAME / "root.json"
        self.assertEqual(stat.S_IMODE(anchor_path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(anchor_path.parent.stat().st_mode), 0o700)

    def test_fixed_runtime_script_leaf_anchors_are_separate_from_coverage(self) -> None:
        expected_files = {
            "root": "root.json",
            "root-nextest-retry": "root-nextest-retry.json",
            "performance": "performance.json",
            "runtime-asset-script-other": "runtime-asset-script-other.json",
            "automation-performance-bootstrap-test": "automation-performance-bootstrap-test.json",
            "runtime-unused-script-regression": "runtime-unused-script-regression.json",
            **{producer: f"{producer}.json" for producer in profiles.RUNTIME_SCRIPT_PROFILES},
            "runtime-quality-owned-source-inventory":
                "runtime-quality-owned-source-inventory.json",
            "runtime-quality-owned-validation-contract":
                "runtime-quality-owned-validation-contract.json",
        }
        self.assertEqual(anchor.PRODUCERS, expected_files)
        quality_profiles = {
            "runtime-quality-owned-source-inventory": (
                "./scripts/quality/owned-source-inventory_test.ts",
                "runtime-quality-owned-source-inventory-run",
            ),
            "runtime-quality-owned-validation-contract": (
                "./scripts/quality/owned-validation-contract_test.ts",
                "runtime-quality-owned-validation-contract-run",
            ),
        }
        for producer, (test_path, recipe) in quality_profiles.items():
            with self.subTest(quality_producer=producer):
                self.assertEqual(anchor.PRODUCERS[producer], f"{producer}.json")
                self.assertEqual(profiles.QUALITY_SCRIPT_PROFILES[producer], test_path)
                self.assertTrue(profiles.is_supported_test_path(test_path, producer))
                self.assertEqual(profiles.producer_recipe(producer), recipe)
        leaf_anchors: dict[str, tuple[str, str, bytes]] = {}
        for index, producer in enumerate(expected_files):
            identity = f"{index:064x}"
            receipt = f"receipt:{producer}".encode()
            epoch = anchor.prepare(self.root, producer, identity)
            self.assertIsNotNone(epoch)
            self.assertTrue(anchor.commit(self.root, producer, identity, epoch or "", receipt))
            self.assertTrue(anchor.verify(self.root, producer, identity, epoch or "", receipt))
            self.assertFalse(anchor.verify(self.root, producer, identity, epoch or "", b"other receipt"))
            leaf_anchors[producer] = (identity, epoch or "", receipt)

        anchor_directory = self.root / ".git" / anchor.DIRECTORY_NAME
        self.assertEqual(set(os.listdir(anchor_directory)), set(expected_files.values()))
        root_identity, root_epoch, _ = leaf_anchors["root"]
        leaf_identity, leaf_epoch, leaf_receipt = leaf_anchors["runtime-asset-script-other"]
        self.assertFalse(
            anchor.verify(
                self.root,
                "root",
                leaf_identity,
                leaf_epoch,
                leaf_receipt,
            )
        )
        self.assertFalse(
            anchor.verify(
                self.root,
                "runtime-asset-script-other",
                root_identity,
                root_epoch,
                leaf_receipt,
            )
        )
        with self.assertRaisesRegex(ValueError, "invalid local coverage anchor identity"):
            anchor.prepare(self.root, "runtime-script", "e" * 64)

        (anchor_directory / "unexpected.json").write_text("{}", encoding="utf-8")
        self.assertIsNone(anchor.prepare(self.root, "runtime-unused-script-regression", "d" * 64))

    def test_coverage_collection_begin_invalidates_success_without_rotating_epoch(self) -> None:
        begin_calls: dict[str, Callable[[Path, str, str], bool]] = {
            "root": lambda repo, identity, epoch: anchor.begin_root_collection(
                repo, identity, epoch
            ),
            "performance": lambda repo, identity, epoch: anchor.begin_coverage_collection(
                repo, "performance", identity, epoch
            ),
        }
        for producer, begin in begin_calls.items():
            with self.subTest(producer=producer):
                identity = "c" * 64
                epoch = anchor.prepare(self.root, producer, identity)
                self.assertIsNotNone(epoch)
                previous_receipt = f"previous {producer} collection".encode()
                self.assertTrue(
                    anchor.commit(self.root, producer, identity, epoch or "", previous_receipt)
                )
                self.assertTrue(
                    anchor.verify(self.root, producer, identity, epoch or "", previous_receipt)
                )

                self.assertTrue(begin(self.root, identity, epoch or ""))
                self.assertEqual(anchor.prepare(self.root, producer, identity), epoch)
                self.assertFalse(
                    anchor.verify(self.root, producer, identity, epoch or "", previous_receipt)
                )

                next_receipt = f"new {producer} collection".encode()
                self.assertTrue(
                    anchor.commit(self.root, producer, identity, epoch or "", next_receipt)
                )
                self.assertTrue(
                    anchor.verify(self.root, producer, identity, epoch or "", next_receipt)
                )
