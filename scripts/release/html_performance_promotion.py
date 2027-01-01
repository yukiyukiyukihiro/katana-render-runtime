"""正式なpaired HTML性能証跡から改善の有意性を判定する。"""
from __future__ import annotations
import promotion_comparison
import promotion_records

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Never
import html_performance_retained_runs as retention
import verify_html_performance_evidence as gate
from promotion_comparison import (
    PromotionResult as PromotionResult, _compare as _compare, _measure as _measure,
    _runtime_identity as _runtime_identity,
    improvement_established as improvement_established,
)
from promotion_records import (
    _candidate_pins as _candidate_pins, _memory_policy_record as _memory_policy_record,
    _record as _record, _schema_validate as _schema_validate,
)
from promotion_comparison import _verified_reuse


def promote(directory: Path, root: Path, evidence_directory: Path, run_id: str, *,
            reuse_request: Path | None = None) -> PromotionResult:
    """正式な84条件の結果を履歴へ追加し、有意改善時だけ現行基準を更新する。"""
    from produce_html_performance_evidence import candidate_build_locks

    root = root.resolve(strict=True)
    with candidate_build_locks(root):
        return _promote(directory, root, evidence_directory, run_id, reuse_request=reuse_request)


def _promote(directory: Path, root: Path, evidence_directory: Path, run_id: str, *,
             reuse_request: Path | None) -> PromotionResult:
    execution_environment = dict(os.environ)
    runtime_identity = promotion_comparison._runtime_identity(root)
    directory = directory.resolve(strict=True)
    gate.require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", run_id) is not None,
                 "promotion run id is invalid")
    gate.require(not any((directory / name).exists() or (directory / name).is_symlink()
                         for name in ("reuse-request.json", "acquisition.json")),
                 "promotion requires a local original bundle")
    history_path = root / "docs/performance/html-performance-history.json"
    gate.require(history_path.is_file() and not history_path.is_symlink()
                 and history_path.resolve() == history_path, "history is not a regular file")
    evidence_parent = evidence_directory.parent.resolve(strict=True)
    gate.require(evidence_parent.is_relative_to((root / "tmp").resolve(strict=True))
                 and not evidence_parent.is_relative_to(directory),
                 "promotion evidence must use a private temporary directory")
    evidence_directory = evidence_parent / evidence_directory.name
    before = history_path.read_bytes()
    head = gate.git(root, "rev-parse", "HEAD").strip()
    committed = gate.git(root, "show", f"{head}:docs/performance/html-performance-history.json").encode()
    gate.require(before == committed, "history differs from the measured commit")
    history = json.loads(before, object_pairs_hook=gate.unique_object)
    gate.require(isinstance(history, dict), "history is invalid")
    promotion_records._schema_validate(root, before)
    manifest_sha = gate.sha256(directory / "bundle.json")
    request_sha = gate.sha256(reuse_request) if reuse_request is not None else None
    eligibility = (_verified_reuse(reuse_request, root, directory, manifest_sha, request_sha)
                   if reuse_request is not None and request_sha is not None else None)
    gate.require(dict(os.environ) == execution_environment, "promotion environment changed before verification")
    evidence_directory.mkdir(mode=0o700, parents=False, exist_ok=False)
    evidence_directory.chmod(0o700)
    gate.require(not evidence_directory.is_symlink()
                 and evidence_directory.stat().st_mode & 0o777 == 0o700,
                 "promotion evidence directory is not private")
    stdout_path = evidence_directory / "verifier.stdout"
    stderr_path = evidence_directory / "verifier.stderr"
    argv = [sys.executable, str(root / "scripts/release/verify_html_performance_evidence.py"),
            "--repo", str(root), "--evidence-dir", str(directory),
            "--require-current-memory-policy"]
    if reuse_request is not None:
        argv.extend(["--reuse-request", str(reuse_request)])
    with (evidence_directory / "command.json").open("x", encoding="utf8") as command:
        json.dump(argv, command)
    with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
        result = subprocess.run(argv, cwd=root, stdout=stdout, stderr=stderr, check=False,
                                env=execution_environment.copy())
    completed_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    with (evidence_directory / "exit.json").open("x", encoding="utf8") as exit_file:
        json.dump({"exitCode": result.returncode, "completedAtUtc": completed_at}, exit_file)
    gate.require(result.returncode == 0, "formal performance verification failed")
    gate.require(dict(os.environ) == execution_environment, "promotion environment changed during verification")
    gate.require(gate.sha256(directory / "bundle.json") == manifest_sha,
                 "promotion bundle changed during verification")
    verified = gate.read_json(stdout_path)
    if eligibility is not None:
        gate.require(verified == eligibility, "performance reuse verification differs")
        verified = gate._object(verified.get("measuredResult"), "reused measured result")
    gate._require_cli_current_memory(verified, reused=False)
    bundle = gate.Bundle(directory)
    improvement, phases = promotion_comparison._measure(bundle, verified)
    gate.require(dict(os.environ) == execution_environment, "promotion environment changed during comparison")
    gate.require(promotion_comparison._runtime_identity(root) == runtime_identity,
                 "promotion runtime identity changed during comparison")
    gate.require(gate.sha256(directory / "bundle.json") == manifest_sha,
                 "promotion bundle changed during comparison")
    summary_path = evidence_directory / "summary.json"
    with summary_path.open("xb") as summary:
        summary.write((json.dumps({"schema": "krr-html-performance-promotion-summary-v1",
                                   "bundleManifestSha256": manifest_sha,
                                   "candidatePhaseStatistics": phases,
                                   "significantImprovement": improvement},
                                  sort_keys=True, separators=(",", ":")) + "\n").encode())
    stdout_sha, summary_sha = gate.sha256(stdout_path), gate.sha256(summary_path)
    record = promotion_records._record(bundle, verified, phases, run_id, manifest_sha,
                     stdout_sha, summary_sha, completed_at)
    records = gate._objects(history["records"], "history records")
    gate.require(all(item.get("id") != record["id"] for item in records), "record already exists")
    history["records"] = [*records, record]
    if "memoryPolicy" in record:
        history["schema"] = "krr-html-performance-history-v2"
    if improvement:
        history["activeReferenceRecordId"] = record["id"]
        history["activeReferenceSelectionNote"] = "正式な同一条件の比較で有意な改善と非劣化を確認。"
    after = (json.dumps(history, ensure_ascii=False, indent=2) + "\n").encode()
    promotion_records._schema_validate(root, after)
    gate.require(gate.sha256(directory / "bundle.json") == manifest_sha
                 and gate.sha256(stdout_path) == stdout_sha
                 and gate.sha256(summary_path) == summary_sha,
                 "promotion evidence changed before update")
    gate.require(promotion_comparison._runtime_identity(root) == runtime_identity,
                 "promotion runtime identity changed")
    if reuse_request is not None and request_sha is not None:
        gate.require(_verified_reuse(reuse_request, root, directory, manifest_sha, request_sha) == eligibility,
                     "performance reuse changed before update")
    gate.require(dict(os.environ) == execution_environment, "promotion environment changed before update")
    if improvement:
        retention.stage_reference_change(root, directory / "bundle.json", manifest_sha)
    _atomic_history_update(root, history_path, before, after, head)
    if improvement:
        retention.reconcile_reference(root)
    return PromotionResult(gate._text(record["id"], "new reference id"),
                           "promoted" if improvement else "recorded")


