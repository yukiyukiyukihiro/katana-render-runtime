from __future__ import annotations

from collections.abc import Sequence
from typing import IO
from push_contract_types import ContractViolation, _SHA_PATTERN, _ZERO_SHA


def _read_push_input(stream: IO[str]) -> str:
    if stream.isatty():
        return ""
    return stream.read()


def parse_push_updates(raw: str) -> tuple[tuple[str, str, str, str], ...]:
    updates: list[tuple[str, str, str, str]] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        fields = line.split()
        if len(fields) != 4:
            raise ContractViolation(f"pre-push updateの形式が不正です: {line!r}")
        local_ref, local_sha, remote_ref, remote_sha = fields
        if not _is_local_ref(local_ref):
            raise ContractViolation(f"pre-push local refの形式が不正です: {local_ref!r}")
        if not _is_remote_ref(remote_ref):
            raise ContractViolation(
                f"pre-push refの形式が不正です: {local_ref!r} -> {remote_ref!r}"
            )
        if not _SHA_PATTERN.fullmatch(local_sha) or not _SHA_PATTERN.fullmatch(
            remote_sha
        ):
            raise ContractViolation(
                f"pre-push SHAの形式が不正です: {local_sha!r} -> {remote_sha!r}"
            )
        updates.append((local_ref, local_sha, remote_ref, remote_sha))
    return tuple(updates)


def _is_remote_ref(reference: str) -> bool:
    """Accept a branch or tag ref using Git's refname safety constraints."""
    if not (reference.startswith("refs/heads/") or reference.startswith("refs/tags/")):
        return False
    suffix = reference.removeprefix("refs/heads/")
    if suffix == reference:
        suffix = reference.removeprefix("refs/tags/")
    if not suffix or suffix.startswith("/") or suffix.endswith("/"):
        return False
    if "//" in suffix or ".." in suffix or "@{" in suffix or suffix.endswith("."):
        return False
    forbidden = set(" ~^:?*[")
    if any(character.isspace() or ord(character) < 32 or character in forbidden for character in suffix):
        return False
    if "\\" in suffix:
        return False
    return all(
        component not in {"", ".", ".."}
        and not component.startswith(".")
        and not component.endswith(".lock")
        for component in suffix.split("/")
    )


def _is_local_ref(reference: str) -> bool:
    if reference == "(delete)":
        return True
    if any(character.isspace() for character in reference):
        return False
    return (
        _SHA_PATTERN.fullmatch(reference) is not None
        or _is_remote_ref(reference)
        or reference == "HEAD"
        or "~" in reference
        or "^" in reference
    )


def pushed_branch_updates(
    updates: Sequence[tuple[str, str, str, str]],
    *,
    default_branch: str,
) -> tuple[tuple[str, str], ...]:
    targets: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for _local_ref, local_sha, remote_ref, _remote_sha in updates:
        if local_sha == _ZERO_SHA:
            continue
        if not remote_ref.startswith("refs/heads/"):
            continue
        branch = remote_ref.removeprefix("refs/heads/")
        if not branch or branch == default_branch:
            continue
        key = (branch, local_sha)
        if key not in seen:
            targets.append(key)
            seen.add(key)
    return tuple(targets)
