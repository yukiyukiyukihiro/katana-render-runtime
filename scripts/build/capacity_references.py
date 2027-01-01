from __future__ import annotations

import json
import os
from pathlib import Path

from capacity_values import _array


def collect_protected_references(cli_refs: object, environment_value: str | None,
                                 *, allow_empty_environment: bool = False) -> list[str]:
    """Validate and combine every declared Cargo consumer reference."""
    if cli_refs is None:
        cli_refs = []
    if not isinstance(cli_refs, list):
        raise RuntimeError("--protected-ref values must be a list of absolute paths")

    sources = [("--protected-ref", _array(cli_refs, "--protected-ref values"))]
    if environment_value is not None:
        try:
            environment_refs: object = json.loads(environment_value)
        except json.JSONDecodeError as error:
            raise RuntimeError(
                "CARGO_CAPACITY_PROTECTED_REFS must be a JSON list of absolute paths"
            ) from error
        if not isinstance(environment_refs, list) or (not environment_refs and not allow_empty_environment):
            raise RuntimeError("CARGO_CAPACITY_PROTECTED_REFS must be a JSON list of absolute paths")
        sources.append(("CARGO_CAPACITY_PROTECTED_REFS", _array(environment_refs, "protected references")))

    validated = []
    for source_name, references in sources:
        for reference in references:
            if not isinstance(reference, (str, os.PathLike)):
                raise RuntimeError(f"{source_name} values must be absolute paths")
            value = os.fspath(reference)
            if not isinstance(value, str) or not Path(value).is_absolute():
                raise RuntimeError(f"{source_name} values must be absolute paths")
            validated.append(value)
    return list(dict.fromkeys(validated))
