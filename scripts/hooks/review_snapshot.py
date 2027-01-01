from __future__ import annotations
import review_command_io

import hashlib
import os
from pathlib import Path
import stat
from typing import Any
from review_command_io import ReviewError


def file_record(root: Path, name: str) -> dict[str, Any]:
    path = root / name
    try:
        mode = path.lstat().st_mode
    except (FileNotFoundError, NotADirectoryError):
        return {"kind": "deleted"}
    if stat.S_ISLNK(mode):
        content = os.fsencode(os.readlink(path))
        kind = "symlink"
    elif stat.S_ISREG(mode):
        content = path.read_bytes()
        kind = "file"
    elif stat.S_ISDIR(mode):
        return {"kind": "deleted"}
    else:
        raise ReviewError(f"unsupported source entry: {name}")
    return {"kind": kind, "executable": bool(mode & stat.S_IXUSR),
            "sha256": hashlib.sha256(content).hexdigest()}


def ensure_normal_index_flags(root: Path) -> None:
    for option in ("-v", "-f"):
        records = review_command_io.command(["git", "ls-files", option, "-z"], root).split("\0")
        for record in records:
            if record and not record.startswith("H "):
                marker = record[0] if record else "?"
                raise ReviewError(f"git index has unsupported {option} marker: {marker!r}")


def source_snapshot(root: Path, base: str) -> dict[str, Any]:
    base_sha = review_command_io.command(["git", "rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}"], root).strip()
    head_sha = review_command_io.command(["git", "rev-parse", "--verify", "HEAD^{commit}"], root).strip()
    ensure_normal_index_flags(root)
    names = review_command_io.command(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], root)
    baseline = review_command_io.command(["git", "ls-tree", "-r", "--name-only", "-z", base_sha], root)
    base_names = set(baseline.split("\0")) - {""}
    cached_diff_base_names = set(review_command_io.command(
        ["git", "diff", "--cached", "--no-renames", "--name-only", "-z", base_sha, "--"], root
    ).split("\0")) - {""}
    head_diff_base_names = set(review_command_io.command(
        ["git", "diff", "--no-renames", "--name-only", "-z", base_sha, head_sha, "--"], root
    ).split("\0")) - {""}
    working_diff_base_names = set(review_command_io.command(
        ["git", "diff", "--no-renames", "--name-only", "-z", base_sha, "--"], root
    ).split("\0")) - {""}
    untracked_names = set(review_command_io.command(
        ["git", "ls-files", "--others", "--exclude-standard", "-z"], root
    ).split("\0")) - {""}
    index = review_command_io.command(["git", "ls-files", "--stage", "-z"], root)
    head_tree = review_command_io.command(["git", "ls-tree", "-r", "-z", head_sha], root)
    head_entries = {entry.split("\t", 1)[1]: entry.split("\t", 1)[0]
                    for entry in head_tree.split("\0") if entry}
    entries = [entry for entry in index.split("\0") if entry]
    if any(entry.split("\t", 1)[0].split()[-1] != "0" for entry in entries):
        raise ReviewError("unmerged index cannot be reviewed")
    submodule_paths = {
        entry.split("\t", 1)[1]
        for entry in entries
        if entry.split("\t", 1)[0].split()[0] == "160000"
    }
    submodule_paths.update(
        name for name, entry in head_entries.items() if entry.split()[0] == "160000"
    )
    if submodule_paths:
        raise ReviewError(f"submodule entries cannot be reviewed: {', '.join(sorted(submodule_paths))}")
    paths = set(names.split("\0")) | set(baseline.split("\0")) | set(head_entries)
    files = {name: file_record(root, name) for name in sorted(paths - {""})}
    working_paths = working_diff_base_names | cached_diff_base_names | head_diff_base_names | untracked_names
    working_blobs = {name: working_entry(root, name) for name in sorted(working_paths)}
    candidate_paths = cached_diff_base_names | head_diff_base_names
    omitted_working_paths = (sorted(working_diff_base_names - candidate_paths)
                             if candidate_paths or head_sha != base_sha else [])
    return {"base_sha": base_sha, "files": files,
            "new_tracked_paths": sorted((cached_diff_base_names | head_diff_base_names) - base_names),
            "index_overrides": staged_overrides(root, entries, base_sha, head_sha),
            "head_overrides": head_overrides(root, base_sha, head_sha, head_entries),
            "working_blobs": working_blobs,
            "omitted_working_paths": omitted_working_paths}


def staged_overrides(root: Path, entries: list[str], base_sha: str, head_sha: str) -> list[str]:
    overrides = []
    staged = review_command_io.command(["git", "diff", "--cached", "--no-renames", "--name-only", "-z", base_sha, "--"], root)
    head = review_command_io.command(["git", "diff", "--no-renames", "--name-only", "-z", base_sha, head_sha, "--"], root)
    candidates = (set(staged.split("\0")) | set(head.split("\0"))) - {""}
    indexed = {entry.split("\t", 1)[1]: entry for entry in entries}
    for name in sorted(candidates):
        entry = indexed.get(name)
        current = working_entry(root, name)
        indexed_value = None if entry is None else entry.split("\t", 1)[0].rsplit(" ", 1)[0]
        if indexed_value != current:
            overrides.append(entry if entry is not None else f"deleted\t{name}")
    return sorted(overrides)


def head_overrides(root: Path, base_sha: str, head_sha: str, entries: dict[str, str]) -> list[str]:
    changed = review_command_io.command(["git", "diff", "--no-renames", "--name-only", "-z", base_sha, head_sha, "--"], root)
    overrides = []
    for name in sorted(set(changed.split("\0")) - {""}):
        entry = entries.get(name)
        fields = None if entry is None else entry.split()
        value = None if fields is None else f"{fields[0]} {fields[2]}"
        if value != working_entry(root, name):
            overrides.append(f"deleted\t{name}" if value is None else f"{value}\t{name}")
    return overrides


def working_entry(root: Path, name: str) -> str | None:
    path = root / name
    try:
        mode = path.lstat().st_mode
    except (FileNotFoundError, NotADirectoryError):
        return None
    if stat.S_ISLNK(mode):
        content = os.fsencode(os.readlink(path))
        file_mode = "120000"
    elif stat.S_ISREG(mode):
        file_mode = "100755" if mode & stat.S_IXUSR else "100644"
        blob = review_command_io.command(["git", "hash-object", f"--path={name}", "--", name], root).strip()
        return f"{file_mode} {blob}"
    elif stat.S_ISDIR(mode):
        return None
    else:
        raise ReviewError(f"unsupported source entry: {name}")
    blob = review_command_io.command(["git", "hash-object", "--stdin", "--no-filters"], root,
                   input_bytes=content).strip()
    return f"{file_mode} {blob}"
