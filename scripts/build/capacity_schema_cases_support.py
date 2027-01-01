from __future__ import annotations
import cargo_capacity_guard_state as state_schema


def _reference(value: dict[str, object]) -> dict[str, object]:
    return state_schema._object(value["reference"], "reference")
