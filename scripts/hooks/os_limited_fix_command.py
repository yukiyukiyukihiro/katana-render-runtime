"""OS限定検証のコマンド実行と実行記録。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def _write_json(path: Path, value: dict[str, object], *, exclusive: bool) -> None:
    mode = "x" if exclusive else "w"
    with path.open(mode, encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def _command_record(run_dir: Path, argv: tuple[str, ...]) -> Path:
    run_dir.mkdir(parents=True, exist_ok=True)
    record = Path(tempfile.mkdtemp(prefix="command-", dir=run_dir))
    _write_json(record / "argv.json", {"argv": list(argv)}, exclusive=True)
    return record


def run(*argv: str, env: dict[str, str] | None = None, run_dir: Path) -> str:
    record = _command_record(run_dir, argv)
    stdout_path = record / "stdout.raw"
    stderr_path = record / "stderr.raw"
    try:
        with stdout_path.open("xb") as stdout_file, stderr_path.open("xb") as stderr_file:
            result = subprocess.run(
                argv,
                env=env,
                stdout=stdout_file,
                stderr=stderr_file,
                check=False,
            )
    except BaseException as error:
        _write_json(
            record / "result.json",
            {"argv": list(argv), "error": str(error), "exit_code": None},
            exclusive=True,
        )
        raise
    stdout = stdout_path.read_bytes().decode("utf-8", errors="replace")
    stderr = stderr_path.read_bytes().decode("utf-8", errors="replace")
    _write_json(
        record / "result.json",
        {"argv": list(argv), "exit_code": result.returncode},
        exclusive=True,
    )
    if stdout:
        sys.stdout.write(stdout)
        sys.stdout.flush()
    if stderr:
        sys.stderr.write(stderr)
        sys.stderr.flush()
    result.check_returncode()
    return stdout + stderr
