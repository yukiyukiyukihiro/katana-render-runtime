from __future__ import annotations
import unittest
import capacity_validation_cases_source_snapshot as source_snapshot
import capacity_validation_cases_candidate_capture as candidate_capture


class CapacityValidationTests(
    source_snapshot.SourceSnapshotCases,
    candidate_capture.CandidateCaptureCases,
):
    pass


if __name__ == "__main__":
    unittest.main()
