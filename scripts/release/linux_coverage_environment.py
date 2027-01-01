from __future__ import annotations
import linux_coverage_files

import shutil
import stat
from collections.abc import Mapping
from pathlib import Path
from linux_coverage_files import (
    EXTRA_TOOLS, FIXED_ENV, LinuxCoverageContextError, UNSUPPORTED_OVERRIDES, _record_tree, _run, _safe_text, _sha256,
)


def _command_path(name: str) -> Path:
    resolved = shutil.which(name)
    if resolved is None:
        raise LinuxCoverageContextError("a required Linux tool is unavailable")
    path = Path(resolved)
    try:
        if not stat.S_ISREG(path.stat().st_mode):
            raise LinuxCoverageContextError("a required Linux tool is not a regular file")
        path.resolve(strict=True)
    except OSError as error:
        raise LinuxCoverageContextError("a required Linux tool is unavailable") from error
    return path


def _record_tools(records: dict[str, str], rustup_llvm_cov: Path) -> dict[str, str]:
    commands = {
        "rustc": (["rustc", "--version"], "rustc"),
        "cargo": (["cargo", "--version"], "cargo"),
        "cargoLlvmCov": (["cargo", "llvm-cov", "--version"], "cargo-llvm-cov"),
        "cargoNextest": (["cargo", "nextest", "--version"], "cargo-nextest"),
        "java": (["java", "-version"], "java"),
        "bun": (["bun", "--version"], "bun"),
        "node": (["node", "--version"], "node"),
        "python": (["python3", "--version"], "python3"),
    }
    tools: dict[str, str] = {}
    for key, (argv, executable) in commands.items():
        path = _command_path(executable)
        linux_coverage_files._file_digest(path, records, f"tool:{key}")
        tools[key] = linux_coverage_files._version(argv, key)
    tools["llvm"] = _record_llvm_version(records, rustup_llvm_cov)
    for name in EXTRA_TOOLS:
        path = _command_path(name)
        linux_coverage_files._file_digest(path, records, f"extra-tool:{name}")
        linux_coverage_files._version([name, "--version"], name)
    return tools


def _record_llvm_version(records: dict[str, str], path: Path) -> str:
    linux_coverage_files._file_digest(path, records, "rustup-llvm:llvm-cov-selected")
    return linux_coverage_files._version([str(path), "--version"], "llvm")


def _validate_environment(env: Mapping[str, str], system: str, machine: str) -> dict[str, str]:
    if system != "Linux" or machine not in {"x86_64", "amd64"}:
        raise LinuxCoverageContextError("only the Linux x86_64 hosted profile is supported")
    expected = {**FIXED_ENV, "RUNNER_OS": "Linux", "RUNNER_ARCH": "X64"}
    if any(env.get(key) != value for key, value in expected.items()):
        raise LinuxCoverageContextError("runner or fixed test environment differs from the reviewed profile")
    if not env.get("ImageOS") or not env.get("ImageVersion") or not env.get("GITHUB_WORKFLOW_SHA"):
        raise LinuxCoverageContextError("hosted image or workflow identity is unavailable")
    for key in UNSUPPORTED_OVERRIDES:
        if env.get(key):
            raise LinuxCoverageContextError("an unsupported toolchain or runtime override is present")
    if any(key.startswith(("CARGO_", "RUST")) and key not in FIXED_ENV for key in env):
        raise LinuxCoverageContextError("an unsupported Cargo or Rust override is present")
    if any(env.get(key) for key in env if key.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_"))):
        raise LinuxCoverageContextError("a Git configuration override is present")
    if env.get("TEST_THREADS") != "1":
        raise LinuxCoverageContextError("coverage requires one test thread")
    return {
        "runnerOs": "Linux", "runnerArch": "X64", "imageOS": _safe_text(env["ImageOS"], "image OS"),
        "imageVersion": _safe_text(env["ImageVersion"], "image version"),
        "testThreads": "1",
    }


def _record_environment(env: Mapping[str, str], records: dict[str, str]) -> None:
    for key in (*FIXED_ENV, "LANG", "LC_ALL", "LC_CTYPE", "TZ"):
        records[f"environment:{key}"] = _sha256(env.get(key, "<absent>").encode())
    locale_output = _run(["locale"])
    records["locale:effective"] = _sha256(locale_output.encode())


def _record_runtime_configs(repo: Path, records: dict[str, str], env: Mapping[str, str]) -> None:
    cursors = [repo, *repo.parents]
    for index, base in enumerate(cursors):
        for name in (".cargo/config", ".cargo/config.toml", "rust-toolchain", "rust-toolchain.toml"):
            candidate = base / name
            if candidate.exists() or candidate.is_symlink():
                _record_tree(candidate, records, f"repo-config-{index}/{name}")
    cargo_home = Path.home() / ".cargo"
    for name in ("config", "config.toml"):
        _record_tree(cargo_home / name, records, f"cargo-home/{name}")
    _record_tree(Path.home() / ".rustup" / "settings.toml", records, "rustup/settings.toml")
    java_home = env.get("JAVA_HOME")
    if not java_home:
        raise LinuxCoverageContextError("JAVA_HOME is unavailable")
    java_root = Path(java_home)
    for relative in ("release", "lib/modules", "lib/server/libjvm.so", "lib/libjava.so"):
        _record_tree(java_root / relative, records, f"java/{relative}")
    _record_tree(Path("/etc/fonts"), records, "fontconfig/etc")
    _record_tree(Path("/usr/share/fontconfig"), records, "fontconfig/share")
    _record_tree(Path.home() / ".fonts.conf", records, "fontconfig/home-fonts.conf")
    _record_tree(Path.home() / ".config" / "fontconfig", records, "fontconfig/home")
    _record_fontconfig_closure(records)


def _record_fontconfig_closure(records: dict[str, str]) -> None:
    executable = _command_path("fc-conflist")
    linux_coverage_files._file_digest(executable, records, "fontconfig:fc-conflist")
    config_paths = _fontconfig_config_paths(_run([str(executable)]))
    for index, config_path in enumerate(config_paths):
        _record_tree(config_path, records, f"fontconfig:ruleset-{index}")


def _fontconfig_config_paths(output: str) -> list[Path]:
    config_paths: list[Path] = []
    for line in output.splitlines():
        marker, separator, entry = line.partition(" ")
        raw_path, delimiter, _details = entry.partition(":")
        candidate = Path(raw_path.strip())
        if marker not in {"+", "-"} or not separator or not delimiter or not candidate.is_absolute():
            raise LinuxCoverageContextError("fontconfig configuration closure is unknown")
        config_paths.append(candidate)
    if not config_paths:
        raise LinuxCoverageContextError("fontconfig configuration closure is empty")
    return config_paths


def _font_inventory_digest(output: str, records: dict[str, str]) -> str:
    entries: list[str] = []
    for row in output.splitlines():
        fields = row.split("\t", 3)
        if len(fields) != 4 or not all(fields[:3]) or not fields[3]:
            raise LinuxCoverageContextError("fontconfig returned an incomplete inventory")
        family, style, index, raw_path = fields
        path = Path(raw_path)
        if not path.is_absolute() or not path.exists():
            raise LinuxCoverageContextError("fontconfig returned an unavailable font file")
        digest = _sha256(linux_coverage_files._file_digest(path, records, f"font:{family}:{style}:{index}"))
        entries.append("\t".join((family, style, index, digest)))
    if not entries:
        raise LinuxCoverageContextError("fontconfig inventory is empty")
    return _sha256("\n".join(sorted(entries)).encode())
