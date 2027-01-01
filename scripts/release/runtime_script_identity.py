"""Collect a conservative current identity for the runtime-unused test leaf."""
from __future__ import annotations
import script_identity_facts
import script_identity_model
import script_tool_facts

import argparse
import json
import sys
from pathlib import Path
from typing import cast
import runtime_script_profiles as profiles
import runtime_script_definitions_inputs as definitions
import runtime_script_recipe as recipe_reader
import runtime_script_tool_fingerprint_inputs as pilot
from script_identity_facts import _pilot_facts as _pilot_facts
from script_identity_model import (
    ALL_SCHEMA as ALL_SCHEMA, IdentityReport as IdentityReport,
    IdentityReports as IdentityReports, MATHJAX_EVIDENCE as MATHJAX_EVIDENCE,
    MOON_TASK_ID_RE as MOON_TASK_ID_RE, PREPARED_RUNTIME as PREPARED_RUNTIME,
    PROFILE as PROFILE, RUST_FACTS_HOST as RUST_FACTS_HOST, SCHEMA as SCHEMA,
    SHA256_RE as SHA256_RE, TOOL_FINGERPRINT as TOOL_FINGERPRINT,
    _CollectionFailure as _CollectionFailure, _canonical_digest as _canonical_digest,
    _digest_bytes as _digest_bytes, _miss as _miss, _run_json as _run_json,
    _source_state as _source_state,
)
from script_tool_facts import (
    _mathjax_evidence_fingerprint as _mathjax_evidence_fingerprint,
    _python_context as _python_context, _quality_fingerprint as _quality_fingerprint,
    _runtime_bundle_fingerprint as _runtime_bundle_fingerprint,
    _rust_host_fingerprint as _rust_host_fingerprint, _tool_fingerprint as _tool_fingerprint,
)
from script_identity_facts import (
    _collect_facts, _definitions_facts, _identity_from_facts, _shared_pilot_facts,
)
from script_tool_facts import _moon_context, _quality_tool_fingerprint


def _read_execution_facts(
    repo: Path, producer: str
) -> tuple[str, str, recipe_reader.RuntimeScriptRecipe, dict[str, object]]:
    if not repo.is_absolute() or repo.resolve(strict=True) != repo:
        raise _CollectionFailure("repository_root_not_canonical")
    source_digest, source_inputs_digest = script_identity_model._source_state(repo)
    recipe = recipe_reader.read_runtime_script_recipe(repo, producer)
    if recipe.recipe_name != profiles.producer_recipe(producer):
        raise _CollectionFailure("recipe_profile_mismatch")
    if producer == pilot.PROFILE:
        source_inputs_digest, tool = script_identity_facts._pilot_facts(repo)
    elif producer == definitions.PROFILE:
        facts = _definitions_facts(repo, _shared_pilot_facts(repo, (producer,)))
        if facts is not None:
            source_inputs_digest, tool = facts
        else:
            tool = script_tool_facts._tool_fingerprint(repo)
    elif producer in pilot.QUALITY_PROFILES:
        tool = _quality_tool_fingerprint(repo, (source_digest, source_inputs_digest))
    else:
        tool = script_tool_facts._tool_fingerprint(repo)
    return source_digest, source_inputs_digest, recipe, tool


def collect_execution_snapshot(repo: Path, producer: str) -> IdentityReport:
    """Read one execution-side identity snapshot; callers must pair it around a run."""
    if producer not in profiles.accepted_producers():
        return _miss(producer, "unknown_profile")
    _, moon_task_hash = _moon_context()
    try:
        source_digest, source_inputs_digest, recipe, fingerprint = _read_execution_facts(
            repo, producer
        )
    except (OSError, _CollectionFailure, recipe_reader.RuntimeScriptRecipeError) as error:
        return _miss(producer, _collection_miss_reason(error), moon_task_hash)
    return _identity_from_facts(
        producer, source_digest, source_inputs_digest, recipe, fingerprint, moon_task_hash
    )


