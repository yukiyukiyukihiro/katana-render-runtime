from __future__ import annotations

import re
from push_contract_types import ContractViolation, _CLOSING_ISSUE_REFERENCE_PATTERN, _FULL_ISSUE_PATTERN, _SHORT_ISSUE_PATTERN


def issue_numbers(message: str, repository: str) -> set[int]:
    """Return same-repository Issues named by explicit ``Refs`` clauses only."""

    expected_repository = repository.casefold()
    numbers: set[int] = set()
    for line in message.splitlines():
        clause = re.search(r"\brefs\b(?:[ \t]*:[ \t]*|[ \t]+)(?P<references>.+)$", line, re.IGNORECASE)
        if clause is None:
            continue
        references = clause.group("references")
        numbers.update(int(match.group("number")) for match in _SHORT_ISSUE_PATTERN.finditer(references))
        for match in _FULL_ISSUE_PATTERN.finditer(references):
            if f"{match.group('owner')}/{match.group('repo')}".casefold() == expected_repository:
                numbers.add(int(match.group("number")))
    return numbers


def closing_issue_numbers(body: str, repository: str) -> set[int]:
    """Return same-repository Issues referenced with a GitHub closing keyword."""

    if not isinstance(body, str):
        raise ContractViolation("PR本文の形式が不正です")
    expected_repository = repository.casefold()
    numbers: set[int] = set()
    for clause in _CLOSING_ISSUE_REFERENCE_PATTERN.finditer(body):
        reference = clause.group("reference")
        if reference.startswith("#"):
            numbers.add(int(reference[1:]))
            continue
        match = _FULL_ISSUE_PATTERN.fullmatch(reference)
        if match is not None and f"{match.group('owner')}/{match.group('repo')}".casefold() == expected_repository:
            numbers.add(int(match.group("number")))
    return numbers


def parse_commit_messages(raw: str) -> list[str]:
    """Keep one `git log -z` record per commit, including empty messages."""
    if not raw:
        return []
    if not raw.endswith("\0"):
        raise ContractViolation("git log -z outputが途中で切れています")
    return raw.split("\0")[:-1]
