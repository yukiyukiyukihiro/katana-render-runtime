from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TypedDict
import verify_html_performance_evidence as gate
from performance_declared_inputs import DeclaredEpochInputs, _pin, _verified_pins


class EpochProjection(TypedDict):
    declared: DeclaredEpochInputs
    operational_pins: dict[str, gate.JsonObject]
    operational_digest: str
    unclassified_context_digest: str


def _program_pins(reader: gate.FileReader, root: Path, snapshot: gate.JsonObject,
                  programs: Mapping[str, gate.JsonObject], *,
                  program_records: gate.SourceRecords | None = None) -> dict[str, tuple[str, str]]:
    result = _verified_pins(reader, programs, "program")
    gate.require(bool(result), "program inventory is empty")
    records = (gate.records_map(reader.json(snapshot)["records"])
               if program_records is None else program_records)
    for role, (path, checksum) in result.items():
        actual = Path(path)
        relative = actual.relative_to(root).as_posix()
        if role.startswith("scripts/") or role == "Justfile":
            alias = root / "tmp/html-performance-programs" / checksum / role
            gate.require(actual == root / role or actual == alias,
                         "program source storage path differs")
            relative = role
        gate.require(records.get(relative, (None,))[0] == checksum,
                     "program source snapshot differs")
    return result


def _capacity_pins(reader: gate.FileReader, root: Path, proof: gate.JsonObject,
                   context: gate.JsonObject,
                   measurement_binding: gate.JsonObject | None = None) -> dict[str, gate.JsonObject]:
    capacity_pin = _pin(proof.get("capacityInputRef"), "capacity input")
    capacity = reader.json(capacity_pin)
    binding_pin = _pin(capacity.get("bindingRef"), "capacity binding")
    binding = reader.json(binding_pin)
    gate.require(binding.get("schema") == "krr-html-performance-capacity-binding-v1",
                 "capacity binding schema differs")
    source_pin = _pin(capacity.get("sourceBeforeRef"), "capacity source")
    reader.file(source_pin)
    pins = {"capacityInputRef": capacity_pin, "bindingRef": binding_pin,
            "sourceBeforeRef": source_pin}
    for role, binding_role in (("stateRef", "state"), ("protectedRegistryRef", "protectedRegistry")):
        pin = _pin(capacity.get(role), role)
        gate.require(pin == _pin(binding.get(binding_role), binding_role),
                     "capacity binding reference differs")
        pins[role] = pin
    for pin in pins.values():
        reader.file(pin)
    if measurement_binding is None:
        measured = {role: pins[role] for role in ("bindingRef", "stateRef", "protectedRegistryRef")}
    else:
        from produce_html_performance_evidence import load_capacity_binding

        measured_binding = _pin(measurement_binding, "measurement capacity binding")
        measured_data = reader.json(measured_binding)
        gate.require(set(measured_data) == {"schema", "state", "protectedRegistry"}
                     and measured_data.get("schema") == "krr-html-performance-capacity-binding-v1",
                     "measurement capacity binding differs")
        validated = load_capacity_binding(root, Path(str(measured_binding["path"])),
                                          str(measured_binding["sha256"]), reader=reader)
        measured = {"bindingRef": measured_binding,
                    "stateRef": {"path": str(validated.state), "sha256": validated.state_sha256},
                    "protectedRegistryRef": {"path": str(validated.registry), "sha256": validated.registry_sha256}}
        pins.update({"measurement" + role[0].upper() + role[1:]: pin for role, pin in measured.items()})
    rows = gate._objects(context["inputs"], "context inputs")
    indexed = {gate._text(row["path"], "context path"): row for row in rows}
    gate.require(len(indexed) == len(rows), "duplicate context input")
    for role in ("bindingRef", "stateRef", "protectedRegistryRef"):
        pin = measured[role]
        row = indexed.get(gate._text(pin["path"], role))
        gate.require(row is not None and row.get("exists") is True
                     and row.get("sha256") == pin["sha256"], "capacity context differs")
        reader.file(pin)
    return pins


def _operational_pins(reader: gate.FileReader, root: Path, context: gate.JsonObject,
                      expected: gate.JsonObject, snapshot: gate.JsonObject,
                      capture: gate.JsonObject | None, links: list[gate.JsonObject],
                      refs: Mapping[str, gate.JsonObject],
                      binaries: Mapping[str, gate.JsonObject],
                      measurement_binding: gate.JsonObject | None = None) -> dict[str, gate.JsonObject]:
    pins = {"sourceSnapshot": _pin(snapshot, "snapshot")}
    arms = gate._object(expected["arms"], "expected arms")
    for role, arm in (("baselineBuild", gate.baseline_arm_id(expected)),
                      ("candidateBuild", "candidate")):
        pins[role] = _pin(gate._object(arms[arm], "arm")["build_artifact_ref"], role)
    proof = reader.json(pins["candidateBuild"])
    gate.require(proof.get("schema") == "krr-html-performance-build-artifact-v3"
                 and proof.get("arm") == "candidate"
                 and _pin(proof.get("frozenBinary"), "candidate frozen binary") == _pin(binaries["candidate"], "candidate binary")
                 and _pin(proof.get("sourceSnapshotRef"), "candidate snapshot") == _pin(snapshot, "snapshot"),
                 "candidate build proof differs")
    capacity_pins = _capacity_pins(reader, root, proof, context, measurement_binding)
    source_pair = gate._object(expected.get("sourcePair"), "source pair")
    gate.require(_pin(proof.get("sourceBeforeRef"), "candidate source")
                 == capacity_pins["sourceBeforeRef"]
                 == _pin(source_pair.get("before"), "source before"),
                 "capacity source reference differs")
    pins.update(capacity_pins)
    for key in ("catalogManifestRef", "catalogPlanRef", "catalogCaptureValidationRef",
                "catalogBinaryProofRef", "catalogBuildReportRef", "catalogCaptureBinaryRef",
                "catalogCurrentBuildReportRef", "chromeCaptureRef", "chromeReceiptRef",
                "fontIdentityRequestRef", "fontIdentityResponseRef", "fontIdentityProbeBinary"):
        if capture is not None:
            pins[key] = _pin(expected[key], key)
    if capture is not None:
        pins["capture"] = _pin(capture, "capture")
        for index, pin in enumerate(links):
            pins["link:" + str(index)] = _pin(pin, "link")
    pins["lock"] = {"path": str(root / gate.HARNESS_ROOT / "Cargo.lock"), "sha256": gate.LOCK_SHA}
    context_independent = {"capacityInputRef", "sourceBeforeRef", "bindingRef", "stateRef", "protectedRegistryRef",
                           "measurementBindingRef", "measurementStateRef", "measurementProtectedRegistryRef"}
    for role, pin in pins.items():
        path = gate._text(pin["path"], role)
        if role not in context_independent:
            gate.require(refs.get(path) == pin, "operational reference is not authenticated")
        reader.file(pin)
    return pins
