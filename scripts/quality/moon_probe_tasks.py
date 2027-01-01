from __future__ import annotations

import json
from moon_probe_fixture import (
    MoonFixture,
)
from moon_probe_inputs import (
    FixtureTask,
)
from moon_probe_scheduler import (
    SCHEDULER_DEPENDENCIES,
    SCHEDULER_NOOP_TASKS,
    SCHEDULER_TASK_OPTIONS,
)


def settings(ctx: MoonFixture, extra_key: str = "baseline", *, cas_integrity: bool = False) -> None:
    tasks: dict[str, FixtureTask] = {
        "unit": {
            "command": [str(ctx.bun), "test", "./moon-cache-subject.test.ts"],
            "inputs": ctx.inputs,
            "outputs": [".outputs/unit.json"],
            "env": {**ctx.common_env, "CONTRACT_PHASE": "unit"},
        },
        "coverage": {
            "command": [
                str(ctx.bun),
                "test",
                "--coverage",
                "--coverage-reporter=lcov",
                "--coverage-dir",
                ".outputs/coverage",
                "./moon-cache-subject.test.ts",
            ],
            "inputs": ctx.inputs,
            "outputs": [".outputs/coverage.json", ".outputs/coverage/lcov.info"],
            "env": {**ctx.common_env, "CONTRACT_PHASE": "coverage"},
        },
        "static": {
            "command": [str(ctx.bun), "run", "moon-cache-task.ts", "static"],
            "inputs": ctx.inputs,
            "env": ctx.common_env,
            "options": {"cache": False},
        },
        "heavy": {
            "command": [str(ctx.bun), "run", "moon-cache-task.ts", "heavy"],
            "inputs": ctx.inputs,
            "env": ctx.common_env,
            "deps": ["static"],
            "options": {"cache": False},
        },
        "failure": {
            "command": [str(ctx.bun), "run", "moon-cache-task.ts", "failure"],
            "inputs": ctx.inputs,
            "env": ctx.common_env,
        },
    }
    for task in tasks.values():
        task["toolchains"] = ["system"]
        task["checks"] = [
            {"check": "fingerprint", "script": f"{ctx.bun} --version", "hash": "stdout"}
        ]
        task.setdefault("options", {})["cacheKey"] = f"{ctx.run_dir.name}-{extra_key}"
        task["options"]["shell"] = False
    if cas_integrity:
        tasks["before-unit"] = {
            "command": [
                str(ctx.bun),
                "-e",
                "require('node:fs').rmSync('.outputs/unit.json', { force: true })",
            ],
            "inputs": [],
            "env": ctx.common_env,
            "options": {"cache": False, "shell": False},
            "toolchains": ["system"],
        }
        tasks["unit"]["deps"] = ["before-unit"]
    (ctx.fixture_root / "moon.yml").write_text(json.dumps({"tasks": tasks}))


def settings_scheduler(ctx: MoonFixture,
    *,
    static_failure: bool,
    expect_failure: bool = False,
    acquisition_failure: bool = False,
    foundation_failure: bool = False,
    preparation_failure: bool = False,
    pin_preflight_failure: bool = False,
    ast_failure: bool = False,
) -> None:
    ctx.config["staticFailure"] = static_failure
    ctx.config_path.write_text(json.dumps(ctx.config))
    tasks: dict[str, FixtureTask] = {}
    for name, deps in SCHEDULER_DEPENDENCIES.items():
        command = (
            "noop"
            if name in SCHEDULER_NOOP_TASKS
            else [
                str(ctx.bun),
                str(ctx.fixture_root / "moon-cache-task.ts"),
                (
                    "failure"
                    if (
                        (acquisition_failure and name == "mathjax-owned-evidence")
                        or (
                            pin_preflight_failure
                            and name == "mathjax-import-pin-preflight"
                        )
                        or (foundation_failure and name == "typecheck")
                        or (
                            preparation_failure
                            and name == "rust-facts-host-prebuild"
                        )
                        or (ast_failure and name == "ast-lint")
                    )
                    else "static"
                    if name == "biome"
                    else name
                ),
            ]
        )
        task: FixtureTask = {
            "command": command,
            "deps": deps,
            "env": ctx.common_env,
            "inputs": ctx.inputs,
            "toolchains": ["system"],
        }
        if expect_failure and name == "biome":
            task["options"] = {"expectFailure": True}
        tasks[name] = task
    (ctx.fixture_root / "moon.yml").write_text(
        json.dumps(
            {
                "taskOptions": SCHEDULER_TASK_OPTIONS,
                "tasks": tasks,
            }
        )
    )
