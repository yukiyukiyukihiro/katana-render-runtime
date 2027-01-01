from __future__ import annotations

import json
import re
from pathlib import Path
from typing import cast
import local_macos_evidence as mac
import html_performance_memory_policy as memory_policy
import html_performance_source_reuse_cli as reuse_cli
import verify_html_performance_evidence as gate
from local_html_scope import (
    COMMAND, MARKER, REUSE_COMMAND, SCHEMA, VISUAL_COMMAND, VISUAL_KINDS, scope,
    visual_scope,
)


def valid_macos_version(value: object) -> bool:
    if not isinstance(value, str) or re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,2}", value) is None:
        return False
    return int(value.split(".", 1)[0]) > 0


def require_measurement_host(directory: Path, host_platform: str) -> None:
    bundle = gate.Bundle(directory)
    attempts = gate._objects(bundle.manifest.get("attempts"), "performance attempts")
    gate.require(len(attempts) == 84, "measurement host requires all 84 conditions")
    for attempt in attempts:
        expected = bundle.json(attempt["expected"])
        endpoint = gate._object(expected.get("endpointRefs"), "measurement endpoints")
        before = bundle.json(endpoint.get("before"))
        tools = gate._object(before.get("toolContext"), "measurement tool context")
        manifest = bundle.json(attempt["pairManifest"])
        gate.require(tools.get("platform") == host_platform and manifest.get("platform") == host_platform,
                     "measurement platform differs from current host")


def _payload(comment: object) -> dict[str, object] | None:
    if not isinstance(comment, dict) or not isinstance(comment.get("body"), str):
        return None
    body = comment["body"]
    if not body.startswith(MARKER + "\n"):
        return None
    try:
        value = json.loads(body[len(MARKER) + 1:], object_pairs_hook=mac.reject_duplicate_keys)
        return cast(dict[str, object], value) if isinstance(value, dict) else None
    except (ValueError, TypeError):
        return None


def valid(comment: object, repository: str, number: int, base: str, head: str,
          workflow_sha: str, owner: str, now: int, *, hosted_macos: str | None = None) -> bool:
    value = _payload(comment)
    if not isinstance(comment, dict) or value is None:
        return False
    verification_kind = value.get("verification_kind")
    visual = verification_kind in VISUAL_KINDS
    if visual:
        keys = {"schema", "repository", "pull_request", "base_sha", "head_sha", "workflow_sha256",
                "scope_sha256", "completed_at", "command", "verification_kind", "platform", "os_version",
                "capture_manifest_sha256", "plan_sha256", "source_digest", "result_sha256",
                "accepted_conditions", "threshold", "font_identity_equivalence"}
        try:
            completed = mac.iso_timestamp(value.get("completed_at"))
            created = mac.iso_timestamp(comment.get("created_at"))
            updated = mac.iso_timestamp(comment.get("updated_at"))
        except mac.EvidenceError:
            return False
        user = comment.get("user")
        login = user.get("login") if isinstance(user, dict) else None
        return (set(value) == keys and isinstance(login, str) and login.lower() == owner.lower()
                and comment.get("author_association") == "OWNER" and value.get("schema") == SCHEMA
                and value.get("repository") == repository and type(value.get("pull_request")) is int and value.get("pull_request") == number
                and value.get("base_sha") == base and value.get("head_sha") == head
                and value.get("workflow_sha256") == workflow_sha
                and value.get("scope_sha256") == visual_scope(workflow_sha, str(verification_kind))
                and value.get("command") == VISUAL_COMMAND and value.get("platform") == "macos-arm64"
                and mac.macos_major(value.get("os_version")) == 27
                and (hosted_macos is None or mac.macos_major(hosted_macos) == 26)
                and all(mac.is_sha256(value.get(key)) for key in ("capture_manifest_sha256", "plan_sha256", "source_digest", "result_sha256"))
                and value.get("accepted_conditions") == 84 and value.get("threshold") == 90
                and value.get("font_identity_equivalence") == "established"
                and created == updated and abs(completed - created) <= 300 and 0 <= now - completed <= mac.FRESHNESS_SECONDS)
    keys = {"schema", "repository", "pull_request", "base_sha", "head_sha", "workflow_sha256",
            "scope_sha256", "completed_at", "command", "bundle_manifest_sha256", "result_sha256",
            "conditions", "candidate_conditions", "checks", "formal_pass", "platform", "os_version",
            "tools", "memory_policy_version"}
    kind = value.get("verification_kind")
    source_reuse = isinstance(kind, str) and kind in (
        "documentation-source-reuse-v1", *reuse_cli.ARTIFACT_REUSE_KINDS
    )
    if source_reuse:
        keys |= {"verification_kind", "measured_head", "eligibility_sha256"}
    user = comment.get("user")
    login = user.get("login") if isinstance(user, dict) else None
    raw_tools = value.get("tools")
    if not isinstance(raw_tools, dict):
        return False
    tools = cast(dict[str, object], raw_tools)
    if (set(value) != keys or not isinstance(login, str)
            or login.lower() != owner.lower()
            or comment.get("author_association") != "OWNER"
            or value.get("schema") != SCHEMA or value.get("repository") != repository
            or value.get("memory_policy_version") != memory_policy.CURRENT_ACCEPTANCE_POLICY_VERSION
            or type(value.get("pull_request")) is not int or value["pull_request"] != number
            or value.get("base_sha") != base or value.get("head_sha") != head
            or value.get("workflow_sha256") != workflow_sha or value.get("scope_sha256") != scope(workflow_sha)
            or value.get("command") != (REUSE_COMMAND if source_reuse else COMMAND)
            or (source_reuse and (not isinstance(value.get("measured_head"), str)
                                  or mac.SHA_RE.fullmatch(cast(str, value["measured_head"])) is None
                                  or not mac.is_sha256(value.get("eligibility_sha256"))))
            or value.get("platform") != "macos-arm64"
            or not valid_macos_version(value.get("os_version"))
            or (hosted_macos is not None and not mac.macos_proof_matches_host(
                value.get("os_version"), hosted_macos))
            or set(tools) != {"python", "scipy", "runtime_sha256"}
            or not isinstance(tools.get("python"), str)
            or not tools["python"]
            or tools.get("scipy") != "1.18.1"
            or not mac.is_sha256(tools.get("runtime_sha256"))
            or type(value.get("conditions")) is not int or value["conditions"] != 84
            or type(value.get("candidate_conditions")) is not int or value["candidate_conditions"] != 84
            or type(value.get("checks")) is not int or value["checks"] != 1680
            or value.get("formal_pass") is not True
            or not mac.is_sha256(value.get("bundle_manifest_sha256"))
            or not mac.is_sha256(value.get("result_sha256"))):
        return False
    try:
        completed = mac.iso_timestamp(value.get("completed_at"))
        created = mac.iso_timestamp(comment.get("created_at"))
        updated = mac.iso_timestamp(comment.get("updated_at"))
        return (created == updated and abs(completed - created) <= 300
                and 0 <= now - completed <= mac.FRESHNESS_SECONDS)
    except mac.EvidenceError:
        return False
