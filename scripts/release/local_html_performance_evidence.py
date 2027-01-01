"""Owner-authenticated local HTML performance evidence; no private raw transport."""
from __future__ import annotations
import local_html_evidence_api
import local_html_scope

import platform
import subprocess
import time
from pathlib import Path
import local_macos_evidence as mac
import verify_html_performance_evidence as gate
from local_html_evidence_api import (
    collect as collect, verify_from_api as verify_from_api,
    verify_merged_from_api as verify_merged_from_api,
)
from local_html_payload import (
    require_measurement_host as require_measurement_host, valid as valid,
    valid_macos_version as valid_macos_version,
)
from local_html_scope import (
    COMMAND as COMMAND, DEFERRED_VISUAL_KIND as DEFERRED_VISUAL_KIND, MARKER as MARKER,
    REUSE_COMMAND as REUSE_COMMAND, SCHEMA as SCHEMA, V026_VISUAL_KIND as V026_VISUAL_KIND,
    VISUAL_COMMAND as VISUAL_COMMAND, VISUAL_KIND as VISUAL_KIND,
    VISUAL_KINDS as VISUAL_KINDS, VISUAL_OBSERVER_SHA256 as VISUAL_OBSERVER_SHA256,
    _current_source_digest as _current_source_digest, scope as scope,
    validate_visual as validate_visual, visual_kind_for_version as visual_kind_for_version,
    visual_scope as visual_scope, workspace_version as workspace_version,
)
from local_html_payload import _payload


def collect_visual(repository: str, number: int, manifest: Path, plan: Path) -> dict[str, object]:
    os_version = mac.macos_product_version()
    if platform.system() != "Darwin" or platform.machine() != "arm64" or mac.macos_major(os_version) != 27:
        raise mac.EvidenceError("visual collection requires macOS Apple Silicon 27")
    mac.require_standard_index_flags()
    if mac.git_status() or not mac.workflow_scope_supported():
        raise mac.EvidenceError("source or workflow is not eligible")
    visual_kind = visual_kind_for_version(local_html_scope.workspace_version())
    head = mac.run_git("rev-parse", "HEAD")
    source = mac.head_worktree_bytes_digest(head)
    workflow_sha = mac.workflow_digest()
    token = mac.gh_token()
    owner = mac.canonical_owner(mac.api_request(token, "GET", f"repos/{repository}"), repository)
    login = mac.api_request(token, "GET", "user")
    if not isinstance(login, dict) or login.get("login", "").lower() != owner.lower():
        raise mac.EvidenceError("repository owner required")
    base, pr_head = mac.validate_pr(mac.api_request(token, "GET", f"repos/{repository}/pulls/{number}"), repository, number)
    if head != pr_head or mac.run_git("merge-base", base, head) != base:
        raise mac.EvidenceError("PR source differs")
    proof = validate_visual(manifest.resolve(), plan.resolve())
    if (mac.git_status() or mac.run_git("rev-parse", "HEAD") != head or mac.macos_product_version() != os_version or
            mac.head_worktree_bytes_digest(head) != source or mac.workflow_digest() != workflow_sha or
            mac.validate_pr(mac.api_request(token, "GET", f"repos/{repository}/pulls/{number}"), repository, number) != (base, head)):
        raise mac.EvidenceError("source or PR changed during visual verification")
    return {"schema": SCHEMA, "repository": repository, "pull_request": number, "base_sha": base,
            "head_sha": head, "workflow_sha256": workflow_sha, "scope_sha256": visual_scope(workflow_sha, visual_kind),
            "completed_at": mac.utc_now(), "command": VISUAL_COMMAND, "verification_kind": visual_kind,
            "platform": "macos-arm64", "os_version": os_version, **proof}


def ci_reused_local_evidence(jobs: list[dict[str, object]]) -> bool:
    paired = [job for job in jobs if job.get("name") == "Native paired HTML time and RSS nonregression"]
    if len(paired) != 1:
        return False
    steps = gate._objects(paired[0].get("steps", []), "paired job steps")
    return any(step.get("name") == "Report local HTML performance evidence"
               and step.get("conclusion") == "success" for step in steps)


def require_fresh_measurement_if_local_expired(jobs: list[dict[str, object]]) -> None:
    gate.require(not ci_reused_local_evidence(jobs),
                 "local HTML performance evidence expired or changed; rerun the required CI job for fresh measurement")


