from __future__ import annotations
import capacity_incremental

import os
import shutil
from pathlib import Path
from collections.abc import Mapping
from cargo_capacity_guard_lock import (is_successful_build, retained_profile_paths)

from capacity_cleanup_policy import _cargo_configuration
from capacity_incremental import _incremental_names
from capacity_values import _array, _object, _text


def validate_build_selection(root: Path, environment: Mapping[str, str] | None = None) -> None:
    environment = os.environ if environment is None else environment
    if "CARGO_BUILD_TARGET" in environment:
        raise RuntimeError("retained build profile does not support environment target selection")
    for path in capacity_incremental.cargo_configuration_paths(root, environment):
        try:
            config = _cargo_configuration(path)
        except (ImportError, OSError, ValueError) as exc:
            raise RuntimeError("Cargo target selection cannot be verified") from exc
        build = config.get("build", {})
        unstable = config.get("unstable", {})
        if not isinstance(unstable, dict) or unstable:
            raise RuntimeError("retained build profile does not support unstable Cargo configuration")
        if not isinstance(build, dict) or "include" in config or "target" in build:
            raise RuntimeError("retained build profile does not support configured or unknown target selection")


def validate_build_profile(profile: str, command: list[str]) -> None:
    if not is_successful_build(command) or Path(command[0]).name not in {"cargo", "rtk"}:
        raise RuntimeError("retained build profile requires direct Cargo build in the guard environment")
    if any(part.startswith("+") or (part.startswith("-") and not part.startswith("--")
                                    and "Z" in part[1:]) for part in command):
        raise RuntimeError("retained build profile does not support child toolchain or unstable options")
    if any(part in {"--profile", "--target", "--target-dir", "--config", "--manifest-path", "-C"}
           or part.startswith(("--profile=", "--target=", "--target-dir=", "--config=", "--manifest-path=", "-C="))
           or (part.startswith("-") and not part.startswith("--")
               and len(part) > 2 and ("r" in part[1:] or part.startswith("-C"))) for part in command):
        raise RuntimeError("retained build profile does not support child profile/directory/config overrides")
    release = "--release" in command or "-r" in command
    if release != (profile == "release"):
        raise RuntimeError("retained build profile differs from child Cargo build")


def validate_build_executable(root: Path, command: list[str],
                              environment: Mapping[str, str] | None = None) -> None:
    index = 0 if Path(command[0]).name == "cargo" else (2 if command[1] == "proxy" else 1)
    search_path = os.pathsep.join(str(Path(part) if Path(part).is_absolute() else root / part)
                                  for part in (os.get_exec_path() if environment is None else os.get_exec_path(environment)))
    token = command[index]
    has_directory = os.sep in token or (os.altsep is not None and os.altsep in token)
    if Path(token).is_absolute():
        value = str(Path(token))
    elif has_directory:
        value = str(root / token)
    else:
        value = token
    expected = shutil.which("cargo", path=search_path)
    actual = shutil.which(value, path=search_path)
    try:
        if expected is None or actual is None or Path(expected).resolve(strict=True) != Path(actual).resolve(strict=True):
            raise RuntimeError("retained build profile Cargo executable differs from metadata")
    except OSError as exc:
        raise RuntimeError("retained build profile Cargo executable cannot be verified") from exc


def current_build_profiles(target: Path, metadata: object, profile: str) -> tuple[Path, ...]:
    metadata = _object(metadata, "cargo metadata")
    if "target_directory" not in metadata:
        raise RuntimeError("retained build profile requires Cargo metadata")
    values = []
    for value in (metadata["target_directory"], metadata.get("build_directory", metadata["target_directory"])):
        base = Path(_text(value, "cargo build directory"))
        if not base.is_absolute():
            raise RuntimeError("Cargo metadata build directory must be absolute")
        path = base / profile
        try:
            parts = path.relative_to(target).parts
        except ValueError as exc:
            raise RuntimeError("Cargo metadata build profile escapes target") from exc
        if (not parts or ".." in parts or len(parts) > 3
                or (len(parts) == 3 and parts[1] != "build")):
            raise RuntimeError("Cargo metadata build profile is outside known profile scope")
        if path.exists() or path.is_symlink():
            values.append(path)
    return retained_profile_paths(target, values)


def workspace_incremental_prefixes(root: Path, metadata: object) -> list[str]:
    value = _object(metadata, "cargo metadata")
    members = {_text(member, "cargo workspace member")
               for member in _array(value.get("workspace_members", []), "cargo workspace members")}
    names = []
    for item in _array(value.get("packages", []), "cargo packages"):
        package = _object(item, "cargo package")
        package_id = package.get("id")
        if package_id is not None:
            package_id = _text(package_id, "cargo package id")
        if package_id not in members:
            continue
        manifest = Path(_text(package["manifest_path"], "workspace manifest"))
        if not manifest.is_absolute() or manifest.resolve() != manifest:
            raise RuntimeError("workspace manifest must be canonical and absolute")
        if not manifest.is_relative_to(root):
            continue
        names.extend(_incremental_names(package, "workspace"))
    return sorted(set(names))
