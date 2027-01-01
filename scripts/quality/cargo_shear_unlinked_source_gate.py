#!/usr/bin/env python3
"""判定cargo-shearの未接続sourceをKRR所有範囲へ限定する。"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from cargo_shear_schema import (
    EXPECTED_CARGO_SHEAR_VERSION,
    GateError,
    JsonObject,
    KNOWN_VENDOR_UNLINKED_BY_PACKAGE,
    OWNED_TARGET_PREFIXES,
    SCHEMA,
    _object,
    _string,
    _unlinked_paths,
    _validate_finding,
    _validate_summary,
)
from cargo_shear_packages import _package_name, _validated_package_roots, run_cargo_metadata


def evaluate_report(root: Path, payload: object, package_roots: dict[str, Path], *,
                    tool_exit: int | None = None, tool_stderr: str = "") -> dict[str, object]:
    """Validate cargo-shear JSON and return an independent unlinked-source result."""
    root = root.resolve(strict=True)
    package_roots = _validated_package_roots(root, package_roots)
    report = _object(payload, "cargo-shear report")
    if set(report) != {"summary", "findings"}:
        raise GateError("unknown cargo-shear report schema")
    summary = _validate_summary(report["summary"])
    raw_findings = report["findings"]
    if not isinstance(raw_findings, list):
        raise GateError("findings must be an array")
    findings = [_validate_finding(value) for value in raw_findings]
    if tool_exit is not None and tool_exit not in {0, 1}:
        raise GateError(f"cargo-shear exited with unsupported status {tool_exit}")
    error_count = sum(finding["severity"] == "error" for finding in findings)
    warning_count = sum(finding["severity"] == "warning" for finding in findings)
    if summary["errors"] != error_count or summary["warnings"] != warning_count:
        raise GateError("cargo-shear summary severity counts do not match findings")
    if summary["fixed"] != 0:
        raise GateError("cargo-shear fixed count must be zero without --fix")

    unlinked: list[tuple[str, list[str]]] = []
    unlinked_findings: list[JsonObject] = []
    other: list[JsonObject] = []
    for finding in findings:
        if finding["code"] == "shear/unlinked_files":
            if finding.get("file") is not None or finding.get("location") is not None:
                raise GateError("unlinked_files must not have a source location")
            message = _string(finding["message"], "finding.message")
            package = _package_name(message, package_roots)
            parsed_package, paths = _unlinked_paths(package_roots[package], message)
            if parsed_package != package:
                raise GateError("unlinked_files package header changed during parsing")
            unlinked.append((package, paths))
            unlinked_findings.append(finding)
        else:
            other.append(finding)
    owned_src: list[dict[str, str]] = []
    vendor: list[dict[str, str]] = []
    out_of_scope: list[dict[str, str]] = []
    seen_paths: set[tuple[str, str]] = set()
    for package, paths in unlinked:
        if package not in package_roots:
            raise GateError("unlinked file package is absent from cargo metadata")
        for path in paths:
            if not isinstance(path, str):
                raise GateError("unlinked path is not a string")
            qualified_path = (package, path)
            if qualified_path in seen_paths:
                raise GateError("duplicate unlinked path across cargo-shear diagnostics")
            seen_paths.add(qualified_path)
            item = {"package": package, "path": path}
            if path.startswith(OWNED_TARGET_PREFIXES):
                owned_src.append(item)
            elif path in KNOWN_VENDOR_UNLINKED_BY_PACKAGE.get(package, frozenset()):
                vendor.append(item)
            elif path.startswith("vendor/"):
                raise GateError(f"unapproved vendor path: {path}")
            else:
                out_of_scope.append(item)

    result: dict[str, object] = {
        "schema": SCHEMA,
        "summary": summary,
        "toolExit": tool_exit,
        "unlinkedFindings": unlinked_findings,
        "ownedTargetUnlinked": owned_src,
        "approvedVendorUnlinked": vendor,
        "outOfScopeUnlinked": out_of_scope,
        "otherFindings": other,
    }
    if tool_stderr:
        result["toolStderr"] = tool_stderr
    result["status"] = "fail" if owned_src or out_of_scope else "pass"
    return result


def check_cargo_shear_version(cargo: str, root: Path) -> None:
    try:
        completed = subprocess.run(
            [cargo, "shear", "--version"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as error:
        raise GateError(f"cargo-shear version could not be checked: {error}") from error
    if completed.returncode != 0:
        raise GateError(f"cargo-shear version check failed with exit {completed.returncode}")
    version = re.escape(EXPECTED_CARGO_SHEAR_VERSION)
    version_patterns = (re.compile(rf"\bcargo-shear\s+{version}\b"),
                        re.compile(rf"\bversion:\s*{version}\b", re.IGNORECASE))
    if not any(pattern.search(completed.stdout) for pattern in version_patterns):
        raise GateError(
            f"unsupported cargo-shear version; expected {EXPECTED_CARGO_SHEAR_VERSION}: "
            f"{completed.stdout.strip()}"
        )


def run_cargo_shear(root: Path, cargo: str) -> dict[str, object]:
    """Run cargo-shear; a launch failure is never converted into a passing report."""
    check_cargo_shear_version(cargo, root)
    package_roots = run_cargo_metadata(root, cargo)
    try:
        completed = subprocess.run(
            [cargo, "shear", "--locked", "--check-test-targets", "--format=json"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as error:
        raise GateError(f"cargo-shear could not be started: {error}") from error
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as error:
        raise GateError("cargo-shear did not produce valid JSON") from error
    return evaluate_report(root, payload, package_roots, tool_exit=completed.returncode, tool_stderr=completed.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--cargo", default="cargo")
    args = parser.parse_args()
    try:
        root = args.root.resolve(strict=True)
        if not root.is_dir() or args.root.is_symlink():
            raise GateError("--root must be a real directory")
        result = run_cargo_shear(root, args.cargo)
    except (OSError, GateError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    json.dump(result, sys.stdout, separators=(",", ":"))
    sys.stdout.write("\n")
    return 1 if result["status"] == "fail" else 0


if __name__ == "__main__":
    raise SystemExit(main())
