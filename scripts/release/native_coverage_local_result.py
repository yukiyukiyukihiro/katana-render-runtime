"""Create fail-closed local receipts for the existing KRR coverage producers."""
from __future__ import annotations
import coverage_local_identity
import coverage_local_policy
import coverage_local_sources

import json
from pathlib import Path
from typing import cast
import native_coverage_result as coverage_result
import native_coverage_local_anchor as local_anchor
from coverage_local_identity import (
    _bound_identity as _bound_identity, _ensure_report_directory as _ensure_report_directory,
    _read_json_bytes as _read_json_bytes, _write_atomic as _write_atomic,
)
from coverage_local_policy import (
    _collection_report_records as _collection_report_records,
    _execution_environment_digest as _execution_environment_digest,
    _local_context as _local_context, _threads as _threads,
)
from coverage_local_session import (
    _current_run as _current_run, local_begin as local_begin, local_key as local_key,
)
from coverage_local_sources import (
    AUTHENTICITY as AUTHENTICITY, COLLECTION_RECEIPT_SCHEMA as COLLECTION_RECEIPT_SCHEMA,
    JsonObject as JsonObject, KEY_SCHEMA as KEY_SCHEMA,
    LOCAL_CONTEXT_SCHEMA as LOCAL_CONTEXT_SCHEMA, LOCAL_HOST_KEYS as LOCAL_HOST_KEYS,
    LOCAL_TOOL_KEYS as LOCAL_TOOL_KEYS, LocalCoverageError as LocalCoverageError,
    PROBE_SCHEMA as PROBE_SCHEMA, PRODUCERS as PRODUCERS, REPORT_NAMES as REPORT_NAMES,
    RUN_SCHEMA as RUN_SCHEMA, SAFE_REASON_RE as SAFE_REASON_RE, SHA256_RE as SHA256_RE,
    SOURCE_INPUTS_SCHEMA as SOURCE_INPUTS_SCHEMA, _digest as _digest,
    _producer_domains as _producer_domains, _source_digest as _source_digest,
    _source_state as _source_state,
)
from coverage_local_identity import _paths
from coverage_local_session import _probe_token


def _commit_receipt(
    repo: Path, producer: str, identity: JsonObject, receipt: JsonObject
) -> None:
    receipt_path = _paths(repo, producer)["receipt"]
    _write_atomic(receipt_path, receipt)
    epoch = identity["anchorEpoch"]
    if epoch is None:
        return
    receipt_bytes = receipt_path.read_bytes()
    if not local_anchor.commit(
        repo,
        producer,
        cast(str, identity["baseIdentitySha256"]),
        cast(str, epoch),
        receipt_bytes,
    ):
        raise LocalCoverageError("trusted local coverage anchor could not be committed")


def _collection_receipt(
    repo: Path, producer: str, identity: JsonObject, token: str | None,
    receipt: object,
) -> JsonObject:
    receipt = coverage_result._object(receipt, "collection receipt")
    required = {
        "schema", "role", "authenticity", "producer", "producerExit", "cacheable",
        "probeToken", "sourceManifestDigest", "identity", "domains",
    }
    source_manifest_digest = receipt.get("sourceManifestDigest")
    if (
        not isinstance(source_manifest_digest, str)
        or SHA256_RE.fullmatch(source_manifest_digest) is None
    ):
        raise LocalCoverageError("collection receipt identity or report differs")
    if (
        set(receipt) != required
        or receipt.get("schema") != COLLECTION_RECEIPT_SCHEMA
        or receipt.get("role") != "collection"
        or receipt.get("authenticity") != AUTHENTICITY
        or receipt.get("producer") != producer
        or type(receipt.get("producerExit")) is not int
        or receipt.get("producerExit") != 0
        or receipt.get("cacheable") is not identity["cacheable"]
        or receipt.get("probeToken") != token
        or receipt.get("identity") != identity
    ):
        raise LocalCoverageError("collection receipt identity or report differs")
    if receipt.get("domains") != coverage_local_policy._collection_report_records(repo, producer):
        raise LocalCoverageError("coverage reports changed or no longer satisfy collection totals")
    return receipt


