from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path
from verify_push_issue import ContractViolation
from push_worktree_git import (
    _cached_checkout_attributes,
    _checkout_configuration,
    _core_symlinks_disabled,
    _git_bytes,
    _git_head,
    _index_eol_classifications,
    _supports_worktree_executable_mode,
)
from push_worktree_crlf import _is_builtin_crlf_materialization


def _assert_checkout_matches_head(repository: Path, reviewed_head: str) -> None:
    tree_records = _git_bytes(
        repository, "ls-tree", "-r", "-z", "--full-tree", reviewed_head
    ).split(b"\0")
    tree: dict[str, tuple[str, str]] = {}
    for record in tree_records:
        if not record:
            continue
        metadata, raw_name = record.split(b"\t", 1)
        mode, object_type, object_id = metadata.decode("ascii").split()
        name = os.fsdecode(raw_name)
        if object_type == "commit":
            raise ContractViolation(f"submoduleは品質確認できません: {name}")
        tree[name] = (mode, object_id)

    index_records = _git_bytes(repository, "ls-files", "--stage", "-z").split(b"\0")
    index: dict[str, tuple[str, str]] = {}
    for record in index_records:
        if not record:
            continue
        metadata, raw_name = record.split(b"\t", 1)
        mode, object_id, stage = metadata.decode("ascii").split()
        name = os.fsdecode(raw_name)
        if stage != "0":
            raise ContractViolation("unmerged index cannot be pushed")
        index[name] = (mode, object_id)

    for option in ("-v", "-f"):
        flags = _git_bytes(repository, "ls-files", option, "-z").split(b"\0")
        if any(record and not record.startswith(b"H ") for record in flags):
            raise ContractViolation("git index flagがHEADと一致しません")

    if index != tree:
        raise ContractViolation("git indexがHEADと一致しません")

    untracked = _git_bytes(
        repository, "ls-files", "--others", "--exclude-standard", "-z"
    ).split(b"\0")
    if any(untracked):
        raise ContractViolation("未追跡ファイルが品質確認対象に含まれます")

    compare_executable_mode = _supports_worktree_executable_mode(repository)
    tracked_contents: dict[str, bytes] = {}
    for name, (expected_mode, _object_id) in tree.items():
        path = repository / name
        try:
            actual_mode = path.lstat().st_mode
        except (FileNotFoundError, NotADirectoryError) as error:
            raise ContractViolation(f"HEADと一致しません: {name}") from error

        if expected_mode == "120000":
            if stat.S_ISLNK(actual_mode):
                actual_bytes = os.fsencode(os.readlink(path))
            elif stat.S_ISREG(actual_mode) and _core_symlinks_disabled(repository):
                # symlink無効checkoutはリンク先文字列を通常ファイルへ展開するため、HEAD blobとの完全一致で検証する。
                actual_bytes = path.read_bytes()
            else:
                raise ContractViolation(f"HEADと一致しません: {name}")
        elif expected_mode in ("100644", "100755"):
            if not stat.S_ISREG(actual_mode):
                raise ContractViolation(f"HEADと一致しません: {name}")
            executable = bool(actual_mode & 0o111)
            if compare_executable_mode and executable != (expected_mode == "100755"):
                raise ContractViolation(f"HEADと一致しません: {name}")
            actual_bytes = path.read_bytes()
        else:
            raise ContractViolation(f"HEADのentry modeを確認できません: {name}")

        tracked_contents[name] = actual_bytes

    object_ids = sorted({object_id for _mode, object_id in tree.values()})
    if object_ids:
        batch = subprocess.run(
            ["git", "--no-replace-objects", "cat-file", "--batch"],
            cwd=repository,
            check=True,
            capture_output=True,
            input=("\n".join(object_ids) + "\n").encode("ascii"),
        ).stdout
        offset = 0
        committed_blobs: dict[str, bytes] = {}
        for expected_id in object_ids:
            newline = batch.find(b"\n", offset)
            if newline < 0:
                raise ContractViolation("HEAD blobを読み取れません")
            object_id, object_type, size_text = batch[offset:newline].decode("ascii").split()
            if object_id != expected_id or object_type != "blob":
                raise ContractViolation("HEAD blobを読み取れません")
            size = int(size_text)
            start = newline + 1
            end = start + size
            if end >= len(batch) or batch[end:end + 1] != b"\n":
                raise ContractViolation("HEAD blobを読み取れません")
            committed_blobs[object_id] = batch[start:end]
            offset = end + 1

        mismatched = {
            name: (mode, committed_blobs[object_id], tracked_contents[name])
            for name, (mode, object_id) in tree.items()
            if tracked_contents[name] != committed_blobs[object_id]
        }
        if mismatched:
            names = sorted(mismatched)
            configuration = _checkout_configuration(repository)
            attributes = _cached_checkout_attributes(repository, names)
            index_eol = _index_eol_classifications(repository)
            for name, (mode, committed, actual) in mismatched.items():
                if not _is_builtin_crlf_materialization(
                    committed,
                    actual,
                    attributes[name] if mode in ("100644", "100755") else {},
                    configuration,
                    index_eol.get(name),
                ):
                    raise ContractViolation(f"HEADと一致しません: {name}")

    current_head = _git_head(repository)
    if current_head != reviewed_head:
        raise ContractViolation(
            "品質確認中にcheckout HEADが変わりました: "
            f"{reviewed_head} -> {current_head}"
        )
