from __future__ import annotations
import html_performance_python_identity
import local_html_payload
import local_html_scope
import verify_completed_release_context

import importlib.metadata
import platform
import subprocess
import time
from pathlib import Path
from typing import cast
import local_macos_evidence as mac
import html_performance_memory_policy as memory_policy
import html_performance_source_reuse_cli as reuse_cli
import verify_html_performance_evidence as gate
from local_html_payload import _payload, valid, valid_macos_version
from local_html_scope import (
    COMMAND, MARKER, REUSE_COMMAND, SCHEMA, VISUAL_KINDS, scope, visual_kind_for_version,
    visual_scope,
)


def verify_from_api(repository: str, number: int, base: str, head: str, *,
                    hosted_macos: str | None = None, merge_head: str | None = None,
                    visual: bool = False) -> bool:
    try:
        if not mac.workflow_scope_supported():
            return False
        token = mac.gh_token()
        def snapshot() -> tuple[str, object, object, list[object]]:
            owner = mac.canonical_owner(mac.api_request(token, "GET", f"repos/{repository}"), repository)
            pr = mac.api_request(token, "GET", f"repos/{repository}/pulls/{number}")
            if mac.validate_pr(pr, repository, number, merge_head=merge_head) != (base, head):
                raise mac.EvidenceError("PR changed")
            compare = mac.api_request(token, "GET", f"repos/{repository}/compare/{base}...{head}")
            if not mac.base_is_merged(compare, base):
                raise mac.EvidenceError("base is not merged")
            comments = mac.read_comments_api(token, repository, number)
            return owner, pr, compare, comments
        first, second = snapshot(), snapshot()
        if mac.canonical(first) != mac.canonical(second):
            return False
        workflow_sha = mac.workflow_digest()
        visual_kind = visual_kind_for_version(local_html_scope.workspace_version()) if visual else None
        if visual_kind is None:
            expected_scope = scope(workflow_sha)
        else:
            expected_scope = visual_scope(workflow_sha, visual_kind)
        now = int(time.time())
        marked = [item for item in first[3] if isinstance(item, dict)
                  and isinstance(item.get("body"), str) and item["body"].startswith(MARKER)]
        if any(_payload(item) is None for item in marked):
            return False
        current = [item for item in marked if (p := _payload(item)) is not None
                   and p.get("repository") == repository and p.get("pull_request") == number
                   and p.get("base_sha") == base and p.get("head_sha") == head
                   and p.get("workflow_sha256") == workflow_sha and p.get("scope_sha256") == expected_scope
                   and (p.get("verification_kind") == visual_kind if visual else p.get("verification_kind") not in VISUAL_KINDS)
                   and not mac.is_expired_receipt(item, p, now)]
        return len(current) == 1 and valid(current[0], repository, number, base, head,
                                           workflow_sha, first[0], now, hosted_macos=hosted_macos)
    except (mac.EvidenceError, ValueError, TypeError, KeyError, OSError, RuntimeError,
            subprocess.SubprocessError):
        return False


def verify_merged_from_api(repository: str, merge_head: str, *,
                           hosted_macos: str | None = None, visual: bool = False) -> bool:
    try:
        if not mac.workflow_scope_supported():
            return False
        token = mac.gh_token()

        def fetch(path: str) -> object:
            return mac.api_request(token, "GET", path)

        binding = verify_completed_release_context.verified_merged_pr_binding(fetch, repository, merge_head)
        if not verify_from_api(repository, *binding, hosted_macos=hosted_macos, merge_head=merge_head, visual=visual):
            return False
        return verify_completed_release_context.verified_merged_pr_binding(fetch, repository, merge_head) == binding
    except (mac.EvidenceError, ValueError, TypeError, KeyError, OSError, RuntimeError,
            subprocess.SubprocessError):
        return False


