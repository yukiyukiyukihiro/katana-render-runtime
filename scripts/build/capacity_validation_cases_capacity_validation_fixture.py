from __future__ import annotations
import json
from pathlib import Path
import tempfile
import unittest
from cargo_capacity_guard import CAPACITY_METRIC, CAPACITY_METRIC_VERSION
from cargo_capacity_guard_validation import (
    CapacityInputs,
)


class CapacityValidationFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name).resolve()
        self.target = self.root / "target"
        self.tree = self.target / "current"
        self.tree.mkdir(parents=True)
        self.code = self.root / "guard.py"
        self.output = self.target / "consumer"
        self.state = self.root / "state.json"
        self.lock = self.root / "Cargo.lock"
        for path in (self.code, self.output, self.lock, self.tree / "input"):
            path.write_bytes(b"retained bytes")
        self.state.write_text(json.dumps({
            "target": str(self.target), "baseline_bytes": 1_000_000,
            "metric": CAPACITY_METRIC, "metric_version": CAPACITY_METRIC_VERSION,
        }))
        self.inputs = CapacityInputs(self.root, self.target, (self.code,), (self.output,),
                                     (self.tree,), self.state, self.lock)
