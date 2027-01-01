from __future__ import annotations
import json
import unittest
from pathlib import Path
from cas_environment_cases_support import epoch_fixture, epoch_patches


class CasEnvironmentEpochsTest(unittest.TestCase):
    def test_repaired_epoch_seeds_new_action_and_validates_hit_and_restore(self) -> None:
        diagnostic, snapshot = epoch_fixture()
        actions: list[dict[str, object]] = [{"actionHash": "new-action"}] * 3
        with epoch_patches(diagnostic, snapshot, actions, [{"prior"}] * 4) as mocks:
            result = diagnostic._verify_repaired_epoch_cache(Path("/fixture/raw"))
        self.assertEqual(result["actionHash"], "new-action")
        self.assertTrue(result["hitAndRestoreValidated"])
        self.assertEqual(mocks.moon.call_count, 3)
        self.assertEqual(mocks.hydrated.call_count, 3)
        self.assertEqual(mocks.validate.call_count, 3)
        mocks.remove.assert_called_once()

    def test_repaired_epoch_accepts_verified_seed_then_requires_cached_hits(self) -> None:
        diagnostic, snapshot = epoch_fixture()
        task = {"status": "passed", "meta": {"type": "task-execution", "exitCode": 0,
                "command": "just runtime-unused-script-verify-run runtime-unused-fragment-loader"}}
        archive = {"status": "passed", "meta": {"type": "archive-creation"}}
        seed: dict[str, object] = {"actionHash": "new-action", "action": {"status": "passed", "operations": [task, archive]}}
        actions: list[dict[str, object]] = [seed, {"actionHash": "new-action"}, {"actionHash": "new-action"}]
        with epoch_patches(diagnostic, snapshot, actions, [{"prior"}] * 4) as mocks:
            result = diagnostic._verify_repaired_epoch_cache(Path("/fixture/raw"))
        self.assertTrue(result["hitAndRestoreValidated"])
        self.assertEqual(mocks.hydrated.call_count, 2)
        self.assertEqual(mocks.validate.call_count, 3)
        mocks.log.assert_not_called()
        mocks.remove.assert_called_once()

    def test_repaired_epoch_rejects_unverified_seed_without_hydration(self) -> None:
        diagnostic, snapshot = epoch_fixture()
        seed: dict[str, object] = {"actionHash": "new-action", "action": {"status": "passed", "operations": []}}
        with epoch_patches(diagnostic, snapshot, [seed], [set()] * 2) as mocks:
            mocks.hydrated.side_effect = RuntimeError("seed was not hydrated")
            with self.assertRaisesRegex(RuntimeError, "seed was not hydrated"):
                diagnostic._verify_repaired_epoch_cache(Path("/fixture/raw"))
            mocks.validate.assert_not_called()

    def test_repaired_epoch_rejects_old_action_and_changed_epoch(self) -> None:
        diagnostic, snapshot = epoch_fixture()
        with epoch_patches(diagnostic, snapshot, [{"actionHash": "old-action"}], [set()]):
            with self.assertRaisesRegex(RuntimeError, "new Moon action"):
                diagnostic._verify_repaired_epoch_cache(Path("/fixture/raw"))
        changed = json.dumps({"identitySha256": "identity", "epoch": "old"}).encode()
        snapshot[diagnostic.receipt] = (changed, 0o600)
        with epoch_patches(diagnostic, snapshot, [{"actionHash": "new-action"}], [set()] * 2):
            with self.assertRaisesRegex(RuntimeError, "identity or epoch"):
                diagnostic._verify_repaired_epoch_cache(Path("/fixture/raw"))

    def test_repaired_epoch_records_fresh_seed_producer_log(self) -> None:
        diagnostic, snapshot = epoch_fixture()
        inventories = [{"prior"}, {"prior", "seed"}, {"prior", "seed"}, {"prior", "seed"}]
        with epoch_patches(diagnostic, snapshot, [{"actionHash": "new-action"}] * 3, inventories) as mocks:
            result = diagnostic._verify_repaired_epoch_cache(Path("/fixture/raw"))
        self.assertEqual(result["seedProducerLog"], {"pin": "seed"})
        mocks.log.assert_called_once_with(Path("/fixture/raw"), {"prior"}, ["bun"])

    def test_repaired_epoch_rejects_changed_action_or_new_hit_log(self) -> None:
        diagnostic, snapshot = epoch_fixture()
        cases: tuple[tuple[list[dict[str, object]], list[set[str]], str], ...] = (
            ([{"actionHash": "new-action"}, {"actionHash": "different"}],
             [{"prior"}, {"prior"}], "action changed"),
            ([{"actionHash": "new-action"}, {"actionHash": "new-action"}],
             [{"prior"}, {"prior"}, {"prior", "unexpected"}], "created a producer log"),
        )
        for actions, inventories, expected in cases:
            with self.subTest(expected=expected):
                with epoch_patches(diagnostic, snapshot, actions, inventories):
                    with self.assertRaisesRegex(RuntimeError, expected):
                        diagnostic._verify_repaired_epoch_cache(Path("/fixture/raw"))
