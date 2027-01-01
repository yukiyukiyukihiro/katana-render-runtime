from __future__ import annotations
import push_github

from collections.abc import Sequence
from push_contract_types import ContractViolation, PathEdgeRecords, TreeEntries, _require_sha
from push_remote_tree import _git_tree_entries
from push_surviving_paths import _surviving_paths_through_parent_edges
from push_pr_blobs import _pr_blob_bytes
from push_git_copies import _native_copy_sources
from push_pr_edge_records import _pr_path_edge_records


def _pr_surviving_paths_at_head(
    repository: str,
    sha: str,
    head_sha: str,
    source_paths: Sequence[str],
    edge_cache: dict[tuple[str, str], tuple[tuple[str, tuple[str, ...]], ...]],
    tree_cache: dict[str, TreeEntries] | None = None,
    commit_cache: dict[str, dict[str, object]] | None = None,
    blob_cache: dict[str, bytes] | None = None,
) -> list[str]:
    """Trace source paths through every source-descendant parent edge to the PR head."""
    sha = _require_sha(sha, "provenance commit SHA")
    head_sha = _require_sha(head_sha, "provenance head SHA")
    if sha == head_sha:
        return list(source_paths)
    comparison = push_github._gh_json(f"repos/{repository}/compare/{sha}...{head_sha}")
    if not isinstance(comparison, dict):
        raise ContractViolation("closed Issue rename provenanceのcompare responseが不正です")
    base_commit = comparison.get("base_commit")
    if not isinstance(base_commit, dict) or _require_sha(
        base_commit.get("sha"), "rename provenance base SHA"
    ) != sha:
        raise ContractViolation("closed Issue rename provenanceのbase SHAが一致しません")
    commits = comparison.get("commits")
    total_commits = comparison.get("total_commits")
    ahead_by = comparison.get("ahead_by")
    if (
        not isinstance(commits, list)
        or not commits
        or type(total_commits) is not int
        or total_commits != len(commits)
        or type(ahead_by) is not int
        or ahead_by != total_commits
    ):
        raise ContractViolation("closed Issue rename provenanceのcommit一覧が不完全です")
    parents_by_commit: dict[str, tuple[str, ...]] = {}
    tree_cache = {} if tree_cache is None else tree_cache
    commit_cache = {} if commit_cache is None else commit_cache
    blob_cache = {} if blob_cache is None else blob_cache

    def tree_loader(commit_sha: str) -> TreeEntries:
        if commit_sha not in tree_cache:
            tree_cache[commit_sha] = _git_tree_entries(
                repository=repository, commit_sha=commit_sha,
                label="closed Issue provenance", commit_payload=commit_cache.get(commit_sha),
            )
        return tree_cache[commit_sha]

    for commit_record in commits:
        if not isinstance(commit_record, dict):
            raise ContractViolation("closed Issue rename provenanceのcommit entryが不正です")
        commit_sha = _require_sha(commit_record.get("sha"), "rename provenance commit SHA")
        if commit_sha in parents_by_commit:
            raise ContractViolation("closed Issue rename provenanceのcommit一覧に重複があります")
        commit_payload: object | None = commit_cache.get(commit_sha)
        if commit_payload is None:
            commit_payload = push_github._gh_json(f"repos/{repository}/git/commits/{commit_sha}")
        if not isinstance(commit_payload, dict) or _require_sha(
            commit_payload.get("sha"), "rename provenance commit SHA"
        ) != commit_sha:
            raise ContractViolation("closed Issue rename provenance commitが不正です")
        commit_cache[commit_sha] = commit_payload
        parents = commit_payload.get("parents")
        if not isinstance(parents, list) or any(not isinstance(parent, dict) for parent in parents):
            raise ContractViolation("closed Issue rename provenanceのparent一覧が不正です")
        parents_by_commit[commit_sha] = tuple(
            _require_sha(parent.get("sha"), "rename provenance parent SHA")
            for parent in parents
        )
    def edge_loader(parent_sha: str, commit_sha: str) -> PathEdgeRecords:
        return _pr_path_edge_records(
            repository, parent_sha, commit_sha, edge_cache, tree_loader
        )

    def copy_detector(sources: TreeEntries, candidates: TreeEntries) -> dict[str, str]:
        return _native_copy_sources(
            sources, candidates,
            lambda blob_sha: _pr_blob_bytes(repository, blob_sha, blob_cache),
        )

    return _surviving_paths_through_parent_edges(
        sha, head_sha, source_paths, parents_by_commit, edge_loader, tree_loader, copy_detector
    )
