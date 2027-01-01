from __future__ import annotations

import json
import shutil
from moon_probe_execution import (
    events,
    invoke,
    miss,
    verify_coverage,
)
from moon_probe_fixture import (
    MoonFixture,
)
from moon_probe_inputs import (
    digest,
)
from moon_probe_tasks import (
    settings,
)


def exercise_cache(ctx: MoonFixture) -> None:
    settings(ctx)
    miss(ctx, "unit-first")
    before = events(ctx, "unit")
    original_report = (ctx.fixture_root / ".outputs/unit.json").read_bytes()
    invoke(ctx, "unit-repeat", "unit")
    assert events(ctx, "unit") == before, "Same input did not skip execution"
    (ctx.fixture_root / ".outputs/unit.json").unlink()
    invoke(ctx, "unit-restore", "unit")
    assert (
        events(ctx, "unit") == before
        and (ctx.fixture_root / ".outputs/unit.json").read_bytes() == original_report
    ), "Output was not restored from real moon cache"
    for filename, label in [
        ("moon-cache-subject.ts", "source-change"),
        ("moon-cache-subject.test.ts", "test-change"),
    ]:
        path = ctx.fixture_root / filename
        path.write_bytes(
            ctx.originals[path] + "\n// キャッシュ入力の変更を検証する。\n".encode()
        )
        miss(ctx, label)
    ctx.config["revision"] = "changed"
    ctx.config_path.write_text(json.dumps(ctx.config))
    miss(ctx, "config-change")
    ctx.lock_path.write_text(json.dumps({"revision": "changed"}))
    miss(ctx, "lock-change")
    ctx.environment["CACHE_CONTRACT_ENV"] = "changed"
    miss(ctx, "environment-change")
    settings(ctx, "changed")
    miss(ctx, "task-config-change")
    ctx.config["staticFailure"] = True
    ctx.config_path.write_text(json.dumps(ctx.config))
    before_heavy = events(ctx, "heavy")
    invoke(ctx, "static-failure", "heavy", succeeds=False)
    assert events(ctx, "static") > 0 and events(ctx, "heavy") == before_heavy, (
        "Heavy task ran despite failed static dependency"
    )
    before_failure = events(ctx, "failure")
    invoke(ctx, "failure-first", "failure", succeeds=False)
    invoke(ctx, "failure-repeat", "failure", succeeds=False)
    assert events(ctx, "failure") == before_failure + 2, (
        "Failed result was reused as success"
    )
    ctx.config["staticFailure"] = False
    ctx.config_path.write_text(json.dumps(ctx.config))
    invoke(ctx, "coverage-first", "coverage")
    lcov = ctx.fixture_root / ".outputs/coverage/lcov.info"
    coverage_hash = digest(lcov)
    assert verify_coverage(lcov, coverage_hash), (
        "Real Bun LCOV has uncovered/absent lines"
    )
    before = events(ctx, "coverage")
    lcov.unlink()
    invoke(ctx, "coverage-restore", "coverage")
    assert events(ctx, "coverage") == before and verify_coverage(lcov, coverage_hash), (
        "Real LCOV was not restored without rerunning coverage"
    )
    lcov.write_text(lcov.read_text() + "DA:999,0\n")
    assert not verify_coverage(lcov, coverage_hash), "Tampered LCOV was accepted"
    invoke(ctx, "coverage-tampered-hit", "coverage")
    if verify_coverage(lcov, coverage_hash):
        tamper_behavior = "moon restored original LCOV"
    else:
        tamper_behavior = (
            "moon retained tampered LCOV; KRR-specific verifier rejected it"
        )
    ctx.results.append(
        {
            "label": "coverage-tamper-rejected",
            "passed": True,
            "coverage_sha256": coverage_hash,
            "moon_behavior": tamper_behavior,
        }
    )
    shutil.copyfile(lcov, ctx.run_dir / "lcov-after-tampered-hit.info")
    lcov.unlink()
    invoke(ctx, "coverage-recover", "coverage")
    assert events(ctx, "coverage") == before and verify_coverage(lcov, coverage_hash), (
        "Rejected LCOV could not be restored from real cache"
    )
    shutil.copyfile(lcov, ctx.run_dir / "lcov-verified.info")
    ctx.results.append(
        {
            "label": "coverage-canonical-artifact",
            "path": str(ctx.run_dir / "lcov-verified.info"),
            "sha256": coverage_hash,
        }
    )
