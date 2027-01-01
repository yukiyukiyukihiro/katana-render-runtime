from __future__ import annotations
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from collections.abc import Callable
import capacity_guard_cases_metadata_leaf_fixture


class IncrementalCliCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    @unittest.skipIf(os.name == 'nt', 'POSIX native no-follow eviction fixture')
    def test_incremental_index_stage_interruption_moves_no_objects_and_keeps_recovery(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _, fp, artifact, cache, obj = self.incremental_fixture(directory)
            rename = os.rename
            def interrupt(
                source: str,
                destination: str,
                *args: str,
                rename_operation: Callable[..., None] = rename,
                **kwargs: int | None,
            ) -> None:
                if source == 'work-products.bin':
                    raise OSError('owned index stage interruption')
                rename_operation(source, destination, *args, **kwargs)
            with patch('os.rename', side_effect=interrupt):
                code, report = self.incremental_evict(target)
            self.assertEqual(code, 1, report)
            self.assertFalse(fp.exists())
            self.assertTrue(obj.exists())
            self.assertTrue(artifact.exists())
            self.assertEqual(report['deleted_files'], 0)
            self.assertTrue(report['recovery_required_paths'])
            self.assertTrue(all(p.endswith('.bin') for p in report['staged_paths']))

    @unittest.skipIf(os.name == 'nt', 'POSIX native no-follow eviction fixture')
    def test_incremental_three_indexes_closed_hardlinks_count_unique_allocation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, _, _, artifact, cache, obj = self.incremental_fixture(directory)
            other = cache.parent.parent / 's-owned-1-cache'
            other.mkdir()
            for index in cache.parent.glob('*.bin'):
                os.link(index, other / index.name)
            expected = sum(p.stat().st_blocks * 512 for p in [artifact, obj, *cache.parent.glob('*.bin')])
            code, report = self.incremental_evict(target, dry_run=True)
            self.assertEqual(code, 0, report)
            self.assertEqual(report['estimated_candidate_bytes'], expected)
            self.assertEqual(len(report['candidate_paths']), 8)
            code, report = self.incremental_evict(target)
            self.assertEqual(code, 0, report)
            self.assertEqual(report['deleted_files'], 8)
            self.assertEqual(list(other.iterdir()), [])

    @unittest.skipIf(os.name == 'nt', 'POSIX native no-follow eviction fixture')
    def test_cli_and_environment_protected_refs_form_union(self) -> None:
        script = str(Path(__file__).resolve().parent / "cargo_capacity_guard.py")
        cases: tuple[tuple[str, list[int], list[int] | None, list[int]], ...] = (
            ("cli-only", [0], None, [0]),
            ("environment-only", [], [0], [0]),
            ("both-equal", [0], [0], [0]),
            ("both-different", [1], [0], [0, 1]),
        )
        for label, cli_indexes, env_indexes, expected_indexes in cases:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                target, profile, _, first = self.artifact_fixture(directory)
                second = profile / "deps/libsecond-3333333333333333.rlib"
                bulk = profile / "deps/libbulk-4444444444444444.rlib"
                second.write_bytes(b"y" * 8192)
                bulk.write_bytes(b"z" * 262144)
                references = [first, second]
                for index, reference in enumerate((first, second, bulk)):
                    timestamp = 1_700_000_000_000_000_000 + index * 1_000_000_000
                    os.utime(reference, ns=(timestamp, timestamp))
                state = root / "state.json"
                state.write_text(json.dumps({
                    "baseline_bytes": 32768,
                    "metric": "unique-inode-allocated-bytes",
                    "metric_version": 1,
                    "target": str(target),
                }))
                marker = root / "command-ran"
                command = [sys.executable, script, "--root", str(root),
                           "--target", str(target), "--state", str(state), "--print-json"]
                for index in cli_indexes:
                    command.extend(["--protected-ref", str(references[index])])
                command.extend(["--", sys.executable, "-c",
                                f"open({str(marker)!r}, 'w').close()"])
                environment = os.environ.copy()
                environment["CARGO_CAPACITY_FACTOR"] = "2"
                if env_indexes is None:
                    environment.pop("CARGO_CAPACITY_PROTECTED_REFS", None)
                else:
                    environment["CARGO_CAPACITY_PROTECTED_REFS"] = json.dumps(
                        [str(references[index]) for index in env_indexes]
                    )
                result = subprocess.run(
                    command, cwd=root, env=environment, capture_output=True, text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(report["cleanup_status"], "completed", report)
                self.assertTrue(marker.exists())
                for index in expected_indexes:
                    self.assertTrue(references[index].exists(), label)

    def test_invalid_environment_protected_refs_with_cli_fail_before_cleanup_or_child(self) -> None:
        script = str(Path(__file__).resolve().parent / "cargo_capacity_guard.py")
        invalid_values = ("{", "[]", json.dumps(["relative/path"]), json.dumps([17]))
        for invalid_value in invalid_values:
            with self.subTest(environment_value=invalid_value), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                target, profile, fingerprint, artifact = self.artifact_fixture(directory)
                bulk = profile / "deps/libbulk-5555555555555555.rlib"
                bulk.write_bytes(b"z" * 262144)
                state = root / "state.json"
                state_contents = json.dumps({
                    "baseline_bytes": 32768,
                    "metric": "unique-inode-allocated-bytes",
                    "metric_version": 1,
                    "target": str(target),
                })
                state.write_text(state_contents)
                before_bytes = self.measured_size(target)
                marker = root / "command-ran"
                command = [sys.executable, script, "--root", str(root),
                           "--target", str(target), "--state", str(state),
                           "--protected-ref", str(artifact), "--", sys.executable,
                           "-c", f"open({str(marker)!r}, 'w').close()"]
                environment = os.environ.copy()
                environment["CARGO_CAPACITY_FACTOR"] = "2"
                environment["CARGO_CAPACITY_PROTECTED_REFS"] = invalid_value
                result = subprocess.run(
                    command, cwd=root, env=environment, capture_output=True, text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("CARGO_CAPACITY_PROTECTED_REFS", result.stderr)
                self.assertFalse(marker.exists())
                self.assertEqual(self.measured_size(target), before_bytes)
                self.assertTrue(fingerprint.exists())
                self.assertTrue(artifact.exists())
                self.assertTrue(bulk.exists())
                self.assertEqual(state.read_text(), state_contents)
