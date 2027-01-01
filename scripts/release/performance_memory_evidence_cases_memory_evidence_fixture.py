from __future__ import annotations
import json
import unittest
from pathlib import Path
import verify_html_performance_evidence as gate
import verify_html_performance_evidence_test as fixture_module


class MemoryEvidenceFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.fixture = fixture_module.PerformanceEvidenceTest("runTest")
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.paths = self.fixture.report_paths[0]
        self.expected = gate.read_json(self.fixture.expected_paths[0])
        self.retained = [100.0] * 25

    def set_actual_full_y_scroll(self) -> None:
        path = next(path for path in self.paths if path.name == "candidate-0.json")
        report = gate.read_json(path)
        sample = gate._objects(report["samples"], "samples")[0]
        full_y = gate._object(gate._object(sample["phases"], "phases")["full_y"], "full-Y phase")
        full_y.update(scroll_steps=1, max_scroll=1, final_scroll_y=1, max_frame_elapsed_ms=0.000583)
        gate._object(full_y["frame"], "full-Y frame")["scroll_y"] = 1
        path.write_text(json.dumps(report))

    def match_candidate_full_y_to_baseline(self) -> None:
        for path in (path for path in self.paths if path.name.startswith("candidate-")):
            report = gate.read_json(path)
            baseline = gate.read_json(path.with_name(path.name.replace("candidate", "baseline")))
            for sample, baseline_sample in zip(
                gate._objects(report["samples"], "candidate samples"),
                gate._objects(baseline["samples"], "baseline samples"),
                strict=True,
            ):
                full_y = gate._object(gate._object(sample["phases"], "phases")["full_y"], "full-Y phase")
                baseline_full_y = gate._object(
                    gate._object(baseline_sample["phases"], "phases")["full_y"], "baseline full-Y phase",
                )
                full_y["elapsed_ms"] = baseline_full_y["elapsed_ms"]
                full_y["peak_rss_bytes"] = baseline_full_y["peak_rss_bytes"]
            path.write_text(json.dumps(report))

    def match_full_y_rss_to_re_display(self) -> None:
        for path in self.paths:
            report = gate.read_json(path)
            for sample in gate._objects(report["samples"], "samples"):
                phases = gate._object(sample["phases"], "phases")
                full_y = gate._object(phases["full_y"], "full-Y phase")
                re_display = gate._object(phases["re_display"], "re-display phase")
                full_y["peak_rss_bytes"] = re_display["peak_rss_bytes"]
            path.write_text(json.dumps(report))

    def add_catalog_identity(self, paths: list[Path], catalog_expected: gate.JsonObject) -> None:
        identity = gate._object(catalog_expected["catalogCondition"], "catalog")
        reference = gate._object(catalog_expected["operationEvidenceRef"], "operation evidence")
        self.expected.update(catalogCondition=identity, operationEvidenceRef=reference)
        for path in paths:
            report = gate.read_json(path)
            report.update(
                condition_id=identity["condition_id"], case_id=identity["case_id"],
                state=identity["state"], operation_kind=identity["operation_kind"],
                operation_evidence_ref=reference, catalog_condition=identity,
            )
            for sample in gate._objects(report["samples"], "samples"):
                sample["catalog_condition"] = {
                    "profile": "catalog-plan84", "condition_id": identity["condition_id"],
                    "case_id": identity["case_id"], "state": identity["state"],
                    "operation_kind": identity["operation_kind"],
                    "operation_evidence_sha256": reference["sha256"],
                }
            path.write_text(json.dumps(report))

    def set_full_y_comparison(self) -> None:
        _, expected, _, _, _ = self.fixture._noncomparable_baseline_fixture("memory")
        self.add_catalog_identity(self.paths, expected)
        for path in self.paths:
            report = gate.read_json(path)
            candidate = path.name.startswith("candidate-")
            for sample in gate._objects(report["samples"], "samples"):
                phases = gate._object(sample["phases"], "phases")
                full_y = gate._object(phases["full_y"], "full-Y phase")
                full_y.update(actual_bottom=True, scroll_steps=0, max_scroll=0,
                              final_scroll_y=0, max_frame_elapsed_ms=0)
                full_y["elapsed_ms"] = 0.000583 if candidate else 0.000500
                frame = gate._object(full_y["frame"], "full-Y frame")
                viewport = gate._object(sample["viewport"], "viewport")
                frame.update(scroll_y=0, content_height=viewport["height"], viewport=viewport)
            path.write_text(json.dumps(report))

    def candidate_fixture(self) -> list[Path]:
        _, self.expected, _, _, _ = self.fixture._noncomparable_baseline_fixture("memory")
        candidates = [path for path in self.paths if path.name.startswith("candidate-")]
        self.add_catalog_identity(candidates, self.expected)
        return candidates