def _authenticated_collection(
    repo: Path, producer: str
) -> tuple[JsonObject, JsonObject]:
    source_state = coverage_local_sources._source_state(repo)
    identity = coverage_local_identity._bound_identity(repo, producer, source_state, prepare_anchor=False)
    token = _probe_token(repo, producer, identity)
    receipt_path = _paths(repo, producer)["receipt"]
    try:
        receipt_bytes = _read_json_bytes(receipt_path, "collection receipt")
        receipt_value = json.loads(receipt_bytes)
    except (LocalCoverageError, UnicodeDecodeError, json.JSONDecodeError) as error:
        if identity["anchorEpoch"] is not None:
            local_anchor.invalidate(
                repo, producer, cast(str, identity["baseIdentitySha256"]),
                cast(str, identity["anchorEpoch"]),
            )
        raise LocalCoverageError("collection receipt is unavailable or invalid") from error
    if identity["anchorEpoch"] is not None:
        if not local_anchor.verify(
            repo,
            producer,
            cast(str, identity["baseIdentitySha256"]),
            cast(str, identity["anchorEpoch"]),
            receipt_bytes,
        ):
            local_anchor.invalidate(
                repo,
                producer,
                cast(str, identity["baseIdentitySha256"]),
                cast(str, identity["anchorEpoch"]),
            )
            raise LocalCoverageError("trusted collection anchor does not match receipt bytes")
    try:
        receipt = _collection_receipt(repo, producer, identity, token, receipt_value)
    except (LocalCoverageError, coverage_result.CoverageResultError):
        if identity["anchorEpoch"] is not None:
            local_anchor.invalidate(
                repo,
                producer,
                cast(str, identity["baseIdentitySha256"]),
                cast(str, identity["anchorEpoch"]),
            )
        raise
    return receipt, identity


def local_finish(repo: Path, producer: str, producer_exit: int) -> JsonObject:
    """Collect the receipt, then apply strict 100/0 policy without invalidating it."""
    result = local_collect_finish(repo, producer, producer_exit)
    receipt, _identity = _authenticated_collection(repo, producer)
    coverage_result.validate_collection_policy(receipt["domains"], _producer_domains(producer))
    return result


def local_collect_finish(repo: Path, producer: str, producer_exit: int) -> JsonObject:
    """Record a successful test/report collection without accepting coverage policy."""
    coverage_local_identity._ensure_report_directory(repo)
    if type(producer_exit) is not int or producer_exit != 0:
        raise LocalCoverageError("coverage collection producer did not exit successfully")
    run, identity, token = _current_run(repo, producer)
    receipt: JsonObject = {
        "schema": COLLECTION_RECEIPT_SCHEMA,
        "role": "collection",
        "authenticity": AUTHENTICITY,
        "producer": producer,
        "producerExit": 0,
        "cacheable": identity["cacheable"],
        "probeToken": token,
        "sourceManifestDigest": run["sourceManifestDigest"],
        "identity": identity,
        "domains": coverage_local_policy._collection_report_records(repo, producer),
    }
    _commit_receipt(repo, producer, identity, receipt)
    return {"schema": COLLECTION_RECEIPT_SCHEMA, "created": True, "cacheable": identity["cacheable"]}


def local_validate(repo: Path, producer: str) -> JsonObject:
    coverage_local_identity._ensure_report_directory(repo)
    receipt, identity = _authenticated_collection(repo, producer)
    coverage_result.validate_collection_policy(receipt["domains"], _producer_domains(producer))
    return {"schema": COLLECTION_RECEIPT_SCHEMA, "valid": True,
            "cacheable": identity["cacheable"], "producer": producer}


def local_collection_validate(repo: Path, producer: str) -> JsonObject:
    """Validate collection authenticity while leaving coverage policy to aggregate."""
    coverage_local_identity._ensure_report_directory(repo)
    _receipt, identity = _authenticated_collection(repo, producer)
    return {"schema": COLLECTION_RECEIPT_SCHEMA, "valid": True, "cacheable": identity["cacheable"],
            "producer": producer}
