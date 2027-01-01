#!/usr/bin/env python3
"""Bind reusable Nextest records to the complete local artifact trees."""
from __future__ import annotations

import os
from pathlib import Path
from typing import cast
from native_coverage_local_context import (
    LocalCoverageContextError,
    _dependency_tree_digest,
)
from nextest_store_scan import SCHEMA as SCHEMA, TREE_PATHS as TREE_PATHS
from nextest_store_scan import (
    _SHA256, _canonical_uuid, _open_directory, _real_directory, _scan_run_directories,
)


def recorded_run_ids(repo: Path) -> set[str]:
    root = _real_directory(repo / TREE_PATHS["nextest"])
    root_fd = _open_directory(root)
    found: set[str] = set()
    try:
        _scan_run_directories(root_fd, found)
    finally:
        os.close(root_fd)
    return found


def _tree_snapshot(repo: Path, relative: Path) -> dict[str, object]:
    root = _real_directory(repo / relative)
    try:
        digest, entry_count, total_bytes = _dependency_tree_digest(root)
    except LocalCoverageContextError as error:
        raise ValueError(f"artifact tree is unsupported: {relative}") from error
    _real_directory(root)
    return {"sha256": digest, "entryCount": entry_count, "totalBytes": total_bytes}


def snapshot(repo: Path, run_id: str) -> dict[str, object]:
    if not _canonical_uuid(run_id):
        raise ValueError("runId must be a canonical full UUID")
    if run_id not in recorded_run_ids(repo):
        raise ValueError("runId has no regular Nextest store.zip")
    trees = {
        name: _tree_snapshot(repo, relative) for name, relative in TREE_PATHS.items()
    }
    if run_id not in recorded_run_ids(repo):
        raise ValueError("runId changed while artifact snapshot was collected")
    return {"schema": SCHEMA, "runId": run_id, "trees": trees}


def verify_snapshot(repo: Path, value: object) -> bool:
    if not isinstance(value, dict) or set(value) != {"schema", "runId", "trees"}:
        return False
    if value.get("schema") != SCHEMA or not _canonical_uuid(value.get("runId")):
        return False
    trees = value.get("trees")
    if not isinstance(trees, dict) or set(trees) != set(TREE_PATHS):
        return False
    for entry in trees.values():
        if not isinstance(entry, dict) or set(entry) != {
            "sha256",
            "entryCount",
            "totalBytes",
        }:
            return False
        digest = entry.get("sha256")
        entry_count = entry.get("entryCount")
        total_bytes = entry.get("totalBytes")
        if (
            not isinstance(digest, str)
            or _SHA256.fullmatch(digest) is None
            or not isinstance(entry_count, int)
            or isinstance(entry_count, bool)
            or entry_count < 1
            or not isinstance(total_bytes, int)
            or isinstance(total_bytes, bool)
            or total_bytes < 0
        ):
            return False
    try:
        current = snapshot(repo, cast(str, value["runId"]))
    except (OSError, ValueError):
        return False
    return current == value
