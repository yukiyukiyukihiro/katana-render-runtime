from __future__ import annotations
import performance_remote_candidate
import verify_html_performance_evidence

import zipfile
from pathlib import Path, PurePosixPath
import html_performance_reference as reference_domain
from verify_html_performance_evidence import (
    Bundle, FileReader, HARNESS_ROOT, JsonObject, _canonical_build_path, _object, _objects, _require_formal_release_result, _text, read_json, require, selected_historical_lock, sha256,
)


def extract_remote_transport(directory: Path, archive: Path, expected_head: str) -> None:
    """Verify only the acquired transport envelope, without asserting performance acceptance."""
    with zipfile.ZipFile(archive) as zipped:
        seen: set[Path] = set()
        names: set[str] = set()
        for entry in zipped.infolist():
            relative = PurePosixPath(entry.filename)
            path = (directory / entry.filename).resolve()
            require(not relative.is_absolute() and all(part not in {".", ".."} for part in relative.parts)
                    and path.is_relative_to(directory.resolve()) and path not in seen
                    and path != archive.resolve() and path != (directory / "acquisition.json").resolve()
                    and (entry.external_attr >> 16) & 0o170000 != 0o120000,
                    "unsafe/duplicate archive path")
            seen.add(path)
            if not entry.is_dir():
                names.add(relative.as_posix())
        zipped.extractall(directory)
    bundle = Bundle(directory)
    require(bundle.manifest.get("head") == expected_head, "remote bundle HEAD differs")
    allowed = {"bundle.json", *bundle.relative_files}
    if "producer-verification.json" in names:
        allowed.add("producer-verification.json")
    require(names == allowed, "remote bundle archive inventory differs")


def validate_producer_verification_receipt(directory: Path, expected_head: str) -> JsonObject:
    """Check the producer result binding; authentication and remote recomputation are separate."""
    bundle = Bundle(directory)
    path = directory / "producer-verification.json"
    require(path.is_file() and not path.is_symlink(), "producer verification receipt is missing")
    receipt = read_json(path)
    require(set(receipt) == {"schema", "role", "head", "bundleManifestSha256", "result"}
            and receipt.get("schema") == "krr-html-performance-producer-verification-v1"
            and receipt.get("role") == "producer-formal-verification"
            and receipt.get("head") == expected_head == bundle.manifest.get("head")
            and receipt.get("bundleManifestSha256") == sha256(directory / "bundle.json"),
            "producer verification receipt identity differs")
    result = _object(receipt.get("result"), "producer verification result")
    require(result.get("head") == expected_head and result.get("conditions") == 84
            and result.get("candidateConditions") == 84
            and result.get("checks") == 1680
            and len(_objects(bundle.manifest.get("attempts"), "viewport attempts")) == 84,
            "producer verification result scope differs")
    _require_formal_release_result(result)
    return result


def validate_remote_candidate_build(bundle: FileReader, root: Path, reference: object, head: str, *,
                                    historical: reference_domain.ActiveReference | None = None) -> JsonObject:
    """Inspect transported candidate build bytes; callers must independently authenticate the artifact."""
    proof_path = bundle.file(reference)
    proof = read_json(proof_path)
    require(proof.get("schema") == "krr-html-performance-build-artifact-v3"
            and proof.get("arm") == "candidate" and proof.get("buildExit") == 0,
            "remote candidate build role differs")
    before = bundle.json(proof.get("sourceBeforeRef"))
    require(before.get("head") == head, "remote candidate source HEAD differs")
    records = (verify_html_performance_evidence.current_source(root, before) if historical is None else
               verify_html_performance_evidence._historical_reference_source(root, before, historical, git_query=None))
    logical_root = _canonical_build_path(before.get("root"), "producer source root")
    controller_root = logical_root
    if proof.get("referenceRole") == "fresh-history-source":
        from html_performance_source_materialization import verify_transported_source_proof
        if historical is None:
            raise ValueError("fresh remote build requires the selected reference")
        controller_ref = _object(proof.get("controllerSourceBeforeRef"), "remote controller source")
        controller_pin = {"path": _text(controller_ref.get("path"), "controller source path"),
                          "sha256": _text(controller_ref.get("sha256"), "controller source SHA")}
        controller_before = bundle.json(controller_ref)
        verify_html_performance_evidence.current_source(root, controller_before)
        controller_root = _canonical_build_path(controller_before.get("root"), "controller source root")
        selected_proof = bundle.json(proof.get("selectedSourceProofRef"))
        require(verify_transported_source_proof(root, historical, controller_pin, selected_proof,
                                               controller_root, file_resolver=bundle.file) == records
                and selected_proof.get("materializedRoot") == str(logical_root),
                "remote fresh source proof differs")
    else:
        require(proof.get("referenceRole") is None, "unknown remote build role")
    require(sha256(root / HARNESS_ROOT / "Cargo.lock") == verify_html_performance_evidence.LOCK_SHA, "current lock pin differs")
    lock_sha = verify_html_performance_evidence.LOCK_SHA if historical is None else selected_historical_lock(root, historical)[1]
    return performance_remote_candidate._validate_transported_candidate_body(
        bundle, proof_path, proof, head, records, logical_root, controller_root, lock_sha,
    )
