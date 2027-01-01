from __future__ import annotations
import runtime_cas_files

import hashlib
import json
import os
import re
import stat
from collections.abc import Mapping
from pathlib import Path
from moon_probe_inputs import (
    moon_json_object,
)
from runtime_cas_paths import RUNTIME_CAS_PRODUCER, RUNTIME_CAS_TASK


def _runtime_cas_action(cache_root: Path, run_dir: Path, label: str) -> dict[str, object]:
    report_path = cache_root / "runReport.json"
    report_bytes = runtime_cas_files._runtime_cas_safe_file(report_path)
    snapshot = run_dir / f"{label}.runReport.json"
    snapshot.write_bytes(report_bytes)
    report = moon_json_object(json.loads(report_bytes))
    actions = report.get("actions")
    if not isinstance(actions, list):
        raise RuntimeError("Moon run report has no action list")
    matches = []
    for raw_action in actions:
        action = moon_json_object(raw_action)
        node = moon_json_object(action.get("node"))
        params = moon_json_object(node.get("params"))
        if params.get("target") == RUNTIME_CAS_TASK:
            matches.append(action)
    if len(matches) != 1:
        raise RuntimeError("Moon report does not identify one target action")
    operations = matches[0].get("operations")
    if not isinstance(operations, list):
        raise RuntimeError("Moon target action has no operations")
    hashes = []
    for raw_operation in operations:
        meta = moon_json_object(moon_json_object(raw_operation).get("meta"))
        if meta.get("type") == "hash-generation":
            hashes.append(meta.get("hash"))
    if len(hashes) != 1 or not isinstance(hashes[0], str):
        raise RuntimeError("Moon target action has no unique action hash")
    return {
        "action": matches[0],
        "actionHash": hashes[0],
        "runReport": str(snapshot),
        "runReportSha256": hashlib.sha256(report_bytes).hexdigest(),
    }


def _runtime_cas_report_is_fresh(
    previous_report_sha256: str, action: Mapping[str, object]
) -> bool:
    current_report_sha256 = action.get("runReportSha256")
    return (
        isinstance(current_report_sha256, str)
        and current_report_sha256 != previous_report_sha256
    )


def _runtime_cas_manifest_blob(
    cache_root: Path, action_hash: str, relative_output: str
) -> tuple[Path, Path, bytes, dict[str, object]]:
    manifest_path = cache_root / "manifests" / action_hash[:2] / action_hash[2:]
    manifest = moon_json_object(json.loads(runtime_cas_files._runtime_cas_safe_file(manifest_path)))
    files = manifest.get("files")
    if not isinstance(files, list):
        raise RuntimeError("Moon output manifest has no file list")
    matches = [
        moon_json_object(item)
        for item in files
        if moon_json_object(item).get("path") == relative_output
    ]
    if len(matches) != 1:
        raise RuntimeError("Moon manifest does not pin one selected receipt")
    digest_record = moon_json_object(matches[0].get("digest"))
    blob_digest = digest_record.get("hash")
    size = digest_record.get("size")
    if (
        not isinstance(blob_digest, str)
        or re.fullmatch(r"[0-9a-f]{64}", blob_digest) is None
        or type(size) is not int
        or size < 1
    ):
        raise RuntimeError("Moon receipt blob identity is invalid")
    blob_path = cache_root / "blobs" / blob_digest[:2] / blob_digest[2:]
    blob_bytes = runtime_cas_files._runtime_cas_safe_file(blob_path)
    if len(blob_bytes) != size or hashlib.sha256(blob_bytes).hexdigest() != blob_digest:
        raise RuntimeError("Moon receipt blob differs from its manifest digest")
    return manifest_path, blob_path, blob_bytes, matches[0]


def _runtime_cas_unique_blob_owner(
    cache_root: Path, blob_digest: str, expected_manifest: Path, output_path: str
) -> int:
    owners: list[tuple[Path, str]] = []
    manifest_root = cache_root / "manifests"
    root_info = manifest_root.lstat()
    if stat.S_ISLNK(root_info.st_mode) or not stat.S_ISDIR(root_info.st_mode):
        raise RuntimeError("Moon manifest root is not a real directory")
    for current, directories, filenames in os.walk(manifest_root, followlinks=False):
        current_path = Path(current)
        for name in directories:
            info = (current_path / name).lstat()
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
                raise RuntimeError("Moon manifest inventory contains a non-directory")
        for filename in filenames:
            manifest_path = current_path / filename
            info = manifest_path.lstat()
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
                raise RuntimeError("Moon manifest inventory contains a non-file")
            entries = moon_json_object(json.loads(runtime_cas_files._runtime_cas_safe_file(manifest_path))).get("files")
            if not isinstance(entries, list):
                raise RuntimeError("Moon manifest inventory is ambiguous")
            for entry in entries:
                record = moon_json_object(entry)
                digest_record = moon_json_object(record.get("digest"))
                if digest_record.get("hash") == blob_digest:
                    owners.append((manifest_path, str(record.get("path"))))
    if owners != [(expected_manifest, output_path)]:
        raise RuntimeError("selected Moon CAS blob has more than one output owner")
    return len(owners)


def _runtime_cas_has_cached_hydration(operations: object) -> bool:
    if not isinstance(operations, list):
        return False
    for raw_operation in operations:
        operation = moon_json_object(raw_operation)
        meta = moon_json_object(operation.get("meta"))
        if meta.get("type") == "output-hydration" and operation.get("status") == "cached":
            return True
    return False


def _runtime_cas_has_verified_seed(action: object) -> bool:
    if not isinstance(action, dict) or action.get("status") != "passed":
        return False
    operations = action.get("operations")
    if not isinstance(operations, list):
        return False
    relevant = [moon_json_object(value) for value in operations]
    for kind in ("task-execution", "archive-creation"):
        matches = [item for item in relevant if moon_json_object(item.get("meta")).get("type") == kind]
        if len(matches) != 1 or matches[0].get("status") != "passed":
            return False
        if kind == "task-execution":
            meta = moon_json_object(matches[0].get("meta"))
            if type(meta.get("exitCode")) is not int or meta.get("exitCode") != 0 or meta.get("command") != (
                f"just runtime-unused-script-verify-run {RUNTIME_CAS_PRODUCER}"
            ):
                return False
    return True
