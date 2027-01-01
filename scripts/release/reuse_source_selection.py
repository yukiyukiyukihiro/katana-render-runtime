from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from reuse_binary_migration import SAME_BINARY_REVIEWED_BASE
from reuse_program_inputs import GitBytes, Records
from reuse_scroll_policy import ZERO_SCROLL_SELF
from reuse_validation_changes import (
    FROZEN_RELEASE_MEASURED_HEAD, FROZEN_RELEASE_PREFLIGHT_CHANGES,
    FROZEN_RELEASE_TARGET_GATE,
)
from reuse_validation_cohort import validation_cohort_change


@dataclass(frozen=True)
class SourceReuseContext:
    measured_head: str
    eligible_head: str
    measured_records: Mapping[str, tuple[str, int]]
    changed_paths: tuple[str, ...]
    artifact_equivalence: bool = False
    program_equivalence: bool = False


def _modes(raw: bytes) -> dict[str, str]:
    result: dict[str, str] = {}
    for entry in raw.split(b"\0"):
        if not entry:
            continue
        metadata, name = entry.split(b"\t", 1)
        mode, kind, _oid = metadata.decode("ascii").split()
        path = name.decode("utf8")
        if kind != "blob" or mode not in ("100644", "100755") or path in result:
            raise ValueError("unsupported source tree entry")
        result[path] = mode
    return result


def _reviewed_parse5_cohort(
    root: Path, measured_head: str, current: Records, measured: Records,
    old_modes: Mapping[str, str], new_modes: Mapping[str, str], git_bytes: GitBytes,
) -> bool:
    if measured_head != SAME_BINARY_REVIEWED_BASE:
        return False
    pairs = {
        "package.json": (
            ("e084ea89276814cbe65f383c5d76a5d1896b6cae76f869dc8aa3de05cf6cdc61", 2306),
            ("dc042ef81b6d708539359e9fa7febd3588eaa81ad3cb9cd8a584216520c105b3", 2306)),
        "bun.lock": (
            ("a158d17634338c8bb8d90e535488f1f437bd6c4be7927ac09518f030a319aca3", 37784),
            ("a718edcc3070d497cc7243d143fe48e4d92db256dcda13fdc7a4d781ea58f470", 37784)),
    }
    replacements = {
        "package.json": ((b'"parse5": "8.1.0"', b'"parse5": "8.1.1"'),),
        "bun.lock": (
            (b'"parse5": "8.1.0"', b'"parse5": "8.1.1"'),
            (b'"parse5@8.1.0", "", { "dependencies": { "entities": "^9.0.0" } }, '
             b'"sha512-sq3qBFpee5jeocbFbO48VHlGr8sT7mbXS0vxlKN6sottBtJzrOG3998sr0llSZcQAGgfpdmEYAIZE0P9z0dE8w=="',
             b'"parse5@8.1.1", "", { "dependencies": { "entities": "^9.0.0" } }, '
             b'"sha512-EcR/6WDcU7b2N3vQSxKALCk9lXGtUMQxXio008OEMBE0kavu/7JLfBEeFPzi43nMqVDSbEn3QCK+BMCc9zO//w=="'),
        ),
    }
    for path, (old_record, new_record) in pairs.items():
        if (measured.get(path) != old_record or current.get(path) != new_record
                or old_modes.get(path) != "100644" or new_modes.get(path) != "100644"):
            return False
        old = git_bytes(("show", measured_head + ":" + path))
        new = (root / path).read_bytes()
        if ((hashlib.sha256(old).hexdigest(), len(old)) != old_record
                or (hashlib.sha256(new).hexdigest(), len(new)) != new_record):
            return False
        expected = old
        for previous, replacement in replacements[path]:
            if expected.count(previous) != 1:
                return False
            expected = expected.replace(previous, replacement, 1)
        if expected != new:
            return False
    return True


def _release_manifest_pin_source(data: bytes) -> bytes | None:
    for field, width in ((b"REQUIRED_RELEASE_MANIFEST_SHA256", 64), (b"RELEASE_VALIDATION_SNAPSHOT", 40)):
        pattern = rb'(?m)^' + field + rb' = "[0-9a-f]{' + str(width).encode("ascii") + rb'}"$'
        data, count = re.subn(pattern, field + b' = "' + b"0" * width + b'"', data)
        if count != 1:
            return None
    return data


def _reviewed_frozen_release_programs(
    root: Path, measured_head: str, current: Records, measured: Records,
    old_modes: Mapping[str, str], new_modes: Mapping[str, str], git_bytes: GitBytes,
) -> set[str]:
    if measured_head != FROZEN_RELEASE_MEASURED_HEAD:
        return set()
    programs = {*FROZEN_RELEASE_PREFLIGHT_CHANGES, ZERO_SCROLL_SELF}
    if not all(validation_cohort_change(path, measured.get(path), current.get(path),
                                        old_modes.get(path), new_modes.get(path)) for path in programs):
        return set()
    gate = FROZEN_RELEASE_TARGET_GATE
    if old_modes.get(gate) != "100755" or new_modes.get(gate) != "100755":
        return set()
    old_gate = _release_manifest_pin_source(git_bytes(("show", measured_head + ":" + gate)))
    new_gate = _release_manifest_pin_source((root / gate).read_bytes())
    if old_gate is None or old_gate != new_gate:
        return set()
    return programs | {gate}
