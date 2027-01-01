from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import PurePosixPath
from push_dependency_fields import (
    _EVIDENCE_FIELDS,
    _LOCKFILE_ORIGIN_MANIFESTS,
    _NON_PATH_EVIDENCE_FIELDS,
    _NON_PATH_PLACEHOLDER_EVIDENCE_VALUES,
    _REQUIRED_EVIDENCE_PLACEHOLDER_VALUES,
    _path_tokens,
)


def dependency_evidence_errors(
    body: str,
    manifests: Sequence[str],
    lockfiles: Sequence[str],
) -> list[str]:
    errors: list[str] = []
    if not re.search(
        r"(?im)^##+\s*(?:依存更新証跡|Dependency Update Evidence)\s*$",
        body,
    ):
        errors.append("依存更新証跡の見出し")
    evidence_values: dict[str, str] = {}
    for display_name, labels in _EVIDENCE_FIELDS:
        label_pattern = "|".join(re.escape(label) for label in labels)
        match = re.search(
            rf"(?im)^\s*[-*]\s*(?:{label_pattern})\s*[:：]\s*(?P<value>.+?)\s*$",
            body,
        )
        value = match.group("value").strip() if match is not None else ""
        placeholder = value.casefold()
        if match is None or placeholder in _REQUIRED_EVIDENCE_PLACEHOLDER_VALUES or (
            display_name in _NON_PATH_EVIDENCE_FIELDS
            and placeholder in _NON_PATH_PLACEHOLDER_EVIDENCE_VALUES
        ):
            errors.append(display_name)
        elif display_name not in evidence_values:
            evidence_values[display_name] = value

    manifest_tokens = _path_tokens(evidence_values.get("依存manifest", ""))
    if manifests:
        expected_manifest_paths = set(manifests)
        actual_manifest_paths = set(manifest_tokens)
        for path in manifests:
            if path not in actual_manifest_paths:
                errors.append(path)
        if (
            len(manifest_tokens) != len(actual_manifest_paths)
            or actual_manifest_paths - expected_manifest_paths
        ):
            errors.append("依存manifest")

    lockfile_tokens = _path_tokens(evidence_values.get("lockfile", ""))
    if lockfiles:
        expected_lockfile_paths = set(lockfiles)
        actual_lockfile_paths = set(lockfile_tokens)
        if (
            actual_lockfile_paths != expected_lockfile_paths
            or len(lockfile_tokens) != len(actual_lockfile_paths)
        ):
            errors.append("lockfile")

    if lockfiles and not manifests:
        origin_paths = sorted(
            {
                str(PurePosixPath(lockfile).with_name(_LOCKFILE_ORIGIN_MANIFESTS[PurePosixPath(lockfile).name]))
                for lockfile in lockfiles
            }
        )
        if (
            set(manifest_tokens) != set(origin_paths)
            or len(manifest_tokens) != len(origin_paths)
        ):
            errors.append("依存manifest")

    return errors
