from __future__ import annotations
import promotion_records
import copy
from unittest.mock import patch
import html_performance_promotion as promotion
import verify_html_performance_evidence as gate
from performance_promotion_cases_support import _memory_v3_assessments, _memory_v4_assessments
import performance_promotion_cases_promotion_memory_policy_fixture


class PromotionMemoryPolicyCases(performance_promotion_cases_promotion_memory_policy_fixture.PromotionMemoryPolicyFixture):
    def test_v1_has_no_new_fields_and_v2_binds_policy_and_retention(self) -> None:
        self.assertEqual(promotion._memory_policy_record(self.bundle, {}), {})
        record = promotion._memory_policy_record(self.bundle, self.summary)
        self.assertEqual(record, {"memoryPolicy": {
            "version": "html-memory-v2", "policySha256": gate._v3_json_digest([self.policy] * 84),
            "retentionEvidenceSha256": gate._v3_json_digest([self.retention] * 84),
            "candidateConditions": 84, "acceptedConditions": 84, "warmupCycles": 5,
            "measuredCycles": 25,
        }})
        self.bundle.file(self.retention).write_text("tampered")
        with self.assertRaisesRegex(ValueError, "original pin mismatch"):
            promotion._memory_policy_record(self.bundle, self.summary)

    def test_v3_binds_assessments_and_retention_digests(self) -> None:
        for original_versions in (("html-memory-v3",),
                                  ("html-memory-v2", "html-memory-v3")):
            assessments = _memory_v3_assessments(original_versions)
            result: gate.JsonObject = {"memoryPolicyVersion": "html-memory-v3",
                                       "retainedMemoryConditions": 84,
                                       "memoryPolicyAssessments": assessments}
            retention = sorted(
                ({"conditionId": gate._text(item["conditionId"], "condition id"),
                  "sha256": gate._text(item["retentionSha256"], "retention SHA256")}
                 for item in assessments),
                key=lambda item: gate._text(item["conditionId"], "condition id"),
            )
            with self.subTest(original_versions=original_versions):
                self.assertEqual(promotion._memory_policy_record(self.bundle, result), {
                    "memoryPolicy": {
                        "version": "html-memory-v3",
                        "policySha256": gate._v3_json_digest(assessments),
                        "retentionEvidenceSha256": gate._v3_json_digest(retention),
                        "candidateConditions": 84, "acceptedConditions": 84,
                        "warmupCycles": 5, "measuredCycles": 25,
                    },
                })

    def test_v3_rejects_incomplete_or_duplicate_assessments(self) -> None:
        assessments = _memory_v3_assessments()
        for result in (
            {"memoryPolicyVersion": "unknown", "retainedMemoryConditions": 84,
             "memoryPolicyAssessments": assessments},
            {"memoryPolicyVersion": "html-memory-v3", "retainedMemoryConditions": 83,
             "memoryPolicyAssessments": assessments},
            {"memoryPolicyVersion": "html-memory-v3", "retainedMemoryConditions": 84,
             "memoryPolicyAssessments": assessments[:-1]},
        ):
            with self.subTest(result=result), self.assertRaisesRegex(ValueError, "promotion|memory policy"):
                promotion._memory_policy_record(self.bundle, result)
        duplicate = copy.deepcopy(assessments)
        duplicate[1]["conditionId"] = duplicate[0]["conditionId"]
        with self.assertRaisesRegex(ValueError, "duplicated"):
            promotion._memory_policy_record(self.bundle, {
                "memoryPolicyVersion": "html-memory-v3", "retainedMemoryConditions": 84,
                "memoryPolicyAssessments": duplicate,
            })
        unknown_version = copy.deepcopy(assessments)
        unknown_version[0]["originalPolicyVersion"] = "html-memory-v4"
        with self.assertRaisesRegex(ValueError, "assessment fields"):
            promotion._memory_policy_record(self.bundle, {
                "memoryPolicyVersion": "html-memory-v3", "retainedMemoryConditions": 84,
                "memoryPolicyAssessments": unknown_version,
            })

    def test_v4_assessments_accept_v2_v3_and_v4_originals(self) -> None:
        for versions in (("html-memory-v2",), ("html-memory-v3",),
                         ("html-memory-v4",), ("html-memory-v2", "html-memory-v3", "html-memory-v4")):
            result: gate.JsonObject = {"memoryPolicyVersion": "html-memory-v4",
                                       "retainedMemoryConditions": 84,
                                       "memoryPolicyAssessments": _memory_v4_assessments(versions)}
            with self.subTest(versions=versions):
                record = promotion._memory_policy_record(self.bundle, result)
                policy = gate._object(record["memoryPolicy"], "memory policy")
                self.assertEqual(policy["version"], "html-memory-v4")
        unknown = {"memoryPolicyVersion": "html-memory-v4", "retainedMemoryConditions": 84,
                   "memoryPolicyAssessments": _memory_v4_assessments(("html-memory-v5",))}
        with self.assertRaisesRegex(ValueError, "assessment fields"):
            promotion._memory_policy_record(self.bundle, unknown)

    def test_v2_rejects_unknown_version_and_incomplete_conditions(self) -> None:
        cases = (({**self.summary, "memoryPolicyVersion": "unknown"}, "version differs"),
                 ({**self.summary, "retainedMemoryConditions": 83}, "all retained-memory"))
        for value, expected_error in cases:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, expected_error):
                promotion._memory_policy_record(self.bundle, value)
        self.bundle.manifest["attempts"] = gate._array(self.bundle.manifest["attempts"], "attempts")[:-1]
        with self.assertRaisesRegex(ValueError, "all retained-memory"):
            promotion._memory_policy_record(self.bundle, self.summary)

    def test_record_adds_only_v2_memory_metadata_to_existing_fields(self) -> None:
        result: gate.JsonObject = {
            "head": self.bundle.manifest["head"], "checks": 1680,
            "htmlStage90": {"acceptance": True, "fontIdentityEquivalence": "established",
                            "minimumScore": 95, "threshold": 90},
        }
        with patch.object(promotion_records, "_candidate_pins", return_value={"pin": "fixture"}):
            v1 = promotion._record(self.bundle, result, {}, "run", "a" * 64, "b" * 64,
                                   "c" * 64, "2026-01-01T00:00:00Z")
            v2 = promotion._record(self.bundle, {**result, **self.summary}, {}, "run",
                                   "a" * 64, "b" * 64, "c" * 64, "2026-01-01T00:00:00Z")
        self.assertNotIn("memoryPolicy", v1)
        self.assertEqual({key: value for key, value in v2.items() if key != "memoryPolicy"}, v1)
        self.assertEqual(v2["memoryPolicy"], promotion._memory_policy_record(self.bundle, self.summary)["memoryPolicy"])

    def test_record_adds_v3_assessment_digest_without_rewriting_other_fields(self) -> None:
        result: gate.JsonObject = {
            "head": self.bundle.manifest["head"], "checks": 1680,
            "htmlStage90": {"acceptance": True, "fontIdentityEquivalence": "established",
                            "minimumScore": 95, "threshold": 90},
            "memoryPolicyVersion": "html-memory-v3", "retainedMemoryConditions": 84,
            "memoryPolicyAssessments": _memory_v3_assessments(),
        }
        v1_result = {key: value for key, value in result.items()
                     if key not in {"memoryPolicyVersion", "retainedMemoryConditions", "memoryPolicyAssessments"}}
        with patch.object(promotion_records, "_candidate_pins", return_value={"pin": "fixture"}):
            v1 = promotion._record(self.bundle, v1_result, {}, "run", "a" * 64, "b" * 64,
                                   "c" * 64, "2026-01-01T00:00:00Z")
            v3 = promotion._record(self.bundle, result, {}, "run", "a" * 64, "b" * 64,
                                   "c" * 64, "2026-01-01T00:00:00Z")
        self.assertEqual({key: value for key, value in v3.items() if key != "memoryPolicy"}, v1)
        self.assertEqual(v3["memoryPolicy"], promotion._memory_policy_record(self.bundle, result)["memoryPolicy"])
