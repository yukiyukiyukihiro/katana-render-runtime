from __future__ import annotations

from collections.abc import Sequence
from pathlib import PurePosixPath
from push_contract_types import ContractViolation


_MANIFEST_NAMES = {
    "Cargo.toml",
    "package.json",
    "pyproject.toml",
    "go.mod",
    "Gemfile",
}


_LOCKFILE_NAMES = {
    "Cargo.lock",
    "bun.lock",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "poetry.lock",
    "go.sum",
    "Gemfile.lock",
}


_LOCKFILE_ORIGIN_MANIFESTS = {
    "Cargo.lock": "Cargo.toml",
    "bun.lock": "package.json",
    "package-lock.json": "package.json",
    "pnpm-lock.yaml": "package.json",
    "yarn.lock": "package.json",
    "poetry.lock": "pyproject.toml",
    "go.sum": "go.mod",
    "Gemfile.lock": "Gemfile",
}


_MANIFEST_TOKEN_DELIMITERS = frozenset({","})


_EVIDENCE_FIELDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("上流公開版", ("上流公開版", "Upstream release")),
    ("API移行", ("API移行", "API migration")),
    (
        "依存manifest",
        ("依存manifest", "Dependency manifest", "Dependency manifests"),
    ),
    ("lockfile", ("lockfile", "Lockfiles")),
    ("検証証跡", ("検証証跡", "Verification")),
)


_NON_PATH_EVIDENCE_FIELDS = frozenset({"上流公開版", "API移行", "検証証跡"})


_REQUIRED_EVIDENCE_PLACEHOLDER_VALUES = frozenset({"", "-", "todo", "tbd"})


_NON_PATH_PLACEHOLDER_EVIDENCE_VALUES = frozenset(
    {
        "n/a",
        "na",
        "n.a.",
        "none",
        "null",
        "nil",
        "not applicable",
        "not available",
        "未定",
        "該当なし",
    }
)


def _path_tokens(value: str) -> tuple[str, ...]:
    """Parse exact path tokens with optional backtick quoting."""
    tokens: list[str] = []
    index = 0
    value_length = len(value)
    while index < value_length:
        while index < value_length and (
            value[index].isspace() or value[index] in _MANIFEST_TOKEN_DELIMITERS
        ):
            index += 1
        if index == value_length:
            break
        if value[index] == "`":
            closing = value.find("`", index + 1)
            if closing < 0:
                raise ContractViolation("依存manifest欄のquoted tokenが閉じていません")
            token = value[index + 1 : closing]
            if not token:
                raise ContractViolation("依存manifest欄のquoted tokenが空です")
            index = closing + 1
            if index < value_length and not (
                value[index].isspace() or value[index] in _MANIFEST_TOKEN_DELIMITERS
            ):
                raise ContractViolation("依存manifest欄のquoted token隣接が不正です")
        else:
            start = index
            while index < value_length and not (
                value[index].isspace()
                or value[index] in _MANIFEST_TOKEN_DELIMITERS
                or value[index] == "`"
            ):
                index += 1
            token = value[start:index]
            if index < value_length and value[index] == "`":
                raise ContractViolation("依存manifest欄のtoken隣接が不正です")
        tokens.append(token)
    return tuple(tokens)


def dependency_contract_paths(paths: Sequence[str]) -> tuple[list[str], list[str]]:
    manifests: set[str] = set()
    lockfiles: set[str] = set()
    for raw_path in paths:
        path = PurePosixPath(raw_path)
        if path.name in _MANIFEST_NAMES:
            manifests.add(raw_path)
        if path.name in _LOCKFILE_NAMES:
            lockfiles.add(raw_path)
    return sorted(manifests), sorted(lockfiles)
