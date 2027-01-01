from __future__ import annotations
import push_github

from push_contract_types import ContractViolation, _require_sha
from push_remote_tree import _pr_changed_paths_from_trees


def _pr_changed_paths(
    *, repository: str, base_sha: str, head_sha: str
) -> list[str]:
    """Read paths from immutable base..head objects, never mutable PR metadata."""

    comparison = push_github._gh_json(f"repos/{repository}/compare/{base_sha}...{head_sha}")
    if not isinstance(comparison, dict):
        raise ContractViolation("GitHub compare responseの形式が不正です")
    base_commit = comparison.get("base_commit")
    if not isinstance(base_commit, dict) or (
        _require_sha(base_commit.get("sha"), "compare base SHA") != base_sha
    ):
        raise ContractViolation("GitHub compare responseのbase SHAが一致しません")
    files = comparison.get("files")
    if not isinstance(files, list):
        raise ContractViolation("GitHub compare filesの形式が不正です")
    paths: list[str] = []
    for changed_file in files:
        if not isinstance(changed_file, dict):
            raise ContractViolation("GitHub compare files entryの形式が不正です")
        filename = changed_file.get("filename")
        if not isinstance(filename, str) or not filename:
            raise ContractViolation("GitHub compare files entryのfilenameが不正です")
        paths.append(filename)
        previous_filename = changed_file.get("previous_filename")
        if previous_filename is not None:
            if not isinstance(previous_filename, str) or not previous_filename:
                raise ContractViolation(
                    "GitHub compare files entryのprevious_filenameが不正です"
                )
            paths.append(previous_filename)
    # GitHub returns at most 300 paths for a comparison.  When the response
    # reaches that limit, compare the immutable merge-base and head commit
    # trees instead of trusting a partial file list.  Comparing the current
    # base tip would incorrectly classify changes made only on the default
    # branch after the PR diverged as PR changes.  The tree endpoint is also
    # fail-closed on truncation and malformed entries.
    if len(files) >= 300:
        merge_base_commit = comparison.get("merge_base_commit")
        if not isinstance(merge_base_commit, dict):
            raise ContractViolation("GitHub compare responseにmerge-base commitがありません")
        merge_base_sha = _require_sha(
            merge_base_commit.get("sha"), "compare merge-base SHA"
        )
        return _pr_changed_paths_from_trees(
            repository=repository,
            baseline_sha=merge_base_sha,
            head_sha=head_sha,
        )
    return paths
