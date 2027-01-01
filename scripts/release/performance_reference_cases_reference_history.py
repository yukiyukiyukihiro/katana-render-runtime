from __future__ import annotations
import hashlib
import json
import tempfile
from pathlib import Path
import html_performance_reference as reference
from performance_reference_cases_support import _write
import performance_reference_cases_active_reference_fixture


class ReferenceHistoryCases(performance_reference_cases_active_reference_fixture.ActiveReferenceFixture):
    def test_v3_active_reference_accepts_only_complete_memory_assessments(self) -> None:
        history = self.history()
        history["schema"] = "krr-html-performance-history-v2"
        history["activeReferenceSelectionNote"] = "existing active reference retained"
        rows = history["records"]
        assert isinstance(rows, list) and isinstance(rows[0], dict)
        rows[0]["memoryPolicy"] = self.memory_policy_v3()
        legacy = dict(rows[0])
        legacy["id"] = "legacy-v1"
        legacy.pop("memoryPolicy")
        rows.append(legacy)
        selected = reference.active_reference_at_commit(
            Path("/fixture"), "b" * 40, self.history_query(history),
        )
        self.assertEqual(selected.record_id if selected else None, "first")

        for field, value in (("candidateConditions", 83), ("acceptedConditions", 83),
                             ("warmupCycles", 4), ("measuredCycles", 24),
                             ("retentionEvidenceSha256", "bad")):
            with self.subTest(field=field):
                invalid = json.loads(json.dumps(history))
                records = invalid["records"]
                assert isinstance(records, list) and isinstance(records[0], dict)
                policy = records[0]["memoryPolicy"]
                assert isinstance(policy, dict)
                policy[field] = value
                with self.assertRaises(ValueError):
                    reference.active_reference_at_commit(
                        Path("/fixture"), "b" * 40, self.history_query(invalid),
                    )

        invalid_v1 = self.history()
        records = invalid_v1["records"]
        assert isinstance(records, list) and isinstance(records[0], dict)
        records[0]["memoryPolicy"] = self.memory_policy_v3()
        with self.assertRaisesRegex(ValueError, "v1 history cannot contain"):
            reference.active_reference_at_commit(
                Path("/fixture"), "b" * 40, self.history_query(invalid_v1),
            )

        unknown = json.loads(json.dumps(history))
        unknown["schema"] = "krr-html-performance-history-v3"
        with self.assertRaisesRegex(ValueError, "unsupported reference history"):
            reference.active_reference_at_commit(
                Path("/fixture"), "b" * 40, self.history_query(unknown),
            )

    def test_reference_accepts_mixed_legacy_history_and_rejects_bad_counts(self) -> None:
        for version in ("html-memory-v4", "html-memory-v5", "html-memory-v6"):
            with self.subTest(version=version):
                self.check_reference_accepts_mixed_legacy_history(version)

    def test_history_wrapper_binds_selected_candidate_and_rejects_role_or_pin_changes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            binary = root / "binary"
            binary.write_bytes(b"binary")
            binary_pin = {"path": str(binary), "sha256": hashlib.sha256(binary.read_bytes()).hexdigest()}
            snapshot_pin = _write(root / "snapshot.json", {"records": []})
            build_pin = _write(root / "build.json", {"arm": "candidate"})
            context_pin = _write(root / "context.json", {"inputs": [binary_pin]})
            manifest_pin = _write(root / "bundle.json", {
                "schema": "krr-html-performance-release-bundle-v1", "head": "1" * 40})
            stdout_pin = _write(root / "stdout.json", {"acceptance": True})
            pins = {field: "4" * 64 for field in reference.REFERENCE_BUILD_FIELDS}
            pins.update({"binarySha256": binary_pin["sha256"], "sourceSnapshotSha256": snapshot_pin["sha256"],
                         "buildArtifactSha256": build_pin["sha256"], "contextBeforeSha256": context_pin["sha256"]})
            selection = reference.ActiveReference("first", "1" * 40, manifest_pin["sha256"],
                                                  stdout_pin["sha256"], pins)
            wrapper: dict[str, object] = {
                "schema": "krr-html-performance-reference-history-v1", "recordId": "first",
                "role": "reference-history-first", "referenceKind": "accepted-history-candidate",
                "originalArm": "candidate", "publishedSdk": False, "parentHead": "1" * 40,
                "sourceBundleManifest": manifest_pin, "verifierStdout": stdout_pin,
                "originalBuildArtifact": build_pin, "sourceSnapshot": snapshot_pin,
                "frozenBinary": binary_pin, "parentContextBefore": context_pin,
            }
            wrapper_path = root / "wrapper.json"
            validated: dict[str, object] = {"head": "1" * 40, **pins}
            def resolve(value: object, _label: str) -> Path:
                assert isinstance(value, dict)
                path = value.get("path")
                assert isinstance(path, str)
                return Path(path)
            def validate(_value: object, _selection: reference.ActiveReference) -> dict[str, object]:
                return validated
            for field, replacement in ((None, None), ("role", "reference-parent-371274ed"),
                                       ("originalArm", "baseline"), ("recordId", "other")):
                with self.subTest(field=field):
                    current = dict(wrapper)
                    if field is not None:
                        current[field] = replacement
                    _write(wrapper_path, current)
                    if field is None:
                        result = reference.load_history_reference_proof(
                            wrapper_path, selection, file_resolver=resolve, validate_build=validate)
                        self.assertEqual(result.role, "reference-history-first")
                        self.assertEqual(result.binary_sha256, binary_pin["sha256"])
                    else:
                        with self.assertRaises(ValueError):
                            reference.load_history_reference_proof(
                                wrapper_path, selection, file_resolver=resolve, validate_build=validate)
            _write(wrapper_path, wrapper)
            validated["binarySha256"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "validated build differs"):
                reference.load_history_reference_proof(
                    wrapper_path, selection, file_resolver=resolve, validate_build=validate)
