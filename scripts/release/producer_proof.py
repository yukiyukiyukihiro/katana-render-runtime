from __future__ import annotations
import measurement_command
import producer_arm_build
import producer_capacity
import producer_files
import producer_source

import os
import platform
from pathlib import Path
import verify_html_performance_evidence as gate
import html_performance_transport_scratch as transport_scratch

from producer_build_sources import write_build_source_inputs
from producer_input_types import FilePin
from producer_pins import capacity_transport_refs
from producer_transport import write_transport_bundle


def produce_candidate_build_proof(root: Path, output: Path, capacity_document: Path,
                                 capacity_document_sha256: str) -> gate.JsonObject:
    gate.require(platform.system() == "Darwin" and platform.machine() == "arm64",
                 "measurement lane requires macOS Apple Silicon")
    tmp_root = root / "tmp"
    gate.require(not tmp_root.is_symlink() and output.is_relative_to(tmp_root)
                 and not output.exists() and not output.is_symlink(),
                 "fresh ignored owned output required")
    lifecycle = output.parent / f"{output.name}.lifecycle"
    gate.require(not lifecycle.exists() and not lifecycle.is_symlink(),
                 "fresh measurement lifecycle output required")
    os.environ["GIT_OPTIONAL_LOCKS"] = "0"
    git_query = producer_source._make_git_query(lifecycle, scratch_root=root / "tmp")
    initial = producer_source.source(root, git_query=git_query)
    measurement_command._measurement_command(["just", "runtime-bundle-check"], cwd=root,
                         role="preflight", log_directory=lifecycle)
    gate.require(producer_source.source(root, git_query=git_query) == initial,
                 "source changed during runtime bundle check")
    binding = producer_capacity.load_capacity_binding(root, capacity_document, capacity_document_sha256)
    output.mkdir(parents=True)
    build_inputs = write_build_source_inputs(root, output, initial, binding, git_query=git_query)
    harness = root / gate.HARNESS_ROOT
    gate.require(gate.sha256(harness / "Cargo.lock") == gate.LOCK_SHA, "common lock pin differs")
    build = producer_arm_build.guarded_arm_build(root, harness, "candidate", binding, build_inputs.source_records,
                              output / "builds" / "candidate")
    build.proof.update({"sourceBeforeRef": build_inputs.source_before,
                        "sourceSnapshotRef": build_inputs.snapshot,
                        "capacityInputRef": build_inputs.capacity_input})
    artifact_pin = producer_files.write(output / "builds" / "candidate" / "build-artifact.json", build.proof)
    source_end = producer_files.write(output / "source-end.json", producer_source.source(root, git_query=git_query))
    gate.require(gate.read_json(Path(source_end["path"])) == initial,
                 "source changed during candidate build")
    refs: list[FilePin] = [build_inputs.source_before, source_end, build_inputs.snapshot,
                           build_inputs.capacity_input, artifact_pin, *build.pins,
                           {"path": str(build.binary), "sha256": build.binary_sha256},
                           *capacity_transport_refs(binding)]
    for log_directory in (lifecycle, *(output / "builds").glob("*.lifecycle")):
        for path in sorted(log_directory.rglob("*")):
            if path.is_file():
                refs.append({"path": str(path), "sha256": gate.sha256(path)})
    bundle = output / "bundle"
    with transport_scratch.transport_workspace(tmp_root) as staging:
        relative_paths = write_transport_bundle(bundle, gate._text(initial["head"], "source HEAD"),
                                                refs, [], staging=staging)
    bundle_sha256 = gate.sha256(bundle / "bundle.json")
    relative_artifact = relative_paths[artifact_pin["path"]]
    facts = gate.validate_candidate_build_proof(
        bundle, root, bundle_sha256, relative_artifact, artifact_pin["sha256"],
        git_query=git_query,
    )
    gate.require(producer_source.source(root, git_query=git_query) == initial,
                 "source changed during candidate build proof validation")
    relative_binary = relative_paths[str(build.binary)]
    return {
        "schema": "krr-html-candidate-build-proof-result-v1",
        "buildProofValidated": True,
        "htmlPerformanceAcceptance": "not-evaluated",
        "bundleManifest": {"path": str(bundle / "bundle.json"), "sha256": bundle_sha256},
        "candidateBuildArtifact": {"path": str(bundle / relative_artifact),
                                   "sha256": artifact_pin["sha256"]},
        "candidateProbeBinary": {"path": str(bundle / relative_binary),
                                  "sha256": build.binary_sha256},
        "candidateBuildFacts": facts,
    }
