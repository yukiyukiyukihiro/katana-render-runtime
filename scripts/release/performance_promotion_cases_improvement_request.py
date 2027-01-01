from __future__ import annotations
import promotion_comparison
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import html_performance_promotion as promotion
import html_performance_source_reuse_cli as reuse
import verify_html_performance_evidence as gate
from performance_promotion_cases_support import _memory_assessments
import performance_promotion_cases_promotion_atomicity_fixture


class ImprovementRequestCases(performance_promotion_cases_promotion_atomicity_fixture.PromotionAtomicityFixture):
    def test_improvement_uses_separately_bound_reuse_request(self) -> None:
        root, bundle, request = self.reuse_fixture()
        measured: gate.JsonObject = {"memoryPolicyVersion": "html-memory-v7",
                                    "retainedMemoryConditions": 84,
                                    "memoryPolicyAssessments": _memory_assessments("html-memory-v7")}
        result: gate.JsonObject = {"reuseEligibility": True, "measuredResult": measured}
        with (patch.object(promotion_comparison, "_runtime_identity", return_value="runtime"),
              patch.object(reuse, "verify_reuse_request", return_value=result) as verify,
              patch.object(gate, "verify", side_effect=AssertionError("unbound verification")),
              patch.object(gate, "Bundle", return_value=object()),
              patch.object(promotion_comparison, "_measure", return_value=(True, {})) as measure):
            self.assertTrue(promotion.improvement_established(bundle, root, reuse_request=request))
        self.assertGreaterEqual(verify.call_count, 2)
        self.assertEqual(verify.call_args.kwargs["expected_measured_dir"], bundle)
        self.assertEqual(verify.call_args.kwargs["expected_measured_manifest_sha256"], gate.sha256(bundle / "bundle.json"))
        self.assertEqual(verify.call_args.kwargs["expected_request_sha256"], gate.sha256(request))
        self.assertEqual([call.args[0] for call in verify.call_args_list], [request, request])
        self.assertEqual([call.kwargs["memory_policy_version"] for call in verify.call_args_list],
                         ["html-memory-v7", "html-memory-v7"])
        measure.assert_called_once_with(unittest.mock.ANY, measured)

    def test_improvement_requires_current_memory_policy_for_fresh_and_reused_results(self) -> None:
        root, bundle, request = self.reuse_fixture()
        result: gate.JsonObject = {"memoryPolicyVersion": "html-memory-v7",
                                   "retainedMemoryConditions": 84,
                                   "memoryPolicyAssessments": _memory_assessments("html-memory-v7")}
        with (patch.object(promotion_comparison, "_runtime_identity", return_value="runtime"),
              patch.object(gate, "verify", return_value=result) as verify,
              patch.object(gate, "Bundle", return_value=object()),
              patch.object(promotion_comparison, "_measure", return_value=(True, {}))):
            self.assertTrue(promotion.improvement_established(bundle, root))
        self.assertEqual(verify.call_args.kwargs["memory_policy_version"], "html-memory-v7")

        v6: gate.JsonObject = {"memoryPolicyVersion": "html-memory-v6",
                                "retainedMemoryConditions": 84,
                                "memoryPolicyAssessments": _memory_assessments("html-memory-v6")}
        with (patch.object(promotion_comparison, "_runtime_identity", return_value="runtime"),
              patch.object(gate, "verify", return_value=v6),
              patch.object(gate, "Bundle", return_value=object()),
              patch.object(promotion_comparison, "_measure", return_value=(True, {})) as measure):
            with self.assertRaisesRegex(ValueError, "requires v7 retained memory"):
                promotion.improvement_established(bundle, root)
        measure.assert_not_called()

        reused_v6: gate.JsonObject = {"reuseEligibility": True, "measuredResult": v6}
        with (patch.object(promotion_comparison, "_runtime_identity", return_value="runtime"),
              patch.object(reuse, "verify_reuse_request", return_value=reused_v6),
              patch.object(gate, "Bundle", return_value=object()),
              patch.object(promotion_comparison, "_measure", return_value=(True, {})) as measure):
            with self.assertRaisesRegex(ValueError, "requires v7 retained memory"):
                promotion.improvement_established(bundle, root, reuse_request=request)
        measure.assert_not_called()

        legacy: gate.JsonObject = {"candidateConditions": 84}
        with (patch.object(promotion_comparison, "_runtime_identity", return_value="runtime"),
              patch.object(gate, "verify", return_value=legacy),
              patch.object(gate, "Bundle", return_value=object()),
              patch.object(promotion_comparison, "_measure", return_value=(True, {}))):
            with self.assertRaisesRegex(ValueError, "v7 retained memory"):
                promotion.improvement_established(bundle, root)

    def test_improvement_rejects_mismatched_or_changed_request(self) -> None:
        root, bundle, request = self.reuse_fixture()
        for reason in ("request measured bundle differs", "source changed", "request file changed"):
            with self.subTest(reason=reason), patch.object(promotion_comparison, "_runtime_identity", return_value="runtime"), \
                 patch.object(reuse, "verify_reuse_request", side_effect=ValueError(reason)):
                with self.assertRaisesRegex(ValueError, reason):
                    promotion.improvement_established(bundle, root, reuse_request=request)

    def test_cli_forwards_separate_reuse_request(self) -> None:
        output = io.StringIO()
        with (patch.object(sys, "argv", ["promotion", "--repo", "/repo", "--evidence-dir", "/bundle",
                                        "--promotion-evidence-dir", "/proof", "--run-id", "run",
                                        "--reuse-request", "/request"]),
              patch.object(promotion, "promote",
                           return_value=promotion.PromotionResult("record", "recorded")) as promote,
              contextlib.redirect_stdout(output)):
            self.assertEqual(promotion.main(), 0)
        self.assertEqual(promote.call_args.kwargs["reuse_request"], Path("/request"))
        self.assertEqual(json.loads(output.getvalue()), {"status": "recorded", "recordId": "record"})

    def test_changed_bundle_is_rejected_after_formal_verification(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "bundle.json"
            manifest.write_bytes(b"original")

            def altered(_directory: Path, _root: Path, *,
                        memory_policy_version: str | None = None) -> gate.JsonObject:
                self.assertEqual(memory_policy_version, "html-memory-v7")
                manifest.write_bytes(b"modified")
                return {"memoryPolicyVersion": "html-memory-v7",
                        "retainedMemoryConditions": 84,
                        "memoryPolicyAssessments": _memory_assessments("html-memory-v7")}

            with (patch.object(gate, "verify", side_effect=altered),
                  patch.object(promotion_comparison, "_runtime_identity", return_value="runtime")):
                with self.assertRaisesRegex(ValueError, "bundle changed"):
                    promotion.improvement_established(root, root)
