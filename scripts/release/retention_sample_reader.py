from __future__ import annotations

import json
from pathlib import Path
import html_performance_retention_capture as capture_domain
import verify_html_performance_evidence as gate


SCHEMA = "krr-html-retention-observation-v1"


def validate_sample(expected: gate.JsonObject, cycle: int, raw: bytes) -> None:
    """Validate a sample using the existing report contract, without asserting wrapper provenance."""
    plan_ref = gate._object(expected.get("operationPlanRef"), "retention operation plan")
    plan_path = Path(gate._text(plan_ref.get("path"), "retention plan path"))
    gate.require(_pin(plan_path).get("sha256") == plan_ref.get("sha256"), "retention plan bytes differ")
    _validate_sample(expected, cycle, raw, gate.read_json(plan_path))


def _validate_sample(expected: gate.JsonObject, cycle: int, raw: bytes, plan: gate.JsonObject) -> None:
    sample = gate._object(json.loads(raw, object_pairs_hook=gate.unique_object), "retention sample")
    gate.require(type(sample.get("sample")) is int and sample.get("sample") == cycle % 5
                 and sample.get("viewport") == expected.get("viewport"),
                 "retention sample identity differs")
    arms = gate._object(expected.get("arms"), "retention arms")
    candidate = gate._object(arms.get("candidate"), "retention candidate")
    provenance = gate._object(expected.get("provenance"), "retention provenance")
    catalog = gate._object(expected.get("catalogCondition"), "retention catalog")
    report: gate.JsonObject = {
        "arm": "candidate", "source_sha256": expected.get("fixture_sha256"),
        "viewport": expected.get("viewport"), "operation_plan_sha256": expected.get("operation_plan_sha256"),
        "operation": expected.get("operation"), "expected_dom_state_sha256": expected.get("expected_dom_state_sha256"),
        "provenance": {"binary_sha256": candidate.get("binary_sha256"),
                       "source_snapshot_sha256": candidate.get("source_snapshot_sha256"),
                       "deps_lock_sha256": candidate.get("lock_sha256"), **provenance},
        "catalog_condition": catalog, "condition_id": catalog.get("condition_id"),
        "case_id": catalog.get("case_id"), "state": catalog.get("state"),
        "operation_kind": catalog.get("operation_kind"),
        "operation_evidence_ref": expected.get("operationEvidenceRef"),
        "sample_count": 1, "samples": [sample],
    }
    gate._validate_report(report, expected)
    gate.validate_measurement_sample(sample, expected, plan, candidate=True)


def _metrics(path: Path, pid: int, *, total_cycles: int = capture_domain.TOTAL_CYCLES) -> list[int]:
    rows: list[int] = []
    identity: float | None = None
    previous = -1
    with path.open("rb") as stream:
        for cycle in range(total_cycles):
            line = stream.readline(capture_domain.MAX_LINE_BYTES + 1)
            gate.require(bool(line) and len(line) <= capture_domain.MAX_LINE_BYTES and line.endswith(b"\n"),
                         "retention memory row missing or too large")
            row = gate._object(json.loads(line, object_pairs_hook=gate.unique_object), "retention memory row")
            gate.require(set(row) == {"schema", "method", "psutilVersion", "cycle", "warmup", "pid", "createTime",
                                      "rss", "vms", "monotonicNs"}
                         and row.get("schema") == "krr-html-retention-memory-v1"
                         and row.get("method") == "psutil.Process.memory_info" and row.get("psutilVersion") == "7.2.2"
                         and type(row.get("cycle")) is int and row.get("cycle") == cycle
                         and type(row.get("warmup")) is bool and row.get("warmup") == (cycle < 5)
                         and type(row.get("pid")) is int and row.get("pid") == pid,
                         "retention memory identity differs")
            created = gate._nonnegative_number(row.get("createTime"), "retention process creation time")
            gate.require(created > 0 and (identity is None or created == identity), "retention process identity differs")
            identity = created
            monotonic = gate._integer(row.get("monotonicNs"), "retention monotonic clock")
            rss = gate._integer(row.get("rss"), "retention RSS")
            vms = gate._integer(row.get("vms"), "retention VMS")
            gate.require(monotonic > previous and rss > 0 and vms > 0, "retention memory values differ")
            previous = monotonic
            if cycle >= capture_domain.WARMUP_CYCLES:
                rows.append(rss)
        gate.require(not stream.read(1), "extra retention memory row")
    return rows


def read_diagnostic_rss(capture: capture_domain.RetentionCapture) -> list[int]:
    lifecycle = gate.read_json(capture.lifecycle)
    identity = gate._object(lifecycle.get("identity"), "diagnostic retention identity")
    argv = gate._array(lifecycle.get("argv"), "diagnostic retention argv")
    gate.require(len(argv) == 8 and argv[1] == "--retention-diagnostic"
                 and lifecycle.get("runtimeExecution") == capture.runtime_execution,
                 "diagnostic retention lifecycle differs")
    return _metrics(
        capture.directory / "memory.jsonl", gate._integer(identity.get("pid"), "diagnostic retention PID"),
        total_cycles=capture_domain.WARMUP_CYCLES + capture_domain.DIAGNOSTIC_MEASUREMENT_CYCLES,
    )


def _pin(path: Path) -> gate.JsonObject:
    resolved = path.resolve(strict=True)
    gate.require(path.is_absolute() and path == resolved and path.is_file() and not path.is_symlink(),
                 "retention evidence file identity differs")
    return {"path": str(path), "sha256": gate.sha256(path)}


def _native_refs(lifecycle: gate.JsonObject) -> list[gate.JsonObject]:
    native = gate._object(lifecycle.get("nativeRawFdClosure"), "retention FD closure")
    return [gate._object(native.get(name), "retention native reference")
            for name in ("stdout", "stderr", "toolBefore")]
