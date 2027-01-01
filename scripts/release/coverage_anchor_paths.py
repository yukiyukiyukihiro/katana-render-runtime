from __future__ import annotations

import hashlib
import os
import re
import stat
import subprocess
from pathlib import Path
import runtime_script_profiles as profiles


SCHEMA = "krr-native-local-coverage-anchor-v1"


DIRECTORY_NAME = "krr-native-coverage-v1"


PRODUCERS = {
    "root": "root.json",
    "root-nextest-retry": "root-nextest-retry.json",
    "performance": "performance.json",
    "runtime-asset-script-other": "runtime-asset-script-other.json",
    "automation-performance-bootstrap-test": "automation-performance-bootstrap-test.json",
    **{producer: f"{producer}.json" for producer in profiles.accepted_producers()},
}


SHA256_RE = re.compile(r"[0-9a-f]{64}\Z")


Anchor = dict[str, object]


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git_directory(repo: Path) -> Path | None:
    forbidden = (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_COMMON_DIR",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_CEILING_DIRECTORIES",
    )
    if any(name in os.environ for name in forbidden):
        return None
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--absolute-git-dir"],
            cwd=repo,
            text=True,
            capture_output=True,
            check=False,
        )
        if result.returncode != 0 or not result.stdout.strip():
            return None
        path = Path(result.stdout.strip())
        if not path.is_absolute():
            return None
        metadata = path.lstat()
        if stat.S_ISLNK(metadata.st_mode) or not stat.S_ISDIR(metadata.st_mode):
            return None
        if hasattr(os, "geteuid") and metadata.st_uid != os.geteuid():
            return None
        return path
    except (OSError, ValueError):
        return None


def _anchor_directory(repo: Path, create: bool) -> Path | None:
    if os.name != "posix" or not hasattr(os, "geteuid"):
        return None
    git_directory = _git_directory(repo)
    if git_directory is None:
        return None
    directory = git_directory / DIRECTORY_NAME
    try:
        if create:
            directory.mkdir(mode=0o700)
    except FileExistsError:
        pass
    except OSError:
        return None
    try:
        info = directory.lstat()
    except OSError:
        return None
    if (
        stat.S_ISLNK(info.st_mode)
        or not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.geteuid()
        or stat.S_IMODE(info.st_mode) != 0o700
    ):
        return None
    try:
        if set(os.listdir(directory)) - set(PRODUCERS.values()):
            return None
    except OSError:
        return None
    return directory


def _anchor_path(directory: Path, producer: str) -> Path:
    filename = PRODUCERS.get(producer)
    if filename is None:
        raise ValueError("unknown local coverage producer")
    return directory / filename
