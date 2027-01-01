from __future__ import annotations

import hashlib
import importlib.util
import os
import re
import subprocess
import stat
from pathlib import Path
from collections.abc import Mapping
from typing import Protocol, cast

from capacity_coverage_selection import _validate_coverage_environment
from capacity_nextest import _coverage_config_path, _unwrap_cargo, _validate_nextest_thread_tail
from capacity_swiftpm import _path_has_no_symlink_components


class _RootCoverageCommands(Protocol):
    ROOT_TEST_ONLY_SHA256: dict[str, str]

    def clean_arguments(self) -> list[str]: ...
    def nextest_arguments(self, repo: Path, threads: str, parent: str | None) -> list[str]: ...
    def report_arguments(self, repo: Path) -> list[str]: ...
    def root_coverage_ignore_regex(self, repo: Path) -> str: ...


def _root_coverage_commands() -> _RootCoverageCommands:
    path = Path(__file__).resolve().parents[1] / "release/native_nextest_coverage_commands.py"
    spec = importlib.util.spec_from_file_location("_krr_root_coverage_commands", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("root coverage command contract is unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return cast(_RootCoverageCommands, module)


def _validate_root_test_only_scope(root: Path, pins: Mapping[str, str]) -> None:
    for relative, digest in pins.items():
        path = root / relative
        if not _path_has_no_symlink_components(path, root):
            raise RuntimeError("root test-only source escaped its fixed scope")
        try:
            descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            with os.fdopen(descriptor, "rb") as source:
                details = os.fstat(source.fileno())
                content = source.read()
        except OSError as error:
            raise RuntimeError("root test-only source is unavailable") from error
        if (not stat.S_ISREG(details.st_mode) or (os.name != "nt" and stat.S_IMODE(details.st_mode) != 0o644)
                or not content.startswith(b"#![cfg(test)]\n")
                or hashlib.sha256(content).hexdigest() != digest):
            raise RuntimeError("root test-only source differs from its fixed content")
    result = subprocess.run(
        ["git", "ls-files", "--stage", "-z", "--", *pins],
        cwd=root, check=False, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    expected = set(pins)
    entries = result.stdout.split(b"\0")
    if result.returncode != 0 or not entries or entries.pop() != b"":
        raise RuntimeError("root test-only index is unavailable")
    for entry in entries:
        match = re.fullmatch(rb"100644 [0-9a-f]{40} 0\t(.+)", entry)
        if match is None:
            raise RuntimeError("root test-only index mode differs")
        try:
            relative = match.group(1).decode("utf-8")
        except UnicodeError as error:
            raise RuntimeError("root test-only index path differs") from error
        if relative not in expected:
            raise RuntimeError("root test-only index path differs")
        expected.remove(relative)
    if expected:
        raise RuntimeError("root test-only index is incomplete")


def _coverage_report_selection(root: Path, target: Path, words: list[str],
                               environment: Mapping[str, str]) -> tuple[str, Path]:
    selected = target / "llvm-cov-target"
    commands = _root_coverage_commands()
    expected = ["cargo", *commands.report_arguments(root)]
    if words != expected:
        raise RuntimeError("root coverage report differs from its fixed report contract")
    _validate_root_test_only_scope(root, commands.ROOT_TEST_ONLY_SHA256)
    _validate_coverage_environment(root, target, selected, environment, root / "Cargo.toml")
    return "report", selected


def coverage_diagnostic_selection(root: Path, target: Path, command: list[str],
                                  environment: Mapping[str, str]) -> tuple[str, Path]:
    selected = target / "llvm-cov-target"
    words = _unwrap_cargo(command)
    if words[1:3] == ["llvm-cov", "report"]:
        return _coverage_diagnostic_report_selection(root, target, words, environment)
    if len(words) < 15 or Path(words[0]).name != "cargo" or words[1:3] != ["llvm-cov", "nextest"]:
        raise RuntimeError("coverage diagnostic requires the fixed Cargo llvm-cov nextest caller")
    expected = ["--workspace", "--all-targets", "--all-features", "--locked",
                "--cargo-profile", "krr-coverage", "--no-report", "--no-fail-fast", "--retries", "0",
                "--user-config-file"]
    if words[3:14] != expected or not words[14]:
        raise RuntimeError("coverage diagnostic command differs from the fixed initial probe")
    tail = words[15:]
    if tail and tail[0].startswith("--test-threads="):
        _validate_nextest_thread_tail(tail[:1], "coverage diagnostic test threads must be a positive trailing value")
        tail = tail[1:]
    if tail and (len(tail) != 2 or tail[0] != "-E" or not tail[1]):
        raise RuntimeError("coverage diagnostic filter must be one non-empty -E expression")
    _coverage_config_path(root, words[14])
    _validate_coverage_environment(root, target, selected, environment, root / "Cargo.toml",
                                   profile_pool_name="diagnostic")
    return "test", selected


def _coverage_diagnostic_report_selection(root: Path, target: Path, words: list[str],
                                          environment: Mapping[str, str]) -> tuple[str, Path]:
    selected = target / "llvm-cov-target"
    output = root / "tmp/quality/root-coverage-detail.json"
    expected = ["cargo", "llvm-cov", "report", "--workspace", "--profile", "krr-coverage", "--locked",
                "--json", "--show-missing-lines", "--output-path", str(output)]
    if words != expected:
        raise RuntimeError("root coverage diagnostic report differs from its fixed report contract")
    if not _path_has_no_symlink_components(output, root):
        raise RuntimeError("root coverage diagnostic output path contains a symlink component")
    try:
        if not stat.S_ISDIR(output.parent.lstat().st_mode):
            raise RuntimeError("root coverage diagnostic output parent must be a directory")
        try:
            output_info = output.lstat()
        except FileNotFoundError:
            output_info = None
        if output_info is not None and (
                not stat.S_ISREG(output_info.st_mode) or output_info.st_nlink != 1):
            raise RuntimeError("root coverage diagnostic output must be a single-link regular file")
    except OSError as error:
        raise RuntimeError("root coverage diagnostic output path is unavailable") from error
    _validate_coverage_environment(root, target, selected, environment, root / "Cargo.toml")
    return "report", selected
