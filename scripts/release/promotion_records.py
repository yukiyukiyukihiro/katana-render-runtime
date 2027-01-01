from __future__ import annotations

import subprocess
from pathlib import Path
import html_performance_memory_policy as memory_policy
import verify_html_performance_evidence as gate


def _schema_validate(root: Path, payload: bytes) -> None:
    program = ('import {parsePerformanceHistory} from "./scripts/html/performance-history.ts";'
               'parsePerformanceHistory(JSON.parse(await Bun.stdin.text()));')
    subprocess.run(["bun", "-e", program], cwd=root, input=payload, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def _candidate_pins(bundle: gate.Bundle) -> gate.JsonObject:
    first = gate._objects(bundle.manifest["attempts"], "promotion attempts")[0]
    expected = bundle.json(first["expected"])
    candidate = gate._object(gate._object(expected["arms"], "arms")["candidate"], "candidate")
    build_ref = gate._object(candidate["build_artifact_ref"], "build artifact")
    proof = bundle.json(build_ref)
    before = gate._object(gate._object(expected["endpointRefs"], "endpoints")["before"], "before")
    snapshot = gate._object(proof["sourceSnapshotRef"], "source snapshot")
    return {
        "schema": "krr-html-performance-reference-build-pins-v1",
        "buildArtifactSchema": "krr-html-performance-build-artifact-v3",
        "buildArtifactSha256": build_ref["sha256"],
        "sourceSnapshotSha256": snapshot["sha256"],
        "binarySha256": candidate["binary_sha256"],
        "lockSha256": candidate["lock_sha256"],
        "cargoExecutableSha256": gate._object(proof["cargoExecutable"], "cargo")["sha256"],
        "rustcExecutableSha256": gate._object(proof["rustcExecutable"], "rustc")["sha256"],
        "contextBeforeSha256": before["sha256"],
    }


def _memory_policy_record(bundle: gate.Bundle, result: gate.JsonObject) -> gate.JsonObject:
    version = result.get("memoryPolicyVersion")
    if version is None:
        return {}
    attempts = gate._objects(bundle.manifest["attempts"], "memory policy attempts")
    gate.require(len(attempts) == 84 and result.get("retainedMemoryConditions") == 84,
                 "promotion requires all retained-memory conditions")
    if version == "html-memory-v2":
        policies = [bundle.json(attempt["result"])["memoryPolicy"] for attempt in attempts]
        references = [bundle.json(attempt["expected"])["memoryRetentionRef"] for attempt in attempts]
        for reference in references:
            bundle.file(reference)
        return {"memoryPolicy": {
            "version": "html-memory-v2", "policySha256": gate._v3_json_digest(policies),
            "retentionEvidenceSha256": gate._v3_json_digest(references),
            "candidateConditions": 84, "acceptedConditions": 84,
            "warmupCycles": 5, "measuredCycles": 25,
        }}
    version = gate._text(version, "promotion memory policy version")
    supported = memory_policy.SUPPORTED_POLICY_VERSIONS
    gate.require(version in supported, "promotion memory policy version differs")
    assessments = gate._objects(result["memoryPolicyAssessments"], "memory policy assessments")
    gate.require(len(assessments) == 84, "memory policy assessment count differs")
    fields = {"conditionId", "version", "policySha256", "retentionSha256",
              "originalPolicyVersion", "originalPolicySha256"}
    original_versions = supported[:supported.index(version) + 1]
    condition_ids: list[str] = []
    for assessment in assessments:
        gate.require(set(assessment) == fields
                     and assessment.get("version") == version
                     and assessment.get("originalPolicyVersion") in original_versions,
                     "memory policy assessment fields differ")
        condition_ids.append(gate._text(assessment.get("conditionId"), "condition id"))
        for key in ("policySha256", "retentionSha256", "originalPolicySha256"):
            gate.digest(assessment.get(key))
    gate.require(len(condition_ids) == len(set(condition_ids)),
                 "memory policy assessment conditions are duplicated")
    retention = sorted(
        ({"conditionId": gate._text(item["conditionId"], "condition id"),
          "sha256": gate._text(item["retentionSha256"], "retention SHA256")}
         for item in assessments),
        key=lambda item: gate._text(item["conditionId"], "condition id"),
    )
    return {"memoryPolicy": {
        "version": version, "policySha256": gate._v3_json_digest(assessments),
        "retentionEvidenceSha256": gate._v3_json_digest(retention),
        "candidateConditions": 84, "acceptedConditions": 84,
        "warmupCycles": 5, "measuredCycles": 25,
    }}


def _record(bundle: gate.Bundle, result: gate.JsonObject, phases: gate.JsonObject,
            run_id: str, manifest_sha: str, stdout_sha: str, summary_sha: str,
            completed_at: str) -> gate.JsonObject:
    stage = gate._object(result["htmlStage90"], "HTML acceptance")
    gate.require(stage.get("acceptance") is True
                 and stage.get("fontIdentityEquivalence") == "established",
                 "HTML acceptance is not established")
    head = gate._text(result["head"], "verified HEAD")
    gate.require(head == bundle.manifest["head"], "verified bundle HEAD differs")
    return {
        "id": f"html84-{head[:8]}-{run_id}", "sourceCommit": head,
        "verificationCompletedAtUtc": completed_at,
        "bundleManifestSha256": manifest_sha, "referenceBuild": _candidate_pins(bundle),
        "scope": {"catalog": "catalog-stage90", "candidateConditions": 84,
                  "pairedConditions": 84, "candidateOnlyConditions": 0,
                  "trialsPerConditionPerPhase": 25, "candidateSamplesPerPhase": 2100,
                  "candidateAndBaselineSamplesPerPhase": 4200, "phaseRecords": 25200,
                  "checks": result["checks"],
                  "aggregation": "candidate samples pooled across all 84 conditions; no-op phases included"},
        "measuredAcceptance": {"verifierRun": run_id, "verifierExitCode": 0,
                               "performanceNonregression": True,
                               "htmlMinimumScore": stage["minimumScore"],
                               "htmlScoreThreshold": stage["threshold"],
                               "outputFontIdentityEquivalence": "established"},
        "candidatePhaseStatistics": phases,
        "evidence": {"summaryRun": run_id, "summarySha256": summary_sha,
                     "verifierStdoutSha256": stdout_sha},
        "reuseStatus": "historical-result; current-source eligibility must be verified separately",
        **_memory_policy_record(bundle, result),
    }
