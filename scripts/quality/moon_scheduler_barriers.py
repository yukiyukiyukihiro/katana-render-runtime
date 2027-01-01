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
    SCHEDULER_NATIVE_PHASES,
    SCHEDULER_PRE_LINT_PHASES,
    scheduler_failure_barrier_is_closed,
    scheduler_success_order_valid,
)
from moon_probe_tasks import (
    settings_scheduler,
)


def exercise_barriers(ctx: MoonFixture) -> None:
    settings_scheduler(ctx, static_failure=True)
    ctx.events_path.write_text("")
    invoke(ctx, "scheduler-cheap-failure-barrier", "unit-test", succeeds=False)
    failure_phases = [
        json.loads(line)["phase"] for line in ctx.events_path.read_text().splitlines()
    ]
    assert "static" in failure_phases and len(failure_phases) == len(
        set(failure_phases)
    ), f"The failing biome leaf did not emit exactly one event: {failure_phases}"
    assert set(failure_phases) <= set(SCHEDULER_PRE_LINT_PHASES), (
        f"A downstream task ran after a cheap static failure: {failure_phases}"
    )
    assert scheduler_failure_barrier_is_closed(failure_phases), (
        "A final-static producer, consumer, or native task ran after Biome failure"
    )
    ctx.results.append(
        {
            "label": "scheduler-cheap-failure-barrier",
            "passed": True,
            "event_phases": failure_phases,
            "blocked_phases": list(SCHEDULER_BARRIER_PHASES),
        }
    )

    settings_scheduler(ctx, static_failure=False, acquisition_failure=True)
    ctx.events_path.write_text("")
    invoke(ctx, "scheduler-acquisition-failure-barrier", "unit-test", succeeds=False)
    acquisition_phases = [
        json.loads(line)["phase"] for line in ctx.events_path.read_text().splitlines()
    ]
    assert acquisition_phases.count("failure") == 1, (
        "Acquisition failure event missing"
    )
    assert acquisition_phases.index(
        "rust-facts-host-prebuild"
    ) < acquisition_phases.index("failure")
    assert all(
        phase not in acquisition_phases for phase in SCHEDULER_NATIVE_PHASES
    ), f"Consumer or native ran after failed acquisition: {acquisition_phases}"
    ctx.results.append(
        {
            "label": "scheduler-acquisition-failure-barrier",
            "passed": True,
            "event_phases": acquisition_phases,
            "blocked_phases": list(SCHEDULER_NATIVE_PHASES),
        }
    )

    settings_scheduler(ctx, static_failure=True, expect_failure=True)
    ctx.events_path.write_text("")
    invoke(ctx, "scheduler-expectFailure-counterexample", "unit-test")
    counterexample_phases = [
        json.loads(line)["phase"] for line in ctx.events_path.read_text().splitlines()
    ]
    assert scheduler_success_order_valid(counterexample_phases), (
        f"expectFailure counterexample event order changed: {counterexample_phases}"
    )
    assert not scheduler_failure_barrier_is_closed(counterexample_phases), (
        "expectFailure counterexample did not demonstrate the barrier bypass"
    )
    assert all(
        phase in counterexample_phases for phase in SCHEDULER_BARRIER_PHASES
    ), "expectFailure counterexample no longer reaches every downstream phase"
    ctx.results.append(
        {
            "label": "scheduler-expectFailure-counterexample-refused",
            "passed": True,
            "event_phases": counterexample_phases,
            "refused_as_barrier_preserving": True,
        }
    )
