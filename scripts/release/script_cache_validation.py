from __future__ import annotations

import hashlib
import json
import os
import secrets
from contextlib import ExitStack
from pathlib import Path
import native_coverage_local_anchor as anchor
import runtime_script_definitions_inputs as definitions
import runtime_script_identity as identity_collector
import runtime_script_producer as producer_runner
import runtime_script_profiles as profiles
import runtime_script_result as result
import runtime_script_result_verify as result_verify
import runtime_script_tool_fingerprint_inputs as pilot
from script_cache_pilot import PRODUCER, _pilot_diagnostic, _pilot_identity_digests


def _bound_identity_report(
    repo: Path, producer: str
) -> tuple[str, str, identity_collector.IdentityReport]:
    report = identity_collector.collect_identity_report(repo, producer)
    identity = report["identitySha256"]
    if (
        report["schema"] != identity_collector.SCHEMA
        or report["cacheable"] is not True
        or not isinstance(identity, str)
    ):
        raise result.RuntimeScriptResultError(
            "runtime-script cache identity is unavailable: "
            + ",".join(report["missReasons"])
        )
    epoch = anchor.prepare(repo, producer, identity)
    if epoch is None:
        raise result.RuntimeScriptResultError("private runtime-script anchor is unavailable")
    return identity, epoch, report


def bound_identity(repo: Path, producer: str = PRODUCER) -> tuple[str, str]:
    identity, epoch, _report = _bound_identity_report(repo, producer)
    return identity, epoch


def current_key(repo: Path, producer: str = PRODUCER) -> dict[str, str]:
    diagnostic_flag = os.environ.get("KRR_RUNTIME_SCRIPT_KEY_DIAGNOSTICS")
    if producer == pilot.PROFILE and diagnostic_flag not in (None, "1"):
        raise result.RuntimeScriptResultError("pilot key diagnostic flag is invalid")
    identity, epoch, report = _bound_identity_report(repo, producer)
    if producer == pilot.PROFILE and diagnostic_flag == "1":
        projection = {
            "schema": "krr-runtime-script-pilot-key-diagnostic-v1",
            "identity": _pilot_identity_digests(report),
            "diagnostic": _pilot_diagnostic(report),
        }
        directory = repo / result.RECEIPT_DIRECTORY / "key-diagnostics"
        producer_runner._ensure_directory(directory)
        path = directory / f"key-{os.getpid()}-{secrets.token_hex(12)}.json"
        producer_runner._write_exclusive(
            path, json.dumps(projection, sort_keys=True, separators=(",", ":")).encode()
        )
    # 成功出力の破損時だけ世代が変わり、Moon自身の次回実行・保存を必須にする。
    fingerprint = hashlib.sha256(
        f"krr-runtime-script-key-v1\0{identity}\0{epoch}".encode()
    ).hexdigest()
    return {
        "schema": "krr-runtime-script-key-v1",
        "producer": producer,
        "fingerprint": fingerprint,
    }


def validate_current(repo: Path, producer: str = PRODUCER) -> dict[str, str | bool]:
    report = identity_collector.collect_identity_report(repo, producer)
    return _validate_report(repo, producer, report)


def _validate_report(
    repo: Path, producer: str, report: object
) -> dict[str, str | bool]:
    if (
        not isinstance(report, dict)
        or report.get("schema") != identity_collector.SCHEMA
        or report.get("producer") != producer
        or report.get("cacheable") is not True
        or not isinstance(report.get("identitySha256"), str)
        or not isinstance(report.get("sourceManifestSha256"), str)
        or identity_collector.SHA256_RE.fullmatch(report["sourceManifestSha256"]) is None
        or not isinstance(report.get("sourceInputsSha256"), str)
        or identity_collector.SHA256_RE.fullmatch(report["sourceInputsSha256"]) is None
        or not isinstance(report.get("sourceInputScope"), str)
        or report.get("sourceInputScope") not in (
            {pilot.SEMANTIC_SCOPE} if producer == pilot.PROFILE
            else {definitions.SEMANTIC_SCOPE, "krr-native-coverage-source-inputs-v1"}
            if producer == definitions.PROFILE else {"krr-native-coverage-source-inputs-v1"}
        )
    ):
        raise result.RuntimeScriptResultError("fixed producer identity is unavailable")
    identity = report["identitySha256"]
    if not isinstance(identity, str):
        raise result.RuntimeScriptResultError("fixed producer identity is unavailable")
    epoch = anchor.prepare(repo, producer, identity)
    if epoch is None:
        raise result.RuntimeScriptResultError("private runtime-script anchor is unavailable")
    receipt_path = repo / result.RECEIPT_DIRECTORY / f"{producer}.json"
    try:
        result_verify.verify_receipt(repo, producer, identity, epoch, receipt_path)
    except (result.RuntimeScriptResultError, OSError, ValueError):
        anchor.invalidate(repo, producer, identity, epoch)
        raise
    return {
        "schema": "krr-runtime-script-validation-v1",
        "producer": producer,
        "valid": True,
    }


def validate_all(repo: Path) -> dict[str, object]:
    reports = identity_collector.collect_fixed_leaf_identity_reports(repo)
    expected = set(profiles.RUNTIME_SCRIPT_PROFILES)
    if set(reports) != expected:
        raise result.RuntimeScriptResultError("fixed producer identity report set is invalid")
    validated = [
        _validate_report(repo, producer, reports[producer])
        for producer in sorted(expected)
    ]
    return {
        "schema": "krr-runtime-script-validation-all-v1",
        "producers": validated,
        "valid": True,
    }


def _stable_batch_validation(repo: Path) -> tuple[list[str], list[dict[str, str | bool]]]:
    expected = set(profiles.RUNTIME_SCRIPT_PROFILES)
    with ExitStack() as leases:
        for producer in sorted(expected):
            lease, device, inode = producer_runner._lease(repo, producer)
            leases.callback(producer_runner._release_lease, lease, device, inode)
        before = identity_collector.collect_fixed_leaf_identity_reports(repo)
        if set(before) != expected:
            raise result.RuntimeScriptResultError("fixed producer identity report set is invalid")
        invalid: list[str] = []
        validated: list[dict[str, str | bool]] = []
        for producer in sorted(expected):
            try:
                validated.append(_validate_report(repo, producer, before[producer]))
            except result.RuntimeScriptResultError:
                invalid.append(producer)
        if invalid:
            return invalid, validated
        after = identity_collector.collect_fixed_leaf_identity_reports(repo)
        if before != after:
            raise result.RuntimeScriptResultError("batch reuse inputs changed during validation")
        for producer in sorted(expected):
            try:
                _validate_report(repo, producer, after[producer])
            except result.RuntimeScriptResultError:
                invalid.append(producer)
        return invalid, validated
