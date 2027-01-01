from __future__ import annotations
import release_cleanup_git

import json
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlparse
from release_cleanup_git import CleanupError, ReleaseChecker, RemoteBinding


def _github_repository_name(remote_url: str) -> str | None:
    for pattern in (
        r"^git@github\.com:(?P<repository>[^/]+/[^/]+?)(?:\.git)?$",
        r"^https://github\.com/(?P<repository>[^/]+/[^/]+?)(?:\.git)?/?$",
        r"^ssh://git@github\.com/(?P<repository>[^/]+/[^/]+?)(?:\.git)?/?$",
    ):
        match = re.match(pattern, remote_url)
        if match is not None:
            return match.group("repository")
    return None


def _remote_repository_identity(repository: Path, remote_url: str) -> str:
    github_repository = _github_repository_name(remote_url)
    if github_repository is not None:
        return f"github:{github_repository.casefold()}"

    parsed = urlparse(remote_url)
    if parsed.scheme == "file" and parsed.netloc in ("", "localhost"):
        return f"file:{Path(unquote(parsed.path)).resolve()}"
    if not parsed.scheme:
        path = Path(remote_url).expanduser()
        if not path.is_absolute():
            path = repository / path
        return f"file:{path.resolve()}"
    raise CleanupError(f"remote URLのrepositoryを監査できません: {remote_url}")


def _remote_urls(repository: Path, remote: str, *, push: bool) -> tuple[str, ...]:
    arguments = ["remote", "get-url"]
    if push:
        arguments.append("--push")
    arguments.extend(("--all", remote))
    urls = tuple(
        url.strip()
        for url in release_cleanup_git._run_git(repository, *arguments).stdout.splitlines()
        if url.strip()
    )
    if not urls:
        kind = "push" if push else "fetch"
        raise CleanupError(f"remote {remote}の{kind} URLを取得できません")
    return urls


def _bind_remote(repository: Path, remote: str) -> RemoteBinding:
    fetch_urls = _remote_urls(repository, remote, push=False)
    fetch_destinations = {_remote_repository_identity(repository, remote_url) for remote_url in fetch_urls}
    if len(fetch_destinations) != 1:
        raise CleanupError(f"remote {remote}のfetch URLが複数repositoryを指しています")
    fetch_destination = next(iter(fetch_destinations))
    audited_push_urls = _remote_urls(repository, remote, push=True)
    push_destinations = {
        _remote_repository_identity(repository, remote_url) for remote_url in audited_push_urls
    }
    if push_destinations != {fetch_destination}:
        raise CleanupError(
            f"remote {remote}のpush URLが監査対象と異なるrepositoryを指しています"
        )
    # remote名を再解決しない。監査時点のsource/destinationとrepository identityを
    # 固定し、設定変更で公開確認・read・deleteの対象が分離しないようにする。
    return RemoteBinding(
        remote=remote,
        fetch_url=fetch_urls[0],
        push_url=audited_push_urls[0],
        identity=fetch_destination,
        github_repository=_github_repository_name(fetch_urls[0]),
    )


def _github_release_checker(repository_name: str | None) -> ReleaseChecker:
    if repository_name is None:
        raise CleanupError("GitHub repositoryをremote URLから判定できません")

    def is_public(version: str) -> bool:
        result = subprocess.run(
            [
                "gh",
                "release",
                "view",
                version,
                "--repo",
                repository_name,
                "--json",
                "tagName,isDraft",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            return False
        try:
            payload = json.loads(result.stdout)
        except json.JSONDecodeError:
            return False
        return payload.get("tagName") == version and payload.get("isDraft") is False

    return is_public
