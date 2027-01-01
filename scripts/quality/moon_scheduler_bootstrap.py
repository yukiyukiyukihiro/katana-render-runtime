from __future__ import annotations

import json
from moon_probe_execution import (
    invoke,
)
from moon_probe_fixture import (
    MoonFixture,
)
from moon_probe_scheduler import (
    SCHEDULER_BARRIER_PHASES,
    SCHEDULER_DEPENDENCIES,
    SCHEDULER_FOUNDATION_PHASES,
    SCHEDULER_PRE_LINT_PHASES,
    scheduler_failure_barrier_is_closed,
    scheduler_success_order_valid,
)
from moon_probe_tasks import (
    settings_scheduler,
)


def exercise_bootstrap(ctx: MoonFixture) -> None:
    settings_scheduler(ctx, static_failure=False)
    ctx.events_path.write_text("")
    invoke(ctx, "scheduler-exact-success", "unit-test")
    success_phases = [
        json.loads(line)["phase"] for line in ctx.events_path.read_text().splitlines()
    ]
    assert scheduler_success_order_valid(success_phases), (
        f"scheduler success order changed: {success_phases}"
    )
    ctx.results.append(
        {
            "label": "scheduler-exact-success",
            "passed": True,
            "production_task_count": len(SCHEDULER_DEPENDENCIES),
            "event_phases": success_phases,
            "verified": "foundation including the explicit harness lock pin check precedes host prebuild, Biome, AST, Clippy, dependency leak, evidence acquisition, Bun consumer, and native unit",
        }
    )

    settings_scheduler(ctx, static_failure=False, ast_failure=True)
    ctx.events_path.write_text("")
    invoke(ctx, "scheduler-ast-failure-barrier", "unit-test", succeeds=False)
    ast_failure_phases = [
        json.loads(line)["phase"] for line in ctx.events_path.read_text().splitlines()
    ]
    assert ast_failure_phases.count("failure") == 1, "AST failure event missing"
    assert set(SCHEDULER_PRE_LINT_PHASES) <= set(ast_failure_phases), (
        f"AST did not wait for the complete cheap static prerequisites: {ast_failure_phases}"
    )
    assert scheduler_failure_barrier_is_closed(ast_failure_phases), (
        f"Clippy, dependency-leak, evidence, or native work ran after AST failure: {ast_failure_phases}"
    )
    ctx.results.append(
        {
            "label": "scheduler-ast-failure-barrier",
            "passed": True,
            "event_phases": ast_failure_phases,
            "blocked_phases": list(SCHEDULER_BARRIER_PHASES),
        }
    )

    for label, failure_options, blocked_phases in [
        (
            "foundation",
            {"foundation_failure": True},
            (
                "capacity-admission",
                "rust-facts-host-prebuild",
                "static",
                *SCHEDULER_BARRIER_PHASES,
            ),
        ),
        (
            "preparation",
            {"preparation_failure": True},
            ("static", *SCHEDULER_BARRIER_PHASES),
        ),
        (
            "mathjax-pin-preflight",
            {"pin_preflight_failure": True},
            (
                "capacity-admission",
                "rust-facts-host-prebuild",
                "source-static-foundation",
                "biome",
                "source-static",
                "static",
                "ast-lint",
                "lint",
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
            ),
        ),
    ]:
        settings_scheduler(ctx, static_failure=False, **failure_options)
        ctx.events_path.write_text("")
        invoke(ctx, f"scheduler-{label}-failure-barrier", "unit-test", succeeds=False)
        bootstrap_failure_phases = [
            json.loads(line)["phase"]
            for line in ctx.events_path.read_text().splitlines()
        ]
        assert bootstrap_failure_phases.count("failure") == 1, (
            "Bootstrap failure event missing"
        )
        assert all(
            phase not in bootstrap_failure_phases for phase in blocked_phases
        ), (
            f"A downstream task ran after {label} failure: {bootstrap_failure_phases}"
        )
        if label == "preparation":
            assert set(SCHEDULER_FOUNDATION_PHASES) <= set(bootstrap_failure_phases)
        ctx.results.append(
            {
                "label": f"scheduler-{label}-failure-barrier",
                "passed": True,
                "event_phases": bootstrap_failure_phases,
                "blocked_phases": list(blocked_phases),
            }
        )
