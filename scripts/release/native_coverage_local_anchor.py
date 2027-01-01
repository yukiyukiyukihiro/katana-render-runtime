"""Maintain private Git-dir anchors for fixed local quality receipts."""
from __future__ import annotations
import coverage_anchor_paths
import coverage_anchor_records

from pathlib import Path
from typing import cast
import runtime_script_profiles as profiles
from coverage_anchor_paths import (
    Anchor as Anchor, DIRECTORY_NAME as DIRECTORY_NAME, PRODUCERS as PRODUCERS,
    SCHEMA as SCHEMA, SHA256_RE as SHA256_RE, _anchor_directory as _anchor_directory,
    _git_directory as _git_directory,
)
from coverage_anchor_records import _pending as _pending, _read as _read, _write as _write, prepare as prepare
from coverage_anchor_paths import _digest


def read_epoch(repo: Path, producer: str, identity_sha256: str) -> str | None:
    """Read an existing epoch without changing another identity's anchor."""
    if producer not in PRODUCERS or SHA256_RE.fullmatch(identity_sha256) is None:
        raise ValueError("invalid local coverage anchor identity")
    directory = coverage_anchor_paths._anchor_directory(repo, create=False)
    if directory is None:
        return None
    current = coverage_anchor_records._read(directory, producer)
    if current is None:
        return None
    if current["identitySha256"] != identity_sha256:
        raise ValueError("local coverage anchor identity differs")
    return cast(str, current["epoch"])


def _begin_existing(repo: Path, producer: str, identity_sha256: str, epoch: str) -> bool:
    directory = coverage_anchor_paths._anchor_directory(repo, create=False)
    if directory is None:
        return False
    current = coverage_anchor_records._read(directory, producer)
    if (
        current is None
        or current["identitySha256"] != identity_sha256
        or current["epoch"] != epoch
    ):
        return False
    # 実行開始時に世代を変えると、事前計算済みのMoonキーと次回キーが毎回ずれる。
    return coverage_anchor_records._write(directory, _pending(producer, identity_sha256, epoch))


def begin_runtime_script(
    repo: Path, producer: str, identity_sha256: str, epoch: str
) -> bool:
    """Invalidate an old success without changing the already computed Moon key."""
    if producer not in {
        "runtime-asset-script-other",
        "automation-performance-bootstrap-test",
        *profiles.accepted_producers(),
    }:
        raise ValueError("invalid runtime-script anchor producer")
    return _begin_existing(repo, producer, identity_sha256, epoch)


def begin_root_collection(repo: Path, identity_sha256: str, epoch: str) -> bool:
    """Invalidate the previous root success while preserving its identity epoch."""
    return begin_coverage_collection(repo, "root", identity_sha256, epoch)


def begin_coverage_collection(
    repo: Path, producer: str, identity_sha256: str, epoch: str
) -> bool:
    """Invalidate an old root or performance success without changing its key epoch."""
    if (
        producer not in {"root", "performance"}
        or SHA256_RE.fullmatch(identity_sha256) is None
    ):
        return False
    return _begin_existing(repo, producer, identity_sha256, epoch)


def commit(
    repo: Path, producer: str, identity_sha256: str, epoch: str, receipt_bytes: bytes
) -> bool:
    directory = coverage_anchor_paths._anchor_directory(repo, create=False)
    if directory is None:
        return False
    current = coverage_anchor_records._read(directory, producer)
    if (
        current is None
        or current["identitySha256"] != identity_sha256
        or current["epoch"] != epoch
    ):
        return False
    valid: Anchor = {
        **current,
        "state": "valid",
        "receiptSha256": _digest(receipt_bytes),
    }
    return coverage_anchor_records._write(directory, valid)


def verify(
    repo: Path, producer: str, identity_sha256: str, epoch: str, receipt_bytes: bytes
) -> bool:
    directory = coverage_anchor_paths._anchor_directory(repo, create=False)
    if directory is None:
        return False
    current = coverage_anchor_records._read(directory, producer)
    return bool(
        current is not None
        and current["identitySha256"] == identity_sha256
        and current["epoch"] == epoch
        and current["state"] == "valid"
        and current["receiptSha256"] == _digest(receipt_bytes)
    )


def invalidate(repo: Path, producer: str, identity_sha256: str, epoch: str) -> None:
    directory = coverage_anchor_paths._anchor_directory(repo, create=False)
    if directory is None:
        return
    current = coverage_anchor_records._read(directory, producer)
    if (
        current is not None
        and current["identitySha256"] == identity_sha256
        and current["epoch"] == epoch
    ):
        coverage_anchor_records._write(directory, _pending(producer, identity_sha256))
