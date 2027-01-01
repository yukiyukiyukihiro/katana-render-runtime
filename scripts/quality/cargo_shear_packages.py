from __future__ import annotations

import json
import subprocess
from pathlib import Path
from cargo_shear_schema import GateError, UNLINKED_HEADER, _object, _string


def _package_roots(root: Path, payload: object) -> dict[str, Path]:
    metadata = _object(payload, "cargo metadata")
    packages = metadata.get("packages")
    if not isinstance(packages, list):
        raise GateError("cargo metadata packages must be an array")
    result: dict[str, Path] = {}
    repository_root = root.resolve(strict=True)
    for value in packages:
        package = _object(value, "cargo metadata package")
        name = _string(package.get("name"), "cargo metadata package.name")
        manifest_value = _string(package.get("manifest_path"), "cargo metadata package.manifest_path")
        if name in result:
            raise GateError(f"duplicate cargo metadata package: {name}")
        manifest = Path(manifest_value)
        if not manifest.is_absolute():
            manifest = repository_root / manifest
        manifest = manifest.resolve(strict=True)
        if manifest.name != "Cargo.toml" or not manifest.is_file():
            raise GateError(f"invalid cargo metadata manifest path: {manifest_value}")
        try:
            manifest.relative_to(repository_root)
        except ValueError as error:
            raise GateError(f"cargo metadata package is outside repository: {name}") from error
        result[name] = manifest.parent
    return result


def _package_name(message: str, package_roots: dict[str, Path]) -> str:
    lines = message.splitlines()
    if not lines:
        raise GateError("unlinked_files message is empty")
    match = UNLINKED_HEADER.fullmatch(lines[0])
    if match is None:
        raise GateError("unlinked_files message header is invalid")
    package = match.group("package")
    if package not in package_roots:
        raise GateError(f"unknown cargo metadata package: {package}")
    return package


def _validated_package_roots(root: Path, package_roots: dict[str, Path]) -> dict[str, Path]:
    result: dict[str, Path] = {}
    for name, value in package_roots.items():
        if not isinstance(name, str) or not name or not isinstance(value, Path):
            raise GateError("invalid cargo metadata package root")
        package_root = value.resolve(strict=True)
        try:
            package_root.relative_to(root)
        except ValueError as error:
            raise GateError(f"cargo metadata package is outside repository: {name}") from error
        manifest = package_root / "Cargo.toml"
        if not manifest.is_file() or manifest.is_symlink():
            raise GateError(f"cargo metadata package manifest is invalid: {name}")
        result[name] = package_root
    return result


def run_cargo_metadata(root: Path, cargo: str) -> dict[str, Path]:
    try:
        completed = subprocess.run(
            [cargo, "metadata", "--format-version=1", "--no-deps", "--locked"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as error:
        raise GateError(f"cargo metadata could not be started: {error}") from error
    if completed.returncode != 0:
        raise GateError(f"cargo metadata failed with exit {completed.returncode}: {completed.stderr}")
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as error:
        raise GateError("cargo metadata did not produce valid JSON") from error
    return _package_roots(root, payload)
