from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple


JsonObject = dict[str, object]


GitQuery = Callable[[Path, tuple[str, ...]], str]


FileResolver = Callable[[object, str], Path]


REFERENCE_ROLE = "reference-parent-371274ed"


REFERENCE_KIND = "correct-parent-source"


PARENT_HEAD = "371274ed712e088fcac665ce45a1a71ceddcaa01"


PARENT_SOURCE_SNAPSHOT_SHA256 = "416c20fe067c5a50c0673071bc4f20bd92b4efc4aea8d5c815d8a3cae3d40bed"


PARENT_BINARY_SHA256 = "2f268de6f1d1fdfa2e280d23b05dc9238f4dc7bded66b349523c758ecfccfdb9"


PARENT_LOCK_SHA256 = "94c1a2cc5959e5687ace14ef02ad516dfe1797e581704c7b9b37df9105e83ed2"


PARENT_BUILD_ARTIFACT_SHA256 = "85af32ad7964531a77a0623f0757f6de067b110c8afcee0a36029d8c42eac056"


PARENT_CARGO_SHA256 = "7672ead309d505577c018fff2cafb3433601f073e38cbe87359ac1f7b944bbf5"


PARENT_RUSTC_SHA256 = "210df6794001b73ec3d453878707fa1e0bdcb63c427024a6e6574bbe5615a4da"


PARENT_CONTEXT_BEFORE_SHA256 = "e7fbb4ff960eb75b1b7b6d4a61c08b61d18f6a07e69102b457d103d1d24bc268"


HISTORY_PATH = "docs/performance/html-performance-history.json"


REFERENCE_BUILD_FIELDS = frozenset({
    "buildArtifactSha256", "sourceSnapshotSha256", "binarySha256", "lockSha256",
    "cargoExecutableSha256", "rustcExecutableSha256", "contextBeforeSha256",
})


class FilePin(NamedTuple):
    logical_path: str
    sha256: str


class ActiveReference(NamedTuple):
    record_id: str
    source_head: str
    bundle_manifest_sha256: str
    verifier_stdout_sha256: str
    build_pins: dict[str, str]


class ReferenceParentProof(NamedTuple):
    role: str
    original_arm: str
    head: str
    source_snapshot_sha256: str
    binary_sha256: str
    lock_sha256: str
    cargo_sha256: str
    original_build_artifact_sha256: str
    wrapper_sha256: str
    dependency_refs: tuple[FilePin, ...]
    build_artifact_path: Path
    frozen_binary_path: Path
    reference_kind: str = REFERENCE_KIND
    record_id: str | None = None
    transport_sources: tuple[tuple[str, Path], ...] = ()


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(label + " must be non-empty text")
    return value


def _sha(value: object, label: str) -> str:
    result = _text(value, label)
    _require(len(result) == 64 and all(c in "0123456789abcdef" for c in result),
             label + " must be a lowercase SHA256")
    return result


def _file_ref(value: object, label: str) -> tuple[Path, str]:
    if not isinstance(value, dict):
        raise ValueError(label + " must be an object")
    path = Path(_text(value.get("path"), label + " path"))
    checksum = _sha(value.get("sha256"), label + " SHA256")
    _require(path.is_absolute() and path.resolve() == path and path.is_file() and not path.is_symlink(),
             label + " must be a canonical regular file")
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    _require(actual == checksum, label + " bytes differ")
    return path, checksum


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON keys")
    return result
