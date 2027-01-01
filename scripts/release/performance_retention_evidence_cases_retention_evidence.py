from __future__ import annotations
import copy
import json
from typing import cast
import html_performance_retention_capture as capture
import html_performance_retention_evidence as evidence
import verify_html_performance_evidence as gate
from performance_retention_evidence_cases_support import SECRET_MARKER
import performance_retention_evidence_cases_legacy_bundle_fixture


class RetentionEvidenceCases(performance_retention_evidence_cases_legacy_bundle_fixture.LegacyBundleFixture):
    def test_metrics_keep_only_measured_cycles(self) -> None:
        self.assertEqual(evidence._metrics(self.write_rows(self.rows), 123), list(range(1005, 1030)))

    def test_diagnostic_requires_a_diagnostic_process_and_all_100_measurements(self) -> None:
        lifecycle = self.root / "lifecycle.json"
        observed = capture.RetentionCapture(self.root, lifecycle, {})
        argv = ["worker", "--retention-diagnostic", "fixture", "unused", "plan", "800", "600", "1"]
        launch = {"identity": {"pid": 123}, "runtimeExecution": {}, "argv": argv}
        lifecycle.write_text(json.dumps(launch))
        additional = [{**self.rows[-1], "cycle": cycle, "rss": 1000 + cycle, "monotonicNs": 10000 + cycle}
                      for cycle in range(30, 105)]
        self.write_rows([*self.rows, *additional])
        self.assertEqual(evidence.read_diagnostic_rss(observed), list(range(1005, 1105)))
        self.write_rows([*self.rows, *additional[:-1]])
        with self.assertRaisesRegex(ValueError, "row missing"):
            evidence.read_diagnostic_rss(observed)
        argv[1] = "--retention"
        lifecycle.write_text(json.dumps(launch))
        with self.assertRaisesRegex(ValueError, "lifecycle differs"):
            evidence.read_diagnostic_rss(observed)

    def test_metrics_reject_mutations_and_missing_or_extra_rows(self) -> None:
        mutations: tuple[tuple[str, object], ...] = (
            ("cycle", 6), ("warmup", True), ("pid", 999), ("createTime", 101.0),
            ("rss", 0), ("vms", -1), ("monotonicNs", 1), ("psutilVersion", "0"),
        )
        for key, value in mutations:
            with self.subTest(key=key):
                rows = copy.deepcopy(self.rows)
                rows[5][key] = value
                with self.assertRaises(ValueError):
                    evidence._metrics(self.write_rows(rows), 123)
        for rows in (self.rows[:-1], [*self.rows, self.rows[-1]]):
            with self.assertRaises(ValueError):
                evidence._metrics(self.write_rows(rows), 123)

    def test_writer_pins_originals_and_does_not_overwrite(self) -> None:
        directory = self.root / "capture"
        directory.mkdir()
        metrics = directory / "memory.jsonl"
        metrics.write_bytes(self.write_rows(self.rows).read_bytes())
        command = directory / "command.json"
        command.write_text('{}', encoding="utf8")
        files = [directory / name for name in ("stdout.raw", "stderr.raw", "fd-stdout.raw", "fd-stderr.raw", "lsof")]
        for path in files:
            path.write_bytes(b"fixture")
        pins = [{"path": str(path), "sha256": gate.sha256(path)} for path in files]
        lifecycle = directory / "lifecycle.json"
        runtime: gate.JsonObject = {"schema": "synthetic"}
        lifecycle.write_text(json.dumps({"identity": {"pid": 123}, "raw": pins[:2],
            "runtimeExecution": runtime, "argv": ["synthetic"],
            "nativeRawFdClosure": {"stdout": pins[2], "stderr": pins[3], "toolBefore": pins[4],
                "rawIdentities": [{"device": path.stat().st_dev, "inode": path.stat().st_ino}
                                  for path in files[:2]]}}),
            encoding="utf8")
        expected: gate.JsonObject = {"catalogCondition": {"condition_id": "example"},
            "arms": {"candidate": {"binary_sha256": "a" * 64}},
            "fixture_sha256": "b" * 64, "operation_plan_sha256": "c" * 64}
        item = capture.RetentionCapture(directory, lifecycle, runtime)
        output = self.root / "observation.json"
        pin, refs = evidence.write_retention_evidence(output, capture=item, expected=expected)
        self.assertEqual(pin["sha256"], gate.sha256(output))
        self.assertEqual(gate.read_json(output)["retainedRssBytes"], list(range(1005, 1030)))
        self.assertEqual({cast(str, ref["path"]) for ref in refs},
                         {str(output), str(command), str(metrics), str(lifecycle), *(str(path) for path in files)})
        with self.assertRaises(ValueError):
            evidence.write_retention_evidence(output, capture=item, expected=expected)

    def test_reader_rejects_missing_pin_before_any_acceptance(self) -> None:
        bundle_dir = self.root / "bundle"
        bundle_dir.mkdir()
        (bundle_dir / "bundle.json").write_text(json.dumps({
            "schema": "krr-html-performance-release-bundle-v1", "files": []}), encoding="utf8")
        with self.assertRaises((ValueError, KeyError)):
            evidence.read_retained_rss(gate.Bundle(bundle_dir), {})

    def test_reader_rejects_foreign_condition_input_binary_and_tampered_payload(self) -> None:
        expected: gate.JsonObject = {"catalogCondition": {"condition_id": "condition"},
            "fixture_sha256": "a" * 64, "operation_plan_sha256": "b" * 64,
            "arms": {"candidate": {"binary_sha256": "c" * 64}}}
        document: gate.JsonObject = {"schema": evidence.SCHEMA, "conditionId": "condition",
            "fixtureSha256": "a" * 64, "planSha256": "b" * 64, "candidateBinarySha256": "c" * 64,
            "argv": [], "commandRef": {}, "metricsRef": {}, "lifecycleRef": {},
            "stdoutRef": {}, "stderrRef": {}, "runtimeExecution": {}, "retainedRssBytes": []}
        for key in ("conditionId", "fixtureSha256", "planSha256", "candidateBinarySha256"):
            with self.subTest(key=key):
                changed = dict(document)
                changed[key] = "different"
                bundle, pin = self.bundle_document(changed, key)
                with self.assertRaisesRegex(ValueError, "retention source identity differs"):
                    evidence.read_retained_rss(bundle, {**expected, "memoryRetentionRef": pin})
        bundle, pin = self.bundle_document(document, "tamper")
        bundle.file(pin).write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "original pin mismatch"):
            evidence.read_retained_rss(bundle, {**expected, "memoryRetentionRef": pin})

    def test_real_sample_validator_rejects_frame_time_and_operation_drift(self) -> None:
        expected, sample, plan = self.sample_fixture()
        evidence._validate_sample(expected, 0, json.dumps(sample).encode(), plan)
        mutations = (
            ("frame", ("cold_open", "frame", "pixel_bytes"), 1),
            ("time", ("cold_open", "elapsed_ms"), 3000),
            ("operation", ("post_operation", "catalog_operation", "condition_id"), "other"),
        )
        for label, keys, value in mutations:
            with self.subTest(label=label):
                changed = copy.deepcopy(sample)
                current = cast(gate.JsonObject, changed["phases"])
                for key in keys[:-1]:
                    current = cast(gate.JsonObject, current[key])
                current[keys[-1]] = value
                with self.assertRaises(ValueError):
                    evidence._validate_sample(expected, 0, json.dumps(changed).encode(), plan)

    def test_legacy_bundle_validates_and_rejects_source_environment_and_worker_mismatch(self) -> None:
        bundle, expected = self.legacy_bundle("valid")
        self.assertEqual(evidence.read_retained_rss(bundle, expected), list(map(float, range(1005, 1030))))
        observation = bundle.json(expected["memoryRetentionRef"])
        lifecycle = bundle.json(observation["lifecycleRef"])
        closure = gate._object(lifecycle["nativeRawFdClosure"], "closure")
        self.assertNotIn("environment", closure)
        self.assertNotIn(SECRET_MARKER.encode(), json.dumps(lifecycle).encode())
        for path, _checksum in bundle.files.values():
            self.assertNotIn(SECRET_MARKER.encode(), path.read_bytes())
        for kind in ("source", "environment", "worker", "native_schema", "native_projection", "native_environment"):
            with self.subTest(kind=kind):
                bundle, expected = self.legacy_bundle("bad-" + kind, kind)
                with self.assertRaises(ValueError):
                    evidence.read_retained_rss(bundle, expected)
