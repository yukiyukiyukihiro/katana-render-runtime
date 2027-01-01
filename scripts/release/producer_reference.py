from __future__ import annotations
import producer_pins

from pathlib import Path
from collections.abc import Mapping
import verify_html_performance_evidence as gate
import html_performance_reference as reference

from producer_build_identity import ArmBuildResult
from producer_input_types import ArmPin, FilePin
from producer_receipts import _receipt_file_pin


def require_frozen_binary(build: ArmBuildResult) -> None:
    gate.require(not build.binary.is_symlink() and build.binary.resolve() == build.binary
                 and gate.sha256(build.binary) == build.binary_sha256,
                 "frozen build binary changed before measurement")


def expected_arm_pins(builds: Mapping[str, ArmBuildResult], snapshot_sha256: str,
                      build_artifact_refs: Mapping[str, FilePin], *,
                      reference_parent: reference.ReferenceParentProof | None = None,
                      reference_contract: gate.JsonObject | None = None,
                      fresh_snapshot_sha256: str | None = None,
                      fresh_lock_sha256: str | None = None) -> dict[str, ArmPin]:
    gate.require((fresh_snapshot_sha256 is None) == (fresh_lock_sha256 is None),
                 "fresh reference snapshot/lock pins differ")
    arms: dict[str, ArmPin] = {}
    baseline_id = (gate.baseline_arm_id({"referenceParent": reference_contract})
                   if reference_contract is not None else gate.DEFAULT_BASELINE_ARM_ID)
    for arm, build in builds.items():
        require_frozen_binary(build)
        if arm == "baseline" and fresh_lock_sha256 is not None:
            gate.require(build.proof.get("lockSha256") == fresh_lock_sha256,
                         "fresh reference build lock differs")
        source_snapshot = (reference_parent.source_snapshot_sha256
                           if arm == "baseline" and reference_parent is not None else
                           fresh_snapshot_sha256 if arm == "baseline" and fresh_snapshot_sha256 is not None
                           else snapshot_sha256)
        arms[baseline_id if arm == "baseline" else arm] = {
            "binary_sha256": build.binary_sha256,
            "source_snapshot_sha256": source_snapshot,
            "lock_sha256": (reference_parent.lock_sha256
                            if arm == "baseline" and reference_parent is not None
                            else fresh_lock_sha256 if arm == "baseline" and fresh_lock_sha256 is not None
                            else gate.LOCK_SHA),
            "build_artifact_ref": build_artifact_refs[arm],
        }
    return arms


def load_reference_parent(
    root: Path, wrapper: Path, wrapper_sha256: str, *,
    git_query: gate.GitQuery | None = None,
) -> tuple[reference.ReferenceParentProof, gate.JsonObject, FilePin, list[FilePin]]:
    wrapper = wrapper.resolve()
    producer_pins._pinned_file(wrapper, wrapper_sha256)

    def query(path: Path, args: tuple[str, ...]) -> str:
        return gate.git(path, *args, git_query=git_query)
    head = gate.git(root, "rev-parse", "HEAD", git_query=git_query).strip()
    selection = reference.active_reference_at_commit(root, head, query, allow_legacy_missing=True)
    if selection is None:
        proof = reference.load_reference_parent_proof(wrapper, root, git_query=query)
    else:
        wrapper_data = gate.read_json(wrapper)
        manifest_pin = _receipt_file_pin(wrapper_data.get("sourceBundleManifest"), "source bundle manifest")
        manifest_path = Path(manifest_pin["path"])
        gate.require(manifest_path.name == "bundle.json", "historical bundle manifest path differs")
        original = gate.Bundle(manifest_path.parent)

        class OriginalReader:
            def file(self, value: object) -> Path:
                pin = gate._object(value, "historical source pin")
                if pin == manifest_pin:
                    return manifest_path
                return original.file(pin)

            def json(self, value: object) -> gate.JsonObject:
                return gate.read_json(self.file(value))

        historical = gate.HistoricalBuildReader(OriginalReader(), manifest_pin, selection)

        def resolve(value: object, label: str) -> Path:
            if label in {"source bundle manifest", "verifier stdout"}:
                pin = _receipt_file_pin(value, label)
                return Path(pin["path"])
            return historical.file(value)

        def validate(value: object, selected: reference.ActiveReference) -> gate.JsonObject:
            return gate._validate_build_proof(historical, root, value, "candidate",
                                              git_query=git_query, historical_reference=selected)

        proof = reference.load_history_reference_proof(wrapper, selection, file_resolver=resolve,
                                                        validate_build=validate)
        extra = tuple(reference.FilePin(path, checksum) for path, checksum in historical.used.items())
        sources = tuple((path, original.file({"path": path, "sha256": checksum}))
                        for path, checksum in historical.used.items())
        proof = proof._replace(dependency_refs=proof.dependency_refs + extra, transport_sources=sources)
    contract = reference.reference_parent_contract(proof)
    wrapper_pin: FilePin = {"path": str(wrapper), "sha256": proof.wrapper_sha256}
    contract["wrapperRef"] = wrapper_pin
    refs: list[FilePin] = [wrapper_pin]
    for pin in proof.dependency_refs:
        refs.append({"path": pin.logical_path, "sha256": pin.sha256})
    return proof, contract, wrapper_pin, refs
