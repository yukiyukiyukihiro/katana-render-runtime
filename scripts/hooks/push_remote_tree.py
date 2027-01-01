from __future__ import annotations
import push_github

from push_contract_types import ContractViolation, TreeEntries, _require_sha


def _git_tree_entries(
    *, repository: str, commit_sha: str, label: str, commit_payload: object = None
) -> TreeEntries:
    commit = commit_payload if commit_payload is not None else push_github._gh_json(
        f"repos/{repository}/git/commits/{commit_sha}"
    )
    if not isinstance(commit, dict):
        raise ContractViolation(f"{label} commit responseの形式が不正です")
    if _require_sha(commit.get("sha"), f"{label} commit SHA") != commit_sha:
        raise ContractViolation(f"{label} commit SHAが一致しません")
    tree = commit.get("tree")
    if not isinstance(tree, dict):
        raise ContractViolation(f"{label} commit responseにtreeがありません")
    tree_sha = _require_sha(tree.get("sha"), f"{label} tree SHA")
    payload = push_github._gh_json(f"repos/{repository}/git/trees/{tree_sha}?recursive=1")
    if not isinstance(payload, dict) or payload.get("truncated") is not False:
        raise ContractViolation(f"{label} tree responseが打ち切られたか形式不正です")
    if _require_sha(payload.get("sha"), f"{label} tree response SHA") != tree_sha:
        raise ContractViolation(f"{label} tree response SHAが一致しません")
    entries = payload.get("tree")
    if not isinstance(entries, list):
        raise ContractViolation(f"{label} tree entriesの形式が不正です")
    result: dict[str, tuple[str, str, str]] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise ContractViolation(f"{label} tree entryの形式が不正です")
        path = entry.get("path")
        entry_type = entry.get("type")
        mode = entry.get("mode")
        entry_sha = entry.get("sha")
        if (
            not isinstance(path, str)
            or not path
            or "\x00" in path
            or path.startswith("/")
            or any(part in {"", ".", ".."} for part in path.split("/"))
        ):
            raise ContractViolation(f"{label} tree entry pathの形式が不正です")
        valid_modes = {"blob": {"100644", "100755", "120000"}, "tree": {"040000"}, "commit": {"160000"}}
        if not isinstance(entry_type, str) or entry_type not in valid_modes:
            raise ContractViolation(f"{label} tree entry typeの形式が不正です")
        if not isinstance(mode, str) or mode not in valid_modes[entry_type]:
            raise ContractViolation(f"{label} tree entry modeの形式が不正です")
        normalized_sha = _require_sha(entry_sha, f"{label} tree entry SHA")
        if path in result:
            raise ContractViolation(f"{label} tree entry pathが重複しています")
        result[path] = (entry_type, mode, normalized_sha)
    return result


def _pr_changed_paths_from_trees(
    *, repository: str, baseline_sha: str, head_sha: str
) -> list[str]:
    base_entries = _git_tree_entries(
        repository=repository, commit_sha=baseline_sha, label="compare merge-base"
    )
    head_entries = _git_tree_entries(
        repository=repository, commit_sha=head_sha, label="compare head"
    )
    paths = sorted(set(base_entries) | set(head_entries))
    return [
        path for path in paths if base_entries.get(path) != head_entries.get(path)
    ]
