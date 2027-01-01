from __future__ import annotations
import unittest
import verify_html_performance_evidence as gate
import verify_html_performance_evidence_test as gate_fixture


class PromotionMemoryPolicyFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.fixture = gate_fixture.PerformanceEvidenceTest("runTest")
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.policy: gate.JsonObject = {"version": "html-memory-v2", "policyPass": True}
        self.retention = self.fixture.add_file("/captured/memory-retention", "memory/retention.json",
                                               {"retained": "authenticated elsewhere"})
        result = self.fixture.add_file("/captured/memory-result", "memory/result.json",
                                       {"memoryPolicy": self.policy})
        expected = self.fixture.add_file("/captured/memory-expected", "memory/expected.json",
                                         {"memoryRetentionRef": self.retention})
        self.fixture.save_transport()
        self.bundle = gate.Bundle(self.fixture.bundle)
        self.bundle.manifest["attempts"] = [{"result": result, "expected": expected} for _ in range(84)]
        self.summary: gate.JsonObject = {"memoryPolicyVersion": "html-memory-v2",
                                        "retainedMemoryConditions": 84}
