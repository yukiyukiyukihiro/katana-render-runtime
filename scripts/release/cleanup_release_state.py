#!/usr/bin/env python3
from __future__ import annotations
import release_cleanup_git

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from release_cleanup_git import (
    CleanupError as CleanupError, ReleaseChecker as ReleaseChecker,
    RemoteBinding as RemoteBinding, Worktree as Worktree, _run_git as _run_git,
)
from release_cleanup_remote import _remote_repository_identity as _remote_repository_identity
from release_cleanup_git import (
    _fetch_remote_branch, _is_ancestor, _ref_exists, _remote_branch_exists,
    _remote_branch_sha, _worktrees,
)
from release_cleanup_remote import _bind_remote, _github_release_checker
from release_cleanup_worktrees import _switch_and_update_default, _validate_release_target, _worktree_status


def cleanup_release_state(
    *,
    repository: Path,
    version: str,
    release_branch: str,
    remote: str,
    default_branch: str,
    delete_remote: bool = False,
    release_checker: ReleaseChecker | None = None,
) -> list[str]:
    repository = repository.resolve()
    if release_branch == default_branch:
        raise CleanupError("default branchをcleanup対象にはできません")
    _validate_release_target(version, release_branch)
    binding = _bind_remote(repository, remote)
    checker = release_checker or _github_release_checker(binding.github_repository)
    if not checker(version):
        raise CleanupError(f"GitHub Release {version}の公開を確認できません")
    dirty = _worktree_status(repository, repository)
    if dirty:
        raise CleanupError("current worktree is dirty; cleanupを実行しません")
    actions: list[str] = [f"public release {version} verified"]
    release_cleanup_git._run_git(repository, "fetch", binding.fetch_url, "--prune")
    if not _ref_exists(repository, f"refs/remotes/{binding.remote}/{default_branch}"):
        _fetch_remote_branch(repository, binding.fetch_url, binding.remote, default_branch)
    _switch_and_update_default(repository, binding.remote, binding.fetch_url, default_branch, actions)
    release_cleanup_git._run_git(repository, "fetch", binding.fetch_url, "--prune")

    remote_exists = _remote_branch_exists(repository, binding.fetch_url, release_branch)
    audited_remote_sha: str | None = None
    if remote_exists:
        # Refresh even when a tracking ref already exists; ancestry must be
        # checked against the remote tip observed by this cleanup run.
        _fetch_remote_branch(repository, binding.fetch_url, binding.remote, release_branch)
    if remote_exists:
        # Keep the exact commit that passed the ancestry audit. The lease below
        # makes a concurrent remote update fail instead of deleting its tip.
        audited_remote_sha = _remote_branch_sha(repository, binding.remote, release_branch)
    local_exists = _ref_exists(repository, f"refs/heads/{release_branch}")
    target_worktrees = [tree for tree in _worktrees(repository) if tree.branch == release_branch]
    default_ref = f"{binding.remote}/{default_branch}"
    # local/remote refが共存する場合は、どちらのtipも統合先へ含まれる
    # ことをmutation前に確認する。localだけ進んだ状態でworktreeやremote
    # refを先に削除すると、未push commitを失うためfail-closedにする。
    target_refs = []
    if remote_exists:
        target_refs.append(f"{binding.remote}/{release_branch}")
    if local_exists:
        target_refs.append(release_branch)
    for target_ref in target_refs:
        if not _is_ancestor(repository, target_ref, default_ref):
            raise CleanupError(f"{release_branch}は{default_branch}へ未統合のため保持します")

    for worktree in target_worktrees:
        if worktree.path == repository:
            raise CleanupError(f"cleanup対象branchがcurrent worktreeで使用中です: {worktree.path}")
        if worktree.locked:
            raise CleanupError(f"locked worktreeは保持します: {worktree.path}")
        worktree_dirty = _worktree_status(repository, worktree.path, include_ignored=True)
        if worktree_dirty:
            raise CleanupError(f"dirty worktreeは保持します: {worktree.path}")

    for worktree in target_worktrees:
        release_cleanup_git._run_git(repository, "worktree", "remove", str(worktree.path))
        actions.append(f"worktree {worktree.path} removed")
    if local_exists:
        release_cleanup_git._run_git(repository, "branch", "-d", release_branch)
        actions.append(f"local branch {release_branch} deleted")
    if remote_exists and delete_remote:
        if audited_remote_sha is None:
            raise CleanupError("remote branchの監査SHAを取得できません")
        release_cleanup_git._run_git(
            repository,
            "push",
            binding.push_url,
            f"--force-with-lease=refs/heads/{release_branch}:{audited_remote_sha}",
            f":refs/heads/{release_branch}",
        )
        actions.append(f"remote branch {release_branch} deleted")
    elif remote_exists:
        actions.append(f"remote branch {release_branch} preserved")
    release_cleanup_git._run_git(repository, "worktree", "prune")
    actions.append("worktree metadata pruned")
    return actions


def _parse_arguments(arguments: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="公開済みrelease branchとworktreeを安全条件付きで整理します。"
    )
    parser.add_argument("--version", required=True)
    parser.add_argument("--release-branch")
    parser.add_argument("--remote", default="origin")
    parser.add_argument(
        "--delete-remote",
        action="store_true",
        help="統合済みrelease branchをremoteからも削除します（明示指定時のみ）",
    )
    parser.add_argument("--default-branch", default="master")
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    return parser.parse_args(arguments)


def main(arguments: Sequence[str] | None = None) -> int:
    options = _parse_arguments(arguments or sys.argv[1:])
    release_branch = options.release_branch or f"release/{options.version}"
    try:
        actions = cleanup_release_state(
            repository=options.repository,
            version=options.version,
            release_branch=release_branch,
            remote=options.remote,
            default_branch=options.default_branch,
            delete_remote=options.delete_remote,
        )
    except CleanupError as error:
        print(f"Release cleanup blocked: {error}", file=sys.stderr)
        return 1
    for action in actions:
        print(action)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
