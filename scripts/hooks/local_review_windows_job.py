#!/usr/bin/env python3
"""Windows Job Objectでローカルレビューの子孫プロセスを管理する。"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
from collections.abc import Callable
from typing import Protocol, TextIO, runtime_checkable
from windows_job_kernel import LAUNCHER_ARGUMENT
from windows_job_kernel import (
    JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION as JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION,
    JOB_OBJECT_EXTENDED_LIMIT_INFORMATION as JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE as JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE,
    _BasicAccountingInformation as _BasicAccountingInformation,
    _ExtendedLimitInformation as _ExtendedLimitInformation,
    _JobApi as _JobApi,
    _KernelFunction as _KernelFunction,
    _WindowsCtypes as _WindowsCtypes,
)


class _Job(Protocol):
    def assign(self, process_handle: object) -> None: ...
    def terminate(self) -> None: ...
    def wait_empty(self) -> None: ...
    def close(self) -> None: ...


class _Closable(Protocol):
    def close(self) -> None: ...


class _ProcessHandle(Protocol):
    def Close(self) -> None: ...


@runtime_checkable
class _ReviewProcess(Protocol):
    _handle: _ProcessHandle
    stdin: _Closable
    returncode: object

    def communicate(self, input: str | None = None, timeout: float | None = None) -> object: ...
    def poll(self) -> object: ...
    def kill(self) -> None: ...


class _PopenFactory(Protocol):
    def __call__(
        self, args: list[str], *, cwd: Path, env: dict[str, str], stdin: int,
        stdout: int, stderr: TextIO, text: bool, encoding: str,
    ) -> object: ...


def _launcher() -> int:
    try:
        request = json.load(sys.stdin)
        arguments = request["arguments"]
        prompt = request["prompt"]
        if not isinstance(arguments, list) or not all(isinstance(arg, str) for arg in arguments):
            return 2
        if not isinstance(prompt, str):
            return 2
        completed = subprocess.run(
            arguments, input=prompt, text=True, encoding="utf-8", stdout=subprocess.DEVNULL
        )
        return completed.returncode
    except (EOFError, json.JSONDecodeError, KeyError, TypeError, OSError):
        return 2


def run_review_process(
    arguments: list[str], root: Path, environment: dict[str, str], prompt: str,
    diagnostic: Path, timeout: float, *, job_factory: Callable[[], _Job] = _JobApi,
    popen_factory: _PopenFactory = subprocess.Popen,
) -> int:
    """Job割当より前にレビュー本体を起動しないlauncherを実行する。

    Popen._handleはAssignProcessToJobObjectへ渡すlauncherのprocess HANDLE。
    primary thread handleやsuspended processは操作しない。
    """
    job: _Job = job_factory()
    process = None
    assigned = False
    try:
        with diagnostic.open("w") as errors:
            candidate = popen_factory(
                [sys.executable, str(Path(__file__).resolve()), LAUNCHER_ARGUMENT],
                cwd=root, env=environment, stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL, stderr=errors, text=True, encoding="utf-8",
            )
            if not isinstance(candidate, _ReviewProcess):
                raise TypeError("invalid Windows review launcher process")
            process = candidate
            job.assign(process._handle)
            assigned = True
            process.communicate(
                json.dumps({"arguments": arguments, "prompt": prompt}), timeout=timeout
            )
            returncode = process.returncode
            if type(returncode) is not int:
                raise TypeError("invalid Windows review launcher exit code")
            return returncode
    finally:
        try:
            job.terminate()
        except BaseException as terminate_error:
            close_error = None
            try:
                # terminateに失敗した場合はkill-on-close handleを閉じて子孫を終了する。
                job.close()
            except BaseException as error:
                close_error = error
            if process is not None:
                try:
                    if process.poll() is None:
                        process.kill()
                    if not assigned:
                        process.stdin.close()
                    process.communicate()
                except BaseException as error:
                    if close_error is None:
                        close_error = error
                try:
                    process._handle.Close()
                except BaseException as error:
                    if close_error is None:
                        close_error = error
            if close_error is not None:
                raise terminate_error from close_error
            raise
        else:
            try:
                if process is not None:
                    try:
                        if process.poll() is None and not assigned:
                            process.kill()
                        process.communicate()
                    finally:
                        process._handle.Close()
            finally:
                try:
                    job.wait_empty()
                finally:
                    job.close()


if __name__ == "__main__" and sys.argv[1:] == [LAUNCHER_ARGUMENT]:
    raise SystemExit(_launcher())
