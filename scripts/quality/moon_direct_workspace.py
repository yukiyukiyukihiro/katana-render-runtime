from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from dataclasses import dataclass
from moon_probe_fixture import (
    MoonFixture,
)
from moon_probe_inputs import (
    DIRECT_INPUTS,
    ROOT,
    initialize_isolated_git,
)


@dataclass(frozen=True)
class DirectWorkspace:
    workspace_dir: Path
    ledger: Path
    policy_document: Path
    root_tmp: Path
    managed_tmp: Path
    managed_cache: Path
    executions: Path
    generated_inputs: dict[str, Path]


def prepare_direct_workspace(ctx: MoonFixture) -> DirectWorkspace:
    moon_version = json.loads((ROOT / "package.json").read_text())["devDependencies"]["@moonrepo/cli"]
    if not isinstance(moon_version, str) or not re.fullmatch(r"\d+\.\d+\.\d+", moon_version):
        raise ValueError("Moon CLI must have an exact version")
    workspace_dir = ctx.direct_run_dir / "workspace"
    (workspace_dir / ".moon").mkdir(parents=True)
    (workspace_dir / "tmp").mkdir()
    (workspace_dir / "scripts/tmp").mkdir(parents=True)
    (workspace_dir / "scripts/.moon/cache").mkdir(parents=True)
    (workspace_dir / ".gitignore").write_text("/.moon/cache/\n/tmp/\n")
    (workspace_dir / ".moon/workspace.yml").write_text(
        json.dumps(
            {
                "projects": {"probe": "."},
                "versionConstraint": f"={moon_version}",
                "telemetry": False,
                "hasher": {"ignorePatterns": ["!/.moon/cache/**"]},
                "pipeline": {
                    "installDependencies": False,
                    "syncProjects": False,
                    "syncWorkspace": False,
                },
                "vcs": {
                    "client": "git",
                    "defaultBranch": "master",
                    "sync": False,
                },
            }
        )
    )
    (workspace_dir / "source.txt").write_text("baseline source\n")
    ledger = workspace_dir / "docs/quality-gate-improvement-tasks.md"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text("baseline progress\n")
    policy_document = workspace_dir / "docs/coverage-policy.md"
    policy_document.write_text("baseline policy\n")
    root_tmp = workspace_dir / "tmp/generated.txt"
    root_tmp.write_text("baseline generated data\n")
    managed_tmp = workspace_dir / "scripts/tmp/managed.txt"
    managed_tmp.write_text("baseline managed script data\n")
    managed_cache = workspace_dir / "scripts/.moon/cache/managed.txt"
    managed_cache.write_text("baseline managed nested Moon cache data\n")
    generated_inputs = {
        "root target": workspace_dir / "target/build-output.txt",
        "runtime crate target": workspace_dir
        / "crates/katana-render-runtime/target/build-output.txt",
        "ruff cache": workspace_dir / ".ruff_cache/entry",
        "nested mypy cache": workspace_dir / "scripts/.mypy_cache/entry",
        "pytest cache": workspace_dir / "tests/.pytest_cache/entry",
        "Python bytecode": workspace_dir / "scripts/release/__pycache__/verify.cpython-314.pyc",
        "nested fixture Moon cache": workspace_dir
        / "tests/fixtures/quality-cache/.moon/cache/entry",
        "coverage LCOV temp": workspace_dir
        / "tests/fixtures/quality-cache/.outputs/coverage/.lcov.info.contract.tmp",
    }
    for label, generated_path in generated_inputs.items():
        generated_path.parent.mkdir(parents=True, exist_ok=True)
        generated_path.write_text(f"baseline {label}\n")
    executions = ctx.direct_run_dir / "executions.jsonl"
    command_code = (
        "from pathlib import Path; "
        f"Path({str(executions)!r}).open('a').write('ran\\n')"
    )
    (workspace_dir / "moon.yml").write_text(
        json.dumps(
            {
                "tasks": {
                    "hash-probe": {
                        "command": [
                            str(shutil.which("python3") or "python3"),
                            "-c",
                            command_code,
                        ],
                        "inputs": DIRECT_INPUTS,
                        "toolchains": ["system"],
                        "options": {
                            "cache": True,
                            "cacheKey": f"{ctx.direct_run_dir.name}-direct-inputs",
                            "shell": False,
                        },
                    }
                }
            }
        )
    )
    initialize_isolated_git(workspace_dir)
    return DirectWorkspace(
        workspace_dir=workspace_dir,
        ledger=ledger,
        policy_document=policy_document,
        root_tmp=root_tmp,
        managed_tmp=managed_tmp,
        managed_cache=managed_cache,
        executions=executions,
        generated_inputs=generated_inputs,
    )
