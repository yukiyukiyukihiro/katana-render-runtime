from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from cargo_capacity_guard_build_script_ownership import FileStamp, SourcePin


@dataclass(frozen=True)
class CapacityInputs:
    root: Path
    target: Path
    code: tuple[Path, ...]
    protected: tuple[Path, ...]
    retained_trees: tuple[Path, ...]
    state: Path
    lock: Path


@dataclass(frozen=True)
class PhysicalPin:
    source: SourcePin
    allocated_bytes: int


@dataclass(frozen=True)
class DirectoryPin:
    path: Path
    stamp: FileStamp


@dataclass(frozen=True)
class TreePin:
    directories: tuple[DirectoryPin, ...]
    files: tuple[PhysicalPin, ...]


@dataclass(frozen=True)
class CapacityPins:
    code: tuple[PhysicalPin, ...]
    protected: tuple[PhysicalPin, ...]
    retained_trees: tuple[TreePin, ...]
    state: PhysicalPin
    lock: PhysicalPin


@dataclass(frozen=True)
class CapacitySnapshot:
    inputs: CapacityInputs
    pins: CapacityPins
    current_bytes: int
    threshold_bytes: int | float


@dataclass(frozen=True)
class PinChange:
    path: Path
    classification: Literal["unexpected", "declared-build-output-metadata", "declared-build-output-content"]


@dataclass(frozen=True)
class PreservationComparison:
    strict_unchanged: bool
    changes: tuple[PinChange, ...]


@dataclass(frozen=True)
class CandidatePins:
    snapshot: CapacitySnapshot
    files: tuple[PhysicalPin, ...]
