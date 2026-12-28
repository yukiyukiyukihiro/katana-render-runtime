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
REQUIRED_LATEST_RELEASE = "v0.4.28"
REQUIRED_TARGET_RELEASE = "v0.4.29"
REQUIRED_RELEASE_COMMITS = (
    "af716b2ae886f9bad288cf6a0c34b9ff104a2660",
    "e655843486da9f25c11182bb790eaf479422824d",
    "43de6d9fb41fbf29eef88b60971cb8632f34462c",
    "2dea2360d05b5391e2ac42f0f380e7dba547cb17",
    "7c0a3663033f395e8e555468738c0080bee75ab5",
    "798a0692338d88e3df74b1121f50a6037734dd37",
    "e361800c1d1c7a034bc621ae00937421e1bdac6b",
    "1fba20191b6828bfac1d4e9aa4e81cf9c2bb485e",
    "a742dc8fa450e454c09cfeb3b889acc484bf6d8b",
    "5c36d7787ab1fb70b0c29a787b31c8a74c1f3259",
    "de60a79edb4db7d99bd9182831e46d6d1f468d46",
    "6a516694ce5ce668ed686e0eda3040752eaee503",
    "1997d8fe246009ba2ec212239667b9118f57b707",
    "acc114678519aa7e2daccd1b6f92c785d3dbd2b1",
    "b154dde678a1cc8703fa68abcfb3b593e3e9a272",
    "29cc15c7ea4ff796bbbe2292913e9d177049b1e6",
    "92d864779397d4c6ed129f8ed3fade04e8c00a8e",
    "4f29359692ac0b6f180f96c35a2b75430ec16ff2",
    "02f98c10e73bb7eb5fa1e36f7df62ec954e6e350",
    "d8fd1752defd0ab3fb2e5ab0d625fc5668b51c74",
    "56794c2c83976900f0b6aa469ea9bba99c021088",
    "4c810144e71bf06c56295e0a9a3a48c4bc22bc04",
    "058dfc97085fc403ca4e13083c2440310ce00da8",
    "d0682135dcc86ceeeddd4761e61dbe0d7529dc11",
    "bef7ef22347803008502c560f8e18d50167c9c82",
    "66a1ad5bc7ff6d4bbeeefb5429cf52c0b96a470b",
    "629d0d50a9a7d52c7a95a6bf1fc0e3845d8c29d2",
    "f3e2697101bef475d33f585faa5cd13c62bdb933",
    "7580d40c6b03ca6f9850f5985bc5fe949ba926b0",
    "33a499cc03d02c91a94da8a146d7b045876c362a",
    "c32bd9d8ea1c4be745648628386f192e05b87101",
    "e9f6c2e895c952a0e07ccb039cddd46f7a8e0844",
    "7deced36943922339ed9eafb59a83d16353fde33",
    "894def22defcfa7d2ed3a9cfd4204faf28a9925e",
    "6b97238c2f144b1a03d0d6bee3361261b2dea499",
    "aa820e859dcddd4f6746f9887c06711651b44077",
    "1d09a285aa84ee6397c35c23b01f99c7fd953a7e",
    "75756096414e116ce52c9692823f38c0900461f9",
    "82066b72188c8448fa80af935c0828ed01782ac1",
    "d5675a71c65ce9a53b7145a9a2f53d5a8f7779e1",
    "d2be15412d092d39591ae1116a80ed7bc2840cbd",
    "dd1ffe0611fb5be66944f6cfe700d6642a7cd5fe",
    "a742d943f15139188efc75e4e065ca6f0dfa079f",
    "89b19e01be6d29bcfbb6011348e8b1a32e653d80",
    "2118f7084e70d727aaf88959fcf09e8c7c8bab96",
    "b6dccc1f2d4516657bf216d4e3d3276385df895d",
    "f61b1d90be331d045eeed3019f2dc939ed6a62ea",
    "4fca73b9b30011608b16b25129374b5a33668f58",
)
REQUIRED_RELEASE_SOURCE_COMMITS = (PUBLISHED_V0428_SNAPSHOT, *REQUIRED_RELEASE_COMMITS)
REQUIRED_RELEASE_CANDIDATE_ANCESTORS = (PUBLISHED_V0428_SNAPSHOT, *REQUIRED_RELEASE_COMMITS)
REQUIRED_RELEASE_BASE = PUBLISHED_V0428_SNAPSHOT
REQUIRED_RELEASE_MANIFEST_SHA256 = "3fdc9e86343da04eec33f55c46188a6872846cf79cd0100f1f3a408ffe2b0bde"
RELEASE_VALIDATION_SNAPSHOT = "4fca73b9b30011608b16b25129374b5a33668f58"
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
