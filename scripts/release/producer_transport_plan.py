from __future__ import annotations
import producer_pins

from pathlib import Path
from collections.abc import Mapping, Sequence
import verify_html_performance_evidence as gate

from producer_input_types import ArmPin, FilePin


def _validate_planned_inputs(
    context_value: gate.JsonObject,
    plans: Sequence[tuple[gate.JsonObject, gate.JsonObject, gate.JsonObject | None,
                          list[gate.JsonObject], list[gate.JsonObject], list[gate.JsonObject]]],
) -> None:
    for expected, snapshot, capture, links, provenance, execution in plans:
        gate.validate_context_input_refs(context_value, expected, snapshot, capture,
                                         links, provenance, execution)


def _condition_pin_file(value: object, resumed_bundle: gate.Bundle | None) -> Path:
    raw = gate._object(value, "condition reference")
    path = gate._text(raw.get("path"), "condition reference path")
    checksum = gate._text(raw.get("sha256"), "condition reference SHA")
    gate.digest(checksum)
    pin: FilePin = {"path": path, "sha256": checksum}
    if resumed_bundle is not None:
        gate.require(path in resumed_bundle.files, "condition reference absent from resumed bundle")
        return resumed_bundle.file(pin)
    physical = Path(path)
    producer_pins._pinned_file(physical, checksum)
    return physical


def _condition_provenance(row: gate.JsonObject, resumed_bundle: gate.Bundle | None) -> list[gate.JsonObject]:
    evidence = _condition_pin_file(row["operation_evidence"], resumed_bundle)
    return gate.provenance_file_refs(
        gate.read_json(evidence), file_resolver=lambda pin: _condition_pin_file(pin, resumed_bundle))


def _preflight_condition_transport_refs(
    rows: Sequence[gate.JsonObject], resumed_bundle: gate.Bundle | None,
) -> list[FilePin]:
    """Validate the condition-owned transport closure before host inventory."""
    pins: dict[str, FilePin] = {}
    def add(value: object, label: str) -> None:
        raw = gate._object(value, label)
        pin: FilePin = {"path": gate._text(raw.get("path"), label + " path"),
                        "sha256": gate._text(raw.get("sha256"), label + " SHA")}
        gate.digest(pin["sha256"])
        previous = pins.get(pin["path"])
        gate.require(previous is None or previous == pin, "condition transport pin conflicts")
        if previous is not None:
            return
        _condition_pin_file(pin, resumed_bundle)
        pins[pin["path"]] = pin
    for row in rows:
        add({"path": str(row["fixture"]), "sha256": row["fixture_sha256"]}, "fixture")
        add(row["plan_pin"], "operation plan")
        if not row["catalog"]:
            add({"path": str(row["dom"]), "sha256": row["dom_sha256"]}, "DOM evidence")
            continue
        for role in ("operation_evidence", "capture", "chrome_capture", "chrome_receipt",
                     "font_identity_request", "font_identity_response"):
            add(row[role], role)
        add({"path": row["font_identity_binary_path"],
             "sha256": row["font_identity_binary_sha256"]}, "font probe")
        for pin in gate._objects(row["link_captures"], "link captures"):
            add(pin, "link capture")
        for pin in _condition_provenance(row, resumed_bundle):
            add(pin, "provenance")
    return list(pins.values())


def _planned_transport_refs(
    plans: Sequence[tuple[gate.JsonObject, gate.JsonObject, gate.JsonObject | None,
                          list[gate.JsonObject], list[gate.JsonObject], list[gate.JsonObject]]],
    condition_refs: Sequence[FilePin], bundles: Sequence[gate.Bundle],
    transport_sources: Mapping[str, Path],
) -> list[FilePin]:
    pins = {pin["path"]: pin for pin in condition_refs}
    for expected, snapshot, capture, links, provenance, execution in plans:
        required = gate._required_context_input_refs(expected, snapshot, capture, links, provenance, execution)
        for value in required:
            path = gate._text(value.get("path"), "planned transport path")
            checksum = gate._text(value.get("sha256"), "planned transport SHA")
            gate.digest(checksum)
            pin: FilePin = {"path": path, "sha256": checksum}
            previous = pins.get(path)
            gate.require(previous is None or previous == pin, "planned transport pin conflicts")
            if previous is not None:
                continue
            source_bundle = next((bundle for bundle in bundles if path in bundle.files), None)
            if source_bundle is not None:
                source_bundle.file(pin)
            else:
                producer_pins._pinned_file(transport_sources.get(path, Path(path)), checksum)
            pins[path] = pin
    return list(pins.values())


def _preflight_planned_transport(
    root: Path, rows: Sequence[gate.JsonObject], snapshot: gate.JsonObject,
    arms: Mapping[str, ArmPin], binaries: Mapping[str, gate.JsonObject],
    reference_contract: gate.JsonObject | None, catalog_refs: Mapping[str, object],
    condition_refs: Sequence[FilePin], bundles: Sequence[gate.Bundle],
    transport_sources: Mapping[str, Path], resumed_bundle: gate.Bundle | None,
) -> list[FilePin]:
    plans: list[tuple[gate.JsonObject, gate.JsonObject, gate.JsonObject | None,
                      list[gate.JsonObject], list[gate.JsonObject], list[gate.JsonObject]]] = []
    for row in rows:
        dom_ref = (row["operation_evidence"] if row["catalog"] else
                   {"path": str(row["dom"]), "sha256": row["dom_sha256"]})
        expected: gate.JsonObject = {"arms": dict(arms), "fixture_sha256": row["fixture_sha256"],
                                     "operationPlanRef": row["plan_pin"], "domStateRef": dom_ref}
        if reference_contract is not None:
            expected["referenceParent"] = reference_contract
        capture: gate.JsonObject | None = None
        links: list[gate.JsonObject] = []
        provenance: list[gate.JsonObject] = []
        if row["catalog"]:
            expected.update(catalog_refs)
            expected.update({"catalogCondition": {"fixture_path": str(row["fixture"])},
                "operationEvidenceRef": row["operation_evidence"], "chromeCaptureRef": row["chrome_capture"],
                "chromeReceiptRef": row["chrome_receipt"], "fontIdentityRequestRef": row["font_identity_request"],
                "fontIdentityResponseRef": row["font_identity_response"],
                "fontIdentityProbeBinary": {"path": row["font_identity_binary_path"],
                                            "sha256": row["font_identity_binary_sha256"]}})
            capture = gate._object(row["capture"], "capture")
            links = gate._objects(row["link_captures"], "link captures")
            provenance = _condition_provenance(row, resumed_bundle)
        execution = gate.planned_execution_inputs(root, expected, binaries)
        plans.append((expected, snapshot, capture, links, provenance, execution))
    return _planned_transport_refs(plans, condition_refs, bundles, transport_sources)
