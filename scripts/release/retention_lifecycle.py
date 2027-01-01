from __future__ import annotations

from pathlib import Path
import verify_html_performance_evidence as gate
from retention_provenance import _check_legacy_runtime, _check_native_closure


def _check_lifecycle(bundle: gate.Bundle, expected: gate.JsonObject,
                     document: gate.JsonObject) -> int:
    lifecycle = bundle.json(document.get("lifecycleRef"))
    identity = gate._object(lifecycle.get("identity"), "retention lifecycle identity")
    pid = gate._integer(identity.get("pid"), "retention PID")
    argv = gate._array(lifecycle.get("argv"), "retention argv")
    gate.require(len(argv) == 8, "retention argv count differs")
    unused_output = gate._text(argv[3], "retention unused output")
    catalog = gate._object(expected.get("catalogCondition"), "retention catalog")
    plan = gate._object(expected.get("operationPlanRef"), "retention plan")
    viewport = gate._object(expected.get("viewport"), "retention viewport")
    endpoints = gate._object(expected.get("endpointRefs"), "retention endpoints")
    context = bundle.json(endpoints.get("before"))
    candidate = gate._object(gate._object(expected.get("arms"), "retention arms").get("candidate"),
                             "retention candidate")
    pair = gate._object(expected.get("sourcePair"), "retention source pair")
    is_v3 = pair.get("schema") == "krr-html-performance-source-epoch-v3"
    if is_v3:
        workers = gate._object(context.get("systemWorkers"), "retention workers")
        worker = gate._object(gate._object(workers.get("candidate"), "retention worker").get("worker"),
                              "retention worker pin")
        gate.require(pair.get("beforeContextRef") == endpoints.get("before")
                     and pair.get("endContextRef") == endpoints.get("end"),
                     "retention epoch endpoints differ")
        bundle.json(pair.get("epochContextRef"))
    else:
        proof = bundle.json(candidate.get("build_artifact_ref"))
        gate.require(proof.get("schema") == "krr-html-performance-build-artifact-v3"
                     and proof.get("arm") == "candidate" and proof.get("buildExit") == 0
                     and proof.get("sourceBeforeRef") == pair.get("before")
                     and proof.get("sourceSnapshotRef") == pair.get("snapshot"),
                     "legacy retention build role differs")
        worker = gate._object(proof.get("frozenBinary"), "legacy retention worker")
    gate.require(plan.get("sha256") == expected.get("operation_plan_sha256")
                 and worker.get("sha256") == candidate.get("binary_sha256"),
                 "retention source or worker differs")
    bundle.json(endpoints.get("end"))
    fixed_pair = gate.fixed_source_pair(expected)
    bundle.json(fixed_pair.get("before"))
    bundle.json(fixed_pair.get("snapshot"))
    worker_path = bundle.file(worker)
    bundle.file(plan)
    bundle.file({"path": catalog.get("fixture_path"), "sha256": expected.get("fixture_sha256")})
    gate.require(lifecycle.get("schema") == "krr-performance-command-lifecycle-v1"
                 and lifecycle.get("role") == "worker" and lifecycle.get("exitCode") == 0
                 and lifecycle.get("groupClosed") is True and lifecycle.get("rawFdsClosed") is True
                 and lifecycle.get("failure") is None and lifecycle.get("cleanupFailure") is None
                 and pid > 0 and identity.get("sessionId") == pid and identity.get("processGroupId") == pid
                 and document.get("argv") == argv
                 and argv[0] == worker.get("path") and argv[1] == "--retention"
                 and argv[2] == catalog.get("fixture_path") and Path(unused_output).is_absolute()
                 and argv[4] == plan.get("path")
                 and argv[5:] == [str(viewport["width"]), str(viewport["height"]), str(viewport["scale"])],
                 "retention lifecycle/argv differs")
    command = bundle.json(document.get("commandRef"))
    gate.require(command == {"argv": argv, "kind": "retention-observation"},
                 "retention command differs")
    execution = gate._object(lifecycle.get("runtimeExecution"), "retention execution")
    gate.require(document.get("runtimeExecution") == execution, "retention execution differs")
    binary_before = gate._object(execution.get("binaryIdentityBefore"), "retention binary before")
    binary_after = gate._object(execution.get("binaryIdentityAfter"), "retention binary after")
    attempt: gate.JsonObject = {"workerStarted": True, "binarySha256Before": binary_before.get("sha256"),
        "binarySha256After": binary_after.get("sha256"), "runtimeExecution": execution}
    if is_v3:
        gate.validate_v3_worker_runtime_execution(expected, context, "candidate", attempt, lifecycle)
    else:
        _check_legacy_runtime(bundle, expected, context, execution, worker, worker_path)
    _check_native_closure(bundle, lifecycle, document)
    return pid
