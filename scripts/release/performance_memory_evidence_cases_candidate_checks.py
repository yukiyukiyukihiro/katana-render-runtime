from __future__ import annotations
import json
import html_performance_memory_evidence as evidence
import verify_html_performance_evidence as gate
import performance_memory_evidence_cases_memory_evidence_fixture


class CandidateChecksCases(performance_memory_evidence_cases_memory_evidence_fixture.MemoryEvidenceFixture):
    def test_candidate_only_checks_known_condition_and_real_report_metadata(self) -> None:
        candidates = self.candidate_fixture()
        catalog = gate._object(self.expected["catalogCondition"], "catalog")
        catalog["condition_id"] = "unknown"
        with self.assertRaises(ValueError):
            evidence.evaluate_candidate_only(candidates, self.expected, self.retained)
        catalog["condition_id"] = "navigation/top/1280x900@1"
        report = gate.read_json(candidates[0])
        report["measurement_executed"] = False
        candidates[0].write_text(json.dumps(report))
        with self.assertRaises(ValueError):
            evidence.evaluate_candidate_only(candidates, self.expected, self.retained)
