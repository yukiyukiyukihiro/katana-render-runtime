#!/usr/bin/env python3
"""完了CIとマージ済みrelease PRを公開対象のSHAへ固定する。"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib
from completed_release_binding import (
    verified_merged_pr_binding as verified_merged_pr_binding, verify as verify,
    verify_publication_target as verify_publication_target,
)
from completed_release_runs import (
    CI_PATH as CI_PATH, Fetch as Fetch, JsonObject as JsonObject, NATIVE_JOBS as NATIVE_JOBS,
    PAIRED_JOB as PAIRED_JOB, RELEASE as RELEASE, SHA as SHA, api as api,
    complete as complete, integer_value as integer_value, json_object as json_object,
    json_object_rows as json_object_rows, json_string as json_string,
    latest_generation as latest_generation, merge_generation as merge_generation,
    object_field as object_field, pages as pages, positive_integer as positive_integer,
    preflight_generation as preflight_generation, require as require,
    string_field as string_field,
)


def bind_tree(root: Path, context: JsonObject, requested_version: str = "") -> None:
    if context["eligible"] != "true":
        return
    def git(*args: str) -> str:
        return subprocess.check_output(["git", "--no-replace-objects", "-C", str(root), *args], text=True).strip()
    sha = json_string(context.get("sha"), "invalid source SHA")
    tree = json_string(context.get("tree"), "invalid source tree SHA")
    version = json_string(context.get("version"), "invalid release version")
    require(git("rev-parse", f"{sha}^{{tree}}") == tree, "local tree differs from verified merge tree")
    subprocess.run(["git", "--no-replace-objects", "-C", str(root), "merge-base", "--is-ancestor", sha, "origin/master"], check=True)
    cargo = json_object(tomllib.loads(git("show", f"{sha}:Cargo.toml")), "invalid committed Cargo.toml")
    workspace = object_field(cargo, "workspace", "invalid committed Cargo workspace")
    package = object_field(workspace, "package", "invalid committed Cargo workspace package")
    cargo_version = json_string(package.get("version"), "invalid committed Cargo version")
    require("v" + cargo_version == version, "release branch and committed Cargo version differ")
    require(not requested_version or "v" + requested_version.removeprefix("v") == version, "requested release version differs")


def bind_acquisition(context: JsonObject, receipt: JsonObject, repository: str) -> None:
    require(context.get("eligible") == "true", "acquisition cannot authorize nonrelease context")
    run_id = integer_value(receipt.get("runId"), "acquired evidence generation differs from completed release context")
    run_attempt = integer_value(receipt.get("runAttempt"), "acquired evidence generation differs from completed release context")
    sha = json_string(context.get("sha"), "invalid source SHA")
    context_run_id = json_string(context.get("run_id"), "invalid completed release run ID")
    context_run_attempt = json_string(context.get("run_attempt"), "invalid completed release run attempt")
    require(receipt.get("repository") == repository and receipt.get("head") == sha and (str(run_id), str(run_attempt)) == (context_run_id, context_run_attempt), "acquired evidence generation differs from completed release context")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", default=os.environ.get("GITHUB_REPOSITORY", ""))
    parser.add_argument("--event", type=Path, default=Path(os.environ.get("GITHUB_EVENT_PATH", "")))
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--head", default=os.environ.get("GITHUB_SHA", ""))
    parser.add_argument("--version", default="")
    parser.add_argument("--github-output", type=Path)
    parser.add_argument("--acquisition-receipt", type=Path)
    parser.add_argument("--publication-target", action="store_true")
    args = parser.parse_args()
    try:
        event = json_object(json.loads(args.event.read_text()), "invalid event")
        trigger = event.get("workflow_run")
        if args.publication_target:
            require(args.acquisition_receipt is None, "publication target does not accept test evidence")
            pull_request = event.get("pull_request")
            expected_pr = None
            if pull_request is not None:
                pull = json_object(pull_request, "invalid release merge event")
                require(event.get("action") == "closed" and pull.get("merged") is True and pull.get("merge_commit_sha") == args.head, "invalid release merge event")
                expected_pr = positive_integer(pull.get("number"), "invalid release merge event PR")
            context = verify_publication_target(api, args.repository, args.head, expected_pr)
        elif trigger:
            trigger_object = json_object(trigger, "foreign workflow_run source")
            trigger_repository = object_field(trigger_object, "head_repository", "foreign workflow_run source")
            require(trigger_repository.get("full_name") == args.repository, "foreign workflow_run source")
            trigger_sha = json_string(trigger_object.get("head_sha"), "invalid workflow_run source SHA")
            trigger_id = positive_integer(trigger_object.get("id"), "invalid workflow_run source generation")
            trigger_attempt = positive_integer(trigger_object.get("run_attempt"), "invalid workflow_run source generation")
            context = verify(api, args.repository, trigger_sha, trigger_id, trigger_attempt, True)
        else:
            context = verify(api, args.repository, args.head)
        bind_tree(args.repo, context, args.version)
        if args.acquisition_receipt:
            receipt = json_object(json.loads(args.acquisition_receipt.read_text()), "invalid acquisition receipt")
            bind_acquisition(context, receipt, args.repository)
        if args.github_output:
            with args.github_output.open("a") as output:
                output.writelines(f"{key}={value}\n" for key, value in context.items())
        print(json.dumps(context, sort_keys=True))
        return 0
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as error:
        print(f"completed release context rejected: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
