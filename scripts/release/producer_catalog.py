from __future__ import annotations
import producer_pins

from pathlib import Path
import verify_html_performance_evidence as gate

from producer_condition import _read_condition
from producer_input_types import CatalogCondition, FilePin
from producer_pins import _catalog_probe_file


def load_catalog_conditions(
    root: Path, manifest_path: Path,
) -> tuple[list[CatalogCondition], FilePin, FilePin, gate.CatalogBinaryRefs]:
    producer_pins._pinned_file(manifest_path, gate.sha256(manifest_path))
    manifest = gate.read_json(manifest_path)
    gate.require(manifest.get("profile") == "catalog-stage90-captures"
                 and manifest.get("acceptance") is False,
                 "catalog performance input must be the non-accepted stage90 capture manifest")

    def read_catalog_file(pin: gate.FilePin) -> Path:
        path = Path(gate._text(pin.get("path"), "catalog binary proof file path"))
        checksum = gate._text(pin.get("sha256"), "catalog binary proof file SHA")
        producer_pins._pinned_file(path, checksum)
        return path

    binary_refs = gate.validate_catalog_binary_proof(manifest, read_catalog_file)
    plan_path = Path(gate._text(manifest.get("planPath"), "catalog plan path"))
    plan_sha = gate._text(manifest.get("planSha256"), "catalog plan SHA")
    producer_pins._pinned_file(plan_path, plan_sha)
    plan = gate.read_json(plan_path)
    gate.require(plan.get("profile") == "krr-html84-condition-plan-v1"
                 and plan.get("acceptance") is False,
                 "catalog stage90 condition plan profile differs")
    catalog_path = Path(gate._text(manifest.get("catalogPath"), "feature catalog path"))
    catalog_sha = gate._text(manifest.get("catalogSha256"), "feature catalog SHA")
    producer_pins._pinned_file(catalog_path, catalog_sha)
    gate.require(plan.get("catalogPath") == str(catalog_path)
                 and plan.get("catalogSha256") == catalog_sha,
                 "catalog plan is bound to a different feature catalog")
    expected_conditions = gate._objects(plan.get("conditions"), "catalog plan condition")
    captured_conditions = gate._objects(manifest.get("conditions"), "catalog capture condition")
    gate.require(len(expected_conditions) == 84 and len(captured_conditions) == 84,
                 "catalog plan and capture manifest must contain exactly 84 conditions")
    by_id = {gate._text(item.get("conditionId"), "capture condition id"): item
             for item in captured_conditions}
    gate.require(len(by_id) == len(captured_conditions), "catalog capture condition ids are duplicated")
    binary_sha = gate._text(manifest.get("binarySha256"), "catalog capture binary SHA")
    gate.digest(binary_sha)
    font_probe = gate._object(manifest.get("fontIdentityProbe"), "font identity probe pins")
    font_request = _catalog_probe_file(font_probe.get("request"), "font identity request")
    font_response = _catalog_probe_file(font_probe.get("response"), "font identity response")
    font_binary = gate._object(font_probe.get("binary"), "font identity probe binary pin")
    font_binary_path = Path(gate._text(font_binary.get("path"), "font probe binary path"))
    font_binary_sha = gate._text(font_binary.get("sha256"), "font probe binary SHA")
    producer_pins._pinned_file(font_binary_path, font_binary_sha)
    conditions: list[CatalogCondition] = []
    evidence_paths: set[Path] = set()
    evidence_shas: set[str] = set()
    for expected in expected_conditions:
        _read_condition(expected, by_id, conditions, evidence_paths, evidence_shas, binary_sha,
                        font_request, font_response, font_binary_path, font_binary_sha)
    return (conditions,
            {"path": str(manifest_path), "sha256": gate.sha256(manifest_path)},
            {"path": str(plan_path), "sha256": plan_sha},
            binary_refs)
