from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
import verify_html_performance_evidence as gate
import html_performance_host_load as host_load
import html_performance_reference as reference

from producer_batch import _same_arm_identity
from producer_files import _validate_planned_executable
from producer_input_types import ArmPin, FilePin


def _validate_resume_worker_roles(
    bundle: gate.Bundle, receipt: Mapping[str, object], expected: gate.JsonObject,
    arms: Mapping[str, ArmPin], context_value: gate.JsonObject,
    reference_proof: reference.ReferenceParentProof | None,
) -> None:
    artifacts = gate._object(receipt.get("buildArtifacts"), "resume build artifacts")
    workers = gate._object(context_value.get("systemWorkers"), "resume workers")
    old_arms = gate._object(expected.get("arms"), "resume expected arms")
    for role, arm_id in (("baseline", gate.baseline_arm_id(expected)), ("candidate", "candidate")):
        arm = gate._object(old_arms.get(arm_id), "resume expected arm")
        artifact = gate._object(artifacts.get(role), "resume build artifact")
        gate.require(_same_arm_identity(arm, gate._object(arms.get(arm_id), "current arm")),
                     "resume build pins differ")
        gate.require(arm.get("build_artifact_ref") == artifact
                     and gate._object(arms.get(arm_id), "current arm").get("build_artifact_ref") == artifact,
                     "resume role artifact differs")
        proof = bundle.json(artifact)
        frozen = gate._object(proof.get("frozenBinary"), "resume frozen binary")
        worker = gate._object(gate._object(workers.get(role), "resume worker observation").get("worker"),
                              "resume worker pin")
        physical = bundle.file(frozen)
        gate.require(worker.get("sha256") == frozen.get("sha256") == arm.get("binary_sha256"),
                     "resume worker role differs")
        if role == "baseline" and reference_proof is not None and reference_proof.transport_sources:
            _validate_planned_executable(proof, worker, reference_proof=reference_proof)
            bundle.file(worker)
        else:
            gate.require(worker.get("path") in (frozen.get("path"), str(physical)),
                         "resume worker role differs")
        if role == "candidate":
            origin = gate._object(context_value.get("epochOrigin"), "resume epoch origin")
            gate.require(artifact == origin.get("artifact") and worker == frozen,
                         "resume candidate origin differs")


def _validate_legacy_resume_contexts(
    receipt: Mapping[str, object], bundle: gate.Bundle, head: str, source: gate.JsonObject,
    before_context: Mapping[str, object], after_context: Mapping[str, object],
) -> None:
    gate.require(receipt.get("head") == head, "resume batch HEAD differs")
    source_refs = gate._object(receipt.get("source"), "resume source refs")
    context_refs = gate._object(receipt.get("contexts"), "resume context refs")
    gate.require(bundle.json(source_refs["before"]) == source,
                 "resume source-before differs")
    gate.require(bundle.json(context_refs["before"]) == before_context,
                 "resume context-before differs")
    gate.require(bundle.json(context_refs["end"]) == after_context,
                 "resume context-end differs")


def _require_cpu_busy_resume(bundle: gate.Bundle, attempts: Sequence[Mapping[str, FilePin]]) -> None:
    for attempt in attempts:
        manifest = bundle.json(attempt["pairManifest"])
        seen = 0
        for row in gate._objects(manifest.get("order"), "resume pair order"):
            for worker in gate._objects(row.get("workerAttempts"), "resume worker attempts"):
                record = bundle.json(worker["attemptRecord"])
                gate.require(record == {key: value for key, value in worker.items() if key != "attemptRecord"},
                             "resume worker attempt differs")
                tag = gate._object(record.get("hostLoad"), "resume host CPU load")
                gate.require(set(tag) == {"schema", "method", "version", "sampleIntervalSeconds",
                                          "intervalBeforeSeconds", "intervalDuringSeconds",
                                          "cpuTimesBefore", "cpuTimesDuring"}
                             and tag.get("schema") == "krr-host-cpu-busy-v1"
                             and tag.get("method") == "psutil.cpu_times_percent"
                             and tag.get("version") == host_load.VERSION
                             and tag.get("sampleIntervalSeconds") == host_load.INTERVAL_SECONDS,
                             "resume host CPU observation differs")
                before = tag.get("intervalBeforeSeconds")
                gate.require(not isinstance(before, bool) and isinstance(before, (int, float))
                             and math.isfinite(before) and before > 0,
                             "resume host CPU interval is invalid")
                gate.require(host_load.ratio_from_times(tag.get("cpuTimesBefore")) == record.get("loadRatioBefore"),
                             "resume host CPU ratio differs")
                during = tag.get("intervalDuringSeconds")
                if record.get("reason") == "host load observation unavailable":
                    gate.require(record.get("accepted") is False
                                 and record.get("loadRatioAfter") is None
                                 and not isinstance(during, bool) and isinstance(during, (int, float))
                                 and math.isfinite(during) and during >= host_load.INTERVAL_SECONDS,
                                 "resume unavailable host CPU observation differs")
                    try:
                        host_load.ratio_from_times(tag.get("cpuTimesDuring"))
                    except host_load.NoObservation:
                        pass
                    else:
                        raise ValueError("resume host CPU observation was available")
                else:
                    gate.require(not isinstance(during, bool) and isinstance(during, (int, float))
                                 and math.isfinite(during) and during >= host_load.INTERVAL_SECONDS,
                                 "resume host CPU interval is invalid")
                    gate.require(host_load.ratio_from_times(tag.get("cpuTimesDuring")) == record.get("loadRatioAfter"),
                                 "resume host CPU ratio differs")
                seen += 1
        gate.require(seen > 0, "resume worker CPU observations are absent")
