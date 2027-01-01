from __future__ import annotations
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from cargo_capacity_guard_build_script_ownership import SourcePin, source_pin
from cargo_capacity_guard_validation import (
    capture_candidates,
    capture_snapshot,
    compare_snapshots,
)
import capacity_validation_cases_capacity_validation_fixture


class CandidateCaptureCases(capacity_validation_cases_capacity_validation_fixture.CapacityValidationFixture):
    def test_candidate_capture_rejects_stale_snapshot_and_in_observation_drift(self) -> None:
        candidate = self.target / "older"
        candidate.write_bytes(b"optional")
        snapshot = capture_snapshot(self.inputs)
        self.lock.write_bytes(b"different lock")
        with self.assertRaisesRegex(RuntimeError, "snapshot drift"):
            capture_candidates(snapshot, (candidate,))
        snapshot = capture_snapshot(self.inputs)
        original = source_pin

        def changing_candidate(path: Path) -> SourcePin:
            pin = original(path)
            if path == candidate:
                self.code.write_bytes(b"source changed during candidate observation")
            return pin

        with patch('cargo_capacity_guard_build_script_ownership.source_pin', side_effect=changing_candidate):
            with self.assertRaisesRegex(RuntimeError, "drift"):
                capture_candidates(snapshot, (candidate,))

    def test_input_sets_cannot_be_changed_between_comparisons(self) -> None:
        before = capture_snapshot(self.inputs)
        after = capture_snapshot(replace(self.inputs, protected=()))
        with self.assertRaisesRegex(RuntimeError, "inputs"):
            compare_snapshots(before, after)

    def test_invalid_state_fails_existing_guard_validation(self) -> None:
        self.state.write_text("{}")
        with self.assertRaisesRegex(RuntimeError, "threshold"):
            capture_snapshot(self.inputs)
