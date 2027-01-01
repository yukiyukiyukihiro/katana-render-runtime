#!/usr/bin/env python3
"""Create and validate a privacy-safe KRR coverage-result summary."""
from __future__ import annotations
import coverage_manifest_record

import re
from collections.abc import Mapping
from pathlib import Path
from coverage_domain_commands import (
    _coverage_selection as _coverage_selection,
    _coverage_test_only_ignore_regex as _coverage_test_only_ignore_regex,
    _domain_command as _domain_command,
)
from coverage_line_totals import (
    _collected_line_totals as _collected_line_totals, _line_totals as _line_totals,
    coverage_cache_key as coverage_cache_key,
    validate_collection_policy as validate_collection_policy,
)
from coverage_manifest_record import (
    _collection_report_record as _collection_report_record, _report_record as _report_record,
)
from coverage_report_policy import (
    AUTHENTICITY as AUTHENTICITY, COMMIT_RE as COMMIT_RE,
    COVERAGE_CACHE_KEY_SCHEMA as COVERAGE_CACHE_KEY_SCHEMA,
    COVERAGE_CONTEXT_SCHEMA as COVERAGE_CONTEXT_SCHEMA,
    CoveragePolicyError as CoveragePolicyError, CoverageResultError as CoverageResultError,
    DOMAINS as DOMAINS, ENVIRONMENT_SHA256_RE as ENVIRONMENT_SHA256_RE,
    JsonObject as JsonObject, LLVM_VERSION_RE as LLVM_VERSION_RE,
    PROFILE_KEYS as PROFILE_KEYS, REPORT_DIRECTORY as REPORT_DIRECTORY,
    SAFE_PROFILE_VALUE_RE as SAFE_PROFILE_VALUE_RE, SAFE_TOOL_VALUE_RE as SAFE_TOOL_VALUE_RE,
    SCHEMA as SCHEMA, SOURCE_INPUTS as SOURCE_INPUTS, TOOL_KEYS as TOOL_KEYS,
    _object as _object, _verify_tested_source as _verify_tested_source,
    parse_coverage_context as parse_coverage_context,
)
from coverage_source_map import _tracked_rust_source_paths as _tracked_rust_source_paths
from coverage_report_policy import _array, _safe_profile_values, _safe_values, _validate_coverage_policy
from coverage_source_map import _source_pins


def _validate_manifest_domains(root: Path, rows: object, threads: str) -> None:
    domains = _array(rows, "coverage result domains")
    if len(domains) != len(DOMAINS):
        raise CoverageResultError("coverage result must contain exactly three domains")
    for domain, raw_row in zip(DOMAINS, domains, strict=True):
        row = _object(raw_row, f"{domain} result")
        report_name = "root.json" if domain == "root" else f"{domain.removeprefix('performance-')}.json"
        if set(row) != {"domain", "reportName", "sha256", "bytes", "command", "lines"}:
            raise CoverageResultError(f"{domain} result fields differ from the privacy allowlist")
        if row.get("domain") != domain or row.get("reportName") != report_name:
            raise CoverageResultError(f"{domain} result does not use its fixed report identity")
        digest = row.get("sha256")
        size = row.get("bytes")
        if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
            raise CoverageResultError(f"{domain} output digest is invalid")
        if type(size) is not int or size <= 0:
            raise CoverageResultError(f"{domain} output size is invalid")
        lines = _object(row.get("lines"), f"{domain} line totals")
        if set(lines) != {"count", "covered", "unmeasured", "percent"}:
            raise CoverageResultError(f"{domain} line totals differ from the privacy allowlist")
        count = lines["count"]
        covered = lines["covered"]
        unmeasured = lines["unmeasured"]
        percent = lines["percent"]
        if (type(count) is not int or count <= 0 or covered != count or type(covered) is not int
                or unmeasured != 0 or type(unmeasured) is not int or percent != 100.0):
            raise CoverageResultError(f"{domain} coverage does not satisfy 100/0")
        expected_command = _domain_command(root, domain, report_name, threads)
        if row.get("command") != expected_command:
            raise CoverageResultError(f"{domain} command differs from the fixed coverage contract")


