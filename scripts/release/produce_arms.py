from __future__ import annotations
import producer_arm_build
import producer_files
import producer_source

from pathlib import Path
import verify_html_performance_evidence as gate

from performance_production import PerformanceRun
from producer_build_identity import ArmBuildResult
from producer_receipts import _receipt_file_pin
from producer_resume_builds import _resume_builds


def _arms(job: PerformanceRun) -> None:
    if job.catalog_manifest_path is not None:
        manifest_value = gate.read_json(job.catalog_manifest_path)
        feature_catalog_path = Path(gate._text(manifest_value.get("catalogPath"), "feature catalog path"))
        feature_catalog_sha = gate._text(manifest_value.get("catalogSha256"), "feature catalog SHA")
        feature_relative = feature_catalog_path.relative_to(job.root).as_posix()
        gate.require(job.source_records.get(feature_relative, (None,))[0] == feature_catalog_sha,
                     "catalog feature source differs from current committed HEAD")
        for condition in job.catalog_conditions or []:
            fixture_relative = condition["fixture"].relative_to(job.root).as_posix()
            gate.require(job.source_records.get(fixture_relative, (None,))[0] == condition["fixture_sha256"],
                         f"catalog fixture differs from current committed HEAD: {fixture_relative}")
    job.capacity_configs = []
    job.binaries = {}
    job.builds = {}
    job.build_artifact_refs = {}
    job.build_pins = []
    if job.resumed_bundle is not None and job.resumed_receipt is not None:
        job.builds, job.build_artifact_refs, job.build_pins = _resume_builds(
            job.resumed_bundle, job.resumed_receipt, job.resumed_attempts, reference_proof=job.reference_proof,
        )
        job.binaries = {arm: build.binary for arm, build in job.builds.items()}
        if job.reference_wrapper_pin is not None:
            gate.require(job.build_artifact_refs["baseline"] == job.reference_wrapper_pin,
                         "resume baseline reference proof differs")
    elif job.fixed_epoch is not None:
        if job.origin_bundle is None or job.origin_artifact is None or job.reference_proof is None or job.reference_wrapper_pin is None:
            raise ValueError("fixed epoch requires candidate origin and historical baseline")
        proof = job.origin_bundle.json(job.origin_artifact)
        candidate_pin = _receipt_file_pin(proof.get("frozenBinary"), "fixed candidate binary")
        gate.require(candidate_pin == job.fixed_epoch["workers"].get("candidate")
                     and str(job.reference_proof.frozen_binary_path)
                     == job.fixed_epoch["workers"]["baseline"].get("path")
                     and job.reference_proof.binary_sha256
                     == job.fixed_epoch["workers"]["baseline"].get("sha256"),
                     "fixed epoch worker roles differ")
        job.builds = {
            "baseline": ArmBuildResult([], job.reference_proof.frozen_binary_path,
                                       job.reference_proof.binary_sha256, {}, []),
            "candidate": ArmBuildResult([], Path(candidate_pin["path"]), candidate_pin["sha256"], proof, []),
        }
        job.build_artifact_refs = {"baseline": job.reference_wrapper_pin, "candidate": job.origin_artifact}
        job.binaries = {role: build.binary for role, build in job.builds.items()}
        job.build_pins = [job.reference_wrapper_pin, job.origin_artifact]
    for arm in (() if job.resumed_receipt is not None or job.fixed_epoch is not None else ("baseline", "candidate")):
        if arm == "baseline" and job.reference_proof is not None and job.reference_wrapper_pin is not None:
            build = ArmBuildResult([], job.reference_proof.frozen_binary_path,
                                   job.reference_proof.binary_sha256, {}, [])
        elif arm == "baseline" and job.fresh_inputs is not None and job.fresh_reference is not None:
            build = producer_arm_build.guarded_arm_build(job.root, job.fresh_inputs.source_root / gate.HARNESS_ROOT, "candidate",
                                      job.binding, job.source_records, job.output / "builds" / arm,
                                      historical_source=(job.fresh_inputs.source_root, job.fresh_reference),
                                      git_query=job.git_query)
        else:
            build = producer_arm_build.guarded_arm_build(job.root, job.harness, arm, job.binding, job.source_records,
                                      job.output / "builds" / arm)
        job.capacity_configs = build.configs
        if arm == "baseline" and job.reference_wrapper_pin is not None:
            build_artifact_pin = job.reference_wrapper_pin
            job.build_pins.append(job.reference_wrapper_pin)
        else:
            if arm == "baseline" and job.fresh_inputs is not None:
                build.proof.update({"referenceRole": "fresh-history-source",
                                    "controllerSourceBeforeRef": job.build_inputs.source_before,
                                    "selectedSourceProofRef": job.fresh_inputs.materialization,
                                    "sourceBeforeRef": job.fresh_inputs.source_before,
                                    "sourceSnapshotRef": job.fresh_inputs.snapshot,
                                    "capacityInputRef": job.build_inputs.capacity_input})
                job.build_pins.extend([job.fresh_inputs.materialization, job.fresh_inputs.source_before,
                                   job.fresh_inputs.snapshot, job.build_inputs.source_before])
            else:
                build.proof.update({"sourceBeforeRef": job.build_inputs.source_before,
                                    "sourceSnapshotRef": job.build_inputs.snapshot,
                                    "capacityInputRef": job.build_inputs.capacity_input})
            build_artifact_pin = producer_files.write(job.output / "builds" / arm / "build-artifact.json", build.proof)
        job.build_artifact_refs[arm] = build_artifact_pin
        if arm != "baseline" or job.reference_wrapper_pin is None:
            job.build_pins.extend([*build.pins, build_artifact_pin])
        job.binaries[arm] = build.binary
        job.builds[arm] = build
        gate.require(producer_source.source(job.root, git_query=job.git_query) == job.initial, "source changed during build")
    if job.fresh_inputs is not None:
        baseline_proof, candidate_proof = job.builds["baseline"].proof, job.builds["candidate"].proof
        gate.require(all(baseline_proof.get(key) == candidate_proof.get(key) for key in (
            "cargoLauncher", "rustcLauncher", "cargoExecutable", "rustcExecutable",
            "toolVersions", "buildEnvironmentSha256", "cargoConfigPins", "guardPython")),
            "fresh reference and candidate build environments differ")
        if job.reference_contract is None:
            raise ValueError("fresh reference contract is missing")
        job.reference_contract["sourceRefs"] = [baseline_proof[key] for key in (
            "controllerSourceBeforeRef", "selectedSourceProofRef", "sourceBeforeRef", "sourceSnapshotRef")]
    job.measurement_rows = []
