from __future__ import annotations
import coverage_local_identity
import coverage_local_sources

import os
import secrets
import uuid
from pathlib import Path
from typing import cast
import native_coverage_result as coverage_result
import native_coverage_local_anchor as local_anchor
from coverage_local_identity import (
    _paths, _read_json, _write_atomic,
)
from coverage_local_sources import (
    JsonObject, KEY_SCHEMA, LocalCoverageError, PROBE_SCHEMA, RUN_SCHEMA, SHA256_RE, _digest,
)


def local_key(repo: Path, producer: str) -> JsonObject:
    source_state = coverage_local_sources._source_state(repo)
    identity = coverage_local_identity._bound_identity(repo, producer, source_state)
    fingerprint = cast(str, identity["identitySha256"])
    if identity["cacheable"] is False:
        coverage_local_identity._ensure_report_directory(repo)
        token = secrets.token_hex(32)
        fingerprint = token
    else:
        coverage_local_identity._ensure_report_directory(repo)
        token = None
    _write_atomic(
        _paths(repo, producer)["probe"],
        {
            "schema": PROBE_SCHEMA,
            "producer": producer,
            "identitySha256": identity["identitySha256"],
            "cacheable": identity["cacheable"],
            "token": token,
        },
    )
    return {
        "schema": KEY_SCHEMA,
        "producer": producer,
        "cacheable": identity["cacheable"],
        "fingerprint": fingerprint,
        "coverageInputDigest": identity["coverageInputDigest"],
        "contextDigest": identity["contextDigest"],
        "commandDigest": _digest(identity["commands"]),
    }


def _read_key_probe(repo: Path, producer: str, identity: JsonObject) -> str | None:
    probe = _read_json(_paths(repo, producer)["probe"], "local probe token")
    if (
        not isinstance(probe, dict)
        or set(probe) != {"schema", "producer", "identitySha256", "cacheable", "token"}
        or probe.get("schema") != PROBE_SCHEMA
        or probe.get("producer") != producer
        or probe.get("identitySha256") != identity["identitySha256"]
        or probe.get("cacheable") is not identity["cacheable"]
    ):
        raise LocalCoverageError(
            "current non-cacheable probe token does not match this run"
        )
    token = probe.get("token")
    if identity["cacheable"] is True:
        if token is not None:
            raise LocalCoverageError(
                "cacheable key probe unexpectedly contains a token"
            )
        return None
    if not isinstance(token, str) or SHA256_RE.fullmatch(token) is None:
        raise LocalCoverageError("non-cacheable key probe token is invalid")
    return token


def _probe_token(repo: Path, producer: str, identity: JsonObject) -> str | None:
    if identity["cacheable"] is True:
        return None
    return _read_key_probe(repo, producer, identity)


def local_begin(repo: Path, producer: str) -> JsonObject:
    coverage_local_identity._ensure_report_directory(repo)
    source_state = coverage_local_sources._source_state(repo)
    identity = coverage_local_identity._bound_identity(repo, producer, source_state, context_phase="begin")
    if identity["cacheable"] is True and producer == "performance":
        if not local_anchor.begin_coverage_collection(
            repo,
            producer,
            cast(str, identity["baseIdentitySha256"]),
            cast(str, identity["anchorEpoch"]),
        ):
            raise LocalCoverageError(
                "performance collection anchor could not be marked pending"
            )
    moon_managed = "MOON_TASK_ID" in os.environ or "MOON_TASK_HASH" in os.environ
    probe_path = _paths(repo, producer)["probe"]
    if not moon_managed:
        token = secrets.token_hex(32) if identity["cacheable"] is False else None
        _write_atomic(
            probe_path,
            {
                "schema": PROBE_SCHEMA,
                "producer": producer,
                "identitySha256": identity["identitySha256"],
                "cacheable": identity["cacheable"],
                "token": token,
            },
        )
    else:
        token = _read_key_probe(repo, producer, identity)
    run: JsonObject = {
        "schema": RUN_SCHEMA,
        "producer": producer,
        "runId": uuid.uuid4().hex,
        "probeToken": token,
        "sourceManifestDigest": source_state["sourceDigest"],
        "identity": identity,
    }
    _write_atomic(_paths(repo, producer)["run"], run)
    return {"schema": RUN_SCHEMA, "producer": producer, "started": True}


def _current_run(repo: Path, producer: str) -> tuple[JsonObject, JsonObject, str | None]:
    source_state = coverage_local_sources._source_state(repo)
    identity = coverage_local_identity._bound_identity(repo, producer, source_state, prepare_anchor=False,
                               context_phase="current")
    token = _probe_token(repo, producer, identity)
    run = coverage_result._object(
        _read_json(_paths(repo, producer)["run"], "local run"), "local run"
    )
    if (
        set(run)
        != {
            "schema",
            "producer",
            "runId",
            "probeToken",
            "sourceManifestDigest",
            "identity",
        }
        or run.get("schema") != RUN_SCHEMA
        or run.get("producer") != producer
        or run.get("sourceManifestDigest") != source_state["sourceDigest"]
        or run.get("identity") != identity
        or run.get("probeToken") != token
    ):
        raise LocalCoverageError("producer inputs changed between begin and finish")
    return run, identity, token
