from __future__ import annotations

import json
import os
import re
import subprocess
import stat
import sys
from pathlib import Path

from capacity_policy import JsonObject


def _validate_nextest_thread_tail(tail: list[str], message: str) -> None:
    if len(tail) != 1:
        if tail:
            raise RuntimeError(message)
        return
    option = tail[0]
    value = option.removeprefix("--test-threads=")
    if not option.startswith("--test-threads=") or not value.isdecimal() or int(value) < 1:
        raise RuntimeError(message)


def _coverage_config_path(root: Path, value: str) -> Path:
    config = Path(value)
    if ".." in config.parts:
        raise RuntimeError("coverage diagnostic config must not contain parent traversal")
    if not config.is_absolute():
        config = root / config
    root_real = root.resolve()
    lexical = Path(os.path.abspath(str(config)))
    try:
        relative = lexical.relative_to(root_real)
    except ValueError as error:
        raise RuntimeError("coverage diagnostic config must be inside the repository") from error
    cursor = root_real
    try:
        for part in relative.parts:
            cursor /= part
            if cursor.is_symlink():
                raise RuntimeError("coverage diagnostic config path contains a symlink")
        info = config.lstat()
    except OSError as error:
        raise RuntimeError("coverage diagnostic config must be a regular non-symlink file") from error
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise RuntimeError("coverage diagnostic config must be a regular non-symlink file")
    return config


def nextest_tool_version(root: Path, command: list[str]) -> JsonObject:
    words = _unwrap_cargo(command)
    query = words[:1] + ["nextest", "--version"]
    evidence: JsonObject = {"argv": query, "stdout_hex": "", "stderr_hex": "", "exit": None}
    try:
        result = subprocess.run(query, cwd=root, env=os.environ.copy(), capture_output=True,
                                timeout=30, check=False)
        evidence.update(stdout_hex=result.stdout.hex(), stderr_hex=result.stderr.hex(), exit=result.returncode)
        first_line = result.stdout.decode("utf-8", errors="strict").splitlines()[0] if result.stdout else ""
        admitted = re.fullmatch(r"cargo(?:-nextest| nextest) 0\.9\.148(?: \([^\r\n]+\))?", first_line)
        if result.returncode != 0 or admitted is None:
            raise RuntimeError("coverage diagnostic requires admitted cargo-nextest 0.9.148")
    except subprocess.TimeoutExpired as error:
        evidence["failure"] = "timeout"
        raise RuntimeError("coverage diagnostic tool version query timed out") from error
    except OSError as error:
        evidence["failure"] = str(error)
        raise RuntimeError("coverage diagnostic tool version query is unavailable") from error
    finally:
        print(json.dumps({"coverage_diagnostic_tool_query": evidence}, sort_keys=True), file=sys.stderr)
    return evidence


def _unwrap_cargo(command: list[str]) -> list[str]:
    words = list(command)
    if words and Path(words[0]).name == "rtk":
        words.pop(0)
        if words and words[0] == "proxy":
            words.pop(0)
    return words
