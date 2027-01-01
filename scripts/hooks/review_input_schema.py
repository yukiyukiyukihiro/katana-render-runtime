from __future__ import annotations

from typing import cast
from local_review_state import ReviewError


def json_object(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise ReviewError(f"invalid {label} object")
    return cast("dict[str, object]", value)


def input_issue_numbers(inputs: dict[str, object]) -> list[int]:
    issues = inputs.get("issues")
    if not isinstance(issues, list) or not issues:
        raise ReviewError("retained input has no Issue identity")
    numbers: list[int] = []
    for issue in issues:
        number: object = issue.get("number") if isinstance(issue, dict) else None
        if type(number) is not int or number < 1:
            raise ReviewError("retained input has invalid Issue identities")
        numbers.append(number)
    return numbers
