from __future__ import annotations

import re
from completed_release_runs import (
    CI_PATH, Fetch, JsonObject, NATIVE_JOBS, PAIRED_JOB, RELEASE, SHA, complete, json_object,
    json_object_rows, json_string, merge_generation, object_field, pages, positive_integer,
    preflight_generation, require, string_field,
)


def _merged_release_pr(fetch: Fetch, base: str, repository: str, head: str, pulls: list[JsonObject] | None = None) -> tuple[JsonObject, str, re.Match[str]]:
    if pulls is None:
        pulls = pages(fetch, f"{base}/commits/{head}/pulls")
    releases = [pull for pull in pulls if RELEASE.fullmatch(string_field(object_field(pull, "head", "invalid release branch"), "ref", "invalid release branch"))]
    require(len(releases) == 1, "expected one merged release PR for exact source")
    pull = json_object(fetch(f"{base}/pulls/{releases[0]['number']}"), "release PR is not merged and ready")
    require(pull.get("state") == "closed" and pull.get("merged") is True and pull.get("draft") is False and bool(pull.get("merged_at")), "release PR is not merged and ready")
    require(pull.get("merge_commit_sha") == head, "release PR merge SHA differs from measured source")
    pull_base = object_field(pull, "base", "release PR repository/base mismatch")
    pull_base_repo = object_field(pull_base, "repo", "release PR repository/base mismatch")
    pull_head = object_field(pull, "head", "release PR repository/base mismatch")
    pull_head_repo = object_field(pull_head, "repo", "release PR repository/base mismatch")
    require(pull_base.get("ref") == "master" and pull_base_repo.get("full_name") == repository and pull_head_repo.get("full_name") == repository, "release PR repository/base mismatch")
    branch = json_string(pull_head.get("ref"), "invalid release branch")
    match = RELEASE.fullmatch(branch)
    if match is None:
        raise ValueError("invalid release branch")
    return pull, branch, match


def verify_publication_target(fetch: Fetch, repository: str, head: str, expected_pr: int | None = None) -> JsonObject:
    require(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository) is not None, "invalid repository")
    require(SHA.fullmatch(head) is not None, "invalid source SHA")
    base = f"repos/{repository}"
    pull, branch, match = _merged_release_pr(fetch, base, repository, head)
    require(expected_pr is None or pull.get("number") == expected_pr, "release PR differs from the merge event")
    commit = json_object(fetch(f"{base}/git/commits/{head}"), "merge commit/tree identity mismatch")
    tree = string_field(object_field(commit, "tree", "merge commit/tree identity mismatch"), "sha", "merge commit/tree identity mismatch")
    require(commit.get("sha") == head and SHA.fullmatch(tree) is not None, "merge commit/tree identity mismatch")
    return {"eligible": "true", "sha": head, "tree": tree, "version": match[1], "release_branch": branch}


def verified_merged_pr_binding(fetch: Fetch, repository: str, head: str) -> tuple[int, str, str]:
    """Return the immutable base/head binding for a merged release PR after preflight."""
    require(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository) is not None, "invalid repository")
    require(SHA.fullmatch(head) is not None, "invalid source SHA")
    base = f"repos/{repository}"
    workflow = json_object(fetch(f"{base}/actions/workflows/test-and-build.yml"), "unexpected CI workflow")
    require(workflow.get("path") == CI_PATH and workflow.get("state") == "active", "unexpected CI workflow")
    pull, _branch, _version = _merged_release_pr(fetch, base, repository, head)
    commit = json_object(fetch(f"{base}/git/commits/{head}"), "merge commit/tree identity mismatch")
    parents = json_object_rows(commit.get("parents"), "merge commit parent identity mismatch")
    require(len(parents) == 2 and commit.get("sha") == head, "merge commit must have exactly two parents")
    base_sha = json_string(parents[0].get("sha"), "invalid merge base SHA")
    pr_head_sha = json_string(parents[1].get("sha"), "invalid merged PR head SHA")
    require(SHA.fullmatch(base_sha) is not None and SHA.fullmatch(pr_head_sha) is not None, "invalid merge parent SHA")
    pull_base = object_field(pull, "base", "release PR repository/base mismatch")
    pull_head = object_field(pull, "head", "release PR repository/base mismatch")
    require(pull_base.get("sha") == base_sha and pull_head.get("sha") == pr_head_sha, "merge parent differs from release PR refs")
    merge_tree = string_field(object_field(commit, "tree", "merge commit/tree identity mismatch"), "sha", "merge commit/tree identity mismatch")
    require(SHA.fullmatch(merge_tree) is not None, "merge commit/tree identity mismatch")
    pr_head_commit = json_object(fetch(f"{base}/git/commits/{pr_head_sha}"), "merged PR head/tree identity mismatch")
    pr_head_tree = string_field(object_field(pr_head_commit, "tree", "merged PR head/tree identity mismatch"), "sha", "merged PR head/tree identity mismatch")
    require(pr_head_commit.get("sha") == pr_head_sha and SHA.fullmatch(pr_head_tree) is not None and merge_tree == pr_head_tree, "merge tree differs from merged PR head tree")
    preflight = preflight_generation(fetch, base, repository, pull, workflow)
    preflight_jobs = pages(fetch, f"{base}/actions/runs/{preflight['id']}/attempts/{preflight['run_attempt']}/jobs", "jobs")
    matching_jobs = [job for job in preflight_jobs if job.get("name") == "preflight"]
    require(len(matching_jobs) == 1 and matching_jobs[0].get("run_id") == preflight["id"] and matching_jobs[0].get("head_sha") == preflight["head_sha"], "required preflight job absent/foreign/duplicate")
    complete(matching_jobs[0], "release PR preflight")
    require(fetch(f"{base}/pulls/{pull['number']}") == pull, "release PR changed during verification")
    require(fetch(f"{base}/actions/runs/{preflight['id']}") == preflight, "PR preflight generation changed")
    require(preflight_generation(fetch, base, repository, pull, workflow) == preflight, "latest PR preflight generation changed during verification")
    return positive_integer(pull.get("number"), "invalid release PR number"), base_sha, pr_head_sha


