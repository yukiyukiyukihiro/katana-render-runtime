from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from typing import Any


class ReviewError(RuntimeError):
    pass


LOCAL_REPOSITORY = "HiroyukiFuruno/katana-render-runtime"


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def strict_json(raw: str) -> Any:
    def pairs(entries: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in entries:
            if key in result:
                raise ReviewError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    try:
        return json.loads(raw, object_pairs_hook=pairs)
    except (ValueError, TypeError) as error:
        raise ReviewError("invalid review JSON") from error


def command(arguments: list[str], root: Path, input_bytes: bytes | None = None) -> str:
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    if arguments[0] == "git":
        arguments = ["git", "--no-replace-objects", *arguments[1:]]
    rtk = shutil.which("rtk")
    if rtk is None:
        if os.environ.get("CI", "").lower() == "true" or os.environ.get("GITHUB_ACTIONS", "").lower() == "true":
            executable = arguments
        else:
            raise ReviewError("rtk is required for local review commands")
    else:
        executable = [rtk, "proxy", *arguments]
    try:
        result = subprocess.run(
            executable, cwd=root, env=environment,
            capture_output=True,
            text=input_bytes is None and not (arguments[0] == "git" and "-z" in arguments),
            input=input_bytes,
            check=True, timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise ReviewError(f"read-only command failed: {arguments[0]}") from error
    return os.fsdecode(result.stdout) if isinstance(result.stdout, bytes) else result.stdout


def repository_root() -> Path:
    return Path(command(["git", "rev-parse", "--show-toplevel"], Path.cwd()).strip()).resolve()