def collect_fixed_leaf_identity_reports(repo: Path) -> dict[str, IdentityReport]:
    """Collect all fixed leaf identities behind one conservative stability window."""
    producers = tuple(profiles.RUNTIME_SCRIPT_PROFILES)
    try:
        (
            source_digest,
            source_inputs_digest,
            recipes,
            fingerprint,
            pilot_facts,
            definitions_facts,
            moon_task_hash,
        ) = _collect_facts(repo, producers)
    except (OSError, _CollectionFailure, recipe_reader.RuntimeScriptRecipeError) as error:
        reason = _collection_miss_reason(error)
        return {producer: _miss(producer, reason) for producer in producers}
    return {
        producer: _identity_from_facts(
            producer,
            source_digest,
            definitions_facts[0] if producer == definitions.PROFILE and definitions_facts is not None
            else pilot_facts[0] if producer == pilot.PROFILE and pilot_facts is not None else source_inputs_digest,
            recipes[producer],
            definitions_facts[1] if producer == definitions.PROFILE and definitions_facts is not None
            else pilot_facts[1] if producer == pilot.PROFILE and pilot_facts is not None else fingerprint,
            moon_task_hash,
        )
        for producer in producers
    }


def _fixed_leaf_identity_envelope(value: object) -> IdentityReports:
    producers = tuple(profiles.RUNTIME_SCRIPT_PROFILES)
    if not isinstance(value, dict) or set(value) != set(producers):
        raise _CollectionFailure("fixed_leaf_identity_set_invalid")
    identities: list[IdentityReport] = []
    for producer in producers:
        report = value.get(producer)
        if (
            not isinstance(report, dict)
            or report.get("schema") != SCHEMA
            or report.get("producer") != producer
        ):
            raise _CollectionFailure("fixed_leaf_identity_report_invalid")
        identities.append(cast(IdentityReport, report))
    return {"schema": ALL_SCHEMA, "identities": identities}


def collect_all_identity_reports(repo: Path) -> IdentityReports:
    reports = collect_fixed_leaf_identity_reports(repo)
    return _fixed_leaf_identity_envelope(reports)


def _collection_miss_reason(
    error: OSError | _CollectionFailure | recipe_reader.RuntimeScriptRecipeError,
) -> str:
    if isinstance(error, _CollectionFailure):
        return error.reason
    if isinstance(error, recipe_reader.RuntimeScriptRecipeError):
        return str(error)
    return "repository_unavailable"


def collect_identity_report(repo: Path, producer: str) -> IdentityReport:
    """Return current source, recipe and tool identity; unknown inputs are a cache miss."""
    if producer not in profiles.accepted_producers():
        return _miss(producer, "unknown_profile")
    moon_task_hash: str | None = None
    try:
        _, moon_task_hash = _moon_context()
        (
            before,
            source_inputs_digest,
            recipes,
            fingerprint,
            pilot_facts,
            definitions_facts,
            moon_task_hash,
        ) = _collect_facts(repo, (producer,))
    except (OSError, _CollectionFailure, recipe_reader.RuntimeScriptRecipeError) as error:
        return _miss(producer, _collection_miss_reason(error), moon_task_hash)
    return _identity_from_facts(
        producer, before,
        definitions_facts[0] if definitions_facts is not None else pilot_facts[0]
        if producer == pilot.PROFILE and pilot_facts is not None else source_inputs_digest,
        recipes[producer], definitions_facts[1] if definitions_facts is not None else pilot_facts[1]
        if producer == pilot.PROFILE and pilot_facts is not None else fingerprint, moon_task_hash
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--producer")
    selection.add_argument("--all", action="store_true")
    args = parser.parse_args(argv)
    if args.all:
        try:
            report: IdentityReport | IdentityReports = collect_all_identity_reports(args.repo)
        except _CollectionFailure as error:
            parser.error(error.reason)
    elif args.producer is not None:
        report = collect_identity_report(args.repo, args.producer)
    else:
        parser.error("select --producer or --all")
    sys.stdout.write(json.dumps(report, sort_keys=True, separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
