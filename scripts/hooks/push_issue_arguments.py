from __future__ import annotations

import argparse
from push_contract_types import ContractViolation, Issue
from push_github import _load_issue
from push_pr_check import validate_pr_range


def push_arguments() -> argparse.Namespace | None:
    parser = argparse.ArgumentParser(description="Validate Issue references on push")
    parser.add_argument(
        "--remote",
        help="the remote used by the current git push (pre-push hook $1)",
    )
    parser.add_argument(
        "--remote-url",
        help="the remote URL used by the current git push (pre-push hook $2)",
    )
    parser.add_argument(
        "--pr-number",
        type=int,
        help="validate this pull request's base..head range through GitHub metadata",
    )
    parser.add_argument(
        "--pr-base-sha",
        help="trusted pull request base SHA for --pr-number mode",
    )
    parser.add_argument(
        "--pr-head-sha",
        help="trusted pull request head SHA for --pr-number mode",
    )
    parser.add_argument(
        "--pr-branch",
        help="trusted pull request head branch for --pr-number mode",
    )
    parser.add_argument(
        "--repository",
        help="GitHub owner/repository for --pr-number mode",
    )
    arguments = parser.parse_args()

    pr_values = (
        arguments.pr_number,
        arguments.pr_base_sha,
        arguments.pr_head_sha,
        arguments.pr_branch,
        arguments.repository,
    )
    if any(value is not None for value in pr_values):
        if not all(value is not None for value in pr_values):
            raise ContractViolation(
                "PR range modeには--pr-number、--pr-base-sha、--pr-head-sha、"
                "--pr-branch、--repositoryがすべて必要です"
            )
        if arguments.remote is not None or arguments.remote_url is not None:
            raise ContractViolation("PR range modeで--remoteと--remote-urlは使用できません")
        cache: dict[int, Issue | None] = {}

        def load_issue(number: int) -> Issue | None:
            if number not in cache:
                cache[number] = _load_issue(arguments.repository, number)
            return cache[number]

        references = validate_pr_range(
            repository=arguments.repository,
            pr_number=arguments.pr_number,
            base_sha=arguments.pr_base_sha,
            head_sha=arguments.pr_head_sha,
            branch=arguments.pr_branch,
            issue_loader=load_issue,
        )
        print(
            "Issue contract passed: "
            f"targets={arguments.pr_branch}, "
            f"issues={','.join(f'#{number}' for number in sorted(references))}"
        )
        return None
    return arguments
