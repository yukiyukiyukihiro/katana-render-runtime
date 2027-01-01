from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path
import cargo_capacity_guard_state as state_schema


class CapacityStateSchemaFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name).resolve() / "repo"
        self.root.mkdir()
        self.target = self.root / "target"
        self.target.mkdir()

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def write_policy(self) -> Path:
        path = self.root / state_schema.REFERENCE_POLICY
        path.parent.mkdir(parents=True, exist_ok=True)
        policy = {
            "schema": state_schema.REFERENCE_SCHEMA,
            "id": state_schema.REFERENCE_ID,
            "baseline_bytes": state_schema.REFERENCE_BASELINE_BYTES,
            "factor": state_schema.REFERENCE_FACTOR,
            "metric": state_schema.METRIC,
            "metric_version": state_schema.METRIC_VERSION,
            "baseline_observed_at": state_schema.REFERENCE_OBSERVED_AT,
            "source_samples_sha256": state_schema.REFERENCE_SOURCE_SAMPLES_SHA256,
        }
        path.write_text(json.dumps(policy), encoding="utf-8")
        return path
