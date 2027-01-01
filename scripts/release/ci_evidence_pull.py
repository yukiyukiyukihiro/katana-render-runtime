from __future__ import annotations

from ci_evidence_policy import (
    EvidenceError, EvidencePendingError, Fetcher, JsonValue, SHA_RE, SnapshotValidator,
    _canonical,
)


def _read_pull_snapshot_twice(
    fetch: Fetcher,
    path: str,
    repository: str,
    pull_request: int,
    base_sha: str,
    head_sha: str,
    head_ref: str,
) -> dict[str, JsonValue]:
    """Return a stable snapshot bound to the expected release branch and commit."""

    first = _require_dict(fetch(path), "pull request")
    second = _require_dict(fetch(path), "pull request")
    _verify_pull_request(first, repository, pull_request, base_sha, head_sha, head_ref)
    _verify_pull_request(second, repository, pull_request, base_sha, head_sha, head_ref)
    if _canonical(first) != _canonical(second):
        raise EvidencePendingError(f"pull request snapshot changed during verification: {path}")
    return first


def _read_ci_snapshot_twice(fetch: Fetcher, path: str, validate: SnapshotValidator) -> JsonValue:
    """Read a mutable CI endpoint twice without accepting an integrity change."""
    first = fetch(path)
    second = fetch(path)
    # 安定した応答も証跡の型・一意性・期限を満たすまで権限へ昇格しない。
    validate(first)
    validate(second)
    if _canonical(first) == _canonical(second):
        return first
    raise EvidencePendingError(f"CI evidence changed during verification: {path}")


def _require_dict(value: JsonValue, label: str) -> dict[str, JsonValue]:
    if not isinstance(value, dict):
        raise EvidenceError(f"{label} is not an object")
    return value


def _require_sha(value: JsonValue, label: str) -> str:
    if not isinstance(value, str) or SHA_RE.fullmatch(value) is None:
        raise EvidenceError(f"{label} is not a valid SHA")
    return value


def _require_completed_success(value: dict[str, JsonValue], label: str) -> None:
    if value.get("status") != "completed":
        raise EvidencePendingError(f"{label} is still in progress")
    if value.get("conclusion") != "success":
        raise EvidenceError(f"{label} completed unsuccessfully")


def _verify_pull_request(
    pull: dict[str, JsonValue],
    repository: str,
    pull_request: int,
    base_sha: str,
    head_sha: str,
    head_ref: str,
) -> None:
    if pull.get("number") != pull_request or pull.get("state") != "open":
        raise EvidenceError("release pull request identity/state changed")
    base = _require_dict(pull.get("base"), "pull request base")
    head = _require_dict(pull.get("head"), "pull request head")
    base_repo = _require_dict(base.get("repo"), "pull request base repository")
    head_repo = _require_dict(head.get("repo"), "pull request head repository")
    if (
        base.get("sha") != base_sha
        or base_repo.get("full_name") != repository
        or base.get("ref") != "master"
    ):
        raise EvidenceError("release pull request base identity does not match")
    if head.get("sha") != head_sha:
        raise EvidenceError("release pull request head SHA does not match")
    if head.get("ref") != head_ref:
        raise EvidenceError("release pull request head ref does not match")
    if head_repo.get("full_name") != repository:
        raise EvidenceError("release pull request head repository does not match")


def _pull_request_identity(pull: dict[str, JsonValue]) -> tuple[JsonValue, ...]:
    """Return the immutable release-candidate identity from a validated PR snapshot."""
    base = _require_dict(pull.get("base"), "pull request base")
    head = _require_dict(pull.get("head"), "pull request head")
    base_repo = _require_dict(base.get("repo"), "pull request base repository")
    head_repo = _require_dict(head.get("repo"), "pull request head repository")
    return (
        pull.get("number"),
        base.get("sha"),
        base.get("ref"),
        base_repo.get("full_name"),
        head.get("sha"),
        head.get("ref"),
        head_repo.get("full_name"),
    )
