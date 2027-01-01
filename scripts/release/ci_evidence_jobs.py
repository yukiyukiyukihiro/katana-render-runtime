from __future__ import annotations

import re
from datetime import datetime
from ci_evidence_policy import EvidenceError, EvidencePendingError, JOB_NAME, JsonValue
from ci_evidence_pull import _require_completed_success, _require_dict, _require_sha


def _verify_runs(
    runs: list[JsonValue],
    repository: str,
    pull_request: int,
    base_sha: str,
    head_sha: str,
    workflow: str,
) -> dict[str, JsonValue]:
    matching = [run for run in runs if isinstance(run, dict) and run.get("head_sha") == head_sha]
    if not matching:
        # workflow_run から起動した preflight より CI run の登録が遅れることがある。
        raise EvidencePendingError("expected at least one current-head CI run")

    verified = []
    for run in matching:
        pull_requests = run.get("pull_requests")
        if isinstance(pull_requests, list) and len(pull_requests) == 1 and isinstance(pull_requests[0], dict):
            run_base = pull_requests[0].get("base")
            if isinstance(run_base, dict) and isinstance(run_base.get("sha"), str) and run_base["sha"] != base_sha:
                # 同一headでbaseだけが古い履歴runは、現在の候補証跡に使わない。
                continue
        verified.append(_verify_run_binding(run, repository, pull_request, base_sha, head_sha, workflow))
    if not verified:
        raise EvidencePendingError("expected at least one current-base CI run")

    # 古いrunの再実行も新しい世代になるため、IDではなくattemptの開始時刻を使う。
    generations = [(run["id"], run["run_attempt"]) for run in verified]
    if len(set(generations)) != len(generations):
        raise EvidenceError("current-head CI runs have duplicated run generations")
    started_runs = []
    for run in verified:
        started_at = run.get("run_started_at")
        if not isinstance(started_at, str) or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", started_at
        ):
            raise EvidenceError("CI workflow run start time is invalid")
        try:
            started = datetime.strptime(started_at, "%Y-%m-%dT%H:%M:%SZ")
        except ValueError as exc:
            raise EvidenceError("CI workflow run start time is invalid") from exc
        started_runs.append((started, run))
    latest_start = max(started for started, _ in started_runs)
    latest_runs = [run for started, run in started_runs if started == latest_start]
    # 秒精度で順序を確定できない複数世代から、成功だけを選んではならない。
    if len(latest_runs) != 1:
        raise EvidencePendingError("current-head CI run start times are ambiguous")
    latest = latest_runs[0]
    if latest.get("status") != "completed":
        raise EvidencePendingError("all current-head CI runs are still in progress or unsuccessful")
    if latest.get("conclusion") != "success":
        raise EvidenceError("all current-head CI runs completed unsuccessfully")
    return latest


def _verify_run_binding(
    run: dict[str, JsonValue],
    repository: str,
    pull_request: int,
    base_sha: str,
    head_sha: str,
    workflow: str,
) -> dict[str, JsonValue]:
    run_repository = _require_dict(run.get("repository"), "CI workflow repository")
    if (
        run.get("event") != "pull_request"
        or run.get("path") != workflow
        or run_repository.get("full_name") != repository
    ):
        raise EvidenceError("CI workflow run identity does not match")
    _require_sha(run.get("head_sha"), "CI workflow head")
    if type(run.get("id")) is not int or run["id"] < 1:
        raise EvidenceError("CI workflow run id is invalid")
    if type(run.get("run_attempt")) is not int or run["run_attempt"] < 1:
        raise EvidenceError("CI workflow run attempt is invalid")
    pull_requests = run.get("pull_requests")
    if not isinstance(pull_requests, list) or len(pull_requests) != 1:
        raise EvidenceError("CI workflow run PR binding is missing or duplicated")
    run_pull = _require_dict(pull_requests[0], "CI workflow run PR binding")
    if run_pull.get("number") != pull_request:
        raise EvidenceError("CI workflow run PR number does not match")
    run_base = _require_dict(run_pull.get("base"), "CI workflow run base")
    run_head = _require_dict(run_pull.get("head"), "CI workflow run head")
    if run_base.get("sha") != base_sha or run_head.get("sha") != head_sha:
        raise EvidenceError("CI workflow run base/head does not match")
    return run


def _bound_ubuntu_job(
    jobs_payload: dict[str, JsonValue], run_id: int
) -> dict[str, JsonValue]:
    total = jobs_payload.get("total_count")
    jobs = jobs_payload.get("jobs")
    if type(total) is not int or total < 0 or not isinstance(jobs, list) or total != len(jobs):
        raise EvidenceError("CI job page is incomplete or paginated")
    candidates = [job for job in jobs if isinstance(job, dict) and job.get("name") == JOB_NAME]
    if len(candidates) != 1:
        raise EvidenceError("expected exactly one Ubuntu CI job")
    job = _require_dict(candidates[0], "Ubuntu CI job")
    if job.get("run_id") != run_id:
        raise EvidenceError("Ubuntu CI job is bound to another workflow run")
    return job


def _verify_jobs(
    jobs_payload: dict[str, JsonValue], run_id: int, required_steps: tuple[str, ...]
) -> None:
    job = _bound_ubuntu_job(jobs_payload, run_id)
    _require_completed_success(job, "Ubuntu CI job")
    steps = job.get("steps")
    if not isinstance(steps, list):
        raise EvidenceError("Ubuntu CI job steps are missing")
    by_name: dict[str, list[dict[str, JsonValue]]] = {}
    for raw_step in steps:
        step = _require_dict(raw_step, "Ubuntu CI step")
        name = step.get("name")
        if isinstance(name, str):
            by_name.setdefault(name, []).append(step)
    for name in required_steps:
        matches = by_name.get(name, [])
        if len(matches) != 1:
            raise EvidenceError(f"required CI step is missing or duplicated: {name}")
        _require_completed_success(matches[0], f"CI step {name}")


def _validate_jobs_snapshot(payload: JsonValue, run_id: int, required_steps: tuple[str, ...]) -> None:
    """Validate immutable job bindings while permitting CI state to advance."""
    jobs_payload = _require_dict(payload, "workflow jobs")
    job = _bound_ubuntu_job(jobs_payload, run_id)
    steps = job.get("steps")
    if not isinstance(steps, list):
        raise EvidenceError("Ubuntu CI job steps are missing")
    names = [step.get("name") for step in steps if isinstance(step, dict)]
    for name in required_steps:
        if names.count(name) != 1:
            raise EvidenceError(f"required CI step is missing or duplicated: {name}")
