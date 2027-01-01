from __future__ import annotations

import os
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path
from push_contract_types import ContractViolation, TreeEntries
from push_path_status import _parse_name_status_records


def _native_copy_sources(
    sources: TreeEntries, candidates: TreeEntries, blob_loader: Callable[[str], bytes]
) -> dict[str, str]:
    """未証明の追加だけに既存Gitのcopy判定を適用し、object DBを本repoから隔離する。"""
    environment = {
        name: value for name, value in os.environ.items() if not name.startswith("GIT_")
    }
    environment.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull})
    with tempfile.TemporaryDirectory(prefix="krr-provenance-") as directory:
        object_db = Path(directory) / "objects.git"

        def git(*arguments: str, data: bytes = b"") -> bytes:
            result = subprocess.run(
                ["git", "--git-dir", str(object_db), "-c", f"core.attributesFile={os.devnull}", *arguments], input=data,
                cwd=directory, env=environment, capture_output=True, check=False,
            )
            if result.returncode != 0:
                raise ContractViolation("closed Issue provenanceの隔離Git copy判定に失敗しました")
            return result.stdout

        git("init", "--bare", "--template=", str(object_db))
        for sha in sorted({entry[2] for entry in [*sources.values(), *candidates.values()]}):
            actual_sha = git("hash-object", "-w", "--stdin", data=blob_loader(sha)).decode().strip()
            if actual_sha != sha:
                raise ContractViolation("closed Issue provenanceの隔離blob SHAが一致しません")

        def tree(entries: TreeEntries) -> str:
            directories: dict[str, dict[str, tuple[str, str, str]]] = {"": {}}
            for path, entry in entries.items():
                parts = path.split("/")
                parent = ""
                for component in parts[:-1]:
                    child = f"{parent}/{component}" if parent else component
                    directories.setdefault(child, {})
                    parent = child
                directories[parent][parts[-1]] = entry
            for directory_name in sorted(directories, key=lambda name: name.count("/") + bool(name), reverse=True):
                records = b"".join(
                    f"{mode} {entry_type} {sha}\t{name}\0".encode()
                    for name, (entry_type, mode, sha) in sorted(directories[directory_name].items())
                )
                tree_sha = git("mktree", "-z", data=records).decode().strip()
                if not directory_name:
                    return tree_sha
                parent, _, name = directory_name.rpartition("/")
                if name in directories[parent]:
                    raise ContractViolation("closed Issue provenanceの隔離tree pathが衝突しています")
                directories[parent][name] = ("tree", "040000", tree_sha)
            raise ContractViolation("closed Issue provenanceの隔離treeを作成できません")

        before = tree(sources)
        after = tree({**sources, **candidates})
        records = _parse_name_status_records(git(
            "diff", "--no-ext-diff", "--no-textconv", "--name-status", "-z",
            "--find-renames", "--find-copies", "--find-copies-harder", before, after,
        ).decode())
        return {
            paths[1]: paths[0] for kind, paths in records
            if kind == "C" and paths[0] in sources and paths[1] in candidates
        }
