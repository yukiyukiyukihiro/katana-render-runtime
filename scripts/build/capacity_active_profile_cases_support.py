from __future__ import annotations
import json
from pathlib import Path
from cargo_capacity_guard import JsonObject, _object
from cargo_capacity_guard_active_profile_fixtures import (
    cargo_env, real_cargo,
)


def protected_host_metadata(root: Path, target: Path) -> tuple[list[Path], JsonObject]:
    refs = [target / "debug/mathjax_consumer_facts"]
    frozen = root / "frozen"
    frozen.mkdir()
    for index in range(39):
        path = frozen / str(index)
        path.write_bytes(f"consumer {index}".encode())
        refs.append(path)
    metadata = _object(json.loads(real_cargo(root, ["metadata", "--offline", "--locked", "--all-features",
                                                   "--format-version", "1"], cargo_env(target))), "native host fixture")
    return refs, metadata
