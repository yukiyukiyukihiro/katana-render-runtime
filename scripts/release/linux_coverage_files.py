from __future__ import annotations

import hashlib
import re
import stat
import subprocess
from pathlib import Path
import native_coverage_result as coverage_result


SCHEMA = coverage_result.COVERAGE_CONTEXT_SCHEMA


FIXED_ENV = {
    "CARGO_INCREMENTAL": "0",
    "CARGO_TERM_COLOR": "always",
    "RUSTFLAGS": "-D warnings",
    "TEST_THREADS": "1",
}


UNSUPPORTED_OVERRIDES = (
    "AR", "BINDGEN_EXTRA_CLANG_ARGS", "BUN_INSTALL", "CARGO", "CARGO_BUILD_RUSTFLAGS", "CARGO_BUILD_TARGET",
    "CARGO_ENCODED_RUSTDOCFLAGS", "CARGO_ENCODED_RUSTFLAGS", "CARGO_HOME", "CARGO_LLVM_COV_TARGET_DIR",
    "CARGO_TARGET_DIR", "CC", "CFLAGS", "CXX", "CXXFLAGS", "FONTCONFIG_FILE", "FONTCONFIG_PATH",
    "FONTCONFIG_SYSROOT", "GIT_CONFIG_COUNT", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_KEY_0", "GIT_CONFIG_NOSYSTEM",
    "GIT_DIR", "GIT_INDEX_FILE", "GIT_OPTIONAL_LOCKS", "GIT_WORK_TREE", "JAVA_TOOL_OPTIONS",
    "JDK_JAVA_OPTIONS", "KRR_PLANTUML_CACHE_DIR", "LD_AUDIT", "LD_LIBRARY_PATH", "LD_PRELOAD",
    "LLVM_COV", "LLVM_PROFDATA", "LLVM_PROFILE_FILE", "NODE_OPTIONS",
    "PKG_CONFIG_LIBDIR", "PKG_CONFIG_PATH", "PKG_CONFIG_SYSROOT_DIR", "PLANTUML_CACHE_DIR", "PYTHONHOME",
    "PYTHONPATH", "RUSTC", "RUSTC_BOOTSTRAP", "RUSTC_WRAPPER", "RUSTDOC", "RUSTDOCFLAGS", "RUSTUP_HOME",
    "RUSTUP_TOOLCHAIN", "RUSTC_WORKSPACE_WRAPPER", "XDG_CONFIG_HOME",
    "_JAVA_OPTIONS",
)


VERSION_RE = re.compile(r"(?<![A-Za-z0-9])([0-9]+(?:\.[0-9]+){1,3}(?:[-+][A-Za-z0-9._-]+)?)")


SAFE_SUMMARY_RE = re.compile(r"[A-Za-z0-9 .()+_-]{1,120}\Z")


OPAQUE_VERSION_MAX_BYTES = 256


FONT_PACKAGES = (
    "fonts-noto-cjk", "fonts-ipafont-gothic", "fontconfig", "graphviz", "libc6", "libfontconfig1", "libfreetype6", "libharfbuzz0b",
    "libgvc6", "libcgraph6", "libpathplan4", "libcdt5", "libexpat1", "binutils", "gcc", "pkg-config",
)


EXTRA_TOOLS = (
    "rustup", "cargo-sweep", "just", "git", "fc-list", "fc-match", "dpkg-query", "locale", "bash",
    "cc", "gcc", "ld", "ar", "pkg-config",
)


class LinuxCoverageContextError(ValueError):
    """Raised when the live host cannot be proven to match the supported profile."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _run(argv: list[str], *, check: bool = True) -> str:
    try:
        result = subprocess.run(argv, text=True, capture_output=True, check=False, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise LinuxCoverageContextError("a required Linux identity command failed") from error
    output = (result.stdout + result.stderr).strip()
    if check and result.returncode != 0:
        raise LinuxCoverageContextError("a required Linux identity command failed")
    return output


def _safe_text(value: str, label: str) -> str:
    normalized = " ".join(value.split())
    if not normalized or SAFE_SUMMARY_RE.fullmatch(normalized) is None:
        raise LinuxCoverageContextError(f"{label} is outside the safe summary format")
    return normalized


def _version(argv: list[str], label: str) -> str:
    output = _run(argv)
    match = VERSION_RE.search(output)
    if match is None:
        raise LinuxCoverageContextError(f"{label} version could not be identified")
    return _safe_text(f"{label} {match.group(1)}", label)


def _file_digest(path: Path, records: dict[str, str], role: str) -> bytes:
    try:
        mode = path.stat().st_mode
        if not stat.S_ISREG(mode):
            raise LinuxCoverageContextError("a required identity file is not regular")
        data = path.read_bytes()
    except OSError as error:
        raise LinuxCoverageContextError("a required identity file is unavailable") from error
    records[role] = _sha256(data)
    return data


def _record_tree(path: Path, records: dict[str, str], role: str,
                 ancestors: frozenset[tuple[int, int]] = frozenset()) -> None:
    try:
        metadata = path.stat()
    except FileNotFoundError:
        if path.is_symlink():
            raise LinuxCoverageContextError("an identity tree contains a broken symlink") from None
        return
    except OSError as error:
        raise LinuxCoverageContextError("an identity tree is unavailable") from error
    if stat.S_ISREG(metadata.st_mode):
        _file_digest(path, records, role)
        return
    if not stat.S_ISDIR(metadata.st_mode):
        raise LinuxCoverageContextError("an identity tree has an unsupported file type")
    identity = (metadata.st_dev, metadata.st_ino)
    if identity in ancestors:
        raise LinuxCoverageContextError("an identity tree contains a directory cycle")
    children = sorted(path.iterdir(), key=lambda item: item.name)
    if not children:
        records[f"{role}:empty"] = "empty"
    next_ancestors = ancestors | {identity}
    for child in children:
        _record_tree(child, records, f"{role}/{child.name}", next_ancestors)
