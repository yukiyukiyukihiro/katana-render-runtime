from __future__ import annotations
import json
from pathlib import Path
import shutil
import subprocess
import sys
import cargo_capacity_guard as guard
from cargo_capacity_guard_active_profile_fixtures import (
    CompilerMessage,
    GuardReport,
    capacity_report,
    cargo_messages,
)


def build_call(
    root: Path, env: dict[str, str], release: bool = False
) -> tuple[subprocess.CompletedProcess[str], GuardReport | None]:
    env = dict(env, CARGO_CAPACITY_GUARD_ROOT=str(root))
    profile = "release" if release else "debug"
    cargo = shutil.which("cargo")
    if cargo is None:
        raise AssertionError("real Cargo is required")
    child = [cargo, "build", "--offline", "--message-format=json"]
    if release:
        child.append("--release")
    argv = [sys.executable, "-B", guard.__file__, "--retain-build-profile", profile,
            "--state", str(root / "state.json"), "--factor", "2", "--", *child]
    result = subprocess.run(argv, cwd=root, env=env, text=True, capture_output=True, timeout=60)
    report: GuardReport | None = None
    if result.returncode == 0:
        report_value: object = json.loads(result.stderr.splitlines()[0])
        report = capacity_report(report_value)
    return result, report


def artifacts(stdout: str) -> list[CompilerMessage]:
    return [row for row in cargo_messages(stdout) if row.get("reason") == "compiler-artifact"]
