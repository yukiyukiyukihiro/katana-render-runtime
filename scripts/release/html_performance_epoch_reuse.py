"""既に認証されたepoch入力の宣言を比較する。"""
from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
import verify_html_performance_evidence as gate
from performance_declared_inputs import (
    DeclaredEpochInputs as DeclaredEpochInputs,
    SystemOnlyObservation as SystemOnlyObservation, _inventory_digest as _inventory_digest,
    compare_declared_inputs as compare_declared_inputs,
    observe_system_only_worker as observe_system_only_worker,
)
from performance_epoch_pins import (
    EpochProjection as EpochProjection, _capacity_pins as _capacity_pins,
    _program_pins as _program_pins,
)
from performance_declared_inputs import _pin, _verified_pins
from performance_epoch_pins import _operational_pins


def _execution_inputs(root: Path, expected: gate.JsonObject, capture: gate.JsonObject | None,
                      refs: Mapping[str, gate.JsonObject], operational: Mapping[str, gate.JsonObject],
                      retained: set[str]) -> dict[str, gate.JsonObject]:
    for key in ("operationPlanRef", "domStateRef"):
        retained.add(gate._text(gate._object(expected[key], key)["path"], key))
    if capture is not None:
        retained.add(gate._text(gate._object(expected["operationEvidenceRef"],
                                            "operation evidence")["path"], "operation evidence path"))
    catalog = expected.get("catalogCondition")
    fixture = (gate._text(gate._object(catalog, "catalog condition")["fixture_path"], "fixture path")
               if catalog is not None else str(root / "tests/fixtures/html/interaction-fidelity.html"))
    retained.add(fixture)
    retained.add(str(root / gate.HARNESS_ROOT / "Cargo.lock"))
    excluded = {gate._text(pin["path"], "operational path") for pin in operational.values()} - retained
    return {path: pin for path, pin in refs.items() if path not in excluded}


def declared_from_authenticated_refs(
    reader: gate.FileReader, root: Path, context: gate.JsonObject, expected: gate.JsonObject,
    snapshot: gate.JsonObject, capture: gate.JsonObject | None, links: list[gate.JsonObject],
    resources: Mapping[str, gate.JsonObject], fonts: Mapping[str, gate.JsonObject],
    binaries: Mapping[str, gate.JsonObject], programs: Mapping[str, gate.JsonObject],
    *, program_records: gate.SourceRecords | None = None,
    measurement_binding: gate.JsonObject | None = None,
) -> EpochProjection:
    """Project a previously validated attempt; this alone does not establish eligibility.

    The caller must validate the attempt, catalog and complete program closure.
    """
    refs = gate.authenticated_measurement_input_refs(
        root, context, expected, snapshot, capture, links, [*resources.values(), *fonts.values()], binaries,
    )
    for pin in refs.values():
        reader.file(pin)
    for category, values in (("workers", binaries), ("resources", resources), ("fonts", fonts)):
        for role, value in values.items():
            pin = _pin(value, category)
            path = gate._text(pin["path"], category + " path")
            gate.require(bool(role) and refs.get(path) == pin, category + " reference differs")
    program_pins = _program_pins(reader, root, snapshot, programs, program_records=program_records)
    operational = _operational_pins(reader, root, context, expected, snapshot, capture, links, refs, binaries,
                                    measurement_binding)
    worker_paths = {gate._text(value["path"], "worker path") for value in binaries.values()}
    gate.require(not worker_paths.intersection(gate._text(pin["path"], "operational path")
                                                for pin in operational.values()),
                 "worker and operational roles overlap")
    retained = {path for path, _ in program_pins.values()} | worker_paths
    for group in (resources, fonts):
        retained.update(gate._text(pin["path"], "retained path") for pin in group.values())
    inputs = _execution_inputs(root, expected, capture, refs, operational, retained)
    known = set(refs) | {gate._text(pin["path"], "operational path") for pin in operational.values()}
    unknown = [row for row in gate._objects(context["inputs"], "context inputs")
               if gate._text(row["path"], "context input path") not in known]
    unknown.sort(key=lambda row: gate._text(row["path"], "context input path"))
    tool = gate._object(context["toolContext"], "tool context")
    gate.require({"rustc", "cargo", "platform", "cpuCount", "environmentSha256"} <= set(tool),
                 "epoch tool context is incomplete")
    declared: DeclaredEpochInputs = {"workers": binaries, "programs": programs, "inputs": inputs,
                                    "resources": resources, "fonts": fonts, "tool_context": tool}
    return {"declared": declared, "operational_pins": operational,
            "operational_digest": _inventory_digest(operational),
            "unclassified_context_digest": _inventory_digest(unknown)}


def compare_epoch_projections(old_reader: gate.FileReader, old: EpochProjection,
                              new_reader: gate.FileReader, new: EpochProjection, *,
                              program_changes: frozenset[str] = frozenset()) -> None:
    """Compare classified inputs while independently validating operational pins."""
    for reader, value in ((old_reader, old), (new_reader, new)):
        pins = value["operational_pins"]
        gate.require(_inventory_digest(pins) == value["operational_digest"],
                     "operational role inventory differs")
        _verified_pins(reader, pins, "operational")
        gate.digest(value["unclassified_context_digest"])
    gate.require(set(old["operational_pins"]) == set(new["operational_pins"])
                 and old["unclassified_context_digest"] == new["unclassified_context_digest"],
                 "epoch role or unclassified context differs")
    compare_declared_inputs(old_reader, old["declared"], new_reader, new["declared"],
                            program_changes=program_changes)
