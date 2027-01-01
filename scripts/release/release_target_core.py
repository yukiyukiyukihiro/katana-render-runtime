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
PUBLISHED_V0431_SNAPSHOT = "2d238579d97ae23bc46bfef552ee7eb032433fdf"
PUBLISHED_V0432_SNAPSHOT = "87518771d1feae002714fdb198d31ac766fae15d"
REQUIRED_LATEST_RELEASE = "v0.4.32"
REQUIRED_TARGET_RELEASE = "v0.4.33"
REQUIRED_RELEASE_COMMITS = (
    "cdf9c68132af9d1bd0f3c3232aa7568c57d35b9c",
    "9e1b53df313d7e9fac41f198faebf27575047c3c",
    "fb2974b3db070766fc9b9b249e7f1fe20cd5fbe0",
    "3e772d84932130aceee5728e9fe15696cb8d5568",
    "e7b135c81e434642ecbe2b7d78559e5b5f6e1be2",
    "0a523849d1ac57163bc27686e57b4524361055b7",
    "9de632d7bdfd1beacec1f1501bc7096a54b21bef",
    "3789a4337769256dde6a2f962cf8c5c85011ce8a",
    "69526c4cf781b1a1538994abf0d5a859c206378d",
    "0ef19252aee4504240de351f052fb25d7d3c0ae3",
    "2780e817d2138a6e472d7e2eaad2814654e53196",
    "da6933811e5e4f7ab9471b48a6c929358763a1a1",
    "05960c2a0c4fc64e5402f402961b9847a0cc14e1",
    "9c9e32b7ea0249e97b748315794570f759e73b4c",
    "7949f3f8abf9123f576588ffbd6ab5a24fc160ee",
    "2af8bce27239aa96dd3e815d8871ac19e46a6ffd",
    "0392d31ac92c14f5df0a30a114223652290ebcbb",
    "688b89ec295d6267f64170dd6aa4d9491199afb9",
    "93fbdb4ce0688b34a368dd563f515fc0d4b7474c",
    "bb96fb561da86900b9fc9ba591e5599e6d1c44e1",
    "28cd71d1dcda517477d5ba106a223fe4f43cbe29",
    "32efcc3c2e532345d6c31c66da6284178f9a4959",
    "d4d9a1bfbddc838a7f51861887adc5cf1281d458",
    "f4d7fdc6f7b885a64f549b274696a0e65b654ce7",
    "f1d0ec9eca0fd97febb277d23732c71d9872e4c1",
    "4bfe366de77d5c2559bd6019a210415651de2d83",
    "32e32e67ffca3c71e4ee836a86f3f36daa700d67",
    "183b9dd26197b7c8bdd0847b2a163181750e31b0",
    "172ef7d3c04689ae992cc33f480e04b8599ac8eb",
    "7d4615cdac27d3ecfc4eb3b9798d535fb20a998c",
)
REQUIRED_RELEASE_SOURCE_COMMITS = (PUBLISHED_V0432_SNAPSHOT, *REQUIRED_RELEASE_COMMITS)
REQUIRED_RELEASE_CANDIDATE_ANCESTORS = (PUBLISHED_V0432_SNAPSHOT, *REQUIRED_RELEASE_COMMITS)
REQUIRED_RELEASE_BASE = PUBLISHED_V0432_SNAPSHOT
REQUIRED_RELEASE_MANIFEST_SHA256 = "d9a16b4ff04c377b23c524b120d9a94d02f7d0cdb5b9a12cd0023e286601e0a4"
RELEASE_VALIDATION_SNAPSHOT = "7d4615cdac27d3ecfc4eb3b9798d535fb20a998c"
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
