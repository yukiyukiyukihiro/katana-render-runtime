from __future__ import annotations

import json
from pathlib import Path
from html_performance_memory_policy import LEGACY_POLICY_VERSION, SUPPORTED_POLICY_VERSIONS
from performance_proof_model import (
    ActiveReference, GitQuery, HISTORY_PATH, REFERENCE_BUILD_FIELDS, _require, _sha, _text,
    _unique_object,
)


def active_reference_at_commit(root: Path, revision: str, git_query: GitQuery, *,
                               allow_legacy_missing: bool = False) -> ActiveReference | None:
    """Read the selection from the measured commit, never from the working tree."""
    _require(len(revision) == 40 and all(c in "0123456789abcdef" for c in revision),
             "reference selection revision is invalid")
    found = git_query(root, ("ls-tree", "--name-only", revision, "--", HISTORY_PATH)).splitlines()
    if not found:
        _require(allow_legacy_missing, "reference history is absent at selected commit")
        return None
    _require(found == [HISTORY_PATH], "reference history Git tree differs")
    history = json.loads(git_query(root, ("show", f"{revision}:{HISTORY_PATH}")),
                         object_pairs_hook=_unique_object)
    if not isinstance(history, dict):
        raise ValueError("unsupported reference history")
    schema = history.get("schema")
    if not isinstance(schema, str) or schema not in (
        "krr-html-performance-history-v1", "krr-html-performance-history-v2",
    ):
        raise ValueError("unsupported reference history")
    if schema == "krr-html-performance-history-v2":
        _text(history.get("activeReferenceSelectionNote"), "active reference selection note")
    active = _text(history.get("activeReferenceRecordId"), "active reference id")
    records = history.get("records")
    if not isinstance(records, list) or not records or any(not isinstance(row, dict) for row in records):
        raise ValueError("reference history records are invalid")
    for row in records:
        if "memoryPolicy" not in row:
            continue
        if schema == "krr-html-performance-history-v1":
            raise ValueError("v1 history cannot contain memory policy metadata")
        scope = row.get("scope")
        acceptance = row.get("measuredAcceptance")
        if not isinstance(scope, dict) or not isinstance(acceptance, dict):
            raise ValueError("memory policy admission fields are missing")
        _validate_memory_policy(row, scope, acceptance, schema)
    ids = [_text(row.get("id"), "reference record id") for row in records]
    _require(len(ids) == len(set(ids)) and ids.count(active) == 1, "reference record identity differs")
    record = records[ids.index(active)]
    return _active_record(record, active)


def _active_record(record: dict[str, object], active: str) -> ActiveReference:
    source_head = _text(record.get("sourceCommit"), "reference source commit")
    _require(len(source_head) == 40 and all(c in "0123456789abcdef" for c in source_head),
             "reference source commit is invalid")
    acceptance = record.get("measuredAcceptance")
    scope = record.get("scope")
    evidence = record.get("evidence")
    pins = record.get("referenceBuild")
    if not all(isinstance(item, dict) for item in (acceptance, scope, evidence, pins)):
        raise ValueError("reference record admission fields are missing")
    assert isinstance(acceptance, dict) and isinstance(scope, dict)
    assert isinstance(evidence, dict) and isinstance(pins, dict)
    score = acceptance.get("htmlMinimumScore")
    threshold = acceptance.get("htmlScoreThreshold")
    phases = record.get("candidatePhaseStatistics")
    phase_names = {"cold_open", "warm_open", "re_display", "full_y", "post_operation", "same_session_resize"}
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        raise ValueError("reference score is invalid")
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)):
        raise ValueError("reference threshold is invalid")
    _require(type(acceptance.get("verifierExitCode")) is int
             and acceptance.get("verifierExitCode") == 0
             and acceptance.get("performanceNonregression") is True
             and acceptance.get("outputFontIdentityEquivalence") == "established"
             and type(scope.get("candidateConditions")) is int
             and scope.get("candidateConditions") == 84
             and 100.0 >= float(score) >= float(threshold) >= 90.0,
             "reference record is not an accepted complete candidate")
    _require(isinstance(phases, dict) and set(phases) == phase_names,
             "reference phase inventory differs")
    assert isinstance(phases, dict)
    for phase in phases.values():
        if not isinstance(phase, dict):
            raise ValueError("reference phase is invalid")
        duration = phase.get("maxSampleSeconds")
        _require(not isinstance(duration, bool) and isinstance(duration, (int, float))
                 and 0 <= duration < 3.0, "reference phase exceeds the performance limit")
    _require(pins.get("schema") == "krr-html-performance-reference-build-pins-v1"
             and pins.get("buildArtifactSchema") == "krr-html-performance-build-artifact-v3"
             and set(pins) == REFERENCE_BUILD_FIELDS | {"schema", "buildArtifactSchema"},
             "reference build pin schema differs")
    return ActiveReference(active, source_head, _sha(record.get("bundleManifestSha256"), "bundle manifest"),
                           _sha(evidence.get("verifierStdoutSha256"), "verifier stdout"),
                           {field: _sha(pins[field], field) for field in REFERENCE_BUILD_FIELDS})


def _validate_memory_policy(record: dict[str, object], scope: dict[str, object],
                            acceptance: dict[str, object], history_schema: str) -> None:
    if "memoryPolicy" not in record:
        return
    if history_schema == "krr-html-performance-history-v1":
        raise ValueError("v1 history cannot contain memory policy metadata")
    policy = record.get("memoryPolicy")
    fields = {"version", "policySha256", "retentionEvidenceSha256", "candidateConditions",
              "acceptedConditions", "warmupCycles", "measuredCycles"}
    if not isinstance(policy, dict) or set(policy) != fields:
        raise ValueError("memory policy metadata is invalid")
    version = policy.get("version")
    _require(version in SUPPORTED_POLICY_VERSIONS, "memory policy version differs")
    _sha(policy.get("policySha256"), "memory policy SHA256")
    _sha(policy.get("retentionEvidenceSha256"), "retention evidence SHA256")
    candidate_conditions = policy.get("candidateConditions")
    accepted_conditions = policy.get("acceptedConditions")
    _require(type(candidate_conditions) is int and candidate_conditions > 0
             and candidate_conditions == scope.get("candidateConditions")
             and (version == LEGACY_POLICY_VERSION or candidate_conditions == 84),
             "memory policy candidate conditions differ from scope")
    _require(type(accepted_conditions) is int and accepted_conditions == candidate_conditions
             and (version == LEGACY_POLICY_VERSION or accepted_conditions == 84),
             "memory policy accepted conditions differ")
    _require(type(policy.get("warmupCycles")) is int and policy.get("warmupCycles") == 5
             and type(policy.get("measuredCycles")) is int and policy.get("measuredCycles") == 25,
             "memory policy cycle counts differ")
    _require(acceptance.get("performanceNonregression") is True,
             "memory policy requires performance nonregression")
