"""Strict validation of authenticated remote performance transport."""
from __future__ import annotations
import performance_remote_candidate
import performance_remote_receipt

import hashlib
import json
import os
from pathlib import Path
from typing import NamedTuple
import html_performance_reference as reference_domain
from verify_html_performance_evidence import (
    Bundle, FileReader, GitQuery, HARNESS_ROOT, HistoricalBuildReader, JsonObject, _array,
    _canonical_build_path, _object, _text, committed_records, digest, git, read_json, records_map, require, sha256,
)
from performance_remote_candidate import (
    _validate_transported_candidate_body as _validate_transported_candidate_body,
)
from performance_remote_receipt import (
    extract_remote_transport as extract_remote_transport,
    validate_producer_verification_receipt as validate_producer_verification_receipt,
    validate_remote_candidate_build as validate_remote_candidate_build,
)


class FixedEpochCandidateOrigin(NamedTuple):
    """Only the original candidate build identity; never a current release acceptance."""
    head: str
    binary_sha256: str
    snapshot_sha256: str
    lock_sha256: str
    artifact_sha256: str
    cargo_sha256: str
    rustc_sha256: str


def _fixed_epoch_git_records(root: Path, before: JsonObject, head: str, *,
                             git_query: GitQuery | None = None) -> dict[str, tuple[str, int]]:
    require(len(head) == 40 and all(char in "0123456789abcdef" for char in head)
            and git(root, "rev-parse", "--verify", head + "^{commit}", git_query=git_query).strip() == head,
            "fixed epoch commit differs")
    require(before.get("schema") == "krr-native-build-source-inventory-v1"
            and before.get("sourceManifestSchema") == "krr-native-build-source-manifest-v1"
            and before.get("head") == head and before.get("stableEndpoints") is True
            and before.get("untrackedPaths") == [] and before.get("missingTrackedPaths") == [],
            "fixed epoch source declaration differs")
    origin = _canonical_build_path(before.get("root"), "fixed epoch source root")
    require(".." not in origin.parts, "fixed epoch source root differs")
    def relative(value: object) -> str:
        path = _canonical_build_path(value, "fixed epoch tracked path")
        require(".." not in path.parts, "fixed epoch tracked path differs")
        if os.name == "nt":
            return path.relative_to(origin).as_posix()
        require(Path(path.anchor) == Path(origin.anchor), "fixed epoch tracked path differs")
        relative_path = os.path.relpath(path, origin)
        require(relative_path != os.pardir and not relative_path.startswith(os.pardir + os.sep),
                "fixed epoch tracked path differs")
        return Path(relative_path).as_posix()
    tracked = _array(before.get("trackedPaths"), "fixed tracked paths")
    tracked_paths = ({relative(value) for value in tracked} if os.name == "nt" else
                     {_text(value, "fixed epoch tracked path") for value in tracked})
    absolute = records_map(before.get("files"))
    require(len(tracked_paths) == len(tracked)
            and (os.name == "nt" or tracked_paths == absolute.keys()),
            "fixed epoch Git source differs")
    saved = {relative(path): value for path, value in absolute.items()}
    records = committed_records(root, head, git_query=git_query)
    require((os.name != "nt" or tracked_paths == records.keys())
            and len(saved) == len(absolute) and saved == records, "fixed epoch Git source differs")
    index = _object(before.get("index"), "fixed epoch index")
    digest(index.get("sha256"))
    unsigned = {key: value for key, value in before.items() if key != "inventoryDigest"}
    actual_digest = hashlib.sha256(json.dumps(unsigned, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    require(before.get("inventoryDigest") == actual_digest, "fixed epoch source inventory digest differs")
    return records


class _BundleWithManifest:
    """Expose a bundle's own manifest only under its exact pinned identity."""
    def __init__(self, bundle: Bundle, manifest_ref: JsonObject) -> None:
        self.bundle = bundle
        self.manifest_ref = manifest_ref

    def file(self, reference: object) -> Path:
        if reference == self.manifest_ref:
            path = self.bundle.directory / "bundle.json"
            require(sha256(path) == self.manifest_ref["sha256"], "fixed epoch bundle SHA differs")
            return path
        return self.bundle.file(reference)

    def json(self, reference: object) -> JsonObject:
        return read_json(self.file(reference))


def validate_fixed_epoch_candidate_origin_reader(
    reader: FileReader, root: Path, manifest_ref: JsonObject, artifact_ref: JsonObject,
    expected_head: str, *, git_query: GitQuery | None = None,
) -> FixedEpochCandidateOrigin:
    """Authenticate the old build through its pinned transport, not current acceptance."""
    require(set(manifest_ref) == {"path", "sha256"} and set(artifact_ref) == {"path", "sha256"},
            "fixed epoch reference fields differ")
    manifest_sha = _text(manifest_ref.get("sha256"), "fixed epoch manifest SHA")
    artifact_sha = _text(artifact_ref.get("sha256"), "fixed epoch artifact SHA")
    digest(manifest_sha)
    digest(artifact_sha)
    # HistoricalBuildReader confines every resolution to this exact manifest's original pins.
    selection = reference_domain.ActiveReference("fixed-epoch", expected_head, manifest_sha, "", {})
    scoped = HistoricalBuildReader(reader, manifest_ref, selection)
    proof_path = scoped.file(artifact_ref)
    proof = read_json(proof_path)
    require(proof.get("schema") == "krr-html-performance-build-artifact-v3"
            and proof.get("arm") == "candidate" and proof.get("buildExit") == 0
            and proof.get("referenceRole") is None, "fixed epoch candidate build role differs")
    before = scoped.json(proof.get("sourceBeforeRef"))
    records = _fixed_epoch_git_records(root, before, expected_head, git_query=git_query)
    lock_sha = records.get(HARNESS_ROOT + "Cargo.lock", (None,))[0]
    digest(lock_sha)
    if not isinstance(lock_sha, str):
        raise ValueError("fixed epoch lock is missing")
    logical_root = _canonical_build_path(before.get("root"), "fixed epoch source root")
    result = performance_remote_candidate._validate_transported_candidate_body(
        scoped, proof_path, proof, expected_head, records, logical_root, logical_root, lock_sha,
    )
    require(sha256(reader.file(manifest_ref)) == manifest_sha
            and sha256(scoped.file(artifact_ref)) == artifact_sha
            and _fixed_epoch_git_records(root, before, expected_head, git_query=git_query) == records,
            "fixed epoch inputs changed during validation")
    return FixedEpochCandidateOrigin(
        expected_head, _text(result.get("binarySha256"), "fixed binary SHA"),
        _text(result.get("sourceSnapshotSha256"), "fixed snapshot SHA"),
        _text(result.get("lockSha256"), "fixed lock SHA"),
        _text(result.get("buildArtifactSha256"), "fixed artifact SHA"),
        _text(result.get("cargoExecutableSha256"), "fixed cargo SHA"),
        _text(result.get("rustcExecutableSha256"), "fixed rustc SHA"),
    )


def validate_fixed_epoch_candidate_origin(
    directory: Path, root: Path, manifest_sha256: str, artifact_path: str,
    artifact_sha256: str, expected_head: str, *, git_query: GitQuery | None = None,
) -> FixedEpochCandidateOrigin:
    """Verify original transported build and Git source without evaluating current source."""
    digest(manifest_sha256)
    digest(artifact_sha256)
    require(sha256(directory / "bundle.json") == manifest_sha256, "fixed epoch bundle SHA differs")
    bundle = Bundle(directory)
    require(bundle.manifest.get("head") == expected_head, "fixed epoch bundle HEAD differs")
    artifact_ref = bundle.relative_reference(artifact_path, artifact_sha256)
    manifest_ref: JsonObject = {"path": str(bundle.directory / "bundle.json"), "sha256": manifest_sha256}
    return validate_fixed_epoch_candidate_origin_reader(
        _BundleWithManifest(bundle, manifest_ref), root, manifest_ref, artifact_ref,
        expected_head, git_query=git_query,
    )


def validate_remote_history_baseline(bundle: Bundle, root: Path, expected: JsonObject, head: str) -> JsonObject:
    """Bind a transported historical baseline to the active committed reference."""
    from verify_html_performance_evidence import baseline_arm_id, git

    def query(path: Path, args: tuple[str, ...]) -> str:
        return git(path, *args)
    selection = reference_domain.active_reference_at_commit(root, head, query, allow_legacy_missing=True)
    if selection is None:
        raise ValueError("remote history reference is unavailable")
    role = "reference-history-" + selection.record_id
    require(baseline_arm_id(expected) == role, "remote baseline is not the active history reference")
    contract = _object(expected.get("referenceParent"), "remote reference contract")
    wrapper = bundle.file(contract.get("wrapperRef"))
    wrapper_data = read_json(wrapper)
    history = HistoricalBuildReader(bundle, wrapper_data.get("sourceBundleManifest"), selection)

    def resolve(value: object, label: str) -> Path:
        return bundle.file(value) if label in {"source bundle manifest", "verifier stdout"} else history.file(value)

    def validate(value: object, active: reference_domain.ActiveReference) -> JsonObject:
        return performance_remote_receipt.validate_remote_candidate_build(history, root, value, active.source_head, historical=active)

    proof = reference_domain.load_history_reference_proof(wrapper, selection, file_resolver=resolve,
                                                          validate_build=validate)
    arm = _object(_object(expected.get("arms"), "remote arms").get(role), "remote baseline arm")
    require(contract.get("recordId") == selection.record_id and contract.get("parentHead") == selection.source_head
            and contract.get("binarySha256") == proof.binary_sha256
            and arm.get("binary_sha256") == proof.binary_sha256
            and arm.get("source_snapshot_sha256") == proof.source_snapshot_sha256
            and arm.get("lock_sha256") == proof.lock_sha256,
            "remote history baseline proof differs")
    return {"binarySha256": proof.binary_sha256, "sourceSnapshotSha256": proof.source_snapshot_sha256,
            "lockSha256": proof.lock_sha256, "head": proof.head,
            "buildArtifactSha256": proof.wrapper_sha256}
