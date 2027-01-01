from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import cast
import native_coverage_result as coverage_result
from coverage_seed_snapshot import (
    CoverageReuseError, _assert_copy_unchanged, _immutable_copy, _read_json, _sha256,
    _snapshot_manifest,
)


def _context(path: Path, tested_sha: str, workflow_sha: str) -> coverage_result.JsonObject:
    context = coverage_result.parse_coverage_context(_read_json(path, "coverage context"))
    if context["testedSha"] != tested_sha or context["workflowSha"] != workflow_sha:
        raise CoverageReuseError("live context differs from expected source identity")
    return context


def _run_result_cli(repo: Path, argv: list[str]) -> dict[str, object]:
    command = [sys.executable, str(Path(__file__).with_name("native_coverage_result_cli.py")),
               "--repo", str(repo), *argv]
    result = subprocess.run(command, cwd=repo, text=True, capture_output=True, check=False)
    if result.returncode != 0:
        raise CoverageReuseError("coverage manifest validation failed")
    try:
        value = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise CoverageReuseError("coverage manifest validator returned invalid output") from error
    if not isinstance(value, dict):
        raise CoverageReuseError("coverage manifest validator returned invalid output")
    return cast(dict[str, object], value)


def _verify_manifest(repo: Path, context_path: Path, manifest_path: Path,
                     tested_sha: str, workflow_sha: str) -> tuple[bytes, str]:
    _context(context_path, tested_sha, workflow_sha)
    data = _snapshot_manifest(manifest_path)
    digest = _sha256(data)
    with tempfile.TemporaryDirectory(prefix="krr-coverage-local-") as temporary:
        immutable_manifest = _immutable_copy(Path(temporary), data)
        result = _run_result_cli(repo, ["validate", "--context", str(context_path),
                                        "--manifest", str(immutable_manifest)])
        if result != {"authentication": "not-performed", "schema": coverage_result.SCHEMA,
                      "valid": True}:
            raise CoverageReuseError("coverage manifest validator did not confirm the manifest")
        _assert_copy_unchanged(immutable_manifest, data)
    if _snapshot_manifest(manifest_path) != data:
        raise CoverageReuseError("coverage manifest bytes changed during validation")
    return data, digest


def _attestation_command(manifest: Path, repository: str, tested_sha: str,
                         workflow_sha: str, run_ref: str) -> list[str]:
    return ["gh", "attestation", "verify", str(manifest), "--repo", repository,
            "--signer-workflow", f"{repository}/.github/workflows/test-and-build.yml",
            "--signer-digest", workflow_sha, "--source-digest", tested_sha,
            "--source-ref", run_ref, "--deny-self-hosted-runners", "--format", "json"]


def _parse_attestation_output(stdout: str) -> list[dict[str, object]]:
    try:
        verified = json.loads(stdout)
    except json.JSONDecodeError as error:
        raise CoverageReuseError("GitHub CLI returned invalid verification output") from error
    if not isinstance(verified, list) or not verified or not all(
            _is_verified_attestation_row(row) for row in verified):
        raise CoverageReuseError("GitHub CLI returned no verified attestations")
    return cast(list[dict[str, object]], verified)


def _is_verified_attestation_row(value: object) -> bool:
    if not isinstance(value, dict):
        return False
    attestation = value.get("attestation")
    result = value.get("verificationResult")
    if not isinstance(attestation, dict) or not attestation or not isinstance(result, dict):
        return False
    signature = result.get("signature")
    timestamps = result.get("verifiedTimestamps")
    statement = result.get("statement")
    if not isinstance(signature, dict) or not isinstance(signature.get("certificate"), dict):
        return False
    if (not isinstance(timestamps, list) or not all(isinstance(item, dict) for item in timestamps)
            or not isinstance(statement, dict)):
        return False
    subjects = statement.get("subject")
    predicate_type = statement.get("predicateType")
    return (isinstance(subjects, list) and bool(subjects)
            and all(isinstance(subject, dict) for subject in subjects)
            and isinstance(predicate_type, str) and bool(predicate_type)
            and isinstance(statement.get("predicate"), dict))


def verify_cache_manifest(repo: Path, manifest: Path, context_path: Path, repository: str,
                          tested_sha: str, workflow_sha: str, run_ref: str) -> dict[str, object]:
    if run_ref != "refs/heads/master":
        raise CoverageReuseError("coverage reuse is limited to the protected master ref")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise CoverageReuseError("repository identity is invalid")
    data, manifest_sha = _verify_manifest(repo, context_path, manifest, tested_sha, workflow_sha)
    with tempfile.TemporaryDirectory(prefix="krr-coverage-verify-") as temporary:
        immutable_manifest = _immutable_copy(Path(temporary), data)
        _run_result_cli(repo, ["validate", "--context", str(context_path),
                               "--manifest", str(immutable_manifest)])
        _assert_copy_unchanged(immutable_manifest, data)
        command = _attestation_command(immutable_manifest, repository, tested_sha,
                                       workflow_sha, run_ref)
        try:
            result = subprocess.run(command, cwd=repo, text=True, capture_output=True,
                                    check=False, timeout=120)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise CoverageReuseError("GitHub attestation verification is unavailable") from error
        if result.returncode != 0:
            raise CoverageReuseError("GitHub attestation verification failed")
        _parse_attestation_output(result.stdout)
        _assert_copy_unchanged(immutable_manifest, data)
    return {"schema": coverage_result.SCHEMA, "verified": True, "manifestSha256": manifest_sha}
