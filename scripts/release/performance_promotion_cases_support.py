from __future__ import annotations
import hashlib
from unittest.mock import Mock
import verify_html_performance_evidence as gate


def _memory_v3_assessments(
    original_versions: tuple[str, ...] = ("html-memory-v2",),
) -> list[gate.JsonObject]:
    return [
        {"conditionId": f"condition-{index:02}", "version": "html-memory-v3",
         "policySha256": hashlib.sha256(f"policy-{index}".encode()).hexdigest(),
         "retentionSha256": hashlib.sha256(f"retention-{index}".encode()).hexdigest(),
         "originalPolicyVersion": original_versions[index % len(original_versions)],
         "originalPolicySha256": hashlib.sha256(f"legacy-{index}".encode()).hexdigest()}
        for index in range(84)
    ]


def _memory_v4_assessments(
    original_versions: tuple[str, ...] = ("html-memory-v2",),
) -> list[gate.JsonObject]:
    return [{**row, "version": "html-memory-v4"}
            for row in _memory_v3_assessments(original_versions)]


def _memory_assessments(version: str) -> list[dict[str, object]]:
    return [{**row, "version": version} for row in _memory_v4_assessments()]


def _measurement_fixture(memory_policy_version: str) -> tuple[Mock, gate.JsonObject]:
    bundle = Mock(spec=gate.Bundle)
    bundle.manifest = {"attempts": [{"expected": {}} for _ in range(84)]}
    bundle.json.return_value = {"reportPins": []}
    result: gate.JsonObject = {
        "candidateConditions": 84,
        "pairedConditions": 84,
        "nonComparableConditions": 0,
        "performanceNonregression": True,
        "memoryPolicyVersion": memory_policy_version,
    }
    return bundle, result


def _measurement_sample(time: float, rss: int) -> gate.JsonObject:
    phase: gate.JsonObject = {"elapsed_ms": time, "peak_rss_bytes": rss}
    return {"phases": {
        name: ({"measurement": dict(phase)} if name in ("post_operation", "same_session_resize")
               else dict(phase))
        for name in gate.PHASES
    }}


def _grouped_samples(
    baseline_time: float,
    baseline_rss: int,
    candidate_time: float,
    candidate_rss: int,
) -> dict[str, dict[int, gate.JsonObject]]:
    return {
        arm: {pair: {"samples": [_measurement_sample(time, rss) for _ in range(5)],
                     "measurement_executed": True, "pair_index": pair, "sample_count": 5}
              for pair in range(5)}
        for arm, time, rss in (("baseline", baseline_time, baseline_rss),
                               ("candidate", candidate_time, candidate_rss))
    }
