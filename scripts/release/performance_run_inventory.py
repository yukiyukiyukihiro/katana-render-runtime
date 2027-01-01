from __future__ import annotations

import os
import re
import shutil
import stat
from pathlib import Path
import verify_html_performance_evidence as gate


_NAMESPACE = "html-performance-retained"


_RUN = re.compile(r"run-[0-9a-f]{32}\Z")


_HISTORY = "docs/performance/html-performance-history.json"


_MANIFEST = "measurement/bundle/bundle.json"


_RECEIPT = "measurement/batch-receipt.json"


_CANDIDATE = "candidate.sha256"


_RETIREMENT = "reference-retirement.json"


def _directory(path: Path) -> None:
    gate.require(stat.S_ISDIR(path.lstat().st_mode) and not path.is_junction()
                 and path.resolve(strict=True) == path, "retention directory is not physical")


def _active_manifest(root: Path) -> str:
    history = gate.read_json(root / _HISTORY)
    active = gate._text(history.get("activeReferenceRecordId"), "active reference")
    records = [row for row in gate._objects(history.get("records"), "history records") if row.get("id") == active]
    gate.require(len(records) == 1, "active reference is missing or ambiguous")
    checksum = gate._text(records[0].get("bundleManifestSha256"), "active reference manifest SHA")
    gate.digest(checksum)
    return checksum


def _regular(path: Path) -> bool:
    return path.is_file() and not path.is_symlink() and path.resolve(strict=True) == path


def _sealed_candidate(run: Path, checksum: str) -> bool:
    receipt_path = run / _RECEIPT
    if not _regular(receipt_path):
        return False
    try:
        receipt = gate.read_json(receipt_path)
        if receipt.get("schema") not in {"krr-html-performance-batch-receipt-v1",
                                        "krr-html-performance-batch-receipt-v2"} or receipt.get("status") != "closed":
            return False
        completed = gate._array(receipt.get("completeConditionIds"), "completed conditions")
        bundle = gate._object(receipt.get("bundle"), "batch bundle")
    except ValueError:
        return False
    return bool(completed) and bundle == {"path": str(run / _MANIFEST), "sha256": checksum}


def _formal_candidate(candidate: Path) -> bool:
    receipt = gate.read_json(candidate / _RECEIPT)
    completed = gate._array(receipt.get("completeConditionIds"), "completed conditions")
    conditions = receipt.get("conditionIds")
    if (receipt.get("formalAccepted") is True and isinstance(conditions, list)
            and len(conditions) == 84 and len(set(conditions)) == 84 and completed == conditions
            and _regular(candidate / "measurement/bundle/producer-verification.json")):
        from html_performance_remote_evidence import validate_producer_verification_receipt
        validate_producer_verification_receipt(candidate / "measurement/bundle",
                                               gate._text(receipt.get("head"), "batch HEAD"))
        return True
    return False


def _candidate_dependencies(namespace: Path, candidate: Path) -> set[Path]:
    bundle = gate.Bundle(candidate / "measurement/bundle")
    dependencies: set[Path] = set()
    for original, (_, checksum) in bundle.files.items():
        path = Path(original)
        if not path.is_relative_to(namespace):
            continue
        relative = path.relative_to(namespace)
        gate.require(len(relative.parts) > 1 and _RUN.fullmatch(relative.parts[0]) is not None,
                     "invalid managed dependency path")
        run = namespace / relative.parts[0]
        if not run.exists() and not run.is_symlink():
            continue
        _directory(run)
        gate.require(_regular(path) and gate.sha256(path) == checksum,
                     "managed dependency missing or changed")
        dependencies.add(run)
    return dependencies


def _prune(namespace: Path, active: str, *, newest: Path | None = None) -> Path | None:
    from cargo_capacity_guard import collect_protected_references

    reserved: set[Path] = set()
    for raw in collect_protected_references([], os.environ.get("CARGO_CAPACITY_PROTECTED_REFS")):
        path = Path(raw)
        resolved = path.resolve(strict=True)
        reserved.update((path, resolved))

    def protected(path: Path) -> bool:
        return any(ref.is_relative_to(path) or path.is_relative_to(ref) for ref in reserved)

    runs = [run for run in namespace.iterdir() if _RUN.fullmatch(run.name)]
    marked: list[Path] = []
    candidates: list[Path] = []
    for run in runs:
        _directory(run)
        manifest = run / _MANIFEST
        if not _regular(manifest):
            continue
        checksum = gate.sha256(manifest)
        marker = run / _CANDIDATE
        if checksum == active:
            if not protected(marker):
                marker.unlink(missing_ok=True)
            marked.append(run)
        elif _sealed_candidate(run, checksum):
            if run == newest and not protected(marker):
                with marker.open("x", encoding="ascii") as output:
                    output.write(checksum)
            if _regular(marker) and marker.read_bytes() == checksum.encode("ascii"):
                candidates.append(run)
    candidate = newest if newest in candidates else max(
        candidates, key=lambda run: ((run / _RECEIPT).stat().st_mtime_ns, run.name), default=None,
    )
    baseline = min(marked, default=None)
    try:
        formal_candidates = [run for run in candidates if _formal_candidate(run)]
        formal = max(formal_candidates, key=lambda run: ((run / _RECEIPT).stat().st_mtime_ns, run.name),
                     default=None)
        dependencies = (_candidate_dependencies(namespace, candidate)
                        if candidate is not None and candidate != formal else set())
    except (ValueError, OSError, KeyError, TypeError):
        # 参照が壊れている場合は安全に削除対象を特定できない。
        return None
    for run in runs:
        if (run not in (baseline, candidate, formal) and run not in dependencies
                and not protected(run)):
            shutil.rmtree(run)
    if formal is None or formal == candidate:
        return candidate
    return None
