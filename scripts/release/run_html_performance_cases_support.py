from __future__ import annotations
import os
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
import run_html_performance as runner


class DistributionStub:
    def __init__(self, root: Path, version: str, files: tuple[str, ...]) -> None:
        self.root = root
        self.version = version
        self.files = files

    def locate_file(self, relative: str) -> Path:
        return self.root / relative


@contextmanager
def bootstrap_fixture(
    state: str = "existing",
    environment: dict[str, str] | None = None,
    failure: Exception | None = None,
) -> Iterator[tuple[Path, MagicMock]]:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        uv = root / "uv"
        uv.write_bytes(b"uv")
        venv = root / "stable-venv"
        if state == "existing":
            venv.mkdir()
            (venv / "pyvenv.cfg").write_text("existing", encoding="utf-8")
        elif state == "symlink":
            target = root / "target"
            target.mkdir()
            try:
                venv.symlink_to(target, target_is_directory=True)
            except OSError as error:
                raise unittest.SkipTest(f"directory symlinks unavailable: {error}") from error
        completed: subprocess.CompletedProcess[list[str]] = subprocess.CompletedProcess([], 0)
        with ExitStack() as stack:
            stack.enter_context(patch.object(runner, "ROOT", root))
            stack.enter_context(patch.object(runner, "VENV", venv))
            stack.enter_context(patch.object(shutil, "which", return_value=str(uv)))
            if environment is not None:
                stack.enter_context(patch.dict(os.environ, environment, clear=True))
            run = stack.enter_context(patch.object(subprocess, "run", return_value=completed, side_effect=failure))
            yield venv, run
