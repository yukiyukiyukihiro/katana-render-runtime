from __future__ import annotations
import push_git

from collections.abc import Sequence
from pathlib import Path
from push_contract_types import ContractViolation, PathEdgeRecords, TreeEntries, _require_sha
from push_path_status import _parse_name_status_records, parse_name_status_paths
from push_surviving_paths import _surviving_paths_through_parent_edges


def _local_commit_paths(repository: Path, sha: str) -> list[str]:
    parents = push_git._run_git(repository, "rev-list", "--parents", "-n", "1", sha).split()
    if len(parents) != 2 or parents[0] != sha:
        raise ContractViolation("merge commitまたは不完全なclosed Issue provenanceです")
    return parse_name_status_paths(
        push_git._run_git(repository, "diff", "--name-status", "-z", "--find-renames", parents[1], sha)
    )


def _local_surviving_paths_at_head(
    repository: Path,
    sha: str,
    head_sha: str,
    source_paths: Sequence[str],
    edge_cache: dict[tuple[str, str], tuple[tuple[str, tuple[str, ...]], ...]],
    tree_cache: dict[str, TreeEntries] | None = None,
) -> list[str]:
    """全parent edgeを辿り、mergeとrename後の編集・削除を反映する。"""
    sha = _require_sha(sha, "provenance commit SHA")
    head_sha = _require_sha(head_sha, "provenance head SHA")
    if sha == head_sha:
        return list(source_paths)
    if not push_git._is_ancestor(repository, sha, head_sha):
        raise ContractViolation("closed Issue rename provenance commitが検証対象headのancestorではありません")
    commits = push_git._run_git(
        repository,
        "rev-list",
        "--reverse",
        "--topo-order",
        "--ancestry-path",
        f"{sha}..{head_sha}",
    ).splitlines()
    if not commits or head_sha not in commits:
        raise ContractViolation("closed Issue rename provenanceのcommit一覧が不完全です")
    parents_by_commit: dict[str, tuple[str, ...]] = {}
    tree_cache = {} if tree_cache is None else tree_cache

    def tree_loader(commit_sha: str) -> TreeEntries:
        if commit_sha not in tree_cache:
            raw = push_git._run_git(repository, "ls-tree", "-r", "-z", "--full-tree", commit_sha)
            entries: TreeEntries = {}
            for record in raw.split("\x00"):
                if not record:
                    continue
                metadata, separator, path = record.partition("\t")
                fields = metadata.split()
                if not separator or len(fields) != 3 or not path or path in entries:
                    raise ContractViolation("closed Issue provenanceのlocal tree entryが不正です")
                mode, entry_type, entry_sha = fields
                entries[path] = (entry_type, mode, _require_sha(entry_sha, "local tree entry SHA"))
            tree_cache[commit_sha] = entries
        return tree_cache[commit_sha]

    for commit_sha in commits:
        fields = push_git._run_git(repository, "rev-list", "--parents", "-n", "1", commit_sha).split()
        if not fields or fields[0] != commit_sha:
            raise ContractViolation("closed Issue rename provenanceのcommit情報が不正です")
        parents_by_commit[commit_sha] = tuple(fields[1:])
    def edge_loader(parent_sha: str, commit_sha: str) -> PathEdgeRecords:
        return _local_path_edge_records(repository, parent_sha, commit_sha, edge_cache)

    return _surviving_paths_through_parent_edges(
        sha, head_sha, source_paths, parents_by_commit, edge_loader, tree_loader
    )


def _local_path_edge_records(
    repository: Path,
    parent_sha: str,
    commit_sha: str,
    edge_cache: dict[tuple[str, str], tuple[tuple[str, tuple[str, ...]], ...]],
) -> tuple[tuple[str, tuple[str, ...]], ...]:
    key = (parent_sha, commit_sha)
    if key not in edge_cache:
        raw = push_git._run_git(
            repository,
            "diff",
            "--name-status",
            "-z",
            "--find-renames",
            "--find-copies",
            "--find-copies-harder",
            parent_sha,
            commit_sha,
        )
        edge_cache[key] = tuple(_parse_name_status_records(raw))
    return edge_cache[key]
