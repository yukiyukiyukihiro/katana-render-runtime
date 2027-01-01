from __future__ import annotations
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
import cargo_capacity_guard as guard
from cargo_capacity_guard import inspect as inspect_capacity
from cargo_capacity_guard import (
    record_cleanup_result,
    current_build_profiles,
    load_state,
    runtime_incremental_prefixes,
    workspace_incremental_prefixes,
)


class GuardJsonBoundaryUnitCases(unittest.TestCase):
    def test_report_writer_completes_large_json_on_nonblocking_pipe(self) -> None:
        read_descriptor, write_descriptor = os.pipe()
        os.set_blocking(write_descriptor, False)
        writer = os.fdopen(write_descriptor, "w", encoding="utf-8", buffering=1)
        output = bytearray()
        reader_errors: list[BaseException] = []

        def drain_pipe() -> None:
            try:
                with os.fdopen(read_descriptor, "rb") as reader:
                    while chunk := reader.read(16_384):
                        output.extend(chunk)
            except BaseException as error:
                reader_errors.append(error)

        reader = threading.Thread(target=drain_pipe)
        reader.start()
        report = {"payload": "x" * 262_144, "cleanup_status": "not-needed"}
        expected = json.dumps(report, sort_keys=True, indent=2) + "\n"
        try:
            guard._write_text(writer, expected)
            self.assertFalse(os.get_blocking(writer.fileno()))
        finally:
            writer.close()
        reader.join()

        self.assertEqual(reader_errors, [])
        self.assertEqual(bytes(output), expected.encode("utf-8"))
        self.assertEqual(json.loads(output), report)

    def test_metadata_shapes_fail_closed_without_path_or_kind_coercion(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "target"
            manifest = str(root / "crates/katana-render-runtime/Cargo.toml")
            invalid_metadata: list[object] = [None, [], {"packages": None}, {"packages": [False]}]
            target_shapes: list[tuple[str, object]] = [("targets", {}), ("targets", [None])]
            for field, value in target_shapes:
                invalid_metadata.append({"packages": [{"manifest_path": manifest, field: value}]})
            target_fields: list[tuple[str, object]] = [("kind", "lib"), ("kind", [True]), ("name", 17), ("name", True)]
            for field, value in target_fields:
                invalid_metadata.append({"packages": [{"manifest_path": manifest,
                                                       "targets": [{"kind": ["lib"], "name": "runtime", field: value}]}]})
            for metadata in invalid_metadata:
                with self.subTest(metadata=metadata), self.assertRaises(RuntimeError):
                    runtime_incremental_prefixes(root, metadata)
            for metadata in (None, [], {"workspace_members": "package"}, {"workspace_members": [True]},
                             {"workspace_members": ["package"], "packages": [{"id": []}]}):
                with self.subTest(workspace=metadata), self.assertRaises(RuntimeError):
                    workspace_incremental_prefixes(root, metadata)
            for value in (True, 17, [str(target)], {"path": str(target)}):
                with self.subTest(directory=value), self.assertRaises(RuntimeError):
                    current_build_profiles(target, {"target_directory": value}, "debug")

    def test_state_shapes_and_baseline_scalars_fail_closed_without_rewriting_state(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "target"
            target.mkdir()
            state = root / "state.json"
            invalid_values: list[object] = [None, [], True, "state"]
            invalid_baselines: list[object] = [True, False, "4096", [], {}, float("nan"), float("inf")]
            for baseline in invalid_baselines:
                invalid_values.append({"baseline_bytes": baseline, "target": str(target),
                                       "metric": "unique-inode-allocated-bytes", "metric_version": 1})
            for value in invalid_values:
                contents = json.dumps(value)
                state.write_text(contents)
                with self.subTest(state=value), self.assertRaises(RuntimeError):
                    inspect_capacity(root, target, state, 2.0)
                self.assertEqual(state.read_text(), contents)
            for text in ("not-json", "{"):
                state.write_text(text)
                self.assertEqual(load_state(state), {})

    def test_cleanup_report_scalars_and_attempt_shapes_fail_closed_before_mutation(self) -> None:
        invalid_fields: list[tuple[str, object]] = [
            ("current_bytes", True), ("current_bytes", "4096"), ("current_bytes", 4096.5),
            ("post_clean_bytes", False), ("post_clean_bytes", "0"),
            ("threshold_bytes", True), ("threshold_bytes", "2048"),
            ("active_sweep_maxsize_bytes", False), ("active_sweep_maxsize_bytes", "2048"),
            ("cleanup_attempts", {}), ("cleanup_attempts", [False]),
        ]
        attempt: dict[str, object] = {
            "attempt": 1, "exit_code": 0, "actual_removed_bytes": 0, "pre_clean_bytes": 4096,
            "post_clean_bytes": 4096, "maxsize_bytes": 2048, "output": "measured", "dry_run": False,
        }
        invalid_attempt_fields: list[tuple[str, object]] = [
            ("attempt", True), ("exit_code", "0"), ("actual_removed_bytes", False),
            ("pre_clean_bytes", "4096"), ("post_clean_bytes", True),
            ("maxsize_bytes", "2048"), ("output", 17), ("dry_run", 0),
        ]
        for field, value in invalid_attempt_fields:
            invalid_fields.append(("cleanup_attempts", [{**attempt, field: value}]))
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            artifact = target / "retained"
            artifact.write_bytes(b"retained")
            for field, value in invalid_fields:
                report: dict[str, object] = {"current_bytes": 4096, "threshold_bytes": 2048, field: value}
                before = json.dumps(report, sort_keys=True)
                with self.subTest(field=field, value=value), self.assertRaises(RuntimeError):
                    record_cleanup_result(report, target, 0, "measured", False)
                self.assertEqual(json.dumps(report, sort_keys=True), before)
                self.assertEqual(artifact.read_bytes(), b"retained")
