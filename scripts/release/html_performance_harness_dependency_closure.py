"""Strict comparison of the HTML harness's non-SDK Cargo.lock closure."""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path
from harness_lock_graph import (
    CommandRunner as CommandRunner, PackageId as PackageId, PackageRecord as PackageRecord,
    RETAINED_UTF8_ITER_VERSION as RETAINED_UTF8_ITER_VERSION, _graph as _graph,
    _name_index as _name_index, _raw_packages as _raw_packages,
    _resolved_graph as _resolved_graph,
)
from harness_lock_graph import _CARGO_LOCK_PATH, _RETAINED_PACKAGE, _SDK_PACKAGE, _SHA256


def _harness_closure(
    lock_bytes: bytes,
) -> tuple[PackageId, tuple[PackageId, ...], dict[PackageId, PackageRecord]]:
    graph, harness = _graph(lock_bytes)
    roots = tuple(sorted(edge for edge in graph[harness][1] if edge[0] != _SDK_PACKAGE))
    pending = list(roots)
    closure: dict[PackageId, PackageRecord] = {}
    while pending:
        identity = pending.pop()
        if identity[0] == _SDK_PACKAGE or identity in closure:
            continue
        record = graph.get(identity)
        if record is None:
            raise ValueError("Cargo.lock closure references a missing package")
        if any(edge[0] == _SDK_PACKAGE for edge in record[1]):
            raise ValueError("non-SDK harness dependency edge reaches the SDK package")
        closure[identity] = record
        pending.extend(closure[identity][1])
    if not closure:
        raise ValueError("Cargo.lock harness dependency closure is empty")
    return harness, roots, closure


def verify_harness_closure(parent_lock: bytes, current_lock: bytes, expected_parent_sha256: str) -> None:
    """Require the pinned parent lock and candidate to have identical non-SDK closure."""
    if not isinstance(expected_parent_sha256, str) or not _SHA256.fullmatch(expected_parent_sha256):
        raise ValueError("parent Cargo.lock pin is invalid")
    if hashlib.sha256(parent_lock).hexdigest() != expected_parent_sha256:
        raise ValueError("parent Cargo.lock bytes differ from immutable pin")
    if _harness_closure(parent_lock) != _harness_closure(current_lock):
        raise ValueError("HTML harness non-SDK Cargo dependency closure differs")


def load_pinned_parent_lock(root: Path, runner: CommandRunner | None = None) -> bytes:
    parent_head, parent_lock_sha256 = _reference_parent_pins()

    command = ["git", "show", f"{parent_head}:{_CARGO_LOCK_PATH}"]
    active_runner = subprocess.run if runner is None else runner
    completed = active_runner(command, cwd=root, check=False, capture_output=True)
    if completed.returncode != 0 or not isinstance(completed.stdout, bytes):
        raise ValueError("immutable HTML performance parent lock is unavailable")
    if hashlib.sha256(completed.stdout).hexdigest() != parent_lock_sha256:
        raise ValueError("immutable HTML performance parent lock differs from its pin")
    return completed.stdout


def verify_utf8_iter_retention(root_lock: bytes, harness_lock: bytes, parent_lock: bytes) -> None:
    _parent_head, parent_lock_sha256 = _reference_parent_pins()

    verify_harness_closure(parent_lock, harness_lock, parent_lock_sha256)
    parent_packages = _raw_packages(parent_lock)
    expected_rows = [
        (identity, record)
        for identity, record in parent_packages.items()
        if identity[0] == _RETAINED_PACKAGE
    ]
    if len(expected_rows) != 1:
        raise ValueError("immutable HTML parent does not contain one retained utf8_iter package")
    expected_identity, expected_record = expected_rows[0]
    if (expected_identity[1] != RETAINED_UTF8_ITER_VERSION
            or expected_identity[2] != "registry+https://github.com/rust-lang/crates.io-index"):
        raise ValueError("immutable HTML parent utf8_iter identity differs from retention contract")
    for label, lock_bytes in (("root", root_lock), ("harness", harness_lock)):
        rows = [
            (identity, record)
            for identity, record in _raw_packages(lock_bytes).items()
            if identity[0] == _RETAINED_PACKAGE
        ]
        if rows != [(expected_identity, expected_record)]:
            raise ValueError(f"{label} Cargo.lock does not retain the immutable utf8_iter package")


def _reference_parent_pins() -> tuple[str, str]:
    release_dir = str(Path(__file__).resolve().parent)
    sys.path.insert(0, release_dir)
    try:
        from html_performance_reference import PARENT_HEAD, PARENT_LOCK_SHA256
    finally:
        sys.path.remove(release_dir)
    return PARENT_HEAD, PARENT_LOCK_SHA256
