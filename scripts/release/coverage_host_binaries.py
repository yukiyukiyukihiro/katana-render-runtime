from __future__ import annotations
import coverage_host_files

import re
from collections.abc import Mapping
from pathlib import Path
from native_coverage_dependency_tree import (
    LocalCoverageContextError as LocalCoverageContextError,
    _file_identity as _file_identity,
)
from coverage_host_files import (
    _llvm_version, _path_id, _record_file, _resolve_tool, _sha256, _tool_version,
)


def _record_command(name: str, version_argv: list[str], records: dict[str, dict[str, object]], role: str) -> str:
    path = _resolve_tool(name)
    _record_file(path, records, f"tool:{role}:{_path_id(path)}")
    _record_macho_closure(path, records, role)
    return _tool_version(version_argv, role)


def _macho_rpaths(binary: Path) -> list[str]:
    output = coverage_host_files._run(["otool", "-l", str(binary)])
    lines = output.splitlines()
    paths: list[str] = []
    for index, line in enumerate(lines):
        if line.strip() != "cmd LC_RPATH":
            continue
        for candidate in lines[index + 1:index + 6]:
            stripped = candidate.strip()
            if stripped.startswith("path "):
                paths.append(stripped[5:].split(" (", 1)[0])
                break
    return paths


def _resolve_macho_dependency(raw: str, binary: Path, rpaths: list[str]) -> Path | None:
    if raw.startswith(("/System/Library/", "/usr/lib/")):
        return None
    if raw.startswith("/"):
        candidate = Path(raw)
        return candidate if candidate.is_file() else None
    if raw.startswith("@loader_path/"):
        candidates = [binary.parent / raw.removeprefix("@loader_path/")]
    elif raw.startswith("@executable_path/"):
        candidates = [binary.parent / raw.removeprefix("@executable_path/")]
    elif raw.startswith("@rpath/"):
        suffix = raw.removeprefix("@rpath/")
        candidates = []
        for entry in rpaths:
            entry = entry.replace("@loader_path", str(binary.parent)).replace("@executable_path", str(binary.parent))
            candidates.append(Path(entry) / suffix)
        candidates.append(binary.parent.parent / "lib" / suffix)
    else:
        return None
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve(strict=True)
    return None


def _record_macho_closure(path: Path, records: dict[str, dict[str, object]], role: str) -> None:
    queue = [path.resolve(strict=True)]
    visited: set[Path] = set()
    while queue:
        binary = queue.pop()
        if binary in visited:
            continue
        visited.add(binary)
        lines = coverage_host_files._run(["otool", "-L", str(binary)]).splitlines()
        if not lines:
            raise LocalCoverageContextError("macho_dependency_list_unavailable")
        rpaths = _macho_rpaths(binary)
        for line in lines[1:]:
            raw = line.strip().split(" (", 1)[0]
            if not raw:
                continue
            dependency = _resolve_macho_dependency(raw, binary, rpaths)
            if dependency is None:
                if raw.startswith(("/System/Library/", "/usr/lib/")):
                    continue
                raise LocalCoverageContextError("macho_dependency_unresolved")
            _record_file(dependency, records, f"macho:{role}:{_path_id(dependency)}")
            queue.append(dependency)


def _rust_tool_paths(records: dict[str, dict[str, object]]) -> str:
    rustup = _resolve_tool("rustup")
    _record_file(rustup, records, f"tool:rustup:{_path_id(rustup)}")
    rtk = _resolve_tool("rtk")
    _record_file(rtk, records, f"tool:rtk:{_path_id(rtk)}")
    _tool_version(["rtk", "--version"], "rtk")
    rustc = Path(coverage_host_files._run(["rustup", "which", "rustc"])).resolve(strict=True)
    cargo = Path(coverage_host_files._run(["rustup", "which", "cargo"])).resolve(strict=True)
    _record_file(rustc, records, f"rustup:rustc:{_path_id(rustc)}")
    _record_file(cargo, records, f"rustup:cargo:{_path_id(cargo)}")
    _record_macho_closure(rustc, records, "rustc")
    _record_macho_closure(cargo, records, "cargo")
    sysroot = Path(coverage_host_files._run(["rustc", "--print", "sysroot"])).resolve(strict=True)
    host_line = next((line.removeprefix("host: ") for line in coverage_host_files._run(["rustc", "-vV"]).splitlines()
                      if line.startswith("host: ")), "")
    if not host_line:
        raise LocalCoverageContextError("rust_target_unavailable")
    host = host_line
    llvm_root = sysroot / "lib" / "rustlib" / host / "bin"
    for name in ("llvm-cov", "llvm-profdata"):
        candidate = llvm_root / name
        if not candidate.is_file():
            candidate = candidate.with_suffix(".exe")
        _record_file(candidate, records, f"rustup-llvm:{name}:{_path_id(candidate)}")
        _record_macho_closure(candidate, records, name)
        if name == "llvm-cov":
            version = _llvm_version(candidate)
            records["llvm-version"] = {"sha256": _sha256(version.encode()), "size": len(version)}
    standard_library = sysroot / "lib" / "rustlib" / host / "lib"
    try:
        library_files = sorted(item for item in standard_library.iterdir() if item.is_file())
    except OSError as error:
        raise LocalCoverageContextError("rust_standard_library_unavailable") from error
    if not library_files:
        raise LocalCoverageContextError("rust_standard_library_unavailable")
    for item in library_files:
        _record_file(item, records, f"rust-standard-library:{_path_id(item)}")
    return version


def _record_plantuml(repo: Path, records: dict[str, dict[str, object]], env: Mapping[str, str]) -> str:
    if env.get("KRR_PLANTUML_CACHE_DIR"):
        raise LocalCoverageContextError("plantuml_cache_override")
    justfile = (repo / "Justfile").read_text(encoding="utf-8")

    versions = re.findall(r'^PLANTUML_JAR_VERSION := "([^\"]+)"$', justfile, re.M)
    checksums = re.findall(r'^PLANTUML_JAR_CHECKSUM := "([0-9a-f]{64})"$', justfile, re.M)
    if len(versions) != 1 or len(checksums) != 1:
        raise LocalCoverageContextError("plantuml_pin_unavailable")
    cache_root = Path(coverage_host_files._run(["bash", "scripts/plantuml/cache-dir.sh"], timeout=10))
    jar = cache_root / versions[0] / "plantuml.jar"
    jar_bytes = _record_file(jar, records, "plantuml:jar")
    digest = _sha256(jar_bytes)
    if digest != checksums[0]:
        raise LocalCoverageContextError("plantuml_checksum_mismatch")
    records["plantuml:version"] = {"sha256": _sha256(versions[0].encode()), "size": len(versions[0])}
    return f"PlantUML {versions[0]}"
