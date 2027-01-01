from __future__ import annotations

import hashlib
import json
from pathlib import Path
from collections.abc import Mapping
import verify_html_performance_evidence as gate

from producer_input_types import FilePin, SizedFilePin
from producer_plan_types import CapacityBinding


def _catalog_pair_manifest_fields(plan: Mapping[str, object], condition_id: object,
                                  evidence: object) -> gate.JsonObject:
    condition = gate._text(condition_id, "catalog condition id")
    gate.require(plan.get("conditionId") == condition, "catalog pair condition differs from plan")
    binary_sha = gate._text(plan.get("evidenceBinarySha256"), "catalog evidence binary SHA")
    gate.digest(binary_sha)
    return {"condition_id": condition, "operation_evidence_ref": evidence,
            "binarySha256": binary_sha}


def capacity_transport_refs(binding: CapacityBinding) -> list[FilePin]:
    return [
        {"path": str(binding.document), "sha256": binding.document_sha256},
        {"path": str(binding.state), "sha256": binding.state_sha256},
        {"path": str(binding.registry), "sha256": binding.registry_sha256},
    ]


def _pinned_file(path: Path, checksum: str) -> None:
    gate.require(path.is_absolute() and path.resolve() == path and path.is_file()
                 and not path.is_symlink(), "capacity input must be a canonical regular file")
    gate.require(len(checksum) == 64 and all(c in "0123456789abcdef" for c in checksum), "capacity input SHA256 is invalid")
    gate.require(gate.sha256(path) == checksum, "capacity input SHA256 differs")


def _catalog_probe_file(value: object, label: str) -> SizedFilePin:
    pin = gate._object(value, label)
    path = Path(gate._text(pin.get("path"), label + " path"))
    checksum = gate._text(pin.get("sha256"), label + " SHA")
    size = gate._integer(pin.get("sizeBytes"), label + " size")
    _pinned_file(path, checksum)
    gate.require(path.stat().st_size == size, label + " size differs")
    return {"path": str(path), "sha256": checksum, "size": size}


def _pinned_json(path: Path, checksum: str) -> gate.JsonObject:
    _pinned_file(path, checksum)
    raw = path.read_bytes()
    gate.require(hashlib.sha256(raw).hexdigest() == checksum, "capacity input SHA256 differs")
    return gate._object(json.loads(raw, object_pairs_hook=gate.unique_object), "capacity input")
