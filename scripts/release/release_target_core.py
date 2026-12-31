"""Policy and Git/GitHub helpers for the release target gate."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from dataclasses import dataclass
from urllib import error, request

from release_target_manifest import (
    release_manifest_sha256 as release_manifest_sha256,
    release_tree_matches as release_tree_matches,
    rewrite_required_release_manifest as rewrite_required_release_manifest,
    update_required_release_manifest as update_required_release_manifest,
)

PUBLISHED_V0422_SNAPSHOT = "185d056de67282a4056729296e57c164a6a343d6"
PUBLISHED_V0422_RELEASE_MANIFEST_SHA256 = "1ddeddc37c0735a7278755f26f8985aee9176fc978b437766d57be7d0e342d9e"
PUBLISHED_V0426_SNAPSHOT = "e48463b05508d2562193407d2147633b5e546f5c"
PUBLISHED_V0427_SNAPSHOT = "c2bb1dea0b958e92a2b617ffff12850b11e3c032"
PUBLISHED_V0428_SNAPSHOT = "06eb812c91706c62b8b83f58fad2ce2d9aaeee98"
PUBLISHED_V0429_SNAPSHOT = "2a860972dab4c143e6a835f8d3aaa68aa22ce94e"
PUBLISHED_V0430_SNAPSHOT = "064705c06f675fdbe5296db33986f8072a99b795"
REQUIRED_LATEST_RELEASE = "v0.4.30"
REQUIRED_TARGET_RELEASE = "v0.4.31"
REQUIRED_RELEASE_COMMITS = (
    "ae3cbb75d644d6e74b34634f72df0f7e494c74c9",
    "83a40ff381dda1bd4e5bd09a293731be0c240bbe",
    "9de591bdfbd051dd3344e9eee2c47c4608232b87",
    "40ba3ba2da7ce4b6ef3c6fbdf5ba36a83333c6c1",
    "684bc2bf214c8861f0f9ea93ae2821e19456e3cf",
    "26c3bca53837867830984f8673fb61bc7dada5b9",
    "ebe6c5f6fc07a1d726ba0d3beb2b5bca776e5075",
    "0d6bd4eed2009a4be505f36ef281a1249af832ad",
    "9be1f20e765d95036aa6f4772400ecae60bad472",
    "319c0b1b6bb4b807f24cbcf52db7b19a445261c5",
    "da7b1956349d87ad4385865c1da90e38b68b0619",
    "62857cdd41512700d38491f5b6ca6e27d1165509",
    "e319f2789c374eab77df5e6e7d7743ad5a41d573",
    "9607e949215eceb7c9f717d9c6228b47cec65fe2",
)
REQUIRED_RELEASE_SOURCE_COMMITS = (PUBLISHED_V0430_SNAPSHOT, *REQUIRED_RELEASE_COMMITS)
REQUIRED_RELEASE_CANDIDATE_ANCESTORS = (PUBLISHED_V0430_SNAPSHOT, *REQUIRED_RELEASE_COMMITS)
REQUIRED_RELEASE_BASE = PUBLISHED_V0430_SNAPSHOT
REQUIRED_RELEASE_MANIFEST_SHA256 = "de3b5d4c1e49d7992d8c23626afd306dc0179d0bc37b3156b9fbda7a3914d81f"
RELEASE_VALIDATION_SNAPSHOT = "9607e949215eceb7c9f717d9c6228b47cec65fe2"
RELEASE_GATE_PATHS = frozenset({
    "scripts/release/release_target_core.py",
})
REQUIRED_RELEASE_MANIFEST_PATTERN = re.compile(
    r'^REQUIRED_RELEASE_MANIFEST_SHA256 = "[0-9a-f]{64}"$', re.MULTILINE
)
RELEASE_VALIDATION_SNAPSHOT_PATTERN = re.compile(
    r'^RELEASE_VALIDATION_SNAPSHOT = "[0-9a-f]{40}"$', re.MULTILINE
)


@dataclass(frozen=True, order=True)
class StableVersion:
    major: int
    minor: int
    patch: int

    @classmethod
    def parse(cls, value: str) -> StableVersion:
        match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", value.strip())
        if match is None:
            raise ValueError(f"expected vX.Y.Z, got {value!r}")
        return cls(*(int(it) for it in match.groups()))

    def tag(self) -> str:
        return f"v{self.major}.{self.minor}.{self.patch}"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-version", required=True)
    parser.add_argument("--latest-version")
    parser.add_argument("--repo", default="yukiyukiyukihiro/katana-render-runtime")
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--head-ref", default="HEAD")
    parser.add_argument("--print-release-manifest", action="store_true")
    parser.add_argument("--update-release-manifest", action="store_true")
    return parser.parse_args()


def request_headers() -> dict[str, str]:
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "katana-render-runtime-release-target-check"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def latest_github_release(repo: str) -> StableVersion | None:
    api_request = request.Request(f"https://api.github.com/repos/{repo}/releases/latest", headers=request_headers())
    try:
        with request.urlopen(api_request, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except error.HTTPError as github_error:
        if github_error.code == 404:
            return None
        raise
    if payload.get("draft") or payload.get("prerelease"):
        return None
    return StableVersion.parse(str(payload["tag_name"]))


def latest_remote_tag(remote: str) -> StableVersion | None:
    result = subprocess.run(["git", "ls-remote", "--tags", remote, "refs/tags/v[0-9]*.[0-9]*.[0-9]*"], check=True, text=True, stdout=subprocess.PIPE)
    versions: list[StableVersion] = []
    for line in result.stdout.splitlines():
        tag_name = line.split(maxsplit=1)[1].removeprefix("refs/tags/").removesuffix("^{}")
        try:
            versions.append(StableVersion.parse(tag_name))
        except ValueError:
            continue
    return max(versions) if versions else None


def resolve_head_commit(head_ref: str) -> str | None:
    head = subprocess.run(["git", "rev-parse", "--verify", "--end-of-options", f"{head_ref}^{{commit}}"], check=False, capture_output=True, text=True)
    resolved = head.stdout.strip()
    if head.returncode or not re.fullmatch(r"[0-9a-f]{40}", resolved) or (head.stdout and not head.stdout.endswith("\n")):
        return None
    return resolved


def missing_required_commits(head_ref: str, required_commits: tuple[str, ...] = REQUIRED_RELEASE_CANDIDATE_ANCESTORS) -> list[str]:
    if not required_commits or any(re.fullmatch(r"[0-9a-f]{40}", commit) is None for commit in required_commits):
        return list(required_commits)
    resolved = resolve_head_commit(head_ref)
    if resolved is None:
        return list(required_commits)
    result = subprocess.run(["git", "rev-list", "--end-of-options", *required_commits, f"^{resolved}"], check=False, capture_output=True, text=True)
    lines = result.stdout.splitlines()
    if result.returncode or (result.stdout and not result.stdout.endswith("\n")) or any(re.fullmatch(r"[0-9a-f]{40}", line) is None for line in lines):
        return list(required_commits)
    unreachable = set(lines)
    return [commit for commit in required_commits if commit in unreachable]
