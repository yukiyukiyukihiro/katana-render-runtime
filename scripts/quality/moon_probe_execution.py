from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from moon_probe_fixture import (
    MoonFixture,
)
from moon_probe_inputs import (
    digest,
)
from moon_probe_scheduler import (
    SCHEDULER_EVENT_PHASES,
)


def assert_source_fixture_unchanged(ctx: MoonFixture) -> None:
    changed = [
        path
        for path, expected in ctx.source_bytes.items()
        if Path(path).read_bytes() != expected
    ]
    assert not changed, f"Tracked Moon fixture sources changed: {changed}"


def events(ctx: MoonFixture, phase: str) -> int:
    return sum(
        json.loads(line)["phase"] == phase
        for line in ctx.events_path.read_text().splitlines()
    )


def invoke(ctx: MoonFixture, label: str, target: str, *, succeeds: bool = True) -> dict[str, object]:
    started = time.monotonic_ns()
    completed = subprocess.run(
        [
            *ctx.moon_command,
            "run",
            f"fixture:{target}",
            "--no-actions",
            "--summary",
            "detailed",
            "--color=false",
        ],
        cwd=ctx.fixture_root,
        env=ctx.environment,
        text=True,
        capture_output=True,
        check=False,
    )
    assert_source_fixture_unchanged(ctx)
    log = ctx.run_dir / f"{label}.log"
    log.write_text(completed.stdout + completed.stderr)
    record = {
        "label": label,
        "target": target,
        "exit_code": completed.returncode,
        "duration_ms": (time.monotonic_ns() - started) // 1_000_000,
        "log": str(log),
        "log_sha256": digest(log),
        "inputs": {
            str(path.relative_to(ctx.fixture_root)): digest(path)
            for path in (
                *ctx.originals,
                ctx.config_path,
                ctx.lock_path,
                ctx.fixture_root / "moon.yml",
            )
        },
        "environment": ctx.environment["CACHE_CONTRACT_ENV"],
        "events": {
            phase: events(ctx, phase)
            for phase in ("unit", "coverage", "static", "heavy", "failure")
        },
        "scheduler_events": {
            phase: events(ctx, phase) for phase in SCHEDULER_EVENT_PHASES
        },
    }
    ctx.results.append(record)
    assert (completed.returncode == 0) == succeeds, (
        f"{label}: exit={completed.returncode}; see {log}"
    )
    return record


def miss(ctx: MoonFixture, label: str) -> None:
    before = events(ctx, "unit")
    invoke(ctx, label, "unit")
    assert events(ctx, "unit") == before + 1, f"{label} did not execute changed inputs"


def verify_coverage(path: Path, expected_hash: str) -> bool:
    if not path.is_file() or digest(path) != expected_hash:
        return False
    lines = path.read_text().splitlines()
    counts = [int(line.split(",")[1]) for line in lines if line.startswith("DA:")]
    return bool(counts) and all(count > 0 for count in counts)
