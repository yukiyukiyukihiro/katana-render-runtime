"""Retention for producer-owned HTML performance runs."""
from __future__ import annotations

import json
import os
import shutil
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
import verify_html_performance_evidence as gate
from performance_run_inventory import _active_manifest as _active_manifest
from performance_run_inventory import (
    _CANDIDATE, _MANIFEST, _NAMESPACE, _RETIREMENT, _RUN, _directory, _prune, _regular,
    _sealed_candidate,
)


def _register_baseline(namespace: Path, source: Path, active: str) -> None:
    if any(_regular(run / _MANIFEST) and gate.sha256(run / _MANIFEST) == active
           for run in namespace.iterdir() if _RUN.fullmatch(run.name)):
        return
    gate.require(gate.sha256(source / "bundle.json") == active, "baseline manifest is not marked")
    source_bundle = gate.Bundle(source)
    run = namespace / f"run-{uuid.uuid4().hex}"
    bundle = run / "measurement/bundle"
    try:
        bundle.mkdir(parents=True, mode=0o700)
        for relative, (path, _, _) in source_bundle.relative_files.items():
            gate.require(source_bundle.directory / relative == path, "noncanonical baseline payload path")
            destination = bundle / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)
        shutil.copyfile(source / "bundle.json", bundle / "bundle.json")
        gate.require(gate.sha256(bundle / "bundle.json") == active, "baseline manifest changed")
        gate.Bundle(bundle)
    except BaseException:
        if run.is_dir():
            shutil.rmtree(run)
        raise


def _current_candidate(root: Path, active: str) -> Path:
    manifests = []
    for run in (root / "tmp" / _NAMESPACE).iterdir():
        if not _RUN.fullmatch(run.name) or not _regular(run / _MANIFEST):
            continue
        manifest, marker = run / _MANIFEST, run / _CANDIDATE
        checksum = gate.sha256(manifest)
        if (checksum != active and _regular(marker) and marker.read_bytes() == checksum.encode("ascii")
                and _sealed_candidate(run, checksum)):
            manifests.append(manifest)
    if len(manifests) != 1:
        raise ValueError("legacy cleanup requires exactly one retained sealed candidate")
    return manifests[0]


def _finish_retirement(root: Path, namespace: Path, active: str) -> None:
    from html_performance_legacy_stdout import retire_bundles

    marker = namespace / _RETIREMENT
    if not _regular(marker):
        return
    pending = gate.read_json(marker)
    replacement_sha = gate._text(pending.get("replacementSha256"), "replacement reference SHA")
    retired = gate._text(pending.get("retiredSha256"), "retired reference SHA")
    gate.digest(replacement_sha)
    gate.digest(retired)
    replacement = Path(gate._text(pending.get("replacement"), "replacement manifest"))
    if replacement_sha != active:
        marker.unlink()
        return
    gate.require(_regular(replacement) and gate.sha256(replacement) == active,
                 "selected replacement reference is missing or changed")
    if retire_bundles(root, active, retired, replacement):
        marker.unlink()


def stage_reference_change(root: Path, replacement: Path, replacement_sha: str) -> None:
    """Record the old SHA before updating history so the next run can resume cleanup."""
    namespace = root / "tmp" / _NAMESPACE
    namespace.mkdir(mode=0o700, exist_ok=True)
    _directory(namespace)
    active = _active_manifest(root)
    _finish_retirement(root, namespace, active)
    marker = namespace / _RETIREMENT
    gate.require(not marker.exists() and not marker.is_symlink(), "previous reference retirement is pending")
    temporary = marker.with_suffix(".tmp")
    temporary.unlink(missing_ok=True)
    try:
        with temporary.open("x", encoding="utf8") as output:
            json.dump({"retiredSha256": active, "replacementSha256": replacement_sha,
                       "replacement": str(replacement)}, output)
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(marker)
    finally:
        temporary.unlink(missing_ok=True)


def reconcile_reference(root: Path) -> str:
    """Remove superseded baselines after the verified replacement is selected."""
    active = _active_manifest(root)
    namespace = root / "tmp" / _NAMESPACE
    if namespace.exists():
        _directory(namespace)
        _finish_retirement(root, namespace, active)
        _prune(namespace, active)
    return active


@contextmanager
def managed_output(root: Path, *, baseline: Path | None = None) -> Iterator[Path]:
    """Called under the producer lock; an interrupted run is swept on the next entry."""
    tmp = root / "tmp"
    tmp.mkdir(exist_ok=True)
    _directory(tmp)
    namespace = tmp / _NAMESPACE
    namespace.mkdir(mode=0o700, exist_ok=True)
    _directory(namespace)
    active = reconcile_reference(root)
    if baseline is not None:
        _register_baseline(namespace, baseline, active)
    run = namespace / f"run-{uuid.uuid4().hex}"
    run.mkdir(mode=0o700)
    try:
        yield run / "measurement"
    finally:
        candidate = _prune(namespace, active, newest=run)
        if candidate == run and _regular(run / _CANDIDATE):
            from html_performance_legacy_stdout import prune

            prune(root, active, run / _MANIFEST, apply=True)
