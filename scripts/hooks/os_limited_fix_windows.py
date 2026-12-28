"""新規 Windows ランナーの専用領域で限定カバレッジを取得する。"""

from __future__ import annotations

import os
from pathlib import Path
import sys
import uuid

from os_limited_fix_command import run

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "build"))
import cargo_capacity_guard as guard
from windows_coverage_guard import admitted


def collect(root: Path, output: Path, env: dict[str, str], expression: str) -> str:
    target = root / "target"
    clean = ["cargo", "llvm-cov", "clean", "--workspace", "--profraw-only"]
    test = ["cargo", "llvm-cov", "nextest", "--workspace", "--all-targets", "--all-features",
            "--locked", "--cargo-profile", "krr-coverage", "--no-report", "--no-fail-fast",
            "--retries", "0", "--user-config-file", str(root / "scripts/release/nextest-local-user.toml"),
            "--test-threads=" + os.environ["TEST_THREADS"], "-E", expression]
    profile = {**env, "NEXTEST_STATE_DIR": str(target / "nextest-diagnostic-state"),
               "LLVM_PROFILE_FILE_NAME": f"krr-nextest-diagnostic-{uuid.uuid4()}-%4m.profraw"}
    run("just", "plantuml-install", run_dir=output)
    run("just", "runtime-bundle-check", run_dir=output)
    with admitted(root):
        guard.coverage_selection(root, target, "root", clean, env)
        guard.coverage_tool_version(root, clean)
        run("just", "--command", *clean, env=env, run_dir=output)
    with admitted(root):
        guard.coverage_diagnostic_selection(root, target, test, profile)
        guard.coverage_tool_version(root, test)
        guard.nextest_tool_version(root, test)
        return run("just", "--command", *test, env=profile, run_dir=output)
