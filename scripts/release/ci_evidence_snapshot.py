from __future__ import annotations

from ci_base_artifact import _verify_immutable_base_evidence
from ci_evidence_jobs import _validate_jobs_snapshot, _verify_jobs, _verify_runs
from ci_evidence_policy import (
    ArtifactFetcher, EvidenceError, EvidencePendingError, Fetcher, HTML_POLICY,
    REQUIRED_STEPS, WORKFLOW_PATH, _validate_inputs,
)
from ci_evidence_pull import (
    _pull_request_identity, _read_ci_snapshot_twice, _read_pull_snapshot_twice,
    _require_dict,
)
from ci_evidence_runs import _read_all_workflow_runs


def verify_quality_evidence(
    fetch: Fetcher,
    artifact_fetch: ArtifactFetcher,
    *,
    repository: str,
    pull_request: int,
    base_sha: str,
    head_sha: str,
    head_ref: str,
    workflow: str = WORKFLOW_PATH,
    html_policy: dict[str, object] | None = None,
) -> dict[str, str]:
    _validate_inputs(repository, pull_request, base_sha, head_sha, head_ref)
    if html_policy is None:
        version = HTML_POLICY.evidence_policy_version(head_ref)
        html_policy = HTML_POLICY.select_html_policy(version, head_ref)
    pull_path = f"repos/{repository}/pulls/{pull_request}"
    pull = _read_pull_snapshot_twice(
        fetch, pull_path, repository, pull_request, base_sha, head_sha, head_ref
    )
    runs = _verify_runs(
        _read_all_workflow_runs(fetch, repository, pull_request, base_sha, head_sha, workflow),
        repository,
        pull_request,
        base_sha,
        head_sha,
        workflow,
    )
    _verify_immutable_base_evidence(
        fetch, artifact_fetch, repository, runs, base_sha, head_sha, html_policy
    )
    run_id = runs["id"]
    jobs_path = f"repos/{repository}/actions/runs/{run_id}/jobs?per_page=100&page=1"
    jobs = _read_ci_snapshot_twice(
        fetch,
        jobs_path,
        lambda payload: _validate_jobs_snapshot(payload, run_id, REQUIRED_STEPS),
    )
    _verify_jobs(_require_dict(jobs, "workflow jobs"), run_id, REQUIRED_STEPS)
    final_pull = _read_pull_snapshot_twice(
        fetch, pull_path, repository, pull_request, base_sha, head_sha, head_ref
    )
    if _pull_request_identity(pull) != _pull_request_identity(final_pull):
        raise EvidenceError("release pull request identity changed during CI verification")
    # artifact/job の検証中に新しい run や rerun が登録された場合は、旧世代の
    # 成功を流用せず、最新世代の証跡を最初から検証し直す。
    final_run = _verify_runs(
        _read_all_workflow_runs(fetch, repository, pull_request, base_sha, head_sha, workflow),
        repository,
        pull_request,
        base_sha,
        head_sha,
        workflow,
    )
    if (final_run["id"], final_run["run_attempt"]) != (run_id, runs["run_attempt"]):
        raise EvidencePendingError("latest CI workflow generation changed during verification")
    return {"run_id": str(run_id), "run_attempt": str(runs["run_attempt"]), "head_sha": head_sha}