def create_coverage_result_manifest(
    root: Path,
    tested_sha: str,
    workflow_sha: str,
    profile: Mapping[str, str],
    tools: Mapping[str, str],
) -> JsonObject:
    """Summarize the three standard reports without copying report paths or contents."""
    repo = root.resolve(strict=True)
    if COMMIT_RE.fullmatch(tested_sha) is None or COMMIT_RE.fullmatch(workflow_sha) is None:
        raise CoverageResultError("tested and workflow SHA values must remain separate full commit IDs")
    _verify_tested_source(repo, tested_sha)
    if not isinstance(profile, Mapping) or not isinstance(tools, Mapping):
        raise CoverageResultError("profile and tools must be mappings")
    normalized_profile = _safe_profile_values(profile, "profile")
    threads = normalized_profile["testThreads"]
    if threads != "default" and (not threads.isdecimal() or int(threads) < 1):
        raise CoverageResultError("test thread count must be positive or default")
    source_pins = _source_pins(repo)
    manifest: JsonObject = {
        "schema": SCHEMA,
        "authenticity": AUTHENTICITY,
        "testedSha": tested_sha,
        "workflowSha": workflow_sha,
        "coveragePolicy": {"linePercent": 100, "unmeasuredLines": 0},
        "sourceInputs": source_pins,
        "profile": normalized_profile,
        "tools": _safe_values(tools, TOOL_KEYS, SAFE_TOOL_VALUE_RE, "tools"),
        "domains": [{"domain": domain, **coverage_manifest_record._report_record(repo, domain, threads)} for domain in DOMAINS],
    }
    _verify_tested_source(repo, tested_sha)
    if source_pins != _source_pins(repo):
        raise CoverageResultError("pinned source inputs changed while reading coverage reports")
    return manifest


def verify_coverage_result_manifest(
    value: object,
    root: Path,
    expected_tested_sha: str,
    expected_workflow_sha: str,
    expected_profile: Mapping[str, str],
    expected_tools: Mapping[str, str],
) -> None:
    """Validate a sanitized result without requiring the raw coverage reports."""
    repo = root.resolve(strict=True)
    manifest = _object(value, "coverage result manifest")
    if set(manifest) != {"schema", "authenticity", "testedSha", "workflowSha", "coveragePolicy",
                         "sourceInputs", "profile", "tools", "domains"}:
        raise CoverageResultError("manifest fields differ from the privacy allowlist")
    tested_sha = manifest.get("testedSha")
    workflow_sha = manifest.get("workflowSha")
    if (COMMIT_RE.fullmatch(expected_tested_sha) is None
            or COMMIT_RE.fullmatch(expected_workflow_sha) is None):
        raise CoverageResultError("expected tested and workflow SHA values must be full commit IDs")
    if not isinstance(tested_sha, str) or not isinstance(workflow_sha, str):
        raise CoverageResultError("tested and workflow SHA values must remain separate full commit IDs")
    if tested_sha != expected_tested_sha or workflow_sha != expected_workflow_sha:
        raise CoverageResultError("manifest tested or workflow SHA differs from expected identity")
    if manifest.get("schema") != SCHEMA or manifest.get("authenticity") != AUTHENTICITY:
        raise CoverageResultError("coverage result schema or authenticity marker is invalid")
    _validate_coverage_policy(manifest.get("coveragePolicy"))
    expected_profile_values = _safe_profile_values(expected_profile, "expected profile")
    expected_tool_values = _safe_values(expected_tools, TOOL_KEYS, SAFE_TOOL_VALUE_RE, "expected tools")
    received_profile = _safe_profile_values(manifest.get("profile"), "profile")
    received_tools = _safe_values(manifest.get("tools"), TOOL_KEYS, SAFE_TOOL_VALUE_RE, "tools")
    if received_profile != expected_profile_values or received_tools != expected_tool_values:
        raise CoverageResultError("manifest profile or tools differ from independently expected values")
    threads = expected_profile_values["testThreads"]
    if threads != "default" and (not threads.isdecimal() or int(threads) < 1):
        raise CoverageResultError("test thread count must be positive or default")
    _verify_tested_source(repo, expected_tested_sha)
    if manifest.get("sourceInputs") != _source_pins(repo):
        raise CoverageResultError("manifest source inputs differ from current pinned source files")
    _validate_manifest_domains(repo, manifest.get("domains"), threads)
    _verify_tested_source(repo, expected_tested_sha)


def verify_local_coverage_result_manifest(
    value: object,
    root: Path,
    expected_tested_sha: str,
    expected_workflow_sha: str,
    expected_profile: Mapping[str, str],
    expected_tools: Mapping[str, str],
) -> None:
    """Additionally compare the manifest with the three local llvm-cov reports."""
    repo = root.resolve(strict=True)
    verify_coverage_result_manifest(
        value, repo, expected_tested_sha, expected_workflow_sha, expected_profile, expected_tools,
    )
    manifest = _object(value, "coverage result manifest")
    threads = expected_profile["testThreads"]
    expected_domains = [
        {"domain": domain, **coverage_manifest_record._report_record(repo, domain, threads)} for domain in DOMAINS
    ]
    if manifest.get("domains") != expected_domains:
        raise CoverageResultError("coverage result manifest differs from current reports")
    _verify_tested_source(repo, expected_tested_sha)
