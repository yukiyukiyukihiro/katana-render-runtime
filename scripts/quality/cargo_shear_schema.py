from __future__ import annotations

import re
from pathlib import Path
from typing import TypeAlias


SCHEMA = "krr-cargo-shear-unlinked-source-gate-v1"


EXPECTED_CARGO_SHEAR_VERSION = "1.14.1"


KNOWN_CODES = {
    "shear/unused_dependency",
    "shear/unused_workspace_dependency",
    "shear/empty_files",
    "shear/doctest_enabled_without_doctests",
    "shear/test_enabled_without_tests",
    "shear/unlinked_files",
}


KNOWN_VENDOR_UNLINKED_BY_PACKAGE = {
    "katana-render-runtime": frozenset({
        "vendor/private-v8/src/inspector_remote_object.rs",
        "vendor/private-v8/src/scope/tests/scope_deref_tests.rs",
        "vendor/svg-engine/resvg/clip.rs",
        "vendor/svg-engine/resvg/filter/mod.rs",
        "vendor/svg-engine/resvg/geom.rs",
        "vendor/svg-engine/resvg/image.rs",
        "vendor/svg-engine/resvg/mask.rs",
        "vendor/svg-engine/resvg/path.rs",
        "vendor/svg-engine/resvg/render.rs",
        "vendor/svg-engine/usvg/parser/mod.rs",
        "vendor/svg-engine/usvg/text/mod.rs",
        "vendor/svg-engine/usvg/tree/mod.rs",
        "vendor/svg-engine/usvg/writer.rs",
    }),
}


OWNED_TARGET_PREFIXES = ("src/", "tests/", "examples/", "benches/")


UNLINKED_HEADER = re.compile(r"^(?P<count>[0-9]+) unlinked files? in `(?P<package>[^`]+)`$")


JsonObject: TypeAlias = dict[str, object]


class GateError(ValueError):
    """入力またはcargo-shear契約を安全側で拒否する。"""


def _object(value: object, label: str) -> JsonObject:
    if not isinstance(value, dict):
        raise GateError(f"{label} must be an object")
    return value


def _string(value: object, label: str) -> str:
    if not isinstance(value, str):
        raise GateError(f"{label} must be a string")
    return value


def _validate_summary(value: object) -> dict[str, int]:
    summary = _object(value, "summary")
    if set(summary) != {"errors", "warnings", "fixed"}:
        raise GateError("unknown summary schema")
    result: dict[str, int] = {}
    for key in ("errors", "warnings", "fixed"):
        number = summary[key]
        if type(number) is not int or number < 0:
            raise GateError(f"summary.{key} must be a non-negative integer")
        result[key] = number
    return result


def _validate_finding(value: object) -> JsonObject:
    finding = _object(value, "finding")
    required = {"code", "severity", "message", "fixable"}
    allowed = required | {"file", "location", "help"}
    if not required <= set(finding) or not set(finding) <= allowed:
        raise GateError("unknown finding schema")
    code = _string(finding["code"], "finding.code")
    if code not in KNOWN_CODES:
        raise GateError(f"unknown cargo-shear diagnostic code: {code}")
    severity = _string(finding["severity"], "finding.severity")
    if severity not in {"error", "warning"}:
        raise GateError(f"unknown finding severity: {severity}")
    _string(finding["message"], "finding.message")
    if type(finding["fixable"]) is not bool:
        raise GateError("finding.fixable must be a boolean")
    if "file" in finding and finding["file"] is not None and not isinstance(finding["file"], str):
        raise GateError("finding.file must be a string or null")
    if "location" in finding and finding["location"] is not None:
        location = _object(finding["location"], "finding.location")
        if set(location) != {"offset", "length"}:
            raise GateError("unknown finding.location schema")
        for key in ("offset", "length"):
            number = location.get(key)
            if not isinstance(number, int) or isinstance(number, bool) or number < 0:
                raise GateError(f"finding.location.{key} must be a non-negative integer")
    if "help" in finding:
        _string(finding["help"], "finding.help")
    return finding


def _validated_relative_path(root: Path, value: str) -> str:
    if not value or "\x00" in value or "\\" in value:
        raise GateError(f"invalid unlinked path: {value!r}")
    path = Path(value)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in value.split("/")):
        raise GateError(f"invalid unlinked path: {value!r}")
    candidate = root / path
    if not candidate.is_file() or candidate.is_symlink():
        raise GateError(f"unlinked path is not a regular repository file: {value}")
    if candidate.resolve(strict=True) != candidate:
        raise GateError(f"unlinked path resolves outside repository: {value}")
    return value


def _unlinked_paths(crate_root: Path, message: str) -> tuple[str, list[str]]:
    lines = message.splitlines()
    if not lines:
        raise GateError("unlinked_files message is empty")
    match = UNLINKED_HEADER.fullmatch(lines[0])
    if match is None:
        raise GateError("unlinked_files message header is invalid")
    expected = int(match.group("count"))
    paths = [_validated_relative_path(crate_root, line) for line in lines[1:]]
    if len(paths) != expected or len(set(paths)) != len(paths):
        raise GateError("unlinked_files count or uniqueness does not match message")
    return match.group("package"), paths