def _atomic_history_update(root: Path, history_path: Path, before: bytes, after: bytes, head: str) -> None:
    lock = history_path.with_name(history_path.name + ".promotion.lock")
    descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    temporary: Path | None = None
    try:
        gate.require(not history_path.is_symlink() and history_path.read_bytes() == before
                     and gate.git(root, "rev-parse", "HEAD").strip() == head,
                     "history or HEAD changed during promotion")
        mode = history_path.stat().st_mode & 0o777
        with tempfile.NamedTemporaryFile(dir=history_path.parent, prefix=".history-promotion-",
                                         delete=False) as file:
            temporary = Path(file.name)
            os.fchmod(file.fileno(), mode)
            file.write(after)
            file.flush()
            os.fsync(file.fileno())
        gate.require(not history_path.is_symlink() and history_path.read_bytes() == before
                     and gate.git(root, "rev-parse", "HEAD").strip() == head,
                     "history or HEAD changed before replacement")
        os.replace(temporary, history_path)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        os.close(descriptor)
        lock.unlink()


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, _message: str) -> Never:
        raise ValueError("invalid promotion arguments")


def main() -> int:
    parser = _ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--promotion-evidence-dir", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--reuse-request", type=Path)
    try:
        args = parser.parse_args()
        result = promote(args.evidence_dir, args.repo, args.promotion_evidence_dir, args.run_id,
                         reuse_request=args.reuse_request)
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, subprocess.SubprocessError):
        print("HTML performance promotion failed; inspect history and saved evidence", file=sys.stderr)
        return 1
    print(json.dumps({"status": result.status, "recordId": result.record_id}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
