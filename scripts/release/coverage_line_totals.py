from __future__ import annotations

import json
import math
from pathlib import Path
from typing import cast
from coverage_domain_commands import _domain_command
from coverage_report_policy import (
    COVERAGE_CACHE_KEY_SCHEMA, CoveragePolicyError, CoverageResultError, DOMAINS, JsonObject,
    LLVM_VERSION_RE, _array, _object, _sha256, _verify_tested_source, parse_coverage_context,
)
from coverage_source_map import _root_uncovered_source_summary, _source_pins


def coverage_cache_key(root: Path, context_value: object) -> JsonObject:
    """Derive a deterministic key from exact context, commands, policy, and current source pins."""
    repo = root.resolve(strict=True)
    context = parse_coverage_context(context_value)
    tested_sha = cast(str, context["testedSha"])
    _verify_tested_source(repo, tested_sha)
    source_pins = _source_pins(repo)
    profile = cast(dict[str, str], context["profile"])
    commands = []
    for domain in DOMAINS:
        report_name = "root.json" if domain == "root" else f"{domain.removeprefix('performance-')}.json"
        commands.append({"domain": domain, **_domain_command(repo, domain, report_name, profile["testThreads"])})
    payload = {"schema": COVERAGE_CACHE_KEY_SCHEMA, "context": context,
               "coveragePolicy": {"linePercent": 100, "unmeasuredLines": 0},
               "sourceInputs": source_pins, "commands": commands}
    _verify_tested_source(repo, tested_sha)
    if source_pins != _source_pins(repo):
        raise CoverageResultError("pinned source inputs changed while deriving the cache key")
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    return {"schema": COVERAGE_CACHE_KEY_SCHEMA, "key": _sha256(encoded)}


def _collected_line_totals(report: object, domain: str) -> JsonObject:
    root = _object(report, f"{domain} llvm-cov report")
    version = root.get("version")
    if (root.get("type") != "llvm.coverage.json.export"
            or not isinstance(version, str)
            or LLVM_VERSION_RE.fullmatch(version) is None):
        raise CoverageResultError(f"{domain} report does not use the llvm-cov export schema")
    data = _array(root.get("data"), f"{domain} report data")
    if not data:
        raise CoverageResultError(f"{domain} report has no coverage mappings")
    total_count = 0
    total_covered = 0
    for index, raw_item in enumerate(data):
        item = _object(raw_item, f"{domain} data[{index}]")
        totals = _object(item.get("totals"), f"{domain} data[{index}] totals")
        lines = _object(totals.get("lines"), f"{domain} data[{index}] lines")
        if set(lines) != {"count", "covered", "percent"}:
            raise CoverageResultError(f"{domain} line summary fields differ from llvm-cov schema")
        count = lines["count"]
        covered = lines["covered"]
        percent = lines["percent"]
        if (type(count) is not int or count < 0 or type(covered) is not int
                or covered < 0 or covered > count or isinstance(percent, bool)
                or not isinstance(percent, (int, float)) or not math.isfinite(percent)):
            raise CoverageResultError(f"{domain} line summary contains invalid values")
        expected_percent = 100.0 if count == covered and count > 0 else 0.0 if count == 0 else covered * 100.0 / count
        if not math.isclose(float(percent), expected_percent, rel_tol=0.0, abs_tol=0.005):
            raise CoverageResultError(f"{domain} line percentage disagrees with its counts")
        total_count += count
        total_covered += covered
    if total_count <= 0:
        raise CoverageResultError(f"{domain} coverage does not satisfy 100/0: no measured lines")
    unmeasured = total_count - total_covered
    percent = total_covered * 100.0 / total_count
    return {"count": total_count, "covered": total_covered, "unmeasured": unmeasured,
            "percent": percent}


def _line_totals(report: object, domain: str, root: Path | None = None) -> JsonObject:
    totals = _collected_line_totals(report, domain)
    try:
        _require_complete_line_totals(totals, domain)
    except CoveragePolicyError as error:
        summary = _root_uncovered_source_summary(root, report) if domain == "root" and root else None
        if summary is not None:
            raise CoveragePolicyError(f"{error}; {summary}") from error
        raise
    totals["percent"] = 100.0
    return totals


def _require_complete_line_totals(totals: JsonObject, domain: str) -> None:
    if totals["covered"] != totals["count"] or totals["unmeasured"] != 0:
        raise CoveragePolicyError(f"{domain} coverage does not satisfy 100/0")


def validate_collection_policy(value: object, domains: tuple[str, ...]) -> None:
    """Apply strict 100/0 policy to already authenticated collection rows."""
    rows = _array(value, "collection domains")
    if len(rows) != len(domains):
        raise CoverageResultError("collection domains differ from the fixed producer")
    for domain, raw_row in zip(domains, rows, strict=True):
        row = _object(raw_row, f"{domain} collection result")
        lines = _object(row.get("lines"), f"{domain} collection line totals")
        if set(lines) != {"count", "covered", "unmeasured", "percent"}:
            raise CoverageResultError(f"{domain} collection line totals are malformed")
        _require_complete_line_totals(lines, domain)
