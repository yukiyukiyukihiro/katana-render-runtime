from __future__ import annotations

import os
import stat
from pathlib import Path
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from typing import TextIO

from cargo_capacity_guard_lock_paths import _identity, _profiles
from cargo_capacity_guard_lock_runtime import _windows_lock_api, fcntl
from cargo_capacity_guard_lock_types import _Held, _Identity


class ProfileLocks:
    def __init__(self, target: Path, input_check: Callable[[], None] | None = None) -> None:
        names = (".cargo-lock", ".cargo-build-lock", ".cargo-artifact-lock")
        paths = [target / name for name in names]
        if target.exists():
            paths.extend(path for path in target.rglob(".*-lock") if path.name in names)
        self.paths = list(dict.fromkeys(paths))
        self.handles: list[TextIO] = []
        self.identities: list[tuple[Path, _Identity]] = []
        self.target = target
        self.target_identity: _Identity | None = None
        self.ancestors: list[_Held] = []
        self.input_check = input_check

    def __enter__(self) -> ProfileLocks:
        try:
            cursor = Path(os.path.abspath(self.target))
            if os.name == "nt":
                self.target.mkdir(parents=True, exist_ok=True)
                for path in [*reversed(cursor.parents), cursor]:
                    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                    self.ancestors.append((path, descriptor, _identity(os.fstat(descriptor))))
            else:
                # clean直後のtargetは、検証済みparentのdir_fdから安全に作成する。
                current = Path(cursor.anchor)
                parent_fd = os.open(current, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                self.ancestors.append((current, parent_fd, _identity(os.fstat(parent_fd))))
                for name in cursor.parts[1:]:
                    current /= name
                    try:
                        descriptor = os.open(
                            name,
                            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                            dir_fd=parent_fd,
                        )
                    except FileNotFoundError:
                        try:
                            os.mkdir(name, 0o755, dir_fd=parent_fd)
                        except FileExistsError:
                            pass
                        descriptor = os.open(
                            name,
                            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                            dir_fd=parent_fd,
                        )
                    self.ancestors.append((current, descriptor, _identity(os.fstat(descriptor))))
                    parent_fd = descriptor
            self.target_identity = _identity(self.target.lstat())
            for profile in _profiles(self.target):
                self.paths.append(profile / ".cargo-lock")
            for path in dict.fromkeys(self.paths):
                if not path.exists() and path.name != ".cargo-lock":
                    continue
                descriptor = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
                handle = os.fdopen(descriptor, "a+")
                if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                    handle.close()
                    raise BlockingIOError(str(path))
                try:
                    handle.seek(0)
                    if os.name == "nt":
                        windows_lock = _windows_lock_api()
                        windows_lock.locking(handle.fileno(), windows_lock.LK_NBLCK, 1)
                    else:
                        if fcntl is None:
                            raise RuntimeError("POSIX file-lock API is unavailable")
                        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError as error:
                    handle.close()
                    raise BlockingIOError(str(path)) from error
                except BaseException:
                    handle.close()
                    raise
                self.handles.append(handle)
                self.identities.append((path, _identity(os.fstat(handle.fileno()))))
        except BaseException:
            self._release()
            raise
        return self

    def verify(self) -> None:
        if self.input_check is not None:
            self.input_check()
        self._verify_identities()

    def _verify_identities(self) -> None:
        for path, descriptor, identity in self.ancestors:
            if (_identity(path.lstat()) != identity
                    or _identity(os.fstat(descriptor)) != identity):
                raise RuntimeError("target ancestor changed during cleanup")
        if _identity(self.target.lstat()) != self.target_identity:
            raise RuntimeError("target identity changed during cleanup")
        for index in range(min(len(self.handles), len(self.identities))):
            handle = self.handles[index]
            path, expected = self.identities[index]
            if (_identity(os.fstat(handle.fileno())) != expected
                    or _identity(path.lstat()) != expected):
                raise RuntimeError("native lock identity changed during cleanup")

    def _release(self) -> None:
        @contextmanager
        def release_handle(handle: TextIO) -> Iterator[None]:
            try:
                yield
            finally:
                try:
                    handle.seek(0)
                    if os.name == "nt":
                        windows_lock = _windows_lock_api()
                        windows_lock.locking(handle.fileno(), windows_lock.LK_UNLCK, 1)
                    else:
                        if fcntl is None:
                            raise RuntimeError("POSIX file-lock API is unavailable")
                        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
                finally:
                    handle.close()

        @contextmanager
        def release_ancestor(descriptor: int) -> Iterator[None]:
            try:
                yield
            finally:
                os.close(descriptor)
        # 一つのunlockが失敗しても、残handleとancestor FDを既存の逆順で全て解放する。
        with ExitStack() as cleanup:
            cleanup.callback(self.ancestors.clear)
            for _, descriptor, _ in self.ancestors:
                cleanup.enter_context(release_ancestor(descriptor))
            cleanup.callback(self.identities.clear)
            cleanup.callback(self.handles.clear)
            for handle in self.handles:
                cleanup.enter_context(release_handle(handle))

    def __exit__(self, *_: object) -> None:
        self._release()