def verify(fetch: Fetch, repository: str, head: str, run_id: int | None = None, run_attempt: int | None = None, automatic: bool = False) -> JsonObject:
    require(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository) is not None, "invalid repository")
    require(SHA.fullmatch(head) is not None, "invalid source SHA")
    base = f"repos/{repository}"
    # workflow_runはforkのCIにも反応するため、APIでrepoとworkflowの実体を照合する。
    workflow = json_object(fetch(f"{base}/actions/workflows/test-and-build.yml"), "unexpected CI workflow")
    require(workflow.get("path") == CI_PATH and workflow.get("state") == "active", "unexpected CI workflow")
    run = merge_generation(fetch, base, repository, head, workflow)
    if run_id is not None:
        require((run["id"], run["run_attempt"]) == (run_id, run_attempt), "workflow_run event is stale")
    pulls = pages(fetch, f"{base}/commits/{head}/pulls")
    releases = [pull for pull in pulls if RELEASE.fullmatch(string_field(object_field(pull, "head", "invalid release branch"), "ref", "invalid release branch"))]
    if not releases and automatic:
        return {"eligible": "false"}
    require(len(releases) == 1, "expected one merged release PR for exact source")
    pull, branch, match = _merged_release_pr(fetch, base, repository, head, releases)
    jobs = pages(fetch, f"{base}/actions/runs/{run['id']}/attempts/{run['run_attempt']}/jobs", "jobs")
    for name in (*NATIVE_JOBS, PAIRED_JOB):
        matches = [job for job in jobs if job.get("name") == name]
        require(len(matches) == 1 and matches[0].get("run_id") == run["id"] and matches[0].get("head_sha") == head, f"required CI job absent/foreign/duplicate: {name}")
        complete(matches[0], name)
    # PR検査はGitHubのsynthetic merge SHAに付くため、PR headとの対応をrun metadataで確認する。
    preflight = preflight_generation(fetch, base, repository, pull, workflow)
    preflight_jobs = pages(fetch, f"{base}/actions/runs/{preflight['id']}/attempts/{preflight['run_attempt']}/jobs", "jobs")
    matching_jobs = [job for job in preflight_jobs if job.get("name") == "preflight"]
    require(len(matching_jobs) == 1 and matching_jobs[0].get("run_id") == preflight["id"], "required preflight job absent/duplicate")
    complete(matching_jobs[0], "release PR preflight")
    commit = json_object(fetch(f"{base}/git/commits/{head}"), "merge commit/tree identity mismatch")
    tree = string_field(object_field(commit, "tree", "merge commit/tree identity mismatch"), "sha", "merge commit/tree identity mismatch")
    require(commit.get("sha") == head and SHA.fullmatch(tree) is not None, "merge commit/tree identity mismatch")
    # 最新runのrerun開始やPR snapshot変更は公開権限へ昇格しない。
    require(fetch(f"{base}/actions/runs/{run['id']}") == run, "CI generation changed during verification")
    require(fetch(f"{base}/actions/runs/{preflight['id']}") == preflight, "PR preflight generation changed")
    require(fetch(f"{base}/pulls/{pull['number']}") == pull, "release PR changed during verification")
    # 選択済みIDのGETだけでは、新規runが開始された競合を観測できない。
    require(merge_generation(fetch, base, repository, head, workflow) == run, "latest CI generation changed during verification")
    require(preflight_generation(fetch, base, repository, pull, workflow) == preflight, "latest PR preflight generation changed during verification")
    return {"eligible": "true", "sha": head, "tree": tree, "version": match[1], "release_branch": branch, "pull_request": str(pull['number']), "run_id": str(run['id']), "run_attempt": str(run['run_attempt'])}
