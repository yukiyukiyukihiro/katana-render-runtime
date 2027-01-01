"""Transport and authenticate candidate retention observations."""
from __future__ import annotations

import json
from pathlib import Path
import html_performance_retention_capture as capture_domain
import verify_html_performance_evidence as gate
from retention_sample_reader import (
    SCHEMA as SCHEMA, _metrics as _metrics, _validate_sample as _validate_sample,
    read_diagnostic_rss as read_diagnostic_rss, validate_sample as validate_sample,
)
from retention_lifecycle import _check_lifecycle
from retention_sample_reader import _native_refs, _pin


def write_retention_evidence(output: Path, *, capture: capture_domain.RetentionCapture,
                             expected: gate.JsonObject) -> tuple[gate.JsonObject, list[gate.JsonObject]]:
    """Write a pinned observation and return every referenced transport file."""
    lifecycle = gate.read_json(capture.lifecycle)
    raw = gate._objects(lifecycle.get("raw"), "retention raw streams")
    gate.require(len(raw) == 2 and lifecycle.get("runtimeExecution") == capture.runtime_execution,
                 "retention lifecycle differs")
    condition = gate._object(expected.get("catalogCondition"), "retention condition")
    candidate = gate._object(gate._object(expected.get("arms"), "retention arms").get("candidate"),
                             "retention candidate")
    refs = [_pin(capture.directory / "command.json"), _pin(capture.directory / "memory.jsonl"),
            _pin(capture.lifecycle), *raw, *_native_refs(lifecycle)]
    for ref in refs:
        path = Path(gate._text(ref.get("path"), "retention transport path"))
        gate.require(_pin(path).get("sha256") == ref.get("sha256"), "retention transport bytes differ")
    native = gate._object(lifecycle.get("nativeRawFdClosure"), "retention FD closure")
    raw_ids = gate._objects(native.get("rawIdentities"), "retention raw identities")
    gate.require(len(raw_ids) == 2, "retention raw identity count differs")
    for item, ref in zip(raw_ids, raw, strict=True):
        current = Path(gate._text(ref.get("path"), "retention raw path")).stat()
        gate.require(item.get("device") == current.st_dev and item.get("inode") == current.st_ino,
                     "retention raw identity changed after closure")
    document: gate.JsonObject = {
        "schema": SCHEMA, "conditionId": condition.get("condition_id"),
        "fixtureSha256": expected.get("fixture_sha256"),
        "planSha256": expected.get("operation_plan_sha256"),
        "candidateBinarySha256": candidate.get("binary_sha256"),
        "argv": lifecycle.get("argv"), "commandRef": refs[0], "metricsRef": refs[1],
        "lifecycleRef": refs[2], "stdoutRef": refs[3], "stderrRef": refs[4],
        "runtimeExecution": capture.runtime_execution,
        "retainedRssBytes": _metrics(capture.directory / "memory.jsonl",
                                     gate._integer(gate._object(lifecycle.get("identity"),
                                                               "retention lifecycle identity").get("pid"),
                                                   "retention PID")),
    }
    gate.require(output.is_absolute() and not output.exists(), "retention output already exists or is relative")
    for ref in refs:
        gate.require(_pin(Path(gate._text(ref.get("path"), "retention transport path"))).get("sha256")
                     == ref.get("sha256"), "retention transport changed during projection")
    with output.open("xb") as stream:
        stream.write(json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode() + b"\n")
    document_pin = _pin(output)
    return document_pin, [document_pin, *refs]


def _check_samples(path: Path, expected: gate.JsonObject, plan: gate.JsonObject) -> None:
    with path.open("rb") as stream:
        for cycle in range(capture_domain.TOTAL_CYCLES):
            line = stream.readline(capture_domain.MAX_LINE_BYTES + 1)
            prefix = f"SAMPLE {cycle} ".encode("ascii")
            gate.require(len(line) <= capture_domain.MAX_LINE_BYTES and line.endswith(b"\n")
                         and line.startswith(prefix), "retention sample order differs")
            _validate_sample(expected, cycle, line[len(prefix):-1], plan)
            gate.require(stream.readline(128) == f"READY {cycle}\n".encode("ascii"),
                         "retention barrier order differs")
        gate.require(not stream.read(1), "extra retention output")


def read_retained_rss(bundle: gate.Bundle, expected: gate.JsonObject) -> list[float]:
    """Authenticate the raw 30-cycle observation and return only the 25 measured RSS values."""
    document = bundle.json(expected.get("memoryRetentionRef"))
    catalog = gate._object(expected.get("catalogCondition"), "retention catalog")
    candidate = gate._object(gate._object(expected.get("arms"), "retention arms").get("candidate"),
                             "retention candidate")
    condition_id = gate._text(catalog.get("condition_id"), "retention condition id")
    gate.require(bool(condition_id), "retention condition id missing")
    for value in (expected.get("fixture_sha256"), expected.get("operation_plan_sha256"),
                  candidate.get("binary_sha256")):
        gate.digest(value)
    gate.require(set(document) == {"schema", "conditionId", "fixtureSha256", "planSha256",
                 "candidateBinarySha256", "argv", "commandRef", "metricsRef", "lifecycleRef",
                 "stdoutRef", "stderrRef", "runtimeExecution", "retainedRssBytes"}
                 and document.get("schema") == SCHEMA and document.get("conditionId") == condition_id
                 and document.get("fixtureSha256") == expected.get("fixture_sha256")
                 and document.get("planSha256") == expected.get("operation_plan_sha256")
                 and document.get("candidateBinarySha256") == candidate.get("binary_sha256"),
                 "retention source identity differs")
    pid = _check_lifecycle(bundle, expected, document)
    _check_samples(bundle.file(document.get("stdoutRef")), expected,
                   bundle.json(expected.get("operationPlanRef")))
    values = _metrics(bundle.file(document.get("metricsRef")), pid)
    projection = gate._array(document.get("retainedRssBytes"), "retention RSS projection")
    gate.require(all(type(value) is int for value in projection) and projection == values,
                 "retention RSS projection differs")
    return [float(value) for value in values]
