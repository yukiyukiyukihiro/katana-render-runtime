"""Windows の使い捨て CI で、新しい計測領域だけを許可する。"""

from __future__ import annotations

import os
import stat
import sys
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path

import cargo_capacity_guard as guard
import cargo_capacity_guard_lock as locks
import cargo_capacity_guard_state as state
from windows_allocated_bytes import allocated_bytes
from windows_coverage_activity import require_idle


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def _identity(path: Path) -> tuple[int, int, int]:
    info = path.lstat()
    _require(not (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
             and not stat.S_ISLNK(info.st_mode) and info.st_ino != 0, "invalid coverage path")
    return info.st_dev, info.st_ino, info.st_mode


def _host(root: Path) -> None:
    required = {"GITHUB_ACTIONS": "true", "CI": "true", "RUNNER_OS": "Windows",
                "RUNNER_ENVIRONMENT": "github-hosted", "GITHUB_REF": "refs/heads/release/verify"}
    _require(all(os.environ.get(k) == v for k, v in required.items())
             and Path(os.environ["GITHUB_WORKSPACE"]) == root == Path.cwd().resolve(),
             "Windows coverage requires a dedicated hosted verification job")
    _require(not any(k.startswith("CARGO_CAPACITY_") for k in os.environ),
             "cannot use a shared or overridden capacity domain")


def _measure(root: Path, target: Path, digest: str) -> None:
    snapshot = guard.load_state(root / state.REFERENCE_STATE_PATH, digest)
    state.validate_state(snapshot, root, target)
    _require(snapshot == state.create_repository_reference(root, target), "fixed capacity state required")
    _require(guard.resolve_target(root) == target, "noncanonical coverage target")
    size = allocated_bytes(target)
    print(f"Windows target allocated bytes {size} / {state.REFERENCE_THRESHOLD_BYTES}",
          file=sys.stderr, flush=True)
    _require(0 <= size <= state.REFERENCE_THRESHOLD_BYTES, "coverage target exceeds fixed capacity")


def _fresh(target: Path) -> None:
    # 新規領域だけを扱い、事前に存在する出力や保護参照は一切整理しない。
    for name in ("llvm-cov-target", "llvm-cov/html", "llvm-cov/text", "ui",
                 "tests/trybuild", "tests/target", "nextest-diagnostic-state"):
        path = target / name
        try:
            info = _identity(path)
        except FileNotFoundError:
            continue
        _require(stat.S_ISDIR(info[2]) and not any(path.iterdir()), "existing coverage output")


def _lock(stack: ExitStack, path: Path) -> tuple[int, int, int]:
    held = stack.enter_context(locks.GuardLock(path))
    identity = _identity(path)
    _require(held.handle is not None and stat.S_ISREG(identity[2])
             and os.path.samestat(os.fstat(held.handle.fileno()), path.lstat()),
             "coverage lock identity differs")
    return identity


@contextmanager
def admitted(root: Path) -> Iterator[None]:
    _host(root)
    target = root / "target"
    policy = root / state.REFERENCE_STATE_PATH
    with ExitStack() as session:
        directory_ids = {p: _identity(p) for p in (*target.parents, target, policy.parent)}
        lock = policy.parent / ".cargo-capacity-guard.lock"
        directory_ids[lock] = _lock(session, lock)
        before = guard.state_identity(policy)
        if before is None:
            raise RuntimeError("missing capacity state")
        require_idle(target)
        _measure(root, target, before[2])
        with ExitStack() as profiles:
            paths = set(locks.ProfileLocks(target).paths)
            paths.update(profile / ".cargo-lock" for profile in locks._profiles(target))
            pinned = {p: _lock(profiles, p) for p in sorted(paths) if p.exists() or p.name == ".cargo-lock"}
            require_idle(target)
            _fresh(target)
            _require(all(_identity(p) == key for p, key in (directory_ids | pinned).items())
                     and guard.state_identity(policy) == before, "changed coverage inputs")
        # Cargo 自身がプロファイルをロックする間も容量ガードの排他を維持する。
        yield
        _require(guard.state_identity(policy) == before
                 and all(_identity(p) == key for p, key in directory_ids.items()), "changed coverage inputs")
        _measure(root, target, before[2])
