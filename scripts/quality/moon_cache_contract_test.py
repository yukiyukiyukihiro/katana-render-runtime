"""既存moonの結果cacheを、KRR専用の小fixtureで契約検証する。"""
from __future__ import annotations

import argparse
import json
import platform
import shutil
import subprocess
from pathlib import Path
from moon_cache_behavior import (
    exercise_cache,
)
from moon_cache_integrity import (
    run_cas_integrity_contract,
)
from moon_direct_scenarios import (
    verify_direct_input_contract,
)
from moon_probe_fixture import (
    prepare_fixture,
)
from moon_probe_inputs import (
    digest,
    moon_json_object,
)
from moon_scheduler_barriers import (
    exercise_barriers,
)
from moon_scheduler_bootstrap import (
    exercise_bootstrap,
)


def requested_scope(args: argparse.Namespace) -> str:
    if args.cas_integrity_only:
        return "cas-integrity"
    if args.direct_inputs_only:
        return "direct-inputs"
    return "full"


def main() -> int:
    if not __debug__:
        raise RuntimeError("Moon owner requires enabled Python assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--moon", nargs="+", required=True)
    parser.add_argument("--bun", type=Path, default=Path(shutil.which("bun") or "bun"))
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--cas-integrity-only", action="store_true")
    scope.add_argument("--direct-inputs-only", action="store_true")
    args = parser.parse_args()
    ctx = prepare_fixture(args)
    if args.cas_integrity_only:
        status = "failed"
        report_path = ctx.run_dir / "cas-integrity-receipt.json"
        preserved_paths = (
            ctx.fixture_root / "moon.yml",
            ctx.fixture_root / ".moon/workspace.yml",
            ctx.config_path,
            ctx.lock_path,
            ctx.events_path,
        )
        saved_files = {
            path: path.read_bytes() for path in preserved_paths if path.exists()
        }
        output_path = ctx.fixture_root / ".outputs/unit.json"
        saved_output = output_path.read_bytes() if output_path.exists() else None
        try:
            cas_result = run_cas_integrity_contract(ctx)
            ctx.results.append(cas_result)
            cache_observations = moon_json_object(cas_result.get("cache_observations"))
            if not cache_observations.get("corruption_rejected"):
                raise AssertionError("Moon accepted the corrupted CAS output blob")
            status = "passed"
        except Exception as error:
            ctx.results.append({"error": str(error)})
            raise
        finally:
            for path, content in saved_files.items():
                path.write_bytes(content)
            if saved_output is None:
                output_path.unlink(missing_ok=True)
            else:
                output_path.write_bytes(saved_output)
            report_path.write_text(
                json.dumps(
                    {
                        "status": status,
                        "owner_sha256": digest(Path(__file__).resolve()),
                        "fixture_only": True,
                        "krr_coverage_achievement": False,
                        "other_native_platforms_verified": False,
                        "fixture_root": str(ctx.fixture_root),
                        "tracked_fixture_source_sha256": ctx.source_pins,
                        "results": ctx.results,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n"
            )
            print(report_path)
        return 0

    status = "failed"
    try:
        if args.direct_inputs_only:
            ctx.results.append(
                {"label": "durable-direct-input-exclusion", **verify_direct_input_contract(ctx)}
            )
            status = "passed"
            return 0
        exercise_cache(ctx)
        exercise_bootstrap(ctx)
        exercise_barriers(ctx)
        direct_input_result = verify_direct_input_contract(ctx)
        ctx.results.append(
            {"label": "durable-direct-input-exclusion", **direct_input_result}
        )
        status = "passed"
    except Exception as error:
        status = "failed"
        ctx.results.append({"error": str(error)})
        raise
    finally:
        for path, content in ctx.originals.items():
            path.write_bytes(content)
        receipt = {
            "status": status,
            "owner_sha256": digest(Path(__file__).resolve()),
            "moon_version": subprocess.check_output(
                [*ctx.moon_command, "--version"], text=True
            ).strip(),
            "bun_version": subprocess.check_output(
                [str(ctx.bun), "--version"], text=True
            ).strip(),
            "platform": {"system": platform.system(), "machine": platform.machine()},
            "fixture_only": True,
            "requested_scope": requested_scope(args),
            "krr_coverage_achievement": False,
            "other_native_platforms_verified": False,
            "fixture_root": str(ctx.fixture_root),
            "tracked_fixture_source_sha256": ctx.source_pins,
            "results": ctx.results,
        }
        (ctx.run_dir / "receipt.json").write_text(
            json.dumps(receipt, ensure_ascii=False, indent=2) + "\n"
        )
        print(ctx.run_dir / "receipt.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
