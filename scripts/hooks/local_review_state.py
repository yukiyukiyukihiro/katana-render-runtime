from __future__ import annotations
import review_command_io

import hashlib
import os
from pathlib import Path
from review_command_io import (
    ReviewError as ReviewError,
    canonical as canonical,
    command as command,
    digest as digest,
    repository_root as repository_root,
    strict_json as strict_json,
)
from review_snapshot import file_record as file_record, source_snapshot as source_snapshot, working_entry as working_entry
from review_repository import (
    _github_repository as _github_repository,
    issue_context as issue_context,
    resolve_remote_name as resolve_remote_name,
)


def requirements_context(root: Path, path: str | None) -> dict[str, str] | None:
    if path is None:
        return None
    source = (root / path).resolve()
    if not source.is_relative_to(root) or not source.is_file():
        raise ReviewError("requirements must be a repository file")
    content = source.read_text()
    if not content.strip():
        raise ReviewError("requirements file is empty")
    return {"path": str(source.relative_to(root)), "content": content,
            "sha256": hashlib.sha256(content.encode()).hexdigest()}


def gate_configuration(root: Path) -> dict[str, str]:
    names = ("COVERAGE_MIN_LINES", "COVERAGE_MAX_UNCOVERED_LINES", "TEST_THREADS",
             "RUSTFLAGS", "CARGO", "JOBS", "CHECK_JOBS")
    values = {name: review_command_io.command(["just", "--justfile", str(root / "Justfile"),
                            "--evaluate", name], root).rstrip("\n") for name in names}
    cargo_names = ("CARGO_BUILD_TARGET", "CARGO_BUILD_RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS",
                   "CARGO_BUILD_RUSTC", "CARGO_BUILD_RUSTC_WRAPPER",
                   "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER", "CARGO_BUILD_TARGET_DIR",
                   "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "RUSTUP_TOOLCHAIN")
    values.update({name: os.environ.get(name, "") for name in cargo_names})
    values["RUSTC"] = os.environ.get("RUSTC", "rustc")
    values.update({f"{name}_PRESENT": str(name in os.environ).lower()
                   for name in (*cargo_names, "RUSTC")})
    for name in ("CARGO_TARGET_DIR", "CARGO_BUILD_TARGET_DIR"):
        if name in os.environ and not os.environ[name]:
            raise ReviewError(f"{name} must not be empty")
    if "CARGO_BUILD_TARGET_DIR" in os.environ:
        values["CARGO_BUILD_TARGET_DIR"] = str((root / os.environ["CARGO_BUILD_TARGET_DIR"]).resolve())
    target = os.environ.get("CARGO_TARGET_DIR", values["CARGO_BUILD_TARGET_DIR"] or "target")
    values["CARGO_TARGET_DIR"] = str((root / target).resolve())
    build = os.environ.get("CARGO_BUILD_BUILD_DIR", target)
    values["CARGO_BUILD_BUILD_DIR"] = str((root / build).resolve())
    coverage_target = os.environ.get("CARGO_LLVM_COV_TARGET_DIR", str(Path(target) / "llvm-cov-target"))
    coverage_build = os.environ.get("CARGO_LLVM_COV_BUILD_DIR", coverage_target) if "CARGO_LLVM_COV_TARGET_DIR" in os.environ else str(Path(build) / "llvm-cov-target")
    values["CARGO_LLVM_COV_TARGET_DIR"] = str((root / coverage_target).resolve())
    values["CARGO_LLVM_COV_BUILD_DIR"] = str((root / coverage_build).resolve())
    return values


def cache_path(root: Path, value: str) -> Path:
    path = (root / value).resolve()
    cache_root = (root / "tmp").resolve()
    if not cache_root.is_relative_to(root) or not path.is_relative_to(cache_root):
        raise ReviewError("review evidence must be stored under repository tmp/")
    if path == cache_root:
        raise ReviewError("receipt path must identify a file")
    return path
