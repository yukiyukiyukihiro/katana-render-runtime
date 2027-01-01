"""Validate HTML performance source reuse and create an immutable local request."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import sys
from pathlib import Path
import verify_html_performance_evidence as gate
from html_performance_memory_policy import (
    CURRENT_ACCEPTANCE_POLICY_VERSION, PREVIOUS_POLICY_VERSION, REASSESSMENT_POLICY_VERSIONS,
)
from performance_reuse_request import (
    ARTIFACT_REUSE_KINDS as ARTIFACT_REUSE_KINDS, ELIGIBILITY_SCHEMA as ELIGIBILITY_SCHEMA,
    ReuseRequest as ReuseRequest, SCHEMA as SCHEMA, _new_git_query as _new_git_query,
)
from performance_reuse_request import _eligibility_matches, _request, _request_path, _sha, _stamp, _validate


def verify_reuse_request(request_path: Path, root: Path, *,
                         expected_measured_dir: Path | None = None,
                         expected_measured_manifest_sha256: str | None = None,
                         expected_request_sha256: str | None = None,
                         memory_policy_version: str | None = None) -> gate.JsonObject:
    path = _request_path(request_path, root, existing=True)
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(descriptor, "rb") as stream:
        metadata = os.fstat(stream.fileno())
        current = path.lstat()
        if not stat.S_ISREG(metadata.st_mode) or _stamp(metadata) != _stamp(current):
            raise ValueError("request file changed during open")
        raw = stream.read()
        if expected_request_sha256 is not None:
            _sha(expected_request_sha256)
            if hashlib.sha256(raw).hexdigest() != expected_request_sha256:
                raise ValueError("request digest differs")
        value = json.loads(raw.decode("utf8"), object_pairs_hook=gate.unique_object)
        eligibility = None
        has_eligibility = isinstance(value, dict) and value.get("schema") == ELIGIBILITY_SCHEMA
        if has_eligibility and isinstance(value, dict):
            if set(value) != {"schema", "request", "result"}:
                raise ValueError("invalid eligibility schema")
            eligibility = value.get("result")
            value = value.get("request")
        request = _request(value)
        if (expected_measured_dir is not None
                and Path(request["measuredDir"]) != expected_measured_dir.resolve(strict=True)):
            raise ValueError("request measured bundle differs")
        if (expected_measured_manifest_sha256 is not None
                and request["measuredManifestSha256"] != _sha(expected_measured_manifest_sha256)):
            raise ValueError("request measured manifest differs")
        original_version = None
        if has_eligibility and isinstance(eligibility, dict):
            measured = eligibility.get("measuredResult")
            accepted_versions = (PREVIOUS_POLICY_VERSION, *REASSESSMENT_POLICY_VERSIONS)
            if isinstance(measured, dict) and measured.get("memoryPolicyVersion") in accepted_versions:
                original_version = measured["memoryPolicyVersion"]
                if not isinstance(original_version, str):
                    raise ValueError("invalid stored memory policy version")
        with _new_git_query(path.parent) as git_query:
            original = (_validate(request, root.resolve(strict=True), git_query=git_query,
                                  memory_policy_version=original_version) if has_eligibility else None)
            if has_eligibility and (not _eligibility_matches(eligibility, original) or original is None
                    or original.get("reuseKind") not in ARTIFACT_REUSE_KINDS):
                raise ValueError("stored eligibility differs from revalidation")
            result = (original if original is not None and memory_policy_version == original_version else
                      _validate(request, root.resolve(strict=True), git_query=git_query,
                                memory_policy_version=memory_policy_version)
                      if memory_policy_version is not None or original is None else original)
        if not has_eligibility and result.get("reuseKind") in ARTIFACT_REUSE_KINDS:
            raise ValueError("immutable eligibility is required")
        try:
            current = path.lstat()
        except FileNotFoundError as error:
            raise ValueError("request file changed during validation") from error
        if _stamp(metadata) != _stamp(os.fstat(stream.fileno())) or _stamp(metadata) != _stamp(current):
            raise ValueError("request file changed during validation")
        return result


def create_request(request: ReuseRequest, output: Path, root: Path, *,
                   memory_policy_version: str | None = None) -> gate.JsonObject:
    path = _request_path(output, root, existing=False)
    try:
        path.lstat()
    except FileNotFoundError:
        pass
    else:
        raise FileExistsError(f"request already exists: {path}")
    validated = _request(request)
    with _new_git_query(path.parent) as git_query:
        result = _validate(validated, root.resolve(strict=True), git_query=git_query,
                           memory_policy_version=memory_policy_version)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "w", encoding="utf8") as stream:
        payload: object = validated
        if result.get("reuseKind") in ARTIFACT_REUSE_KINDS:
            payload = {"schema": ELIGIBILITY_SCHEMA, "request": validated, "result": result}
        json.dump(payload, stream, sort_keys=True, indent=2)
        stream.write("\n")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--measured-dir", required=True)
    parser.add_argument("--measured-manifest-sha256", required=True)
    parser.add_argument("--current-build-dir", required=True)
    parser.add_argument("--current-build-manifest-sha256", required=True)
    parser.add_argument("--current-build-artifact-path", required=True)
    parser.add_argument("--current-build-artifact-sha256", required=True)
    parser.add_argument("--request-output", type=Path, required=True)
    policy_group = parser.add_mutually_exclusive_group()
    for number in (3, 4, 5):
        version = f"html-memory-v{number}"
        policy_group.add_argument(f"--require-memory-policy-v{number}",
                                  action="store_const", const=version, dest="memory_policy_version")
    policy_group.add_argument("--require-current-memory-policy", action="store_const",
                              const=CURRENT_ACCEPTANCE_POLICY_VERSION, dest="memory_policy_version")
    args = parser.parse_args()
    request: ReuseRequest = {
        "schema": SCHEMA, "measuredDir": args.measured_dir,
        "measuredManifestSha256": args.measured_manifest_sha256,
        "currentBuildDir": args.current_build_dir,
        "currentBuildManifestSha256": args.current_build_manifest_sha256,
        "currentBuildArtifactPath": args.current_build_artifact_path,
        "currentBuildArtifactSha256": args.current_build_artifact_sha256,
    }
    try:
        result = create_request(request, args.request_output, args.repo,
                                memory_policy_version=args.memory_policy_version)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (OSError, ValueError, KeyError) as error:
        print(f"HTML performance source reuse failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
