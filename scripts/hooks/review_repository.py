from __future__ import annotations
import review_command_io

import hashlib
from pathlib import Path
from typing import Any
from urllib.parse import unquote_to_bytes, urlsplit
from review_command_io import LOCAL_REPOSITORY, ReviewError, strict_json


def normalize_remote_url(remote: str) -> str:
    hex_digits = frozenset("0123456789abcdefABCDEF")
    for index, character in enumerate(remote):
        if (character == "%" and
                (index + 2 >= len(remote) or
                 remote[index + 1] not in hex_digits or remote[index + 2] not in hex_digits)):
            raise ReviewError("origin must identify a GitHub repository")
    try:
        raw = urlsplit(remote)
        normalized = unquote_to_bytes(remote).decode("utf-8")
        decoded = urlsplit(normalized)

        def decode_component(value: str | None) -> str | None:
            return None if value is None else unquote_to_bytes(value).decode("utf-8")

        raw_hostname = decode_component(raw.hostname)
        if (raw_hostname is not None and raw_hostname.lower() != decoded.hostname) or \
                raw.scheme != decoded.scheme or \
                decode_component(raw.username) != decoded.username or \
                decode_component(raw.password) != decoded.password or \
                decode_component(raw.path) != decoded.path:
            raise ReviewError("origin must identify a GitHub repository")
    except (UnicodeError, ValueError) as error:
        raise ReviewError("origin must identify a GitHub repository") from error
    if (any(ord(character) <= 32 or ord(character) == 127 or character.isspace()
            for character in normalized) or "?" in normalized or "#" in normalized):
        raise ReviewError("origin must identify a GitHub repository")
    return normalized


def resolve_remote_name(root: Path, remote_name: str) -> str:
    if remote_name.startswith(("git@", "ssh://", "https://", "http://")):
        remotes = review_command_io.command(["git", "remote"], root).splitlines()
        matches = []
        for candidate in remotes:
            urls = review_command_io.command(["git", "remote", "get-url", "--push", "--all", candidate], root).splitlines()
            urls += [review_command_io.command(["git", "remote", "get-url", candidate], root).removesuffix("\n")]
            if any(_same_remote_url(remote_name, url) for url in urls):
                matches.append(candidate)
        if len(matches) != 1:
            raise ReviewError("selected push URL does not identify one configured remote")
        remote_name = matches[0]
    if not remote_name or remote_name.startswith("-"):
        raise ReviewError("selected review remote is invalid")
    return remote_name


def _same_remote_url(left: str, right: str) -> bool:
    try:
        return _github_repository(left).casefold() == _github_repository(right).casefold()
    except ReviewError:
        return False


def _github_repository(remote: str) -> str:
    failure = "selected remote must identify a GitHub repository"

    def repository_path(path: str) -> str:
        if path.endswith("/"):
            path = path[:-1]
        if path.startswith("/") or path.endswith("/") or path.count("/") != 1 or \
                "?" in path or "#" in path:
            raise ReviewError(failure)
        owner, repository = path.split("/", 1)
        repository = repository.removesuffix(".git")
        if not owner or not repository:
            raise ReviewError(failure)
        return f"{owner}/{repository}"

    if any(ord(character) <= 32 or ord(character) == 127 for character in remote):
        raise ReviewError(failure)
    if "@" in remote and ":" in remote and not remote.startswith(("https://", "ssh://")):
        username, separator, authority_path = remote.partition("@")
        host, separator, path = authority_path.partition(":")
        if separator != ":" or username != "git" or host.casefold() != "github.com" or "@" in host or not path:
            raise ReviewError(failure)
        return repository_path(path)
    if not remote.startswith(("http://", "https://", "ssh://")):
        raise ReviewError(failure)
    normalized = normalize_remote_url(remote)
    try:
        parsed = urlsplit(normalized)
        port = parsed.port
    except ValueError as error:
        raise ReviewError(failure) from error
    authority = parsed.netloc.rsplit("@", 1)[-1]
    path = parsed.path.removeprefix("/")
    valid = ((parsed.scheme == "http" and parsed.hostname == "github.com" and
              parsed.username is None and parsed.password is None and port in (None, 80)) or
             (parsed.scheme == "https" and parsed.hostname == "github.com" and
              parsed.username is None and parsed.password is None and port in (None, 443)) or
             (parsed.scheme == "ssh" and parsed.hostname == "github.com" and
              parsed.username == "git" and parsed.password is None and port in (None, 22)))
    if (not valid or authority.endswith(":") or parsed.query or parsed.fragment or
            not path):
        raise ReviewError(failure)
    return repository_path(path)


def issue_context(root: Path, numbers: list[int], remote_name: str = "origin",
                  remote_url: str | None = None) -> list[dict[str, Any]]:
    selected_url = remote_url or (remote_name if remote_name.startswith(
        ("git@", "ssh://", "https://", "http://")) else None)
    remote_name = resolve_remote_name(root, remote_name)
    fetch_url = review_command_io.command(["git", "remote", "get-url", remote_name], root,
                        input_bytes=b"").removesuffix("\n")
    if selected_url is None:
        remote = review_command_io.command(["git", "remote", "get-url", remote_name], root,
                         input_bytes=b"").removesuffix("\n")
    else:
        configured_urls = review_command_io.command(["git", "remote", "get-url", "--push", "--all", remote_name], root).splitlines()
        if not configured_urls:
            configured_urls = [fetch_url]
        if not any(_same_remote_url(selected_url, url) for url in configured_urls):
            raise ReviewError("selected push URL does not match its configured remote")
        remote = selected_url
    repository = _github_repository(remote)
    if selected_url is not None and _github_repository(fetch_url).casefold() != repository.casefold():
        raise ReviewError("selected push URL and remote fetch URL identify different repositories")
    if repository.casefold() != LOCAL_REPOSITORY.casefold():
        raise ReviewError("local review is scoped to katana-render-runtime")
    # GitHubが大小文字を区別しないため、APIとURL照合には同じ正規名を使う。
    repository = LOCAL_REPOSITORY
    issues = []
    for number in sorted(set(numbers)):
        # GH_HOSTの設定に左右されず、検証済みの正規GitHubからIssueを取得する。
        payload = strict_json(review_command_io.command(
            ["gh", "api", "--hostname", "github.com", f"repos/{repository}/issues/{number}"], root))
        if not isinstance(payload, dict) or payload.get("number") != number or "pull_request" in payload:
            raise ReviewError("Issue response does not identify the requested Issue")
        fields = ("title", "body", "state", "html_url")
        if any(not isinstance(payload.get(key), str) or not payload[key] for key in fields):
            raise ReviewError("Issue response is incomplete")
        if payload["state"] != "open":
            raise ReviewError(f"Issue #{number} must remain open during local review")
        if payload["html_url"] != f"https://github.com/{repository}/issues/{number}":
            raise ReviewError("Issue URL does not match its repository identity")
        issue = {key: payload[key] for key in fields}
        issue["number"] = number
        issue["body_sha256"] = hashlib.sha256(payload["body"].encode()).hexdigest()
        issues.append(issue)
    return issues
