from __future__ import annotations

from push_contract_types import ContractViolation, _NAME_STATUS_PATTERN


def parse_name_status_paths(raw: str) -> list[str]:
    """Collect every changed path from `git diff --name-status -z` output."""
    return [
        path
        for _status, record_paths in _parse_name_status_records(raw)
        for path in record_paths
    ]


def _parse_name_status_records(raw: str) -> list[tuple[str, tuple[str, ...]]]:
    """Parse complete name-status records while retaining rename endpoints."""
    if not raw:
        return []
    if not raw.endswith("\0"):
        raise ContractViolation("git diff --name-status -z outputが途中で切れています")
    fields = raw.split("\0")[:-1]
    records: list[tuple[str, tuple[str, ...]]] = []
    index = 0
    while index < len(fields):
        status = fields[index]
        index += 1
        match = _NAME_STATUS_PATTERN.fullmatch(status)
        if match is None:
            raise ContractViolation(f"git diff statusが不正です: {status!r}")
        kind = match.group("kind")
        score = match.group("score")
        if kind in {"R", "C"}:
            if score is None or int(score) > 100:
                raise ContractViolation(
                    f"git diff {kind} statusのrename/copy scoreが不正です"
                )
            required_paths = 2
        else:
            if score is not None:
                raise ContractViolation(f"git diff {kind} statusに不要なscoreがあります")
            required_paths = 1
        if len(fields) - index < required_paths:
            raise ContractViolation("git diff --name-status -z recordが途中で切れています")
        record_paths = fields[index : index + required_paths]
        index += required_paths
        if any(not path for path in record_paths):
            raise ContractViolation("git diff --name-status -z pathが空です")
        records.append((kind, tuple(record_paths)))
    return records
