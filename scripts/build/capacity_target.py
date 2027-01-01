from __future__ import annotations
import capacity_swiftpm

import json
import os
import subprocess
from pathlib import Path

from capacity_build_profile import workspace_incremental_prefixes
from capacity_incremental import runtime_incremental_prefixes
from capacity_policy import JsonObject
from capacity_values import _object, _text


def resolve_target(root: Path, value: str | None = None, incremental_prefixes: list[str] | None = None,
                   inactive_prefixes: list[str] | None = None, build_metadata: JsonObject | None = None,
                   metadata_timeout: float | None = None) -> Path:
    env_target = os.environ.get("CARGO_TARGET_DIR")
    if value is None and env_target is not None and not Path(env_target).is_absolute():
        raise RuntimeError("CARGO_TARGET_DIR must be absolute")
    configured = value or env_target
    if configured is None:
        manifest = root / "Cargo.toml"
        if metadata_timeout is not None:
            try:
                metadata = subprocess.run(["cargo", "metadata", "--no-deps", "--format-version", "1", "--manifest-path", str(manifest)], cwd=root, text=True, capture_output=True, timeout=metadata_timeout, check=False)
            except subprocess.TimeoutExpired as error:
                raise RuntimeError("native target metadata deadline exceeded") from error
        else:
            metadata = subprocess.run(["cargo", "metadata", "--no-deps", "--format-version", "1", "--manifest-path", str(manifest)], cwd=root, text=True, capture_output=True, check=False)
        if metadata.returncode != 0:
            raise RuntimeError("cargo metadata failed while resolving target")
        try:
            metadata_value = _object(json.loads(metadata.stdout), "cargo metadata")
            configured = _text(metadata_value["target_directory"], "cargo target directory")
        except (KeyError, json.JSONDecodeError) as exc:
            raise RuntimeError("cargo metadata returned no target directory") from exc
    raw = Path(configured)
    target = raw if raw.is_absolute() else root / raw
    root_real = root.resolve()
    # The target itself is checked before resolution; ancestor links are
    # covered by the resolved containment check below (a link escaping the
    # repository can never produce an in-repository resolved target).
    if target.is_symlink():
        raise RuntimeError(f"refusing symlink target component: {target}")
    lexical = Path(os.path.abspath(str(target)))
    try:
        relative_lexical = lexical.relative_to(root_real)
    except ValueError:
        relative_lexical = None
    if relative_lexical is not None:
        cursor = root_real
        for part in relative_lexical.parts:
            cursor /= part
            if cursor.is_symlink():
                raise RuntimeError(f"refusing symlink target component: {cursor}")
    if target == root_real:
        raise RuntimeError("target must be a child of repository root")
    if target.exists():
        for child in target.rglob("*"):
            if child.is_symlink() and capacity_swiftpm._swiftpm_release_alias_stat(child, target) is None:
                raise RuntimeError(f"refusing symlink inside target: {child}")
    target = target.resolve()
    try:
        target.relative_to(root_real)
    except ValueError as exc:
        raise RuntimeError(f"target escapes repository: {target}") from exc
    manifest = root_real / "Cargo.toml"
    if manifest.exists():
        if metadata_timeout is not None:
            try:
                metadata = subprocess.run(
                    ["cargo", "metadata", "--no-deps", "--format-version", "1", "--manifest-path", str(manifest)],
                    cwd=root_real, text=True, capture_output=True, timeout=metadata_timeout, check=False,
                )
            except subprocess.TimeoutExpired as error:
                raise RuntimeError("native validation metadata deadline exceeded") from error
        else:
            metadata = subprocess.run(
                ["cargo", "metadata", "--no-deps", "--format-version", "1", "--manifest-path", str(manifest)],
                cwd=root_real, text=True, capture_output=True, check=False,
            )
        if metadata.returncode != 0:
            raise RuntimeError("cargo metadata failed while validating target")
        metadata_value = _object(json.loads(metadata.stdout), "cargo metadata")
        if build_metadata is not None:
            build_metadata.update(metadata_value)
        expected = Path(_text(metadata_value["target_directory"], "cargo target directory")).resolve()
        if expected != target:
            raise RuntimeError(f"target differs from cargo metadata: {target} != {expected}")
        if incremental_prefixes is not None:
            incremental_prefixes.extend(runtime_incremental_prefixes(root_real, metadata_value))
        if inactive_prefixes is not None:
            inactive_prefixes.extend(workspace_incremental_prefixes(root_real, metadata_value))
    return target
