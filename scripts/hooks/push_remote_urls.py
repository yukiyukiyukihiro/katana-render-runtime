from __future__ import annotations
import push_git

import re
import subprocess
from pathlib import Path
from push_contract_types import ContractViolation


def _repository_name(remote_url: str) -> str:
    patterns = (
        r"^git@github\.com:(?P<repository>[^/]+/[^/]+?)(?:\.git)?$",
        r"^https://github\.com/(?P<repository>[^/]+/[^/]+?)(?:\.git)?/?$",
        r"^ssh://git@github\.com/(?P<repository>[^/]+/[^/]+?)(?:\.git)?/?$",
    )
    for pattern in patterns:
        match = re.match(pattern, remote_url)
        if match is not None:
            return match.group("repository")
    raise ContractViolation("GitHub repositoryをremote URLから判定できません")


def branch_remote(repository: Path, branch: str) -> str:
    configured = subprocess.run(
        ["git", "config", f"branch.{branch}.remote"],
        cwd=repository,
        capture_output=True,
        text=True,
        check=False,
    )
    if configured.returncode == 0 and configured.stdout.strip():
        return configured.stdout.strip()
    remotes = push_git._run_git(repository, "remote").splitlines()
    if "origin" in remotes:
        return "origin"
    if len(remotes) == 1:
        return remotes[0]
    raise ContractViolation(f"branch {branch}のpush remoteを判定できません")


def _configured_remote_for_url(repository: Path, remote_url: str) -> str:
    requested = _normalize_remote_url(remote_url)
    matches = [
        remote
        for remote in push_git._run_git(repository, "remote").splitlines()
        if any(
            _normalize_remote_url(configured_url) == requested
            for configured_url in _effective_remote_urls(repository, remote)
        )
    ]
    if len(matches) != 1:
        raise ContractViolation(
            "push URLに対応する設定済remoteを一意に判定できません"
        )
    return matches[0]


def _normalize_remote_url(remote_url: str) -> str:
    return remote_url.strip().removesuffix("/").removesuffix(".git")


def _effective_remote_urls(repository: Path, remote: str) -> tuple[str, ...]:
    """Return every configured push URL, falling back to the fetch URL."""
    try:
        configured = push_git._run_git(repository, "remote", "get-url", "--push", "--all", remote)
    except ContractViolation:
        try:
            configured = push_git._run_git(repository, "remote", "get-url", "--push", remote)
        except ContractViolation:
            configured = ""
    urls = tuple(line.strip() for line in configured.splitlines() if line.strip())
    if urls:
        return urls
    return (push_git._run_git(repository, "remote", "get-url", remote),)


def _matching_push_url(
    repository: Path,
    remote: str,
    requested_url: str | None,
) -> str:
    configured_urls = _effective_remote_urls(repository, remote)
    if requested_url is not None:
        requested = _normalize_remote_url(requested_url)
        matches = [
            configured_url
            for configured_url in configured_urls
            if _normalize_remote_url(configured_url) == requested
        ]
        if not matches:
            raise ContractViolation("--remoteと--remote-urlが同じpush先を示していません")
        selected_url = matches[0]
    else:
        selected_url = configured_urls[0]

    # A remote with push URLs for different repositories is ambiguous.  Keep
    # the hook fail-closed even when the supplied URL happens to match one of
    # those URLs.
    selected_repository = _repository_name(selected_url).casefold()
    if any(
        _repository_name(configured_url).casefold() != selected_repository
        for configured_url in configured_urls
    ):
        raise ContractViolation("remoteに異なるGitHub repositoryのpush URLが混在しています")
    return selected_url


def _remote_for_push(
    repository: Path,
    *,
    remote_name: str | None,
    remote_url: str | None,
    fallback_branch: str | None,
) -> tuple[str, str]:
    """Return the configured remote used for default-ref comparison and its URL."""
    if remote_name:
        if _is_remote_url(remote_name):
            # Keep compatibility with direct invocations that historically passed a URL
            # to --remote, while the hook itself passes the remote name separately.
            if remote_url is not None and (
                _normalize_remote_url(remote_name) != _normalize_remote_url(remote_url)
            ):
                raise ContractViolation("--remoteと--remote-urlが同じpush先を示していません")
            remote_url = remote_url or remote_name
        else:
            configured_url = _matching_push_url(repository, remote_name, remote_url)
            return remote_name, configured_url

    if remote_url:
        remote = _configured_remote_for_url(repository, remote_url)
        return remote, _matching_push_url(repository, remote, remote_url)

    if fallback_branch:
        remote = branch_remote(repository, fallback_branch)
        return remote, _matching_push_url(repository, remote, None)

    remotes = push_git._run_git(repository, "remote").splitlines()
    if "origin" in remotes:
        return "origin", _matching_push_url(repository, "origin", None)
    if len(remotes) == 1:
        remote = remotes[0]
        return remote, _matching_push_url(repository, remote, None)
    raise ContractViolation("push remoteを設定済remoteから一意に判定できません")


def _is_remote_url(value: str) -> bool:
    return value.startswith(("git@", "ssh://", "https://", "http://"))
