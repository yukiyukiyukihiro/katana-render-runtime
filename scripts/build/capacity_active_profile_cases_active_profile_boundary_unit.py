from __future__ import annotations
import json
import unittest
from cargo_capacity_guard_active_profile_fixtures import (
    allocated_bytes, capacity_report, cargo_messages, fixture_state,
    workspace_metadata,
)


class ActiveProfileBoundaryUnitCases(unittest.TestCase):
    def test_workspace_metadata_shape_preserves_native_payload(self) -> None:
        valid: dict[str, object] = {"packages": [{"id": "helper", "extra": 7}],
                                   "workspace_members": ["helper"], "nativeExtra": [1, 2]}
        self.assertIs(workspace_metadata(valid), valid)
        self.assertEqual(workspace_metadata(valid)["packages"][0]["extra"], 7)
        invalid: list[object] = [None, [], {1: "bad"}, {},
                                 {**valid, "packages": {}}, {**valid, "packages": [None]},
                                 {**valid, "packages": [{1: "bad"}]},
                                 {**valid, "workspace_members": "helper"},
                                 {**valid, "workspace_members": [True]}]
        for value in invalid:
            with self.subTest(value=value), self.assertRaises((RuntimeError, KeyError)):
                workspace_metadata(value)

    def test_cargo_message_shape_preserves_fresh_boolean(self) -> None:
        valid: dict[str, object] = {"reason": "compiler-artifact", "fresh": True,
                                   "nativeExtra": {"name": "helper"}}
        self.assertEqual(cargo_messages(json.dumps(valid)), [valid])
        self.assertEqual(cargo_messages('{"reason":"build-finished","success":true}'),
                         [{"reason": "build-finished", "success": True}])
        invalid_fresh: tuple[object, ...] = (1, "true", None, [])
        invalid: list[object] = [[], None, {}, {"reason": True},
                                 {"reason": "compiler-artifact"},
                                 *[{**valid, "fresh": value} for value in invalid_fresh]]
        for value in invalid:
            with self.subTest(value=value), self.assertRaises((RuntimeError, KeyError)):
                cargo_messages(json.dumps(value))

    def test_capacity_report_state_and_allocated_bytes_reject_coercion(self) -> None:
        valid: dict[str, object] = {"threshold_bytes": 4726095872.0, "current_bytes": 7,
                                   "post_clean_bytes": 7, "actual_removed_bytes": 0,
                                   "cleanup_status": "blocked",
                                   "finite_cleanup": {"deleted_files": 0, "error": "closed inactive"},
                                   "nativeExtra": [1, 2]}
        self.assertIs(capacity_report(valid), valid)
        nullable_threshold = {key: value for key, value in valid.items() if key != "finite_cleanup"}
        nullable_threshold.update(threshold_bytes=None, post_clean_bytes=None, cleanup_status="uncalibrated")
        self.assertIs(capacity_report(nullable_threshold), nullable_threshold)
        nullable_post_clean = {key: value for key, value in valid.items() if key != "finite_cleanup"}
        nullable_post_clean.update(post_clean_bytes=None, cleanup_status="not-needed")
        self.assertIs(capacity_report(nullable_post_clean), nullable_post_clean)
        state: dict[str, object] = {"baseline_bytes": 2363047936, "nativeExtra": "preserved"}
        self.assertIs(fixture_state(state), state)
        for field in ("threshold_bytes", "current_bytes", "post_clean_bytes", "actual_removed_bytes"):
            invalid_values: tuple[object, ...] = (True, "7", [], float("nan"))
            if field in {"current_bytes", "actual_removed_bytes"}:
                invalid_values = (*invalid_values, None)
            for value in invalid_values:
                with self.subTest(field=field, value=value), self.assertRaises(RuntimeError):
                    capacity_report({**valid, field: value})
        for value in ([], {"deleted_files": True}, {"deleted_files": 0, "error": 7}):
            with self.subTest(cleanup=value), self.assertRaises(RuntimeError):
                capacity_report({**valid, "finite_cleanup": value})
        self.assertEqual(capacity_report({**valid, "finite_cleanup": {"deleted_files": 0}})["finite_cleanup"]["deleted_files"], 0)
        for value in (True, "2363047936", None, 1.0):
            with self.subTest(baseline=value), self.assertRaises(RuntimeError):
                fixture_state({"baseline_bytes": value})
        self.assertEqual(allocated_bytes(0), 0)
        self.assertEqual(allocated_bytes(7), 7)
        for value in (None, True, "7", 7.0, -1):
            with self.subTest(allocated=value), self.assertRaises(AssertionError):
                allocated_bytes(value)
