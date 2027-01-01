from __future__ import annotations
import script_identity_model
import script_tool_facts

import os
from pathlib import Path
from typing import cast
import runtime_script_profiles as profiles
import runtime_script_definitions_inputs as definitions
import runtime_script_recipe as recipe_reader
import runtime_script_result as result
import runtime_script_tool_fingerprint_inputs as pilot
from script_identity_model import (
    IdentityReport, SCHEMA, SHA256_RE, TOOL_FINGERPRINT, _CollectionFailure,
    _canonical_digest, _miss,
)
from script_tool_facts import _moon_context, _quality_tool_fingerprint


def _pilot_facts(repo: Path) -> tuple[str, dict[str, object]]:
    report = pilot.collect(repo, os.environ)
    digest = report.get("inventorySha256")
    if (report.get("schema") != pilot.SCHEMA or report.get("profile") != pilot.PROFILE
            or report.get("admission") != "candidate-only" or report.get("cacheable") is not False
            or report.get("inputsCollected") is not True or not isinstance(digest, str)
            or not SHA256_RE.fullmatch(digest)):
        raise _CollectionFailure("tool_profile_inputs_unavailable")
    tool = script_identity_model._run_json(repo, ["bun", TOOL_FINGERPRINT], "tool_fingerprint_unavailable")
    if (not isinstance(tool, dict) or tool.get("schema") != "krr-runtime-bundle-tool-fingerprint-v1"
            or not isinstance(tool.get("tools"), dict) or not isinstance(tool.get("environment"), list)):
        raise _CollectionFailure("tool_fingerprint_shape_unsupported")
    components = report.get("componentDigests")
    names = report.get("semanticEnvironmentNames")
    if (not isinstance(components, dict) or not isinstance(names, list)
            or any(not isinstance(name, str) for name in names)
            or any(not isinstance(value, str) or not SHA256_RE.fullmatch(value)
                   for value in components.values())):
        raise _CollectionFailure("tool_profile_diagnostics_unavailable")
    python_context = script_tool_facts._python_context()
    return digest, {"scope": pilot.SEMANTIC_SCOPE, "runtimeBundle": tool, **python_context,
                    "diagnostic": {"inputComponents": components, "environmentNames": names,
                                   "runtimeTool": _canonical_digest(tool),
                                   "pythonContext": _canonical_digest(python_context)}}


def _identity_from_facts(
    producer: str,
    source_digest: str,
    source_inputs_digest: str,
    recipe: recipe_reader.RuntimeScriptRecipe,
    fingerprint: dict[str, object],
    moon_task_hash: str | None,
) -> IdentityReport:
    tool_digest = _canonical_digest({key: value for key, value in fingerprint.items() if key != "diagnostic"})
    scope = (definitions.SEMANTIC_SCOPE if producer == definitions.PROFILE
             and fingerprint.get("scope") == definitions.SEMANTIC_SCOPE
             else pilot.SEMANTIC_SCOPE if producer == pilot.PROFILE
             else "krr-native-coverage-source-inputs-v1")
    input_digest = _canonical_digest(
        {
            "schema": scope if scope != "krr-native-coverage-source-inputs-v1"
                      else "krr-runtime-script-producer-input-v2",
            "producer": producer,
            "sourceInputsSha256": source_inputs_digest,
            "recipeSha256": recipe.recipe_sha256,
            "toolEnvironmentSha256": tool_digest,
        }
    )
    try:
        identity_digest = result.build_identity(producer, input_digest)
    except result.RuntimeScriptResultError:
        return _miss(producer, "producer_identity_rejected", moon_task_hash)
    return {
        "schema": SCHEMA,
        "producer": producer,
        "cacheable": True,
        "missReasons": [],
        "sourceManifestSha256": source_digest,
        "sourceInputsSha256": source_inputs_digest,
        "sourceInputScope": scope,
        "recipeSha256": recipe.recipe_sha256,
        "toolEnvironmentSha256": tool_digest,
        "inputSha256": input_digest,
        "identitySha256": identity_digest,
        "moonTaskHash": moon_task_hash,
        "diagnostic": cast(dict[str, object] | None, fingerprint.get("diagnostic")),
    }


def _collect_facts(
    repo: Path, producers: tuple[str, ...]
) -> tuple[
    str,
    str,
    dict[str, recipe_reader.RuntimeScriptRecipe],
    dict[str, object],
    tuple[str, dict[str, object]] | None,
    tuple[str, dict[str, object]] | None,
    str | None,
]:
    if not repo.is_absolute() or repo.resolve(strict=True) != repo:
        raise _CollectionFailure("repository_root_not_canonical")
    source_before, inputs_before = script_identity_model._source_state(repo)
    pilot_before = _shared_pilot_facts(repo, producers)
    definitions_before = _definitions_facts(repo, pilot_before) if definitions.PROFILE in producers else None
    quality = [producer for producer in producers if producer in pilot.QUALITY_PROFILES]
    if quality and len(producers) != 1:
        raise _CollectionFailure("mixed_quality_profiles_unsupported")
    has_broad_profile = (any(producer not in {pilot.PROFILE, definitions.PROFILE, *pilot.QUALITY_PROFILES}
                             for producer in producers)
                         or (definitions.PROFILE in producers and definitions_before is None))
    tool_before = (_quality_tool_fingerprint(repo, (source_before, inputs_before)) if quality
                   else script_tool_facts._tool_fingerprint(repo) if has_broad_profile else {})
    recipes = {
        producer: recipe_reader.read_runtime_script_recipe(repo, producer)
        for producer in producers
    }
    for producer, recipe in recipes.items():
        if recipe.recipe_name != profiles.producer_recipe(producer):
            raise _CollectionFailure("recipe_profile_mismatch")
    tool_after = (_quality_tool_fingerprint(repo, (source_before, inputs_before)) if quality
                  else script_tool_facts._tool_fingerprint(repo) if has_broad_profile else {})
    pilot_after = _shared_pilot_facts(repo, producers)
    definitions_after = _definitions_facts(repo, pilot_after) if definitions.PROFILE in producers else None
    source_after, inputs_after = script_identity_model._source_state(repo)
    if (
        source_before != source_after
        or inputs_before != inputs_after
        or tool_before != tool_after
        or pilot_before != pilot_after
        or definitions_before != definitions_after
    ):
        raise _CollectionFailure("source_changed_during_collection")
    _, moon_task_hash = _moon_context()
    return source_before, inputs_before, recipes, tool_before, pilot_before, definitions_before, moon_task_hash


def _shared_pilot_facts(repo: Path, producers: tuple[str, ...]) -> tuple[str, dict[str, object]] | None:
    if pilot.PROFILE not in producers and definitions.PROFILE not in producers:
        return None
    try:
        return _pilot_facts(repo)
    except _CollectionFailure:
        if pilot.PROFILE in producers:
            raise
        return None


def _definitions_facts(repo: Path, shared: tuple[str, dict[str, object]] | None) -> tuple[str, dict[str, object]] | None:
    if shared is None:
        return None
    try:
        digest = definitions.collect(repo)
    except (OSError, ValueError, TypeError):
        return None
    return _canonical_digest({"reviewed": digest, "runtime": shared[0]}), {
        "scope": definitions.SEMANTIC_SCOPE, "runtime": shared[1],
    }