def main() -> int:
    import argparse
    import sys
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--pr", type=int)
    parser.add_argument("--base")
    parser.add_argument("--head")
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--reuse-request", type=Path)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--verify-merged-head")
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--visual", action="store_true")
    parser.add_argument("--visual-manifest", type=Path)
    parser.add_argument("--visual-plan", type=Path)
    args = parser.parse_args()
    try:
        if args.verify_merged_head is not None:
            if args.verify or args.publish or args.bundle or args.reuse_request or args.pr is not None or args.base or args.head or args.visual_manifest or args.visual_plan:
                raise mac.EvidenceError("invalid merged verification arguments")
            accepted = (platform.system() == "Darwin" and platform.machine() == "arm64"
                        and local_html_evidence_api.verify_merged_from_api(args.repository, args.verify_merged_head,
                                                   hosted_macos=mac.macos_product_version(), visual=args.visual))
            mac.output_reuse(accepted, __import__("os").environ.get("GITHUB_OUTPUT"))
            return 0
        if args.pr is None:
            raise mac.EvidenceError("PR number is required")
        if args.verify:
            if args.publish or args.bundle or args.reuse_request or args.visual_manifest or args.visual_plan or not args.base or not args.head:
                raise mac.EvidenceError("invalid verification arguments")
            accepted = (platform.system() == "Darwin" and platform.machine() == "arm64"
                        and local_html_evidence_api.verify_from_api(args.repository, args.pr, args.base, args.head,
                                            hosted_macos=mac.macos_product_version(), visual=args.visual))
            mac.output_reuse(accepted, __import__("os").environ.get("GITHUB_OUTPUT"))
            return 0
        if args.visual:
            if args.bundle or args.reuse_request or args.visual_manifest is None or args.visual_plan is None:
                raise mac.EvidenceError("visual manifest and plan are required")
            payload = collect_visual(args.repository, args.pr, args.visual_manifest, args.visual_plan)
        elif args.bundle is None or args.visual_manifest is not None or args.visual_plan is not None:
            raise mac.EvidenceError("bundle is required")
        else:
            payload = collect(args.repository, args.pr, args.bundle.resolve(),
                              args.reuse_request.absolute() if args.reuse_request is not None else None)
        if args.publish:
            token = mac.gh_token()
            base = gate._text(payload.get("base_sha"), "PR base")
            head = gate._text(payload.get("head_sha"), "PR head")
            if local_html_evidence_api.verify_from_api(args.repository, args.pr, base, head, visual=args.visual):
                print("A fresh local HTML proof already exists")
                return 0
            comments = mac.read_comments_api(token, args.repository, args.pr)
            for comment in comments:
                if not isinstance(comment, dict) or not isinstance(comment.get("body"), str):
                    continue
                if not comment["body"].startswith(MARKER):
                    continue
                prior = _payload(comment)
                if prior is None:
                    raise mac.EvidenceError("malformed HTML evidence marker")
                if (all(prior.get(key) == payload[key] for key in
                        ("repository", "pull_request", "base_sha", "head_sha", "workflow_sha256", "scope_sha256"))
                        and not mac.is_expired_receipt(comment, prior, int(time.time()))):
                    raise mac.EvidenceError("ambiguous current HTML evidence")
            posted = mac.api_request(token, "POST", f"repos/{args.repository}/issues/{args.pr}/comments",
                                     {"body": MARKER + "\n" + mac.canonical(payload).decode()})
            user = posted.get("user") if isinstance(posted, dict) else None
            owner = mac.canonical_owner(mac.api_request(token, "GET", f"repos/{args.repository}"), args.repository)
            posted_login = user.get("login") if isinstance(user, dict) else None
            if (not isinstance(posted_login, str) or posted_login.lower() != owner.lower()
                    or posted.get("author_association") != "OWNER"
                    or not local_html_evidence_api.verify_from_api(args.repository, args.pr, base, head, visual=args.visual)):
                raise mac.EvidenceError("published HTML evidence was not independently verified")
        kind = "visual" if args.visual else "performance"
        print(f"Local HTML {kind} evidence validated" + (" and published" if args.publish else ""))
        return 0
    except (mac.EvidenceError, ValueError, TypeError, KeyError, OSError, RuntimeError,
            subprocess.SubprocessError) as error:
        print(f"local HTML performance evidence failed: {type(error).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
