from __future__ import annotations
import script_identity_model

import os
import sys
from pathlib import Path
from typing import cast
import runtime_script_tool_fingerprint_inputs as pilot
from script_identity_model import (
    MATHJAX_EVIDENCE, MOON_TASK_ID_RE, PREPARED_RUNTIME, RUST_FACTS_HOST, SHA256_RE,
    TOOL_FINGERPRINT, _CollectionFailure, _canonical_digest,
)


def _strict_fingerprint(
    repo: Path,
    argv: list[str],
    schema: str,
    failure_reason: str,
    env_updates: dict[str, str] | None = None,
) -> str:
    fingerprint = script_identity_model._run_json(
        repo,
        argv,
        failure_reason,
        env_updates,
    )
    raw_fingerprint = fingerprint.get("fingerprint") if isinstance(fingerprint, dict) else None
    if (
        not isinstance(fingerprint, dict)
        or set(fingerprint) != {"schema", "fingerprint"}
        or fingerprint.get("schema") != schema
        or not isinstance(raw_fingerprint, str)
        or SHA256_RE.fullmatch(raw_fingerprint) is None
    ):
        raise _CollectionFailure(failure_reason.replace("unavailable", "shape_unsupported"))
    return raw_fingerprint


def _rust_host_fingerprint(repo: Path) -> str:
    return _strict_fingerprint(
        repo,
        ["bun", RUST_FACTS_HOST, "fingerprint", str(repo)],
        "krr-rust-facts-host-fingerprint-v1",
        "rust_facts_host_unavailable",
    )


def _mathjax_evidence_fingerprint(repo: Path) -> str:
    return _strict_fingerprint(
        repo,
        ["bun", MATHJAX_EVIDENCE, "fingerprint"],
        "krr-mathjax-evidence-fingerprint-v1",
        "mathjax_evidence_unavailable",
        {"NODE_ENV": "test"},
    )


def _python_context() -> dict[str, object]:
    try:
        python_digest = script_identity_model._digest_bytes(Path(sys.executable).resolve(strict=True).read_bytes())
    except OSError as error:
        raise _CollectionFailure("producer_context_unavailable") from error
    return {
        "pythonVersion": sys.version,
        "pythonExecutableSha256": python_digest,
        "pythonEnvironmentSha256": _canonical_digest(
            {name: value for name, value in sorted(os.environ.items()) if name.startswith("PYTHON")}
        ),
        "pythonFlagsSha256": script_identity_model._digest_bytes(repr(sys.flags).encode()),
        "pythonSearchPathSha256": _canonical_digest(sys.path),
    }


def _runtime_bundle_fingerprint(repo: Path) -> dict[str, object]:
    fingerprint = script_identity_model._run_json(repo, ["bun", TOOL_FINGERPRINT], "tool_fingerprint_unavailable")
    if (
        not isinstance(fingerprint, dict)
        or fingerprint.get("schema") != "krr-runtime-bundle-tool-fingerprint-v1"
        or not isinstance(fingerprint.get("tools"), dict)
        or not isinstance(fingerprint.get("environment"), list)
    ):
        raise _CollectionFailure("tool_fingerprint_shape_unsupported")
    return cast(dict[str, object], fingerprint)


def _tool_fingerprint(repo: Path) -> dict[str, object]:
    fingerprint = _runtime_bundle_fingerprint(repo)
    try:
        prepared_digest = script_identity_model._digest_bytes((repo / PREPARED_RUNTIME).read_bytes())
    except OSError as error:
        raise _CollectionFailure("producer_context_unavailable") from error
    return {
        "runtimeBundle": fingerprint,
        "rustFactsHostFingerprint": _rust_host_fingerprint(repo),
        "mathjaxEvidenceFingerprint": _mathjax_evidence_fingerprint(repo),
        **_python_context(),
        "preparedRuntimeSha256": prepared_digest,
    }


def _quality_fingerprint(repo: Path, source_state: tuple[str, str]) -> str:
    try:
        before = pilot.collect_quality_inputs(repo, os.environ)
        if script_identity_model._source_state(repo) != source_state:
            raise ValueError("quality_source_changed")
        after = pilot.collect_quality_inputs(repo, os.environ)
        if before != after or script_identity_model._source_state(repo) != source_state:
            raise ValueError("quality_inputs_changed")
        return before
    except (OSError, TypeError, ValueError) as error:
        raise _CollectionFailure("quality_inputs_unavailable") from error


def _quality_tool_fingerprint(repo: Path, source_state: tuple[str, str]) -> dict[str, object]:
    return {"runtimeBundle": _runtime_bundle_fingerprint(repo), **_python_context(),
            "qualityInputsSha256": _quality_fingerprint(repo, source_state)}


def _moon_context() -> tuple[str | None, str | None]:
    task_id = os.environ.get("MOON_TASK_ID")
    raw_hash = os.environ.get("MOON_TASK_HASH")
    safe_task_id = task_id if task_id is not None and MOON_TASK_ID_RE.fullmatch(task_id) else None
    safe_hash = raw_hash if raw_hash is not None and SHA256_RE.fullmatch(raw_hash) else None
    return safe_task_id, safe_hash
