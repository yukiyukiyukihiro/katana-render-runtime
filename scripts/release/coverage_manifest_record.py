from __future__ import annotations

import json
from pathlib import Path
from coverage_domain_commands import _domain_command
from coverage_line_totals import _collected_line_totals, _line_totals
from coverage_report_policy import CoverageResultError, JsonObject, REPORT_DIRECTORY, _read_repo_file, _sha256
from coverage_source_map import _validate_root_source_mappings


def _report_record(root: Path, domain: str, threads: str, *, collection: bool = False) -> JsonObject:
    name = "root.json" if domain == "root" else f"{domain.removeprefix('performance-')}.json"
    relative = f"{REPORT_DIRECTORY}/{name}"
    raw = _read_repo_file(root, relative)
    try:
        report = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise CoverageResultError(f"{domain} report is not valid JSON") from error
    if domain == "root":
        _validate_root_source_mappings(root, report)
    return {
        "reportName": name,
        "sha256": _sha256(raw),
        "bytes": len(raw),
        "command": _domain_command(root, domain, name, threads),
        "lines": (_collected_line_totals(report, domain) if collection
                  else _line_totals(report, domain, root)),
    }


def _collection_report_record(root: Path, domain: str, threads: str) -> JsonObject:
    return _report_record(root, domain, threads, collection=True)
