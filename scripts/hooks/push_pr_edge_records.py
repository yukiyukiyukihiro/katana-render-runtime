from __future__ import annotations
import push_github

from collections.abc import Callable
from push_contract_types import ContractViolation, TreeEntries, _require_sha


def _pr_path_edge_records(
    repository: str,
    parent_sha: str,
    commit_sha: str,
    edge_cache: dict[tuple[str, str], tuple[tuple[str, tuple[str, ...]], ...]],
    tree_loader: Callable[[str], TreeEntries] | None = None,
) -> tuple[tuple[str, tuple[str, ...]], ...]:
    key = (parent_sha, commit_sha)
    if key in edge_cache:
        return edge_cache[key]
    comparison = push_github._gh_json(
        f"repos/{repository}/compare/{parent_sha}...{commit_sha}"
    )
    if not isinstance(comparison, dict):
        raise ContractViolation("closed Issue rename provenanceのcommit compareが不正です")
    base_commit = comparison.get("base_commit")
    if not isinstance(base_commit, dict) or _require_sha(
        base_commit.get("sha"), "rename provenance parent SHA"
    ) != parent_sha:
        raise ContractViolation("closed Issue rename provenanceのparent SHAが一致しません")
    files = comparison.get("files")
    if not isinstance(files, list):
        raise ContractViolation(
            f"closed Issue rename provenanceのfile一覧が不完全です: {parent_sha}...{commit_sha}"
        )
    if len(files) >= 300:
        if tree_loader is None:
            raise ContractViolation(
                f"closed Issue rename provenanceのfile一覧が不完全です: {parent_sha}...{commit_sha}"
            )
        # compareの上限に達したedgeは、完全性を検証済みのimmutable treeで置き換える。
        parent_tree = tree_loader(parent_sha)
        child_tree = tree_loader(commit_sha)
        paths = sorted(set(parent_tree) | set(child_tree))
        tree_records: list[tuple[str, tuple[str, ...]]] = []
        for path in paths:
            before = parent_tree.get(path)
            after = child_tree.get(path)
            if before == after:
                continue
            before = before if before is not None and before[0] != "tree" else None
            after = after if after is not None and after[0] != "tree" else None
            if before is None and after is None:
                continue
            kind = "A" if before is None else "D" if after is None else "M"
            tree_records.append((kind, (path,)))
        edge_cache[key] = tuple(tree_records)
        return edge_cache[key]
    records: list[tuple[str, tuple[str, ...]]] = []
    for changed_file in files:
        if not isinstance(changed_file, dict):
            raise ContractViolation("closed Issue rename provenanceのfile entryが不正です")
        filename = changed_file.get("filename")
        status = changed_file.get("status")
        if (
            not isinstance(filename, str)
            or not filename
            or status not in {"added", "removed", "modified", "renamed"}
        ):
            raise ContractViolation("closed Issue rename provenanceのfile情報が不正です")
        previous_filename = changed_file.get("previous_filename")
        if status == "renamed":
            if not isinstance(previous_filename, str) or not previous_filename:
                raise ContractViolation("closed Issue rename provenanceのprevious_filenameが不正です")
            records.append(("R", (previous_filename, filename)))
        elif previous_filename is not None:
            raise ContractViolation("closed Issue rename provenanceに予期しないprevious_filenameがあります")
        else:
            kind = {"added": "A", "removed": "D", "modified": "M"}[status]
            records.append((kind, (filename,)))
    edge_cache[key] = tuple(records)
    return edge_cache[key]
