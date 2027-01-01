from __future__ import annotations

from urllib import parse
from ci_evidence_policy import EvidenceError, EvidencePendingError, Fetcher, JsonValue
from ci_evidence_pull import _read_ci_snapshot_twice, _require_dict


def _workflow_runs_path(repository: str, workflow: str, head_sha: str, page: int) -> str:
    workflow_query = parse.quote(workflow.rsplit("/", 1)[-1], safe="")
    head_query = parse.quote(head_sha, safe="")
    return (
        f"repos/{repository}/actions/workflows/{workflow_query}/runs"
        f"?event=pull_request&head_sha={head_query}&per_page=100&page={page}"
    )


def _validate_workflow_run_snapshot(
    payload: JsonValue,
    repository: str,
    pull_request: int,
    base_sha: str,
    head_sha: str,
    workflow: str,
    page: int,
) -> None:
    snapshot = _require_dict(payload, "workflow runs")
    total = snapshot.get("total_count")
    runs = snapshot.get("workflow_runs")
    expected_count = min(100, max(total - (page - 1) * 100, 0)) if type(total) is int else -1
    if (
        type(total) is not int
        or total < 0
        or not isinstance(runs, list)
        or len(runs) != expected_count
    ):
        raise EvidenceError("workflow run snapshot is incomplete or paginated")
    if any(not isinstance(run, dict) or run.get("head_sha") != head_sha for run in runs):
        raise EvidenceError("workflow head filter returned a non-current-head run")
    run_ids = [run.get("id") for run in runs if isinstance(run, dict)]
    if len(set(run_ids)) != len(run_ids):
        raise EvidenceError("current-head CI runs have duplicated run ids")


def _read_all_workflow_runs(
    fetch: Fetcher,
    repository: str,
    pull_request: int,
    base_sha: str,
    head_sha: str,
    workflow: str,
) -> list[JsonValue]:
    first_path = _workflow_runs_path(repository, workflow, head_sha, 1)
    first_payload = _require_dict(
        _read_ci_snapshot_twice(
            fetch,
            first_path,
            lambda payload: _validate_workflow_run_snapshot(
                payload, repository, pull_request, base_sha, head_sha, workflow, 1
            ),
        ),
        "workflow runs",
    )
    _validate_workflow_run_snapshot(
        first_payload, repository, pull_request, base_sha, head_sha, workflow, 1
    )
    total = first_payload.get("total_count")
    first_runs = first_payload.get("workflow_runs")
    if (
        type(total) is not int
        or total < 0
        or not isinstance(first_runs, list)
        or len(first_runs) != min(total, 100)
    ):
        raise EvidenceError("workflow run page is incomplete or paginated")

    pages = (total + 99) // 100
    all_runs = list(first_runs)
    for page in range(2, pages + 1):
        path = _workflow_runs_path(repository, workflow, head_sha, page)

        def validate_page(snapshot: JsonValue, page_number: int = page) -> None:
            _validate_workflow_run_snapshot(
                snapshot, repository, pull_request, base_sha, head_sha, workflow, page_number
            )

        payload = _require_dict(
            _read_ci_snapshot_twice(
                fetch,
                path,
                validate_page,
            ),
            "workflow runs",
        )
        _validate_workflow_run_snapshot(
            payload, repository, pull_request, base_sha, head_sha, workflow, page
        )
        page_total = payload.get("total_count")
        page_runs = payload.get("workflow_runs")
        expected_count = min(100, total - (page - 1) * 100)
        if type(page_total) is not int or not isinstance(page_runs, list):
            raise EvidenceError("workflow run page is incomplete or paginated")
        if page_total != total:
            # workflow runs はページを跨ぐ間にも追加・削除される。各ページの
            # 個別スナップショットを検証済みなら、全体の世代差は再試行対象である。
            raise EvidencePendingError("workflow run snapshot changed during pagination")
        if len(page_runs) != expected_count:
            raise EvidenceError("workflow run page is incomplete or paginated")
        all_runs.extend(page_runs)

    if len(all_runs) != total:
        raise EvidenceError("workflow run page is incomplete or paginated")
    return all_runs
