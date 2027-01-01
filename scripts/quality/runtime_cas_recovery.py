from __future__ import annotations
import runtime_cas_files

import hashlib
import json
import stat
import sys
from collections.abc import Mapping
from pathlib import Path
from moon_probe_inputs import (
    ROOT,
    moon_json_object,
)
from runtime_cas_paths import RUNTIME_CAS_PRODUCER


def _runtime_cas_raw_directories(raw_root: Path) -> set[str]:
    root_info = raw_root.lstat()
    if stat.S_ISLNK(root_info.st_mode) or not stat.S_ISDIR(root_info.st_mode):
        raise RuntimeError("runtime-script raw log root is not a real directory")
    names: set[str] = set()
    for path in raw_root.iterdir():
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise RuntimeError("runtime-script raw log inventory is not directory-only")
        names.add(path.name)
    return names


def _runtime_cas_new_producer_log(
    raw_root: Path, previous: set[str], expected_command: list[str]
) -> dict[str, object]:
    current = _runtime_cas_raw_directories(raw_root)
    added = current - previous
    if len(added) != 1:
        raise RuntimeError("repair did not create one fresh producer log directory")
    directory = raw_root / next(iter(added))
    directory_info = directory.lstat()
    if stat.S_ISLNK(directory_info.st_mode) or not stat.S_ISDIR(directory_info.st_mode):
        raise RuntimeError("fresh producer log path is not a real directory")
    command_path = directory / "group-001-command.json"
    command = moon_json_object(json.loads(runtime_cas_files._runtime_cas_safe_file(command_path))).get("argv")
    if (
        not isinstance(command, list)
        or any(not isinstance(argument, str) for argument in command)
        or command[: len(expected_command)] != expected_command
        or command[len(expected_command) : len(expected_command) + 2]
        != ["--reporter=junit", "--reporter-outfile"]
        or len(command) != len(expected_command) + 3
    ):
        raise RuntimeError("fresh producer command does not match the fixed profile")
    output_path = command[-1]
    if (
        not isinstance(output_path, str)
        or not output_path.startswith(
            f"tmp/quality/runtime-script-results/{RUNTIME_CAS_PRODUCER}-"
        )
        or not output_path.endswith("-group-001.xml")
    ):
        raise RuntimeError("fresh producer JUnit output is outside its fixed stage")
    exit_path = directory / "group-001-exit.txt"
    if runtime_cas_files._runtime_cas_safe_file(exit_path) != b"0\n":
        raise RuntimeError("fresh producer did not exit successfully")
    raw_files = ["group-001-command.json", "group-001-exit.txt", "group-001-stdout.log", "group-001-stderr.log"]
    pins = {name: hashlib.sha256(runtime_cas_files._runtime_cas_safe_file(directory / name)).hexdigest() for name in raw_files}
    return {"directory": str(directory), "command": command, "filesSha256": pins}


def _runtime_cas_controlled_failed_closed(
    exit_code: int,
    outputs_absent: bool,
    same_action: bool,
    producer_logs_unchanged: bool,
) -> bool:
    return exit_code != 0 and all(
        (outputs_absent, same_action, producer_logs_unchanged)
    )


def _runtime_cas_outputs_absent(outputs: tuple[Path, ...]) -> bool:
    return all(not path.exists() and not path.is_symlink() for path in outputs)


def _runtime_cas_probe_acceptance(
    result: Mapping[str, object],
    outputs_absent: bool,
    producer_logs_unchanged: bool,
) -> str | None:
    exit_code = result.get("exit")
    same_action = result.get("sameAction") is True
    if type(exit_code) is int and _runtime_cas_controlled_failed_closed(
        exit_code, outputs_absent, same_action, producer_logs_unchanged
    ):
        return "controlled_failed_closed"
    if (
        result.get("classification") == "corrupt_blob_hydrated"
        and same_action
        and result.get("hydrationReported") is True
        and result.get("corruptBytesMatch") is True
        and producer_logs_unchanged
    ):
        return "corrupt_blob_hydrated"
    return None


def _runtime_cas_repair_input_mode(
    result: Mapping[str, object], outputs_absent: bool
) -> str:
    if result.get("classification") == "corrupt_blob_hydrated" and not outputs_absent:
        return "preserve-corrupt-output"
    if result.get("probeAcceptance") == "controlled_failed_closed" and outputs_absent:
        return "missing-output"
    return "unclassified"


def _runtime_cas_expected_command() -> list[str]:
    release_directory = str(ROOT / "scripts/release")
    sys.path.insert(0, release_directory)
    try:
        from runtime_script_recipe import read_runtime_script_recipe
    finally:
        sys.path.remove(release_directory)
    recipe = read_runtime_script_recipe(ROOT, RUNTIME_CAS_PRODUCER)
    if len(recipe.commands) != 1:
        raise RuntimeError("selected profile no longer has one declared Bun command")
    return list(recipe.commands[0])
