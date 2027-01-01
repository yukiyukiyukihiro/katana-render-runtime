from __future__ import annotations
import json
from typing import cast
import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
from performance_retention_evidence_cases_support import SECRET_MARKER
import performance_retention_evidence_cases_bundle_set_fixture


class LegacyBundleFixture(performance_retention_evidence_cases_bundle_set_fixture.BundleSetFixture):
    def legacy_bundle(self, name: str, mutation: str = "") -> tuple[gate.Bundle, gate.JsonObject]:
        root = self.root / name
        root.mkdir()
        stored: dict[str, bytes] = {}

        def pin(label: str, data: bytes, *, logical: str | None = None) -> gate.JsonObject:
            path = logical or str(root / label)
            stored[path] = data
            import hashlib
            return {"path": path, "sha256": hashlib.sha256(data).hexdigest()}

        def object_pin(label: str, value: gate.JsonObject) -> gate.JsonObject:
            return pin(label, json.dumps(value, sort_keys=True, separators=(",", ":")).encode())

        expected, sample, plan = self.sample_fixture()
        fixture = pin("fixture.html", b"<p>synthetic</p>")
        plan_ref = object_pin("plan.json", plan)
        snapshot = object_pin("snapshot.json", {"schema": "synthetic-snapshot"})
        source_root = str(root / "foreign") if mutation == "source" else str(root)
        source = object_pin("source.json", {"root": source_root})
        end_source = object_pin("source-end.json", {"root": source_root})
        base_env = {"SYNTHETIC": SECRET_MARKER}
        before = object_pin("before.json", {"toolContext": {"environmentSha256": producer._environment_sha256(base_env)}})
        after = object_pin("after.json", {"endpoint": "after"})
        environment = {**base_env, "KRR_PERF_RUSTC": "r", "KRR_PERF_CARGO": "c",
            "KRR_PERF_ENVIRONMENT_SHA256": before["sha256"],
            "KRR_PERF_LOCK_PATH": str(root / gate.HARNESS_ROOT / "Cargo.lock"),
            "KRR_PERF_SOURCE_SNAPSHOT_PATH": snapshot["path"]}
        executable = root / "worker"
        executable.write_bytes(b"synthetic worker")
        executable.chmod(0o755)
        worker = pin("worker", executable.read_bytes())
        details = executable.stat()
        binary: gate.JsonObject = {"path": worker["path"], "sha256": worker["sha256"],
            "size": details.st_size, "device": details.st_dev, "inode": details.st_ino,
            "mode": details.st_mode, "mtimeNs": str(details.st_mtime_ns), "ctimeNs": str(details.st_ctime_ns)}
        if mutation == "worker":
            binary["sha256"] = "e" * 64
        execution: gate.JsonObject = {"schema": "krr-html-worker-runtime-execution-v1",
            "binaryIdentityBefore": binary, "binaryIdentityAfter": binary,
            **producer._worker_environment_projection(cast(dict[str, str], environment))}
        if mutation == "environment":
            execution["nonMetadataEnvironmentSha256"] = "f" * 64
        proof = object_pin("build.json", {"schema": "krr-html-performance-build-artifact-v3",
            "arm": "candidate", "buildExit": 0, "frozenBinary": worker,
            "sourceBeforeRef": source, "sourceSnapshotRef": snapshot})
        catalog = cast(gate.JsonObject, expected["catalogCondition"])
        catalog["fixture_path"] = fixture["path"]
        expected.update({"fixture_sha256": fixture["sha256"], "operation_plan_sha256": plan_ref["sha256"],
            "operationPlanRef": plan_ref, "sourcePair": {"before": source, "end": end_source, "snapshot": snapshot},
            "endpointRefs": {"before": before, "end": after}})
        cast(gate.JsonObject, expected["provenance"])["environment_sha256"] = before["sha256"]
        candidate = cast(gate.JsonObject, cast(gate.JsonObject, expected["arms"])["candidate"])
        candidate.update({"binary_sha256": worker["sha256"], "build_artifact_ref": proof})
        return self._legacy_bundle_tail(root, stored, expected, sample, plan, worker, execution, environment, mutation)
