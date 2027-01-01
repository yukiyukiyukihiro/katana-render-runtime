from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path
from typing import TypedDict


ROOT = Path(__file__).resolve().parents[2]
FIXTURE_SOURCE = ROOT / "tests/fixtures/quality-cache"
ASSESSMENT = ROOT / "tmp/html-fidelity/test-cache-library-assessment-20261012-r1"
DIRECT_INPUT_EVIDENCE = ROOT / "tmp/quality/moon-tmp-durable-regression-r1"
DIRECT_INPUTS: list[str] = [
    "**/*",
    "!/docs/quality-gate-improvement-tasks.md",
    "!/tmp/**",
    "!/.moon/cache/**",
    "!/target/**",
    "!/crates/katana-render-runtime/target/**",
    "!**/.ruff_cache/**",
    "!**/.mypy_cache/**",
    "!**/.pytest_cache/**",
    "!**/__pycache__/**",
    "!/tests/fixtures/quality-cache/.moon/cache/**",
    "!/tests/fixtures/quality-cache/.outputs/**",
]
RUNTIME_UNUSED_LEAF_IDS = (
    "runtime-unused-fragment-loader",
    "runtime-unused-bundle-definitions",
    "runtime-unused-check",
    "runtime-unused-tool-fingerprint",
    "runtime-unused-mathjax",
    "runtime-unused-native-width",
    "runtime-unused-rust-classic",
)
RUNTIME_QUALITY_LEAF_IDS = (
    "runtime-quality-owned-source-inventory",
    "runtime-quality-owned-validation-contract",
)


MOON_TASK_CONTEXT_VARIABLES = (
    "MOON_CACHE_DIR",
    "MOON_PROJECT_ID",
    "MOON_PROJECT_ROOT",
    "MOON_PROJECT_SOURCE",
    "MOON_PROJECT_SNAPSHOT",
    "MOON_TARGET",
    "MOON_TASK_ID",
    "MOON_TASK_HASH",
    "MOON_WORKSPACE_ROOT",
    "MOON_WORKING_DIR",
)


class OptionalFixtureTask(TypedDict, total=False):
    outputs: list[str]
    options: dict[str, str | bool]
    deps: list[str]
    toolchains: list[str]
    checks: list[dict[str, str]]


class FixtureTask(OptionalFixtureTask):
    command: str | list[str]
    inputs: list[str]
    env: dict[str, str]


class DirectInputRunRecord(TypedDict):
    label: str
    status: str
    actionStatuses: list[str]
    exit_code: int
    hash_prefix: str
    hash: str
    target_state: str
    execution_count: int
    duration_ms: int
    log: str
    log_sha256: str
    report: str
    report_sha256: str
    hash_manifest: str
    hash_manifest_sha256: str
    input_paths: list[str]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def moon_json_object(value: object) -> dict[str, object]:
    assert isinstance(value, dict), "Moon JSON object is required"
    assert all(isinstance(key, str) for key in value), "Moon JSON keys must be strings"
    return {str(key): item for key, item in value.items()}


def initialize_isolated_git(workspace_dir: Path) -> None:
    subprocess.run(
        ["git", "init", "--quiet", "--initial-branch=master", str(workspace_dir)],
        check=True,
    )
    git = ["git", "-C", str(workspace_dir)]
    subprocess.run([*git, "config", "user.name", "Moon Cache Contract"], check=True)
    subprocess.run(
        [*git, "config", "user.email", "moon-cache-contract@example.invalid"],
        check=True,
    )
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run(
        [*git, "commit", "--quiet", "-m", "Create isolated Moon fixture"], check=True
    )
