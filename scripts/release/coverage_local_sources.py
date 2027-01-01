from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import cast


KEY_SCHEMA = "krr-native-local-coverage-key-v2"


RUN_SCHEMA = "krr-native-local-coverage-run-v2"


COLLECTION_RECEIPT_SCHEMA = "krr-native-local-coverage-collection-receipt-v2"


PROBE_SCHEMA = "krr-native-local-coverage-probe-v2"


SOURCE_INPUTS_SCHEMA = "krr-native-coverage-source-inputs-v1"


LOCAL_CONTEXT_SCHEMA = "krr-native-local-coverage-context-v1"


LOCAL_HOST_KEYS = {"os", "productVersion", "buildVersion", "architecture"}


LOCAL_TOOL_KEYS = {
    "rustc",
    "cargo",
    "cargoLlvmCov",
    "cargoNextest",
    "llvm",
    "java",
    "bun",
    "node",
    "python",
    "graphviz",
    "plantuml",
}


AUTHENTICITY = "unsigned-local-moon-cache"


SHA256_RE = re.compile(r"[0-9a-f]{64}\Z")


SAFE_REASON_RE = re.compile(r"[a-z0-9_]{1,80}\Z")


PRODUCERS = {
    "root": ("root",),
    "performance": ("performance-baseline", "performance-candidate"),
}


REPORT_NAMES = {
    "root": "root.json",
    "performance-baseline": "baseline.json",
    "performance-candidate": "candidate.json",
}


JsonObject = dict[str, object]


class LocalCoverageError(ValueError):
    """Raised when a local coverage producer receipt cannot be trusted."""


def _json_bytes(value: object) -> bytes:
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        + "\n"
    ).encode()


def _digest(value: object) -> str:
    canonical = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode()
    return hashlib.sha256(canonical).hexdigest()


def _producer_domains(producer: object) -> tuple[str, ...]:
    if not isinstance(producer, str) or producer not in PRODUCERS:
        raise LocalCoverageError("producer must be root or performance")
    return PRODUCERS[producer]


def _source_query(repo: Path, *, coverage_inputs: bool) -> object:
    script = Path(__file__).resolve().parents[1] / "mermaid/native-source-manifest.ts"
    command = ["bun", "run", str(script), "--root", str(repo)]
    if coverage_inputs:
        command.append("--coverage-inputs")
    label = "native coverage source inputs" if coverage_inputs else "native source manifest"
    try:
        result = subprocess.run(
            command,
            cwd=repo,
            text=True,
            capture_output=True,
            check=False,
        )
    except OSError as error:
        raise LocalCoverageError(
            "canonical native source manifest command is unavailable"
        ) from error
    if result.returncode != 0:
        diagnostic = result.stderr.strip()
        truncated = len(diagnostic) > 2048
        if truncated:
            diagnostic = diagnostic[-2048:]
        suffix = " [stderr tail truncated]" if truncated else ""
        raise LocalCoverageError(
            f"canonical {label} command failed with exit {result.returncode}: "
            f"{diagnostic}{suffix}"
        )
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise LocalCoverageError(
            f"canonical {label} is invalid JSON"
        ) from error


def _source_state(repo: Path) -> JsonObject:
    source_state = _source_query(repo, coverage_inputs=True)
    if (
        not isinstance(source_state, dict)
        or set(source_state) != {"schema", "sourceDigest", "coverageInputDigest"}
        or source_state.get("schema") != SOURCE_INPUTS_SCHEMA
        or not isinstance(source_state.get("sourceDigest"), str)
        or SHA256_RE.fullmatch(source_state["sourceDigest"]) is None
        or not isinstance(source_state.get("coverageInputDigest"), str)
        or SHA256_RE.fullmatch(source_state["coverageInputDigest"]) is None
    ):
        raise LocalCoverageError("canonical native coverage source inputs have an invalid shape")
    return cast(JsonObject, source_state)


def _source_digest(repo: Path) -> str:
    manifest = _source_query(repo, coverage_inputs=False)
    if (
        not isinstance(manifest, dict)
        or set(manifest) != {"schema", "digest", "files"}
        or manifest.get("schema") != "krr-native-build-source-manifest-v1"
        or not isinstance(manifest.get("files"), list)
        or not manifest["files"]
    ):
        raise LocalCoverageError("canonical native source manifest has an invalid shape")
    digest = manifest.get("digest")
    if not isinstance(digest, str) or SHA256_RE.fullmatch(digest) is None:
        raise LocalCoverageError("canonical native source manifest has an invalid shape")
    return digest
