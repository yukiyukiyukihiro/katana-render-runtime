from __future__ import annotations

import io
import json
import zipfile
from ci_evidence_policy import (
    ArtifactFetcher, EvidenceError, EvidencePendingError, Fetcher,
    IMMUTABLE_BASE_EVIDENCE_FILE, JsonValue, MAX_IMMUTABLE_BASE_EVIDENCE_ARCHIVE_BYTES,
    MAX_IMMUTABLE_BASE_EVIDENCE_PAYLOAD_BYTES,
)
from ci_evidence_pull import _read_ci_snapshot_twice, _require_dict


def _artifacts_path(repository: str, run_id: int) -> str:
    return f"repos/{repository}/actions/runs/{run_id}/artifacts?per_page=100&page=1"


def _immutable_base_evidence_name(run_id: int, run_attempt: int) -> str:
    return f"ci-quality-evidence-{run_id}-{run_attempt}"


def _verify_immutable_base_evidence(
    fetch: Fetcher,
    artifact_fetch: ArtifactFetcher,
    repository: str,
    run: dict[str, JsonValue],
    base_sha: str,
    head_sha: str,
    html_policy: dict[str, object],
) -> None:
    """Require CI-produced, run-bound base evidence instead of mutable PR relations."""
    run_id = run.get("id")
    run_attempt = run.get("run_attempt")
    if type(run_id) is not int or run_id < 1 or type(run_attempt) is not int or run_attempt < 1:
        raise EvidenceError("CI workflow run generation is invalid")
    expected_name = _immutable_base_evidence_name(run_id, run_attempt)
    path = _artifacts_path(repository, run_id)

    def validate(payload: JsonValue) -> None:
        value = _require_dict(payload, "CI immutable base evidence")
        total = value.get("total_count")
        artifacts = value.get("artifacts")
        if type(total) is not int or total < 0 or not isinstance(artifacts, list) or total != len(artifacts):
            raise EvidenceError("CI immutable base evidence page is incomplete or paginated")
        matches = [artifact for artifact in artifacts if isinstance(artifact, dict) and artifact.get("name") == expected_name]
        if len(matches) != 1:
            raise EvidencePendingError("CI immutable base evidence is absent or ambiguous")
        artifact = matches[0]
        if (
            type(artifact.get("id")) is not int
            or artifact["id"] < 1
            or artifact.get("expired") is not False
            or type(artifact.get("size_in_bytes")) is not int
            or artifact["size_in_bytes"] < 1
            or artifact["size_in_bytes"] > MAX_IMMUTABLE_BASE_EVIDENCE_ARCHIVE_BYTES
            or not isinstance(artifact.get("archive_download_url"), str)
            or not artifact["archive_download_url"]
        ):
            raise EvidenceError("CI immutable base evidence metadata is invalid")

    payload = _require_dict(_read_ci_snapshot_twice(fetch, path, validate), "CI immutable base evidence")
    artifacts = payload.get("artifacts")
    assert isinstance(artifacts, list)
    artifact = next(item for item in artifacts if isinstance(item, dict) and item.get("name") == expected_name)
    archive_url = artifact.get("archive_download_url")
    assert isinstance(archive_url, str)
    archive = artifact_fetch(archive_url)
    if not isinstance(archive, bytes) or not (0 < len(archive) <= MAX_IMMUTABLE_BASE_EVIDENCE_ARCHIVE_BYTES):
        raise EvidenceError("CI immutable base evidence archive is invalid")
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
            members = bundle.infolist()
            if len(members) != 1:
                raise EvidenceError("CI immutable base evidence archive members are invalid")
            member = members[0]
            if (
                member.filename != IMMUTABLE_BASE_EVIDENCE_FILE
                or member.is_dir()
                or member.file_size < 1
                or member.file_size > MAX_IMMUTABLE_BASE_EVIDENCE_PAYLOAD_BYTES
            ):
                raise EvidenceError("CI immutable base evidence archive members are invalid")
            raw = bundle.read(member)
            if len(raw) != member.file_size or len(raw) > MAX_IMMUTABLE_BASE_EVIDENCE_PAYLOAD_BYTES:
                raise EvidenceError("CI immutable base evidence payload is invalid")
    except (OSError, zipfile.BadZipFile, zipfile.LargeZipFile) as exc:
        raise EvidenceError("CI immutable base evidence archive is malformed") from exc
    try:
        evidence = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise EvidenceError("CI immutable base evidence payload is malformed") from exc
    if (
        not isinstance(evidence, dict)
        or set(evidence) != {"base_sha", "head_sha", "run_attempt", "run_id", "schema", "html_fidelity"}
        or evidence.get("schema") != 2
        or evidence.get("run_id") != run_id
        or evidence.get("run_attempt") != run_attempt
        or evidence.get("base_sha") != base_sha
        or evidence.get("head_sha") != head_sha
        or evidence.get("html_fidelity") != html_policy
    ):
        raise EvidenceError("CI immutable base evidence does not match the current generation")
