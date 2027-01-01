from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from typing import TypedDict
import native_coverage_local_result as coverage_context
import runtime_script_profiles as profiles


SCHEMA = "krr-runtime-script-identity-v2"


ALL_SCHEMA = "krr-runtime-script-identities-v1"


PROFILE = profiles.DEFAULT_PRODUCER


TOOL_FINGERPRINT = "scripts/runtime-bundles/runtime-bundle-tool-fingerprint.ts"


RUST_FACTS_HOST = "scripts/runtime-bundles/runtime-rust-facts-host.ts"


MATHJAX_EVIDENCE = "scripts/runtime-bundles/runtime-mathjax-audit-evidence.ts"


PREPARED_RUNTIME = "tmp/quality/classic-generation-evidence/current.json"


SHA256_RE = re.compile(r"[0-9a-f]{64}\Z")


MOON_TASK_ID_RE = re.compile(r"krr:[a-z0-9-]{1,100}\Z")


class IdentityReport(TypedDict):
    schema: str
    producer: str
    cacheable: bool
    missReasons: list[str]
    sourceManifestSha256: str | None
    sourceInputsSha256: str | None
    sourceInputScope: str | None
    recipeSha256: str | None
    toolEnvironmentSha256: str | None
    inputSha256: str | None
    identitySha256: str | None
    moonTaskHash: str | None
    diagnostic: dict[str, object] | None


class IdentityReports(TypedDict):
    schema: str
    identities: list[IdentityReport]


class _CollectionFailure(ValueError):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _digest_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _canonical_digest(value: object) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return _digest_bytes(encoded.encode())


def _miss(producer: str, reason: str, moon_task_hash: str | None = None) -> IdentityReport:
    return {
        "schema": SCHEMA,
        "producer": producer,
        "cacheable": False,
        "missReasons": [reason],
        "sourceManifestSha256": None,
        "sourceInputsSha256": None,
        "sourceInputScope": None,
        "recipeSha256": None,
        "toolEnvironmentSha256": None,
        "inputSha256": None,
        "identitySha256": None,
        "moonTaskHash": moon_task_hash,
        "diagnostic": None,
    }


def _run_json(
    repo: Path,
    argv: list[str],
    failure_reason: str,
    env_updates: dict[str, str] | None = None,
) -> object:
    environment = {**os.environ, **(env_updates or {})}
    if any(value and (name.startswith("LD_") or name.startswith("DYLD_"))
           for name, value in environment.items()):
        raise _CollectionFailure("unsupported_loader_override")
    try:
        process = subprocess.run(
            argv,
            cwd=repo,
            capture_output=True,
            check=False,
            env=environment,
        )
    except OSError as error:
        raise _CollectionFailure(failure_reason) from error
    if process.returncode != 0:
        raise _CollectionFailure(failure_reason)
    try:
        return json.loads(process.stdout)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise _CollectionFailure(failure_reason) from error


def _source_state(repo: Path) -> tuple[str, str]:
    try:
        state = coverage_context._source_state(repo)
    except (OSError, ValueError) as error:
        raise _CollectionFailure("source_manifest_unavailable") from error
    source_digest = state.get("sourceDigest")
    source_inputs_digest = state.get("coverageInputDigest")
    if (
        not isinstance(source_digest, str)
        or SHA256_RE.fullmatch(source_digest) is None
        or not isinstance(source_inputs_digest, str)
        or SHA256_RE.fullmatch(source_inputs_digest) is None
    ):
        raise _CollectionFailure("source_manifest_unavailable")
    return source_digest, source_inputs_digest
