from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import NamedTuple
import html_performance_memory_evidence as memory_evidence
import html_performance_memory_policy as memory_policy
import html_performance_paired_stats as statistics
import html_performance_python_identity as python_identity
import html_performance_source_reuse_cli as reuse
import run_html_performance as runner
import verify_html_performance_evidence as gate


class PromotionResult(NamedTuple):
    record_id: str
    status: str


def _runtime_identity(root: Path) -> str:
    gate.require(root == runner.ROOT, "promotion repository differs from bootstrap root")
    runner._require_private_venv_path()
    runner._verify_prepared_python()
    gate.require(Path(sys.executable).absolute() == runner._venv_python().absolute()
                 and Path(sys.prefix).resolve(strict=True) == runner.VENV.resolve(strict=True),
                 "promotion Python is outside the prepared environment")
    uv_path = os.environ.get(runner.UV_PATH_ENV)
    gate.require(bool(uv_path) and runner._file_sha256(Path(uv_path or "")) == os.environ.get(runner.UV_ENV),
                 "promotion bootstrap tool identity differs")
    identity = python_identity.installed_identity(runner.SCIPY_VERSION, runner.NUMPY_VERSION)
    gate.require(identity == os.environ.get(runner.IDENTITY_ENV)
                 and os.environ.get(runner.VERSION_ENV) == runner.SCIPY_VERSION,
                 "promotion scientific runtime identity differs")
    return identity


def _compare(baseline: list[float], candidate: list[float]) -> bool:
    gate.require(not statistics.evaluate_paired_regression(baseline, candidate).detected_bad,
                 "promotion detected a regression")
    return statistics.evaluate_paired_regression(candidate, baseline).detected_bad


def _measure(bundle: gate.Bundle, result: gate.JsonObject) -> tuple[bool, gate.JsonObject]:
    gate.require(result.get("candidateConditions") == 84
                 and result.get("pairedConditions") == 84
                 and result.get("nonComparableConditions") == 0
                 and result.get("performanceNonregression") is True,
                 "promotion requires all 84 accepted paired conditions")
    attempts = gate._objects(bundle.manifest["attempts"], "promotion attempts")
    gate.require(len(attempts) == 84, "promotion attempt inventory differs")
    improvement = False
    rss_nonregression = True
    elapsed: dict[str, list[float]] = {phase: [] for phase in gate.PHASES}
    rss: dict[str, list[float]] = {phase: [] for phase in gate.PHASES}
    for attempt in attempts:
        expected = bundle.json(attempt["expected"])
        pins = gate._objects(expected["reportPins"], "promotion report pins")
        grouped = gate._group_reports([bundle.file(pin) for pin in pins], expected)
        baseline_samples = memory_evidence._validated_samples(grouped["baseline"])
        candidate_samples = memory_evidence._validated_samples(grouped["candidate"])
        no_scroll = (result.get("memoryPolicyVersion") in memory_policy.NO_SCROLL_TIMING_POLICY_VERSIONS
                     and memory_evidence._proven_no_scroll(baseline_samples)
                     and memory_evidence._proven_no_scroll(candidate_samples))
        for phase in gate.PHASES:
            no_scroll_phase = no_scroll and phase == "full_y"
            baseline_values = memory_evidence._phase_values(baseline_samples, phase, no_scroll=no_scroll_phase)
            candidate_values = memory_evidence._phase_values(candidate_samples, phase, no_scroll=no_scroll_phase)
            for index in range(2):
                baseline, candidate = baseline_values[index], candidate_values[index]
                if index == 0 or result.get("memoryPolicyVersion") not in memory_policy.SUPPORTED_POLICY_VERSIONS:
                    improvement |= _compare(baseline, candidate)
                else:
                    rss_nonregression &= not statistics.evaluate_paired_regression(
                        baseline, candidate,
                    ).detected_bad
                    # WHY: V4受入で許容したRSS増加でも、基準昇格では全RSSの非劣化を求める。
                    improvement |= statistics.evaluate_paired_regression(
                        candidate, baseline,
                    ).detected_bad
                (elapsed if index == 0 else rss)[phase].extend(candidate)
    phases: gate.JsonObject = {}
    for phase in gate.PHASES:
        gate.require(len(elapsed[phase]) == len(rss[phase]) == 2100,
                     "promotion candidate sample inventory differs")
        gate.require(all(value.is_integer() for value in rss[phase]), "RSS is not integral")
        phases[phase] = {
            "maxSampleSeconds": max(elapsed[phase]) / 1000,
            "medianSeconds": gate._percentile(elapsed[phase], 0.5) / 1000,
            "p95Seconds": gate._percentile(elapsed[phase], 0.95) / 1000,
            "maxPeakRssBytes": int(max(rss[phase])),
        }
    return improvement and rss_nonregression, phases


def _verified_reuse(request: Path, root: Path, directory: Path, manifest_sha: str,
                    request_sha: str) -> gate.JsonObject:
    result = reuse.verify_reuse_request(
        request, root, expected_measured_dir=directory,
        expected_measured_manifest_sha256=manifest_sha, expected_request_sha256=request_sha,
        memory_policy_version=memory_policy.CURRENT_ACCEPTANCE_POLICY_VERSION,
    )
    gate.require(result.get("reuseEligibility") is True, "performance reuse is not eligible")
    return result


def improvement_established(directory: Path, root: Path, *, reuse_request: Path | None = None) -> bool:
    """正式な84条件の検証後、同じ補正で改善方向も判定する。"""
    root = root.resolve(strict=True)
    runtime_identity = _runtime_identity(root)
    manifest_sha = gate.sha256(directory / "bundle.json")
    directory = directory.resolve(strict=True)
    request_sha = gate.sha256(reuse_request) if reuse_request is not None else None
    eligibility = (_verified_reuse(reuse_request, root, directory, manifest_sha, request_sha)
                   if reuse_request is not None and request_sha is not None else None)
    result = (gate._object(eligibility.get("measuredResult"), "reused measured result")
              if eligibility is not None else
              gate.verify(directory, root,
                          memory_policy_version=memory_policy.CURRENT_ACCEPTANCE_POLICY_VERSION))
    gate._require_cli_current_memory(result, reused=False)
    gate.require(gate.sha256(directory / "bundle.json") == manifest_sha,
                 "promotion bundle changed during verification")
    improvement, _ = _measure(gate.Bundle(directory), result)
    if reuse_request is not None and request_sha is not None:
        gate.require(_verified_reuse(reuse_request, root, directory, manifest_sha, request_sha) == eligibility,
                     "performance reuse changed during comparison")
    gate.require(gate.sha256(directory / "bundle.json") == manifest_sha,
                 "promotion bundle changed during comparison")
    gate.require(_runtime_identity(root) == runtime_identity,
                 "promotion runtime identity changed")
    return improvement
