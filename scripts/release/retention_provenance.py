from __future__ import annotations

import stat
from pathlib import Path
import produce_html_performance_evidence as producer
import verify_html_performance_evidence as gate
from retention_sample_reader import _native_refs


def _check_legacy_runtime(bundle: gate.Bundle, expected: gate.JsonObject, context: gate.JsonObject,
                          execution: gate.JsonObject, worker: gate.JsonObject, worker_path: Path) -> None:
    gate.require(set(execution) == {"schema", "binaryIdentityBefore", "binaryIdentityAfter",
                    "actualEnvironmentSha256", "keyNames", "keyNamesSha256", "nonMetadataEnvironmentSha256",
                    "metadataKeys", "metadataValuesSha256"}
                 and execution.get("schema") == "krr-html-worker-runtime-execution-v1",
                 "legacy retention runtime execution differs")
    pair = gate.fixed_source_pair(expected)
    source = bundle.json(pair.get("before"))
    bundle.json(pair.get("end"))
    snapshot = gate._object(pair.get("snapshot"), "legacy retention snapshot")
    bundle.json(snapshot)
    root = Path(gate._text(source.get("root"), "legacy source root"))
    gate.require(root.is_absolute(), "legacy source root differs")
    before = gate._object(execution.get("binaryIdentityBefore"), "legacy binary before")
    after = gate._object(execution.get("binaryIdentityAfter"), "legacy binary after")
    gate.require(before == after and set(before) == {"path", "sha256", "size", "device", "inode", "mode", "mtimeNs", "ctimeNs"}
                 and before.get("path") == worker.get("path") and before.get("sha256") == worker.get("sha256")
                 and type(before.get("size")) is int and before.get("size") == worker_path.stat().st_size,
                 "legacy retention binary differs")
    mode = gate._integer(before.get("mode"), "legacy binary mode")
    gate.require(stat.S_ISREG(mode) and mode & 0o111 != 0, "legacy binary mode differs")
    for key in ("device", "inode"):
        gate.require(gate._integer(before.get(key), "legacy binary identity") >= 0, "legacy binary identity differs")
    for key in ("mtimeNs", "ctimeNs"):
        value = gate._text(before.get(key), "legacy binary timestamp")
        gate.require(value.isascii() and value.isdigit() and str(int(value)) == value,
                     "legacy binary timestamp differs")
    _check_legacy_environment(expected, context, execution, root, snapshot)


def _check_legacy_environment(expected: gate.JsonObject, context: gate.JsonObject,
                              execution: gate.JsonObject, root: Path, snapshot: gate.JsonObject) -> None:
    provenance = gate._object(expected.get("provenance"), "legacy retention provenance")
    endpoint = gate._object(gate._object(expected.get("endpointRefs"), "legacy endpoints").get("before"),
                            "legacy before endpoint")
    tool = gate._object(context.get("toolContext"), "legacy tool context")
    values: gate.JsonObject = {"KRR_PERF_RUSTC": provenance.get("rustc"),
        "KRR_PERF_CARGO": provenance.get("cargo"),
        "KRR_PERF_ENVIRONMENT_SHA256": endpoint.get("sha256"),
        "KRR_PERF_LOCK_PATH": str(root / gate.HARNESS_ROOT / "Cargo.lock"),
        "KRR_PERF_SOURCE_SNAPSHOT_PATH": snapshot.get("path")}
    gate.require(all(isinstance(value, str) and bool(value) for value in values.values()),
                 "legacy metadata values differ")
    gate.require(provenance.get("environment_sha256") == endpoint.get("sha256"),
                 "legacy measurement endpoint differs")
    gate.validate_worker_runtime_environment(
        execution, non_metadata_environment_sha=gate._text(tool.get("environmentSha256"), "legacy environment SHA"),
        metadata_values=values,
    )


def _check_native_closure(bundle: gate.Bundle, lifecycle: gate.JsonObject,
                          document: gate.JsonObject) -> None:
    raw = gate._objects(lifecycle.get("raw"), "retention lifecycle raw")
    gate.require(len(raw) == 2 and raw == [document.get("stdoutRef"), document.get("stderrRef")],
                 "retention raw references differ")
    for ref in raw:
        bundle.file(ref)
    native = gate._object(lifecycle.get("nativeRawFdClosure"), "retention FD closure")
    gate.require(set(native) == {"schema", "toolBefore", "toolAfter", "argv", "cwd", "attemptToken",
                 "environmentSha256", "environmentProjection", "identity", "actualExit", "startedNs",
                 "endedNs", "reaped", "groupClosed", "rawFdsClosed", "runLimitSeconds",
                 "cleanupLimitSeconds", "stdout", "stderr", "rawIdentities", "holders", "descendantClosureProved"}
                 and native.get("schema") == "krr-native-raw-fd-closure-v2"
                 and type(native.get("actualExit")) is int and native.get("actualExit") in (0, 1)
                 and native.get("reaped") is True
                 and native.get("groupClosed") is True and native.get("rawFdsClosed") is True
                 and native.get("holders") == [] and native.get("toolBefore") == native.get("toolAfter"),
                 "retention FD closure differs")
    native_refs = _native_refs(lifecycle)
    native_stdout, native_stderr, tool = [bundle.file(ref) for ref in native_refs]
    tool_pin = native_refs[2]
    tool_path = gate._text(tool_pin.get("path"), "retention FD observer path")
    native_identity = gate._object(native.get("identity"), "retention FD observer identity")
    native_pid = gate._integer(native_identity.get("pid"), "retention FD observer PID")
    execution = gate._object(lifecycle.get("runtimeExecution"), "retention execution")
    projection = gate._object(native.get("environmentProjection"), "retention FD observer environment projection")
    environment_keys = ("actualEnvironmentSha256", "keyNames", "keyNamesSha256",
                        "nonMetadataEnvironmentSha256", "metadataKeys", "metadataValuesSha256")
    gate.require(set(projection) == set(environment_keys)
                 and all(execution.get(key) == projection.get(key) for key in environment_keys),
                 "retention observed environment projection differs")
    source_paths = [gate._text(item.get("path"), "retention raw path") for item in raw]
    gate.require(tool_path in ("/usr/sbin/lsof", "/usr/bin/lsof")
                 and type(tool_pin.get("size")) is int and tool.stat().st_size == tool_pin.get("size")
                 and native.get("argv") == [tool_path, "-nP", "-FpgfatiD", "--", *source_paths]
                 and native.get("cwd") == lifecycle.get("cwd")
                 and native_pid > 0 and native_identity.get("sessionId") == native_pid
                 and native_identity.get("processGroupId") == native_pid
                 and native.get("environmentSha256") == execution.get("actualEnvironmentSha256")
                 and not native_stderr.read_bytes(), "retention FD observer differs")
    raw_ids = gate._objects(native.get("rawIdentities"), "retention raw identities")
    gate.require(len(raw_ids) == 2, "retention raw identity count differs")
    identities = [(gate._integer(item.get("device"), "retention raw device"),
                   gate._integer(item.get("inode"), "retention raw inode")) for item in raw_ids]
    gate.require(producer._writable_raw_holders(native_stdout.read_bytes(), identities) == [],
                 "retention writable raw holder remains")
