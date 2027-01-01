from __future__ import annotations
import push_git

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from push_contract_types import ContractViolation, Issue, TreeEntries, _ZERO_SHA, is_release_branch
from push_updates import _read_push_input, parse_push_updates, pushed_branch_updates
from push_references import issue_numbers, parse_commit_messages
from push_path_status import parse_name_status_paths
from push_contract import _effective_release_issue_numbers, validate_contract
from push_github import _load_issue
from push_git import push_validation_range_base
from push_remote_urls import _remote_for_push, _repository_name
from push_remote_fetch import _bind_remote_default_ref
from push_local_ancestry import _local_commit_paths, _local_surviving_paths_at_head


def validate_branch_push(arguments: argparse.Namespace) -> int:
    repository = Path(push_git._run_git(Path.cwd(), "rev-parse", "--show-toplevel"))
    push_input = _read_push_input(sys.stdin)
    updates = parse_push_updates(push_input)
    branch = push_git._run_git(repository, "branch", "--show-current")
    if not updates and not branch:
        raise ContractViolation("空のpre-push入力ではcheckout branchが必要です")

    remote, pushed_remote_url = _remote_for_push(
        repository,
        remote_name=arguments.remote,
        remote_url=arguments.remote_url,
        fallback_branch=branch if not updates else None,
    )
    repository_name = _repository_name(pushed_remote_url)
    default_branch, default_ref = _bind_remote_default_ref(
        repository,
        remote=remote,
        pushed_remote_url=pushed_remote_url,
        repository_name=repository_name,
    )
    # A non-atomic multi-ref push may update the feature branch while the
    # default-branch update is rejected.  Always validate from the live
    # remote tip fetched above; a local default tip is not an accepted
    # substitute for the base of a feature range.
    default_range_base = default_ref
    push_updates = pushed_branch_updates(updates, default_branch=default_branch)
    pushed_remote_heads = {
        (remote_ref.removeprefix("refs/heads/"), local_sha): remote_sha
        for _local_ref, local_sha, remote_ref, remote_sha in updates
        if local_sha != _ZERO_SHA
        and remote_ref.startswith("refs/heads/")
        and remote_ref.removeprefix("refs/heads/") != default_branch
    }
    validation_targets: list[tuple[str, str, str]] = []
    for target_branch, target_revision in push_updates:
        remote_sha = pushed_remote_heads[(target_branch, target_revision)]
        range_base = default_range_base
        if not is_release_branch(target_branch):
            range_base = push_validation_range_base(
                repository,
                remote_sha=remote_sha,
                local_sha=target_revision,
                default_range_base=default_range_base,
            )
        validation_targets.append((target_branch, target_revision, range_base))
    if not validation_targets and not push_input.strip() and branch != default_branch:
        if not branch:
            raise ContractViolation("空のpre-push入力ではcheckout branchが必要です")
        validation_targets.append((branch, "HEAD", default_range_base))

    if not validation_targets:
        if branch == default_branch:
            print(f"Issue contract skipped on default branch: {branch}")
        else:
            print("Issue contract skipped: no branch push updates")
        return 0

    issue_cache: dict[int, Issue | None] = {}

    def load_issue(number: int) -> Issue | None:
        if number not in issue_cache:
            issue_cache[number] = _load_issue(repository_name, number)
        return issue_cache[number]

    local_edge_cache: dict[tuple[str, str], tuple[tuple[str, tuple[str, ...]], ...]] = {}
    local_tree_cache: dict[str, TreeEntries] = {}
    all_references: set[int] = set()
    for target_branch, target_revision, range_base in validation_targets:
        commit_output = push_git._run_git(
            repository,
            "log",
            "--reverse",
            "-z",
            "--format=%B",
            f"{range_base}..{target_revision}",
        )
        commit_messages = parse_commit_messages(commit_output)
        if is_release_branch(target_branch):
            commit_shas = push_git._run_git(
                repository,
                "log",
                "--reverse",
                "--format=%H",
                f"{range_base}..{target_revision}",
            ).splitlines()
            if len(commit_shas) != len(commit_messages):
                raise ContractViolation("release commit provenanceが不完全です")
        else:
            commit_shas = []
        changed_output = push_git._run_git(
            repository,
            "diff",
            "--name-status",
            "-z",
            "--find-renames",
            "--find-copies",
            "--find-copies-harder",
            f"{range_base}...{target_revision}",
        )
        changed_paths = parse_name_status_paths(changed_output)
        if is_release_branch(target_branch):
            refs_by_commit = [
                (
                    commit_shas[index],
                    issue_numbers(commit_messages[index], repository_name),
                )
                for index in range(len(commit_shas))
            ]

            def local_surviving_paths(
                sha: str,
                paths: Sequence[str],
                revision: str = target_revision,
            ) -> list[str]:
                return _local_surviving_paths_at_head(
                    repository,
                    sha,
                    revision,
                    paths,
                    local_edge_cache,
                    local_tree_cache,
                )

            effective = _effective_release_issue_numbers(
                repository=repository_name,
                references_by_commit=refs_by_commit,
                net_paths=changed_paths,
                issue_loader=load_issue,
                commit_paths=lambda sha: _local_commit_paths(repository, sha),
                commit_surviving_paths=local_surviving_paths,
            )
            if not effective:
                raise ContractViolation("release範囲にOPEN Issue参照がありません")
            all_references.update(effective)
        else:
            for message in commit_messages:
                all_references.update(issue_numbers(message, repository_name))

        validate_contract(
            branch=target_branch,
            default_branch=default_branch,
            repository=repository_name,
            commit_messages=commit_messages,
            changed_paths=changed_paths,
            issue_loader=load_issue,
            release_issue_numbers=effective if is_release_branch(target_branch) else None,
        )

    sorted_references = sorted(all_references)
    print(
        "Issue contract passed: "
        f"targets={','.join(target[0] for target in validation_targets)}, "
        f"issues={','.join(f'#{number}' for number in sorted_references)}"
    )
    return 0
