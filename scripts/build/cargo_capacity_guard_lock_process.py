from __future__ import annotations

import os
import subprocess
from pathlib import Path


def busy_processes(target: Path, root: Path) -> list[str]:
    """Return users of the target, failing closed when inspection is unavailable."""
    if os.name == "nt":
        return ["process inspection unavailable on Windows"]
    try:
        result = subprocess.run(["ps", "-axo", "pid=,ppid=,command="], text=True,
                                capture_output=True, check=False)
    except OSError as error:
        return [f"ps unavailable: {error}"]
    if result.returncode != 0:
        return [f"ps failed with exit code {result.returncode}"]
    needle = str(target)
    target_text = str(target)
    own = str(os.getpid())
    ancestry = {own}
    parent_by_pid = {}
    for line in result.stdout.splitlines():
        fields = line.strip().split(maxsplit=2)
        if len(fields) >= 2 and fields[0].isdigit() and fields[1].isdigit():
            parent_by_pid[fields[0]] = fields[1]
    cursor = own
    while cursor in parent_by_pid and parent_by_pid[cursor] not in ancestry:
        cursor = parent_by_pid[cursor]
        ancestry.add(cursor)
    busy = []
    for line in result.stdout.splitlines():
        fields = line.strip().split(maxsplit=2)
        pid = fields[0] if fields else ""
        if pid in ancestry:
            continue
        if needle in line:
            busy.append(f"pid {pid}: target in command")
            continue
        if len(fields) < 3:
            continue
        lower = line.lower()
        if not pid.isdigit() or not any(name in lower for name in ("cargo", "rustc", "rustdoc", "cargo-sweep")):
            continue
        try:
            location = subprocess.run(["lsof", "-a", "-p", pid, "-d", "cwd", "-Fn"],
                                      text=True, capture_output=True, check=False)
        except OSError as error:
            busy.append(f"pid {pid}: lsof unavailable: {error}")
            continue
        if location.returncode != 0:
            try:
                os.kill(int(pid), 0)
            except ProcessLookupError:
                # psの取得後に終了したプロセスだけは、lsof失敗を安全に無視できる。
                continue
            except OSError:
                pass
            busy.append(f"pid {pid}: lsof failed")
            continue
        cwd = next((item[1:] for item in location.stdout.splitlines() if item.startswith("n")), "")
        if needle in line or cwd == target_text or cwd.startswith(target_text + os.sep) or cwd == str(root):
            busy.append(f"pid {pid}: build target in use")
    return busy


def is_successful_build(command: list[str]) -> bool:
    """Accept cargo/rtk proxy cargo build, including +toolchain syntax only."""
    if not command:
        return False
    cargo_index = next((index for index, part in enumerate(command[:4])
                        if Path(part).name in {"cargo", "rtk"}), None)
    if cargo_index is None:
        return False
    if Path(command[cargo_index]).name == "rtk":
        cargo_index += 1
        if cargo_index < len(command) and command[cargo_index] == "proxy":
            cargo_index += 1
        if cargo_index >= len(command) or Path(command[cargo_index]).name != "cargo":
            return False
    subcommands = command[cargo_index + 1:]
    if subcommands and subcommands[0].startswith("+"):
        subcommands = subcommands[1:]
    return bool(subcommands and subcommands[0] == "build" and "--help" not in subcommands)
