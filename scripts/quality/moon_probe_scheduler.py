from __future__ import annotations

from moon_probe_inputs import (
    RUNTIME_QUALITY_LEAF_IDS,
)


SCHEDULER_DEPENDENCIES: dict[str, list[str]] = {
    "unit-test": ["runtime-asset-script-test"],
    "runtime-asset-script-test": [
        "runtime-asset-script-other",
        "runtime-unused-script-regression",
    ],
    "runtime-unused-script-regression": [
        "runtime-quality-owned-source-inventory-producer",
        "runtime-quality-owned-validation-contract-producer",
    ],
    "runtime-quality-owned-source-inventory-producer": ["runtime-classic-generation-evidence"],
    "runtime-quality-owned-validation-contract-producer": ["runtime-classic-generation-evidence"],
    "runtime-asset-script-other": ["runtime-classic-generation-evidence"],
    "runtime-classic-generation-evidence": ["runtime-asset-script-preflight"],
    "runtime-asset-script-preflight": ["mathjax-owned-evidence"],
    "mathjax-owned-evidence": ["static", "rust-facts-host-prebuild"],
    "rust-facts-host-prebuild": ["capacity-admission"],
    "capacity-admission": ["source-static-foundation"],
    "static": ["source-static", "dependency-leak"],
    "source-static": ["source-static-foundation", "biome", "test-source-reachability"],
    "source-static-foundation": [
        "runtime-bundle-check",
        "runtime-asset-check",
        "fmt-check",
        "typecheck",
        "python-lint",
        "python-typecheck",
        "shell-lint",
        "html-performance-lock-pin-check",
        "duplication-check",
        "html-harness-contract-check",
        "owned-validation-contract-check",
        "mathjax-import-pin-preflight",
    ],
    "html-performance-lock-pin-check": [],
    "mathjax-import-pin-preflight": [],
    "runtime-bundle-check": [],
    "runtime-asset-check": [],
    "biome": ["rust-facts-host-prebuild"],
    "typecheck": [],
    "python-lint": [],
    "python-typecheck": [],
    "test-source-reachability": [],
    "shell-lint": [],
    "duplication-check": [],
    "html-harness-contract-check": [],
    "owned-validation-contract-check": [],
    "dependency-leak": ["lint"],
    "ast-lint": ["fmt-check", "source-static"],
    "lint": ["ast-lint"],
    "fmt-check": [],
}
SCHEDULER_NOOP_TASKS = {
    "static",
    "source-static",
    "source-static-foundation",
}
SCHEDULER_TASK_OPTIONS: dict[str, str | bool] = {
    "cache": False,
    "runInCI": "always",
    "shell": False,
    "allowFailure": False,
    "expectFailure": False,
}
SCHEDULER_EVENT_PHASES = (
    "runtime-bundle-check",
    "runtime-asset-check",
    "fmt-check",
    "typecheck",
    "python-lint",
    "python-typecheck",
    "shell-lint",
    "html-performance-lock-pin-check",
    "duplication-check",
    "html-harness-contract-check",
    "owned-validation-contract-check",
    "mathjax-import-pin-preflight",
    "test-source-reachability",
    "capacity-admission",
    "rust-facts-host-prebuild",
    "static",
    "ast-lint",
    "lint",
    "dependency-leak",
    "mathjax-owned-evidence",
    "runtime-asset-script-preflight",
    "runtime-classic-generation-evidence",
    "runtime-asset-script-other",
    "runtime-quality-owned-source-inventory-producer",
    "runtime-quality-owned-validation-contract-producer",
    "runtime-unused-script-regression",
    "runtime-asset-script-test",
    "unit-test",
)
SCHEDULER_FOUNDATION_PHASES = SCHEDULER_EVENT_PHASES[:12]
SCHEDULER_PRE_LINT_PHASES = SCHEDULER_EVENT_PHASES[:16]
SCHEDULER_BARRIER_PHASES = (
    "lint",
    "ast-lint",
    "dependency-leak",
    "mathjax-owned-evidence",
    "runtime-asset-script-preflight",
    "runtime-classic-generation-evidence",
    "runtime-asset-script-other",
    "runtime-unused-script-regression",
    "runtime-quality-owned-source-inventory-producer",
    "runtime-quality-owned-validation-contract-producer",
    "runtime-asset-script-test",
    "unit-test",
)
SCHEDULER_NATIVE_PHASES = (
    "runtime-asset-script-preflight",
    "runtime-classic-generation-evidence",
    "runtime-asset-script-other",
    "runtime-unused-script-regression",
    "runtime-quality-owned-source-inventory-producer",
    "runtime-quality-owned-validation-contract-producer",
    "runtime-asset-script-test",
    "unit-test",
)


def scheduler_success_order_valid(phases: list[str]) -> bool:
    if len(phases) != len(SCHEDULER_EVENT_PHASES) or set(phases) != set(
        SCHEDULER_EVENT_PHASES
    ):
        return False
    positions = {phase: phases.index(phase) for phase in phases}
    return (
        all(
            positions[phase] < positions["capacity-admission"]
            for phase in SCHEDULER_FOUNDATION_PHASES
        )
        and positions["test-source-reachability"] < positions["static"]
        and positions["capacity-admission"] < positions["rust-facts-host-prebuild"]
        and positions["rust-facts-host-prebuild"]
        < positions["static"]
        < positions["ast-lint"]
        < positions["lint"]
        < positions["dependency-leak"]
        < positions["mathjax-owned-evidence"]
        < positions["runtime-asset-script-preflight"]
        < positions["runtime-classic-generation-evidence"]
        and positions["runtime-classic-generation-evidence"]
        < positions["runtime-asset-script-other"]
        and positions["runtime-asset-script-other"]
        < positions["runtime-asset-script-test"]
        and positions["runtime-classic-generation-evidence"]
        < positions["runtime-unused-script-regression"]
        < positions["runtime-asset-script-test"]
        and all(
            positions["runtime-classic-generation-evidence"]
            < positions[f"{leaf}-producer"]
            < positions["runtime-unused-script-regression"]
            for leaf in RUNTIME_QUALITY_LEAF_IDS
        )
        and positions["runtime-asset-script-test"] < positions["unit-test"]
    )


def scheduler_failure_barrier_is_closed(phases: list[str]) -> bool:
    return all(phase not in phases for phase in SCHEDULER_BARRIER_PHASES)