def collect(repository: str, number: int, directory: Path,
            reuse_request: Path | None = None) -> dict[str, object]:
    os_version = mac.macos_product_version()
    if platform.system() != "Darwin" or platform.machine() != "arm64" or not valid_macos_version(os_version):
        raise mac.EvidenceError("local collection requires macOS Apple Silicon")
    host_platform = platform.platform()
    mac.require_standard_index_flags()
    if mac.git_status() or not mac.workflow_scope_supported():
        raise mac.EvidenceError("source or workflow is not eligible")
    head = mac.run_git("rev-parse", "HEAD")
    source = mac.head_worktree_bytes_digest(head)
    workflow_sha = mac.workflow_digest()
    token = mac.gh_token()
    owner = mac.canonical_owner(mac.api_request(token, "GET", f"repos/{repository}"), repository)
    login = mac.api_request(token, "GET", "user")
    login_name = login.get("login") if isinstance(login, dict) else None
    if not isinstance(login_name, str) or login_name.lower() != owner.lower():
        raise mac.EvidenceError("repository owner required")
    pr_path = f"repos/{repository}/pulls/{number}"
    base, pr_head = mac.validate_pr(mac.api_request(token, "GET", pr_path), repository, number)
    if head != pr_head or mac.run_git("merge-base", base, head) != base:
        raise mac.EvidenceError("PR source differs")
    manifest_sha = gate.sha256(directory / "bundle.json")
    runtime_identity = html_performance_python_identity.installed_identity("1.18.1", "2.5.4")
    eligibility_sha: str | None = None
    verification_kind: str | None = None
    measured_head = head
    if reuse_request is None:
        result = gate.verify(directory, mac.ROOT,
                             memory_policy_version=memory_policy.CURRENT_ACCEPTANCE_POLICY_VERSION)
    else:
        eligibility_sha = gate.sha256(reuse_request)
        reuse_result = reuse_cli.verify_reuse_request(
            reuse_request, mac.ROOT, expected_measured_dir=directory,
            expected_measured_manifest_sha256=manifest_sha,
            expected_request_sha256=eligibility_sha,
            memory_policy_version=memory_policy.CURRENT_ACCEPTANCE_POLICY_VERSION,
        )
        gate.require(reuse_result.get("reuseEligibility") is True
                     and reuse_result.get("eligibleHead") == head,
                     "reuse eligibility does not match PR head")
        measured_head = gate._text(reuse_result.get("measuredHead"), "measured HEAD")
        gate.require(mac.SHA_RE.fullmatch(measured_head) is not None
                     and gate.Bundle(directory).manifest.get("head") == measured_head,
                     "reuse measured bundle head differs")
        reuse_kind = reuse_result.get("reuseKind")
        gate.require(reuse_kind in (None, *reuse_cli.ARTIFACT_REUSE_KINDS),
                     "unsupported reuse kind")
        verification_kind = ("documentation-source-reuse-v1" if reuse_kind is None
                             else cast(str, reuse_kind))
        result = gate._object(reuse_result.get("measuredResult"), "measured formal result")
        gate._require_formal_release_result(result)
        gate.require(gate.sha256(reuse_request) == eligibility_sha, "reuse request changed")
    gate._require_cli_current_memory(result, reused=False)
    if html_performance_python_identity.installed_identity("1.18.1", "2.5.4") != runtime_identity:
        raise mac.EvidenceError("scientific runtime changed during verification")
    local_html_payload.require_measurement_host(directory, host_platform)
    if (result.get("head") != measured_head or result.get("conditions") != 84
            or result.get("candidateConditions") != 84 or result.get("checks") != 1680):
        raise mac.EvidenceError("formal HTML84 result differs")
    mac.require_standard_index_flags()
    if (mac.git_status() or mac.run_git("rev-parse", "HEAD") != head
            or mac.head_worktree_bytes_digest(head) != source or mac.workflow_digest() != workflow_sha
            or not mac.workflow_scope_supported() or gate.sha256(directory / "bundle.json") != manifest_sha
            or mac.macos_product_version() != os_version or platform.platform() != host_platform
            or (reuse_request is not None and gate.sha256(reuse_request) != eligibility_sha)
            or mac.validate_pr(mac.api_request(token, "GET", pr_path), repository, number) != (base, head)
            or not mac.base_is_merged(mac.api_request(token, "GET", f"repos/{repository}/compare/{base}...{head}"), base)):
        raise mac.EvidenceError("source or PR changed during verification")
    projection: dict[str, object] = {"schema": SCHEMA, "repository": repository, "pull_request": number,
            "base_sha": base, "head_sha": head, "workflow_sha256": workflow_sha,
            "scope_sha256": scope(workflow_sha), "completed_at": mac.utc_now(),
            "command": REUSE_COMMAND if reuse_request is not None else COMMAND,
            "bundle_manifest_sha256": manifest_sha, "result_sha256": mac.sha256_bytes(mac.canonical(result)),
            "conditions": 84, "candidate_conditions": 84, "checks": 1680,
            "memory_policy_version": result["memoryPolicyVersion"],
            "formal_pass": True, "platform": "macos-arm64", "os_version": os_version,
            "tools": {"python": platform.python_version(), "scipy": importlib.metadata.version("scipy"),
                      "runtime_sha256": runtime_identity}}
    if reuse_request is not None:
        projection.update({"verification_kind": verification_kind, "measured_head": measured_head,
                           "eligibility_sha256": eligibility_sha})
    return projection
