from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from capacity_policy import JsonObject


def coverage_tool_version(root: Path, command: list[str]) -> JsonObject:
    query = command[:command.index("llvm-cov") + 1] + ["--version"]
    evidence: JsonObject = {"argv": query, "stdout_hex": "", "stderr_hex": "", "exit": None}
    try:
        result = subprocess.run(query, cwd=root, env=os.environ.copy(), capture_output=True,
                                timeout=30, check=False)
        evidence.update(stdout_hex=result.stdout.hex(), stderr_hex=result.stderr.hex(), exit=result.returncode)
        if result.returncode != 0 or result.stdout.strip() != b"cargo-llvm-cov 0.9.4":
            raise RuntimeError("coverage cleanup requires admitted cargo-llvm-cov 0.9.4")
    except subprocess.TimeoutExpired as error:
        evidence["failure"] = "timeout"
        for name, value in (("stdout_hex", error.stdout), ("stderr_hex", error.stderr)):
            if isinstance(value, bytes):
                evidence[name] = value.hex()
        raise RuntimeError("coverage tool version query timed out") from error
    except OSError as error:
        evidence["failure"] = str(error)
        raise RuntimeError("coverage tool version query is unavailable") from error
    finally:
        # queryの失敗もcallerのraw logへ残し、version不明を成功にしない。
        print(json.dumps({"coverage_tool_query": evidence}, sort_keys=True), file=sys.stderr)
    return evidence


def library_alias_cargo_command(command: list[str]) -> str:
    words = list(command)
    if words and Path(words[0]).name == "rtk":
        words.pop(0)
        if words and words[0] == "proxy":
            words.pop(0)
    if (not words or Path(words[0]).name != "cargo"
            or words[1:] != ["build", "-p", "katana-render-runtime-cli"]):
        raise RuntimeError("library alias cache caller differs from the fixed CLI build")
    return words[0]
