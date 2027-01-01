from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import NamedTuple
import verify_html_performance_evidence as gate
import html_performance_frozen_binary as binary_freeze

from producer_input_types import FilePin


class ArmBuildResult(NamedTuple):
    configs: list[Path]
    binary: Path
    binary_sha256: str
    proof: gate.JsonObject
    pins: list[FilePin]


def _bytes(value: object, label: str) -> bytes:
    if not isinstance(value, bytes):
        raise ValueError(label + " must be bytes")
    return value


expected_build = gate.expected_build
cargo_build_artifacts = gate.cargo_build_artifacts
# Mermaidのビルド証跡からも同じ実行ファイル固定処理を利用する。
freeze_binary = binary_freeze.freeze_binary


def _guard_python_pin() -> gate.JsonObject:
    launcher = Path(sys.executable)
    gate.require(launcher.is_absolute() and str(launcher) == sys.executable and launcher.is_file()
                 and os.access(launcher, os.X_OK), "guard Python launcher is invalid")
    executable = launcher.resolve(strict=True)
    gate.require(executable.is_file() and not executable.is_symlink() and os.access(executable, os.X_OK),
                 "guard Python executable is invalid")
    return {"launcher": str(launcher), "executable": {"path": str(executable), "sha256": gate.sha256(executable)}}
