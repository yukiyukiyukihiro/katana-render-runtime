from __future__ import annotations
import promotion_comparison
import promotion_records
import copy
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import IO
from unittest.mock import patch
import html_performance_promotion as promotion
import html_performance_source_reuse_cli as reuse
import run_html_performance as runner
import verify_html_performance_evidence as gate
from performance_promotion_cases_support import _memory_assessments
import performance_promotion_cases_promotion_atomicity_fixture


class PromotionRecordsCases(performance_promotion_cases_promotion_atomicity_fixture.PromotionAtomicityFixture):
    def test_promotion_records_every_accepted_candidate_and_updates_only_on_improvement(self) -> None:
        repository = runner.ROOT
        original = (repository / "docs/performance/html-performance-history.json").read_bytes()
        history = gate._object(json.loads(original), "test history")
        first = gate._objects(history["records"], "test records")[0]
        original_active_id = history["activeReferenceRecordId"]
        original_selection_note = history["activeReferenceSelectionNote"]
        candidate = copy.deepcopy(first)
        candidate["id"] = "new-record"
        candidate["memoryPolicy"] = {
            "version": "html-memory-v7", "policySha256": "a" * 64,
            "retentionEvidenceSha256": "b" * 64, "candidateConditions": 84,
            "acceptedConditions": 84, "warmupCycles": 5, "measuredCycles": 25,
        }
        head = "a" * 40
        for mode in ("accepted", "unchanged", "runtime-changed", "environment-changed", "child-failed",
                     "environment-comparison", "environment-final-reuse", "accepted-reuse", "unchanged-reuse",
                     "v1", "v2", "v3", "v6", "v6-reuse", "short", "unknown", "v1-reuse"):
            with self.subTest(mode=mode), TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                target = root / "docs/performance/html-performance-history.json"
                target.parent.mkdir(parents=True)
                target.write_bytes(original)
                bundle_path = root / "bundle"
                bundle_path.mkdir()
                (bundle_path / "bundle.json").write_text("{}", encoding="utf8")
                candidate["bundleManifestSha256"] = gate.sha256(bundle_path / "bundle.json")
                (root / "tmp").mkdir()
                request = root / "tmp/request.json"
                request.write_bytes(b"request")
                measured: gate.JsonObject = {"memoryPolicyVersion": "html-memory-v7",
                                             "retainedMemoryConditions": 84,
                                             "memoryPolicyAssessments": _memory_assessments("html-memory-v7")}
                if mode.startswith("v1"):
                    measured = {}
                elif mode == "v2":
                    measured["memoryPolicyVersion"] = "html-memory-v2"
                elif mode == "v3":
                    measured["memoryPolicyVersion"] = "html-memory-v3"
                elif mode in ("v6", "v6-reuse"):
                    measured["memoryPolicyVersion"] = "html-memory-v6"
                elif mode == "short":
                    measured["retainedMemoryConditions"] = 83
                elif mode == "unknown":
                    measured["memoryPolicyVersion"] = "unknown"
                reused = {"reuseEligibility": True, "measuredResult": measured}
                bundle = gate.Bundle.__new__(gate.Bundle)
                bundle.manifest = {"head": head}

                def fake_git(_root: Path, *args: str) -> str:
                    return head + "\n" if args[0] == "rev-parse" else original.decode()

                def fake_run(argv: list[str], *, stdout: IO[bytes], stderr: IO[bytes],
                             selected_mode: str = mode, selected_request: Path = request,
                             selected_result: dict[str, object] = reused,
                             selected_measured: gate.JsonObject = measured,
                             **_kwargs: object) -> subprocess.CompletedProcess[bytes]:
                    self.assertTrue(_kwargs.get("env") == dict(os.environ))
                    self.assertIn("--require-current-memory-policy", argv)
                    if selected_mode.endswith("-reuse"):
                        self.assertEqual(argv[-2:], ["--reuse-request", str(selected_request)])
                    stdout.write(json.dumps(selected_result if selected_mode.endswith("-reuse") else selected_measured).encode() + b"\n")
                    if selected_mode == "environment-changed":
                        os.environ["KRR_PROMOTION_TEST_MUTATION"] = "changed"
                    if selected_mode == "child-failed":
                        stderr.write(b"dummy-private-verifier-marker\n")
                    return subprocess.CompletedProcess([], 7 if selected_mode == "child-failed" else 0)

                def fake_measure(*_args: object, selected_mode: str = mode) -> tuple[bool, gate.JsonObject]:
                    if selected_mode == "environment-comparison":
                        os.environ["KRR_PROMOTION_TEST_MUTATION"] = "changed"
                    return not selected_mode.startswith("unchanged"), {}

                reuse_calls = [0]
                def fake_reuse(*_args: object, selected_mode: str = mode,
                               calls: list[int] = reuse_calls,
                               result: dict[str, object] = reused, **_kwargs: object) -> dict[str, object]:
                    calls[0] += 1
                    if selected_mode == "environment-final-reuse" and calls[0] == 2:
                        os.environ["KRR_PROMOTION_TEST_MUTATION"] = "changed"
                    return result

                with (patch.dict(os.environ, {}, clear=False),
                      patch.object(gate, "git", side_effect=fake_git),
                      patch.object(promotion_comparison, "_runtime_identity",
                                   side_effect=["runtime", "changed" if mode == "runtime-changed" else "runtime",
                                                "runtime"]),
                      patch.object(promotion_records, "_schema_validate"),
                      patch.object(reuse, "verify_reuse_request", side_effect=fake_reuse) as verify_reuse,
                      patch.object(subprocess, "run", side_effect=fake_run),
                      patch.object(gate, "Bundle", return_value=bundle),
                      patch.object(promotion_comparison, "_measure", side_effect=fake_measure) as measure,
                      patch.object(promotion_records, "_record", return_value=candidate) as record):
                    request_arg = request if mode.endswith("-reuse") else None
                    if mode.startswith(("accepted", "unchanged")):
                        outcome = promotion.promote(bundle_path, root, root / "tmp/proof", "run", reuse_request=request_arg)
                        self.assertEqual(outcome.record_id, "new-record")
                        expected_status = "recorded" if mode.startswith("unchanged") else "promoted"
                        self.assertEqual(outcome.status, expected_status)
                        updated = gate.read_json(target)
                        self.assertEqual(updated["activeReferenceRecordId"],
                                         original_active_id if expected_status == "recorded" else "new-record")
                        if expected_status == "recorded":
                            self.assertEqual(updated["activeReferenceSelectionNote"], original_selection_note)
                        self.assertEqual(gate._objects(updated["records"], "updated")[0], first)
                        self.assertEqual(gate._objects(updated["records"], "updated")[-1], candidate)
                        self.assertEqual(updated["schema"], "krr-html-performance-history-v2")
                        self.assertEqual((root / "tmp/proof").stat().st_mode & 0o777, 0o700)
                        summary = gate.read_json(root / "tmp/proof/summary.json")
                        self.assertEqual(summary["significantImprovement"], expected_status == "promoted")
                        if request_arg is not None:
                            self.assertEqual(verify_reuse.call_count, 2)
                            self.assertEqual([call.args[0] for call in verify_reuse.call_args_list],
                                             [request, request])
                            self.assertEqual(verify_reuse.call_args.kwargs["expected_measured_dir"], bundle_path)
                            self.assertEqual(verify_reuse.call_args.kwargs["memory_policy_version"],
                                             "html-memory-v7")
                    else:
                        reason = ("requires v7 retained memory" if mode in ("v1", "v2", "v3", "v6", "v6-reuse", "short", "unknown", "v1-reuse") else
                                  "runtime identity changed" if mode == "runtime-changed" else
                                  "environment changed" if mode.startswith("environment-") else
                                  "formal performance verification failed" if mode == "child-failed" else "improvement")
                        with self.assertRaisesRegex(ValueError, reason) as caught:
                            promotion.promote(bundle_path, root, root / "tmp/proof", "run", reuse_request=request_arg)
                        self.assertEqual(target.read_bytes(), original)
                        if mode in ("v1", "v2", "v3", "v6", "v6-reuse", "short", "unknown", "v1-reuse"):
                            measure.assert_not_called()
                            record.assert_not_called()
                        if mode == "child-failed":
                            proof = root / "tmp/proof"
                            self.assertNotIn("dummy-private-verifier-marker", str(caught.exception))
                            self.assertEqual((proof / "verifier.stderr").read_bytes(), b"dummy-private-verifier-marker\n")
                            self.assertEqual(gate.read_json(proof / "exit.json")["exitCode"], 7)
                            self.assertEqual(proof.stat().st_mode & 0o777, 0o700)
