from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
import runtime_script_identity as identity_collector
import runtime_script_junit_outputs as junit_outputs
import runtime_script_result as result
import runtime_script_tool_fingerprint_inputs as pilot


PRODUCER = "runtime-unused-script-regression"


PILOT_COMPONENTS = frozenset(("sources", "packages", "resolver", "bun", "configurationAbsence",
                              "adapter", "semanticEnvironment"))


def _pilot_diagnostic(snapshot: Mapping[str, object]) -> dict[str, object]:
    diagnostic = snapshot.get("diagnostic")
    if not isinstance(diagnostic, dict) or set(diagnostic) != {
        "inputComponents", "environmentNames", "runtimeTool", "pythonContext"
    }:
        raise result.RuntimeScriptResultError("pilot diagnostic shape is invalid")
    components = diagnostic.get("inputComponents")
    names = diagnostic.get("environmentNames")
    if (not isinstance(components, dict) or set(components) != PILOT_COMPONENTS
            or any(not isinstance(value, str) or not identity_collector.SHA256_RE.fullmatch(value)
                   for value in components.values())
            or not isinstance(names, list)
            or any(not isinstance(name, str) or not name or not name.isprintable() or "=" in name
                   for name in names)
            or any(not isinstance(diagnostic.get(key), str)
                   or not identity_collector.SHA256_RE.fullmatch(str(diagnostic[key]))
                   for key in ("runtimeTool", "pythonContext"))):
        raise result.RuntimeScriptResultError("pilot diagnostic fields are invalid")
    return diagnostic


def _pilot_identity_digests(snapshot: Mapping[str, object]) -> dict[str, str | None]:
    fields = (
        "sourceManifestSha256", "sourceInputsSha256", "recipeSha256",
        "toolEnvironmentSha256", "inputSha256", "identitySha256",
    )
    digests: dict[str, str | None] = {}
    for field in fields:
        value = snapshot.get(field)
        digests[field] = (
            value if isinstance(value, str) and identity_collector.SHA256_RE.fullmatch(value)
            else None
        )
    return digests


def _pilot_reuse_attempt(repo: Path, snapshot: Mapping[str, object]) -> dict[str, object]:
    directory = repo / result.RECEIPT_DIRECTORY
    digests = _pilot_identity_digests(snapshot)
    return {
        "receiptExists": (directory / f"{pilot.PROFILE}.json").exists(),
        "currentJunitExists": (directory / f"{pilot.PROFILE}-current-group-001.xml").exists(),
        "receiptIdentityMatches": _pilot_receipt_identity_matches(repo, digests["identitySha256"]),
        "cacheable": snapshot.get("cacheable") is True,
        "identity": digests,
    }


def _pilot_receipt_identity_matches(repo: Path, identity: str | None) -> bool | None:
    if identity is None:
        return None
    relative = f"{result.RECEIPT_DIRECTORY}/{pilot.PROFILE}.json"
    try:
        receipt = json.loads(junit_outputs.read_output(repo, relative, pilot.PROFILE, ".json"))
    except (OSError, ValueError):
        return None
    if (
        not isinstance(receipt, dict)
        or set(receipt) != {"schema", "producer", "identitySha256", "epoch", "junitReports"}
        or receipt.get("schema") != result.SCHEMA
        or receipt.get("producer") != pilot.PROFILE
        or not isinstance(receipt.get("junitReports"), list)
        or any(not isinstance(receipt.get(key), str)
               or not identity_collector.SHA256_RE.fullmatch(receipt[key])
               for key in ("identitySha256", "epoch"))
    ):
        return None
    return bool(receipt["identitySha256"] == identity)
