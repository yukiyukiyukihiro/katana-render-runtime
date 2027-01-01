from __future__ import annotations

import os
from pathlib import Path
import verify_html_performance_evidence as gate

from producer_plan_types import CapacityBinding


def _guarded_environment(root: Path, arm: str, binding: CapacityBinding) -> tuple[Path, dict[str, str], list[str]]:
    import cargo_capacity_guard as capacity

    gate.require(arm in {"baseline", "candidate"}, "measurement arm differs")
    target = root / "target"
    gate.require(target.resolve() == target and not target.is_symlink(), "canonical capacity target required")
    environment = dict(os.environ)
    environment["CARGO_TARGET_DIR"] = str(target)
    references = capacity.collect_protected_references(list(binding.references), environment.get("CARGO_CAPACITY_PROTECTED_REFS"))
    for protected_reference in references:
        path = Path(protected_reference)
        gate.require(path.is_file() and not path.is_symlink() and path.resolve() == path,
                     "protected reference must be a canonical regular file")
    factor = environment.get("CARGO_CAPACITY_FACTOR")
    if factor is not None:
        try:
            gate.require(float(factor) == 2, "capacity environment factor differs")
        except ValueError as error:
            raise ValueError("capacity environment factor differs") from error
    return target, environment, references
