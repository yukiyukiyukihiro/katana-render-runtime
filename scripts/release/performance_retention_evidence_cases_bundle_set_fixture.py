from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path
from typing import cast
import html_performance_retention_evidence as evidence
import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate


class BundleSetFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.rows: list[gate.JsonObject] = [
            {"schema": "krr-html-retention-memory-v1", "method": "psutil.Process.memory_info",
             "psutilVersion": "7.2.2", "cycle": cycle, "warmup": cycle < 5, "pid": 123,
             "createTime": 100.0, "rss": 1000 + cycle, "vms": 2000 + cycle,
             "monotonicNs": 10000 + cycle}
            for cycle in range(30)
        ]

    def write_rows(self, rows: list[gate.JsonObject]) -> Path:
        path = self.root / "memory.jsonl"
        path.write_bytes(b"".join(json.dumps(row).encode() + b"\n" for row in rows))
        return path

    def bundle_document(self, value: gate.JsonObject, name: str) -> tuple[gate.Bundle, gate.JsonObject]:
        directory = self.root / name
        directory.mkdir()
        payload = directory / "payload.json"
        payload.write_text(json.dumps(value), encoding="utf8")
        checksum = gate.sha256(payload)
        original = str(self.root / (name + "-original.json"))
        (directory / "bundle.json").write_text(json.dumps({
            "schema": "krr-html-performance-release-bundle-v1", "files": [{
                "originalPath": original, "relativePath": "payload.json", "sha256": checksum}]}), encoding="utf8")
        return gate.Bundle(directory), {"path": original, "sha256": checksum}

    def sample_fixture(self) -> tuple[gate.JsonObject, gate.JsonObject, gate.JsonObject]:
        viewport: gate.JsonObject = {"width": 100, "height": 100, "scale": 1.0}
        resized: gate.JsonObject = {"width": 75, "height": 100, "scale": 1.0}
        catalog: gate.JsonObject = {"condition_id": "condition", "case_id": "case",
                                    "state": "state", "operation_kind": "static"}
        operation_ref: gate.JsonObject = {"path": "/evidence", "sha256": "d" * 64}
        expected: gate.JsonObject = {"viewport": viewport, "catalogCondition": catalog,
            "operationEvidenceRef": operation_ref, "fixture_sha256": "a" * 64,
            "operation_plan_sha256": "b" * 64, "operation": "static",
            "expected_dom_state_sha256": "", "provenance": {"rustc": "r", "cargo": "c", "environment_sha256": "e"},
            "arms": {"candidate": {"binary_sha256": "f" * 64, "source_snapshot_sha256": "s" * 64,
                                    "lock_sha256": "l" * 64}}}
        def frame(view: gate.JsonObject) -> gate.JsonObject:
            return {"viewport": view, "pixel_bytes": cast(int, view["width"]) * 100 * 4, "scroll_y": 0}
        def measurement(view: gate.JsonObject) -> gate.JsonObject:
            return {"elapsed_ms": 1, "peak_rss_bytes": 1, "frame": frame(view)}
        phases: gate.JsonObject = {key: measurement(viewport) for key in gate.PHASES}
        phases["full_y"] = {**measurement(viewport), "max_frame_elapsed_ms": 1, "scroll_steps": 0,
                            "max_scroll": 0, "final_scroll_y": 0, "actual_bottom": True}
        phases["post_operation"] = {"measurement": measurement(viewport), "catalog_operation": {
            **catalog, "operation_evidence_sha256": "d" * 64, "delivery": "measured-close-and-new-session-open"}}
        phases["same_session_resize"] = {"measurement": measurement(resized), "resize_evidence": {
            "from_viewport": viewport, "to_viewport": resized, "generation_before": 1,
            "generation_after": 2, "real_raster_frame": True}}
        sample: gate.JsonObject = {"sample": 0, "viewport": viewport, "phases": phases,
            "catalog_condition": {"profile": "catalog-plan84", **catalog, "operation_evidence_sha256": "d" * 64}}
        plan: gate.JsonObject = {"operationStream": []}
        return expected, sample, plan

    def _legacy_bundle_tail(self, root: Path, stored: dict[str, bytes], expected: gate.JsonObject,
                            sample: gate.JsonObject, plan: gate.JsonObject, worker: gate.JsonObject,
                            execution: gate.JsonObject, environment: dict[str, object],
                            mutation: str) -> tuple[gate.Bundle, gate.JsonObject]:
        del plan
        import hashlib
        def pin(label: str, data: bytes, logical: str | None = None) -> gate.JsonObject:
            path = logical or str(root / label)
            stored[path] = data
            return {"path": path, "sha256": hashlib.sha256(data).hexdigest()}
        def object_pin(label: str, value: gate.JsonObject) -> gate.JsonObject:
            return pin(label, json.dumps(value, sort_keys=True, separators=(",", ":")).encode())
        lines: list[bytes] = []
        for cycle in range(30):
            value = {**sample, "sample": cycle % 5}
            lines.append(f"SAMPLE {cycle} ".encode() + json.dumps(value).encode() + b"\n")
            lines.append(f"READY {cycle}\n".encode())
        stdout = pin("stdout.raw", b"".join(lines))
        stderr = pin("stderr.raw", b"")
        fd_stdout = pin("fd-stdout.raw", b"")
        fd_stderr = pin("fd-stderr.raw", b"")
        tool = {**pin("tool", b"synthetic lsof", "/usr/sbin/lsof"), "size": len(b"synthetic lsof")}
        metrics = pin("memory.jsonl", b"".join(json.dumps(row).encode() + b"\n" for row in self.rows))
        argv = [worker["path"], "--retention", cast(gate.JsonObject, expected["catalogCondition"])["fixture_path"],
                str(root / "unused.json"), cast(gate.JsonObject, expected["operationPlanRef"])["path"],
                "100", "100", "1.0"]
        command = object_pin("command.json", {"argv": argv, "kind": "retention-observation"})
        native: gate.JsonObject = {"schema": "krr-native-raw-fd-closure-v2", "actualExit": 1,
            "reaped": True, "groupClosed": True, "rawFdsClosed": True, "holders": [],
            "toolBefore": tool, "toolAfter": tool, "stdout": fd_stdout, "stderr": fd_stderr,
            "rawIdentities": [{"device": 1, "inode": 2}, {"device": 1, "inode": 3}],
            "identity": {"pid": 456, "sessionId": 456, "processGroupId": 456}, "cwd": str(root),
            "argv": ["/usr/sbin/lsof", "-nP", "-FpgfatiD", "--", stdout["path"], stderr["path"]],
            "attemptToken": "a" * 64, "startedNs": "1", "endedNs": "2",
            "runLimitSeconds": 1, "cleanupLimitSeconds": 10, "descendantClosureProved": False,
            "environmentProjection": producer._worker_environment_projection(cast(dict[str, str], environment)),
            "environmentSha256": producer._environment_sha256(cast(dict[str, str], environment))}
        if mutation == "native_schema":
            native["schema"] = "krr-native-raw-fd-closure-v1"
        elif mutation == "native_projection":
            cast(gate.JsonObject, native["environmentProjection"])["nonMetadataEnvironmentSha256"] = "f" * 64
        elif mutation == "native_environment":
            native["environment"] = environment
        lifecycle = object_pin("lifecycle.json", {"schema": "krr-performance-command-lifecycle-v1",
            "role": "worker", "exitCode": 0, "groupClosed": True, "rawFdsClosed": True,
            "failure": None, "cleanupFailure": None, "cwd": str(root), "argv": argv,
            "identity": {"pid": 123, "sessionId": 123, "processGroupId": 123}, "raw": [stdout, stderr],
            "runtimeExecution": execution, "nativeRawFdClosure": native})
        document = object_pin("observation.json", {"schema": evidence.SCHEMA, "conditionId": "condition",
            "fixtureSha256": expected["fixture_sha256"], "planSha256": expected["operation_plan_sha256"],
            "candidateBinarySha256": worker["sha256"], "argv": argv, "commandRef": command,
            "metricsRef": metrics, "lifecycleRef": lifecycle, "stdoutRef": stdout, "stderrRef": stderr,
            "runtimeExecution": execution, "retainedRssBytes": list(range(1005, 1030))})
        expected["memoryRetentionRef"] = document
        directory = root / "bundle"
        directory.mkdir()
        rows: list[gate.JsonObject] = []
        for index, (original, data) in enumerate(stored.items()):
            relative = f"payload-{index}"
            (directory / relative).write_bytes(data)
            rows.append({"originalPath": original, "relativePath": relative,
                         "sha256": hashlib.sha256(data).hexdigest()})
        (directory / "bundle.json").write_text(json.dumps({
            "schema": "krr-html-performance-release-bundle-v1", "files": rows}), encoding="utf8")
        return gate.Bundle(directory), expected
