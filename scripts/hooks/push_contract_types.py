from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass


class ContractViolation(RuntimeError):
    pass


@dataclass(frozen=True)
class Issue:
    number: int
    state: str
    body: str
    url: str
    updated_at: str = ""


IssueLoader = Callable[[int], "Issue | None"]


TreeEntries = dict[str, tuple[str, str, str]]


PathEdgeRecords = tuple[tuple[str, tuple[str, ...]], ...]


_MAX_PROVENANCE_BLOB_BYTES = 100 * 1024 * 1024


_ISSUE_URL_TERMINATOR = r"(?=$|[\s)\]}>.,!?;:'\"])"


_FULL_ISSUE_PATTERN = re.compile(
    r"https://github\.com/(?P<owner>[^/\s]+)/(?P<repo>[^/\s]+)/issues/(?P<number>[1-9]\d*)"
    + _ISSUE_URL_TERMINATOR,
    re.IGNORECASE,
)


_SHORT_ISSUE_PATTERN = re.compile(r"(?<![\w/])#(?P<number>[1-9]\d*)\b")


_REFS_ISSUE_PATTERN = re.compile(
    r"\brefs\b(?:[ \t]*:[ \t]*|[ \t]+)[\[(\'\"]?(?P<reference>#[1-9]\d*\b|https://github\.com/[^/\s]+/[^/\s]+/issues/[1-9]\d*"
    + _ISSUE_URL_TERMINATOR
    + r")",
    re.IGNORECASE,
)


_CLOSING_ISSUE_REFERENCE_PATTERN = re.compile(
    r"\b(?:close(?:s|d)?|fix(?:es|ed)?|resolve(?:s|d)?)\b"
    r"(?:[ \t]*:[ \t]*|[ \t]+)"
    r"(?P<reference>#[1-9]\d*\b|https://github\.com/[^/\s]+/[^/\s]+/issues/[1-9]\d*"
    + _ISSUE_URL_TERMINATOR
    + r")",
    re.IGNORECASE,
)


_ZERO_SHA = "0" * 40


_SHA_PATTERN = re.compile(r"^[0-9a-fA-F]{40}$")


_REPOSITORY_PATTERN = re.compile(r"^[^/\s]+/[^/\s]+$")


_RELEASE_BRANCH_PATTERN = re.compile(r"release/v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z")


_NAME_STATUS_PATTERN = re.compile(r"^(?P<kind>[ACDMRTUXB])(?P<score>\d{1,3})?$")


def _require_sha(value: object, label: str) -> str:
    if not isinstance(value, str) or _SHA_PATTERN.fullmatch(value) is None:
        raise ContractViolation(f"{label}は40文字のSHAである必要があります")
    return value.lower()


def is_release_branch(branch: str) -> bool:
    """完全なリリースIssue集合を許可するbranchか判定する。"""
    return _RELEASE_BRANCH_PATTERN.fullmatch(branch) is not None


def _require_repository_name(value: str) -> str:
    if _REPOSITORY_PATTERN.fullmatch(value) is None:
        raise ContractViolation(f"repositoryの形式が不正です: {value!r}")
    return value
