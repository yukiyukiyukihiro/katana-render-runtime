from __future__ import annotations

from collections.abc import Callable, Sequence
from push_contract_types import ContractViolation, PathEdgeRecords, TreeEntries
from push_path_ancestry import _advance_path_state, _prove_path_additions


def _surviving_paths_through_parent_edges(
    sha: str,
    head_sha: str,
    source_paths: Sequence[str],
    parents_by_commit: dict[str, tuple[str, ...]],
    edge_loader: Callable[[str, str], PathEdgeRecords],
    tree_loader: Callable[[str], TreeEntries],
    copy_detector: Callable[[TreeEntries, TreeEntries], dict[str, str]] | None = None,
) -> list[str]:
    states: dict[str, set[str]] = {sha: set(source_paths)}
    pending = set(parents_by_commit)
    while pending:
        ready = [
            commit_sha
            for commit_sha in pending
            if all(parent_sha not in pending for parent_sha in parents_by_commit[commit_sha])
        ]
        if not ready:
            raise ContractViolation("closed Issue rename provenanceのcommit DAGにcycleがあります")
        for commit_sha in ready:
            current: set[str] = set()
            for parent_sha in parents_by_commit[commit_sha]:
                if parent_sha not in states or not states[parent_sha]:
                    continue
                edge = edge_loader(parent_sha, commit_sha)
                proven_edge = _prove_path_additions(
                    states[parent_sha], edge, parent_sha, commit_sha,
                    parents_by_commit[commit_sha], states, tree_loader, copy_detector,
                )
                current.update(_advance_path_state(states[parent_sha], proven_edge))
            if any(parent_sha in states for parent_sha in parents_by_commit[commit_sha]):
                states[commit_sha] = current
            pending.remove(commit_sha)
    if head_sha not in states:
        raise ContractViolation("closed Issue rename provenanceが指定headに到達していません")
    return sorted(states[head_sha])
