from __future__ import annotations

import json
import platform
import subprocess
import tomllib
from pathlib import Path
import local_macos_evidence as mac
import verify_html_performance_evidence as gate


MARKER = "<!-- krr-local-html-performance:v1 -->"


SCHEMA = "krr-local-html-performance-v2"


COMMAND = "verify_html_performance_evidence.verify"


REUSE_COMMAND = "html_performance_source_reuse_cli.verify_reuse_request"


VISUAL_COMMAND = "catalog-stage90-validate-captures"


VISUAL_KIND = "v0.4.24-visual-v1"


DEFERRED_VISUAL_KIND = "v0.4.25-visual-v1"


V026_VISUAL_KIND = "v0.4.26-visual-v1"


VISUAL_KINDS = (VISUAL_KIND, DEFERRED_VISUAL_KIND, V026_VISUAL_KIND)


VISUAL_OBSERVER_SHA256 = "031c93c5e822ffd8d22121bb41ed139fb6fcc4e96f6aa1f43ea31ec36fb9242c"


def scope(workflow_sha: str) -> str:
    return mac.sha256_bytes(mac.canonical({"schema": SCHEMA, "command": COMMAND,
                                          "workflow_sha256": workflow_sha}))


def visual_scope(workflow_sha: str, verification_kind: str = VISUAL_KIND) -> str:
    scope = {"schema": SCHEMA, "command": VISUAL_COMMAND, "workflow_sha256": workflow_sha}
    if verification_kind != VISUAL_KIND:
        scope["verification_kind"] = verification_kind
    return mac.sha256_bytes(mac.canonical(scope))


def visual_kind_for_version(version: str) -> str:
    if version == "0.4.24":
        return VISUAL_KIND
    if version not in ("0.4.25", "0.4.26"):
        raise mac.EvidenceError("visual evidence is limited to v0.4.24 and deferred v0.4.25/v0.4.26")
    mode = subprocess.run(
        ["bash", str(mac.ROOT / "scripts/release/html-performance-publication-mode.sh"), version],
        cwd=mac.ROOT, text=True, capture_output=True, check=True,
    ).stdout.strip()
    if mode != "deferred-to-issue-106":
        raise mac.EvidenceError(f"v{version} visual evidence requires deferred HTML performance policy")
    return DEFERRED_VISUAL_KIND if version == "0.4.25" else V026_VISUAL_KIND


def workspace_version() -> str:
    with (mac.ROOT / "Cargo.toml").open("rb") as cargo:
        version = tomllib.load(cargo)["workspace"]["package"]["version"]
    if not isinstance(version, str):
        raise mac.EvidenceError("workspace version is invalid")
    return version


def _record(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise mac.EvidenceError(f"{label} is invalid")
    return value


def _sha(value: object, label: str) -> str:
    if not isinstance(value, str) or not mac.is_sha256(value):
        raise mac.EvidenceError(f"{label} SHA is invalid")
    return value


def _current_source_digest() -> str:
    result = subprocess.run(
        ["bun", "scripts/mermaid/native-source-manifest.ts", "--root", str(mac.ROOT)],
        cwd=mac.ROOT, text=True, capture_output=True, check=True,
    )
    return _sha(_record(json.loads(result.stdout), "current source manifest").get("digest"), "current source")


def validate_visual(manifest_path: Path, plan_path: Path) -> dict[str, object]:
    """Accept only the independent validator result, bound to current source and observer."""
    manifest_sha, plan_sha = gate.sha256(manifest_path), gate.sha256(plan_path)
    manifest = _record(json.loads(manifest_path.read_text(encoding="utf8")), "visual capture manifest")
    before = _record(manifest.get("producerContext"), "visual producer context")
    after = _record(manifest.get("producerContextAfter"), "visual producer context after")
    host = {"release": platform.release(), "version": platform.version()}
    if before.get("os") != host or after.get("os") != host:
        raise mac.EvidenceError("visual capture host differs from current macOS")
    source = _sha(_record(before.get("sourceManifest"), "visual source manifest").get("digest"), "visual source")
    if source != _sha(_record(after.get("sourceManifest"), "visual source manifest after").get("digest"), "visual source after") or source != _current_source_digest():
        raise mac.EvidenceError("visual capture source differs from current HEAD")
    conditions = manifest.get("conditions")
    if not isinstance(conditions, list) or len(conditions) != 84:
        raise mac.EvidenceError("visual capture does not contain 84 conditions")
    for condition in conditions:
        row = _record(condition, "visual condition")
        receipt_path = row.get("chromeReceiptPath")
        if not isinstance(receipt_path, str):
            raise mac.EvidenceError("visual condition receipt is absent")
        receipt_bytes = Path(receipt_path).read_bytes()
        if mac.sha256_bytes(receipt_bytes) != row.get("chromeReceiptSha256"):
            raise mac.EvidenceError("visual condition receipt SHA differs")
        receipt = _record(json.loads(receipt_bytes), "visual Chrome receipt")
        if receipt.get("browserExecutableSha256") != VISUAL_OBSERVER_SHA256:
            raise mac.EvidenceError("visual capture observer differs from CI pin")
    completed = subprocess.run(
        ["bun", "scripts/html/fidelity-acceptance-cli.ts", VISUAL_COMMAND,
         str(manifest_path), str(plan_path)],
        cwd=mac.ROOT, text=True, capture_output=True, check=True,
    )
    result = _record(json.loads(completed.stdout), "visual validation result")
    validated_conditions = result.get("conditions")
    if (result.get("schema") != "krr-html84-independent-stage90-validation-v1" or
            result.get("acceptance") is not True or result.get("threshold") != 90 or
            result.get("fontIdentityEquivalence") != "established" or
            not isinstance(validated_conditions, list) or len(validated_conditions) != 84 or
            result.get("manifestSha256") != manifest_sha or result.get("planSha256") != plan_sha or
            gate.sha256(manifest_path) != manifest_sha or gate.sha256(plan_path) != plan_sha):
        raise mac.EvidenceError("visual validation did not establish all HTML84 conditions")
    return {"capture_manifest_sha256": manifest_sha, "plan_sha256": plan_sha,
            "source_digest": source, "result_sha256": mac.sha256_bytes(mac.canonical(result)),
            "accepted_conditions": 84, "threshold": 90, "font_identity_equivalence": "established"}
