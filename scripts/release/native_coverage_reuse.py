#!/usr/bin/env python3
"""Verify KRR coverage cache manifests using GitHub CLI attestations."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
import native_coverage_result as coverage_result
from coverage_seed_attestation import (
    _attestation_command as _attestation_command,
    _parse_attestation_output as _parse_attestation_output,
    verify_cache_manifest as verify_cache_manifest,
)
from coverage_seed_snapshot import (
    CoverageReuseError as CoverageReuseError, MAX_MANIFEST_BYTES as MAX_MANIFEST_BYTES,
    REUSE_STATUS_SCHEMA as REUSE_STATUS_SCHEMA, RUN_ID_RE as RUN_ID_RE,
    _assert_copy_unchanged as _assert_copy_unchanged, _immutable_copy as _immutable_copy,
    _snapshot_manifest as _snapshot_manifest,
)
from coverage_seed_attestation import _run_result_cli, _verify_manifest
from coverage_seed_snapshot import _install_seed_copy, _read_json


def verify_fresh_seed(repo: Path, manifest: Path, context_path: Path, cache_key_path: Path,
                      status_path: Path, tested_sha: str, workflow_sha: str,
                      run_id: str, run_attempt: str,
                      cache_output: Path | None = None) -> dict[str, object]:
    status = _read_json(status_path, "coverage seed status")
    if not isinstance(status, dict) or set(status) != {"schema", "fresh", "runId", "runAttempt"}:
        raise CoverageReuseError("coverage seed status fields are invalid")
    if (status.get("schema") != REUSE_STATUS_SCHEMA or status.get("fresh") is not True
            or status.get("runId") != run_id or status.get("runAttempt") != run_attempt
            or RUN_ID_RE.fullmatch(run_id) is None or RUN_ID_RE.fullmatch(run_attempt) is None):
        raise CoverageReuseError("coverage seed was not created by this fresh workflow run")
    data, manifest_sha = _verify_manifest(repo, context_path, manifest, tested_sha, workflow_sha)
    key_result = _run_result_cli(repo, ["cache-key", "--context", str(context_path)])
    cache_key = key_result.get("key")
    try:
        recorded_key = cache_key_path.read_text(encoding="ascii").strip()
    except OSError as error:
        raise CoverageReuseError("coverage cache key is unavailable") from error
    if not isinstance(cache_key, str) or recorded_key != cache_key:
        raise CoverageReuseError("coverage cache key differs from current source and context")
    if cache_output is not None:
        _install_seed_copy(repo, cache_output, data)
    return {"schema": coverage_result.SCHEMA, "eligible": True, "key": cache_key,
            "manifestSha256": manifest_sha}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="native_coverage_reuse.py")
    subparsers = parser.add_subparsers(dest="command", required=True)
    cache = subparsers.add_parser("verify-cache")
    cache.add_argument("--repo", required=True, type=Path)
    cache.add_argument("--manifest", required=True, type=Path)
    cache.add_argument("--context", required=True, type=Path)
    cache.add_argument("--repository", required=True)
    cache.add_argument("--tested-sha", required=True)
    cache.add_argument("--workflow-sha", required=True)
    cache.add_argument("--source-ref", required=True)
    seed = subparsers.add_parser("verify-seed")
    seed.add_argument("--repo", required=True, type=Path)
    seed.add_argument("--manifest", required=True, type=Path)
    seed.add_argument("--context", required=True, type=Path)
    seed.add_argument("--cache-key", required=True, type=Path)
    seed.add_argument("--status", required=True, type=Path)
    seed.add_argument("--tested-sha", required=True)
    seed.add_argument("--workflow-sha", required=True)
    seed.add_argument("--run-id", required=True)
    seed.add_argument("--run-attempt", required=True)
    seed.add_argument("--cache-output", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        repo = args.repo.resolve(strict=True)
        if args.command == "verify-cache":
            result = verify_cache_manifest(repo, args.manifest, args.context, args.repository,
                                           args.tested_sha, args.workflow_sha, args.source_ref)
        else:
            result = verify_fresh_seed(repo, args.manifest, args.context, args.cache_key,
                                      args.status, args.tested_sha, args.workflow_sha,
                                      args.run_id, args.run_attempt, args.cache_output)
    except (OSError, CoverageReuseError, coverage_result.CoverageResultError) as error:
        print(f"coverage reuse: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
