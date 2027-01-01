from __future__ import annotations
import json
import subprocess
from pathlib import Path
import native_coverage_result as coverage_result
import native_nextest_coverage_commands as nextest_coverage_commands


def _fixture_report_path(root: Path, domain: str) -> Path:
    name = "root.json" if domain == "root" else f"{domain}.json"
    return root / coverage_result.REPORT_DIRECTORY / name


def write_fixture_report(root: Path, domain: str, count: int = 12, covered: int = 12,
                         percent: float = 100.0, *,
                         segments: list[list[object]] | None = None) -> None:
    if segments is None:
        segments = [[1, 1, 1, True, True, False], [2, 1, 0, False, False, False]]
    report = {
        "type": "llvm.coverage.json.export",
        "version": "2.0.1",
        "data": [{
            "files": [{"filename": str(root / "private" / "source.rs"), "segments": segments}],
            "totals": {"lines": {"count": count, "covered": covered, "percent": percent}},
        }],
    }
    _fixture_report_path(root, domain).write_text(json.dumps(report), encoding="utf-8")


def initialize_fixture_repository(root: Path) -> tuple[str, dict[str, str], dict[str, str]]:
    for relative in coverage_result.SOURCE_INPUTS:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"input:{relative}\n", encoding="utf-8")
    repository = Path(__file__).resolve().parents[2]
    for relative in nextest_coverage_commands.ROOT_TEST_ONLY_SHA256:
        path = root / relative
        path.write_bytes((repository / relative).read_bytes())
        path.chmod(0o644)
    test_only_source = root / "scripts/html/performance-harness/src/main_tests.rs"
    test_only_source.parent.mkdir(parents=True, exist_ok=True)
    test_only_source.write_text("#![cfg(test)]\n", encoding="utf-8")
    (root / ".gitignore").write_text("tmp/\n", encoding="utf-8")
    fixture_source = root / "private" / "source.rs"
    fixture_source.parent.mkdir()
    fixture_source.write_text("fn fixture() {}\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "KRR coverage fixture"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "coverage-fixture@example.invalid"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-qm", "fixture source"], cwd=root, check=True)
    tested_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=root, check=True, text=True, capture_output=True,
    ).stdout.strip()
    report_root = root / coverage_result.REPORT_DIRECTORY
    report_root.mkdir(parents=True)
    for domain in ("root", "baseline", "candidate"):
        write_fixture_report(root, domain)
    profile = {
        key: f"profile-{index}"
        for index, key in enumerate(
            key for key in coverage_result.PROFILE_KEYS
            if key not in {"environmentSha256", "testThreads"}
        )
    }
    profile["environmentSha256"] = "a" * 64
    profile["testThreads"] = "2"
    tools = {key: f"tool {index}.0" for index, key in enumerate(coverage_result.TOOL_KEYS)}
    return tested_sha, profile, tools
