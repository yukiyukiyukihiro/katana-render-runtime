"""Bind the fixed runtime-unused Moon leaf to independently verified local results."""
from __future__ import annotations
import script_cache_validation

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path
import native_coverage_local_anchor as anchor
import runtime_script_identity as identity_collector
import runtime_script_interrupt as interrupt
import runtime_script_producer as producer_runner
import runtime_script_profiles as profiles
import runtime_script_recipe as recipe_reader
import runtime_script_result as result
import runtime_script_result_verify as result_verify
import runtime_script_tool_fingerprint_inputs as pilot
from script_cache_pilot import (
    PILOT_COMPONENTS as PILOT_COMPONENTS, PRODUCER as PRODUCER,
    _pilot_diagnostic as _pilot_diagnostic,
    _pilot_identity_digests as _pilot_identity_digests,
    _pilot_receipt_identity_matches as _pilot_receipt_identity_matches,
    _pilot_reuse_attempt as _pilot_reuse_attempt,
)
from script_cache_validation import (
    _validate_report as _validate_report, bound_identity as bound_identity,
    current_key as current_key, validate_all as validate_all,
    validate_current as validate_current,
)
from script_cache_validation import _stable_batch_validation


def ensure_all(repo: Path) -> dict[str, object]:
    invalid, validated = _stable_batch_validation(repo)
    for producer in invalid:
        run_current(repo, producer)
    if invalid:
        remaining, validated = _stable_batch_validation(repo)
        if remaining:
            raise result.RuntimeScriptResultError("recovered batch validation failed")
    report: dict[str, object] = {
        "schema": "krr-runtime-script-validation-all-v1",
        "producers": validated,
        "valid": True,
    }
    report["recovered"] = bool(invalid)
    return report


def run_current(repo: Path, producer: str = PRODUCER) -> dict[str, object]:
    before = identity_collector.collect_execution_snapshot(repo, producer)
    input_digest = before["inputSha256"]
    if (
        before["schema"] != identity_collector.SCHEMA
        or before["cacheable"] is not True
        or before.get("producer") != producer
        or not isinstance(input_digest, str)
    ):
        raise result.RuntimeScriptResultError("current producer inputs are unavailable")
    recipe = recipe_reader.read_runtime_script_recipe(repo, producer)
    if recipe.recipe_sha256 != before["recipeSha256"]:
        raise result.RuntimeScriptResultError("producer recipe changed before execution")
    run = producer_runner.run_runtime_script(repo, producer, input_digest, recipe)
    after = identity_collector.collect_execution_snapshot(repo, producer)
    identity_fields = (
        "producer",
        "sourceManifestSha256",
        "sourceInputsSha256",
        "sourceInputScope",
        "recipeSha256",
        "toolEnvironmentSha256",
        "inputSha256",
        "identitySha256",
    )
    if (
        after["schema"] != identity_collector.SCHEMA
        or after["cacheable"] is not True
        or any(before.get(field) != after.get(field) for field in identity_fields)
        or after.get("identitySha256") != run.identity_sha256
    ):
        anchor.invalidate(repo, producer, run.identity_sha256, run.epoch)
        raise result.RuntimeScriptResultError("producer inputs changed during execution")
    try:
        result_verify.verify_receipt(
            repo, producer, run.identity_sha256, run.epoch, repo / run.receipt_path
        )
    except (result.RuntimeScriptResultError, OSError, ValueError):
        anchor.invalidate(repo, producer, run.identity_sha256, run.epoch)
        raise
    report: dict[str, object] = {
        "schema": "krr-runtime-script-execution-v1",
        "producer": producer,
        "valid": True,
        "executedGroups": len(run.reports),
        "rawLogDirectory": run.raw_log_directory,
        "receiptPath": run.receipt_path,
    }
    if producer == pilot.PROFILE:
        report["diagnostic"] = _pilot_diagnostic(after)
    return report


def ensure_current(repo: Path, producer: str = PRODUCER) -> dict[str, object]:
    reuse_attempt: dict[str, object] | None = None
    try:
        lease, device, inode = producer_runner._lease(repo, producer)
        try:
            before = identity_collector.collect_identity_report(repo, producer)
            if producer == pilot.PROFILE:
                reuse_attempt = _pilot_reuse_attempt(repo, before)
            report: dict[str, object] = dict(script_cache_validation._validate_report(repo, producer, before))
            after = identity_collector.collect_identity_report(repo, producer)
            if before != after:
                raise result.RuntimeScriptResultError("reuse inputs changed during validation")
            script_cache_validation._validate_report(repo, producer, after)
            report["executedGroups"] = 0
            if producer == pilot.PROFILE:
                report["diagnostic"] = _pilot_diagnostic(after)
        finally:
            producer_runner._release_lease(lease, device, inode)
    except result.RuntimeScriptResultError:
        report = run_current(repo, producer)
        report["recovered"] = True
        if reuse_attempt is not None:
            report["reuseAttempt"] = reuse_attempt
        return report
    report["recovered"] = False
    if reuse_attempt is not None:
        report["reuseAttempt"] = reuse_attempt
    return report


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "operation", choices=("key", "validate", "validate-all", "ensure-all", "run", "ensure")
    )
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--producer", default=PRODUCER, choices=tuple(sorted(profiles.accepted_producers())))
    args = parser.parse_args(argv)
    try:
        operations: dict[str, Callable[[Path], object]] = {
            "key": lambda repo: current_key(repo, args.producer),
            "validate": lambda repo: validate_current(repo, args.producer),
            "run": lambda repo: run_current(repo, args.producer),
            "ensure": lambda repo: ensure_current(repo, args.producer),
        }
        report: object
        if args.operation == "validate-all":
            report = validate_all(args.repo)
        elif args.operation == "ensure-all":
            report = ensure_all(args.repo)
        else:
            report = operations[args.operation](args.repo)
    except (result.RuntimeScriptResultError, producer_runner.RuntimeScriptProducerError, OSError, ValueError) as error:
        interrupt.raise_if_interrupted()
        print(str(error), file=sys.stderr)
        return 1
    interrupt.raise_if_interrupted()
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))
    return 0


def main(argv: list[str] | None = None) -> int:
    with interrupt.interruptible():
        return _main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
