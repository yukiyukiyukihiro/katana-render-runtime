from __future__ import annotations

from collections.abc import Callable, Collection, Sequence
from push_contract_types import ContractViolation, TreeEntries


def _advance_path_state(
    paths: Collection[str], records: Sequence[tuple[str, tuple[str, ...]]]
) -> set[str]:
    """親commitのpath集合を、1つのimmutable parent-child edgeに沿って進める。"""
    current = set(paths)
    tracked_deletions = {
        record_paths[0]
        for kind, record_paths in records
        if kind == "D" and record_paths[0] in current
    }
    additions = {
        record_paths[0]
        for kind, record_paths in records
        if kind == "A"
    }
    if tracked_deletions and additions:
        raise ContractViolation(
            "closed Issue provenanceでtracked pathの削除と同一edgeの追加がありrename判定できません"
        )
    removed: set[str] = set()
    added: set[str] = set()
    for kind, record_paths in records:
        if kind == "R" and record_paths[0] in current:
            removed.add(record_paths[0])
            added.add(record_paths[1])
        elif kind == "C" and record_paths[0] in current:
            added.add(record_paths[1])
        elif kind == "D" and record_paths[0] in current:
            removed.add(record_paths[0])
    return (current - removed) | added


def _prove_path_additions(
    paths: Collection[str],
    records: Sequence[tuple[str, tuple[str, ...]]],
    parent_sha: str,
    commit_sha: str,
    parents: Sequence[str],
    states: dict[str, set[str]],
    tree_loader: Callable[[str], TreeEntries],
    copy_detector: Callable[[TreeEntries, TreeEntries], dict[str, str]] | None = None,
) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """追加の同一blobコピーと、別parentから来た独立追加だけを証明する。"""
    additions = [record_paths[0] for kind, record_paths in records if kind == "A"]
    if not additions:
        return tuple(records)
    if len(parents) == 1 and any(
        kind == "D" and record_paths[0] in paths for kind, record_paths in records
    ):
        # 大幅編集を伴う移動はblob一致では証明できないため、従来どおり拒否する。
        return tuple(records)
    parent_tree = tree_loader(parent_sha)
    child_tree = tree_loader(commit_sha)
    tracked_entries: dict[tuple[str, str], str] = {}
    for path in paths:
        entry = parent_tree.get(path)
        if entry is None:
            raise ContractViolation("closed Issue provenanceのtracked pathがparent treeにありません")
        tracked_entries[(entry[0], entry[2])] = path
    all_tracked_entries = set(tracked_entries)
    other_trees: list[tuple[str, TreeEntries]] = []
    if len(parents) > 1:
        for other_sha in parents:
            if other_sha == parent_sha:
                continue
            other_tree = tree_loader(other_sha)
            other_trees.append((other_sha, other_tree))
            for path in states.get(other_sha, set()):
                entry = other_tree.get(path)
                if entry is None:
                    raise ContractViolation("closed Issue provenanceのtracked pathがparent treeにありません")
                all_tracked_entries.add((entry[0], entry[2]))
    proven: list[tuple[str, tuple[str, ...]]] = []
    for kind, record_paths in records:
        if kind != "A":
            proven.append((kind, record_paths))
            continue
        path = record_paths[0]
        entry = child_tree.get(path)
        if entry is None or path in parent_tree:
            raise ContractViolation("closed Issue provenanceの追加pathがimmutable treeと一致しません")
        content_identity = (entry[0], entry[2])
        if content_identity in tracked_entries:
            proven.append(("C", (tracked_entries[content_identity], path)))
        elif content_identity not in all_tracked_entries and any(
            other_tree.get(path) == entry and path not in states.get(other_sha, set())
            for other_sha, other_tree in other_trees
        ):
            # mergeの同一path・同一blobが別parentですでに存在する場合だけ除外する。
            continue
        else:
            proven.append((kind, record_paths))
    if copy_detector is not None:
        candidates = {
            record_paths[0]: child_tree[record_paths[0]]
            for kind, record_paths in proven if kind == "A"
            and child_tree[record_paths[0]][0] == "blob"
        }
        sources = {path: parent_tree[path] for path in paths if parent_tree[path][0] == "blob"}
        if candidates and sources:
            copies = copy_detector(sources, candidates)
            proven = [
                ("C", (copies[record_paths[0]], record_paths[0]))
                if kind == "A" and record_paths[0] in copies else (kind, record_paths)
                for kind, record_paths in proven
            ]
    return tuple(proven)
