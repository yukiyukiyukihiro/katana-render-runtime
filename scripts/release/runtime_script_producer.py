"""Run one fixed Bun runtime-script producer and commit its receipt."""
from __future__ import annotations
import script_producer_files

import json
import secrets
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
import native_coverage_local_anchor as anchor
import runtime_script_interrupt as interrupt
import runtime_script_junit as junit
import runtime_script_junit_outputs as junit_outputs
import runtime_script_junit_publish as junit_publish
import runtime_script_profiles as profiles
import runtime_script_recipe as recipe_reader
import runtime_script_result as result
from script_producer_files import (
    RuntimeScriptProducerError as RuntimeScriptProducerError,
    RuntimeScriptRun as RuntimeScriptRun, _ensure_directory as _ensure_directory,
    _expected_files as _expected_files, _lease as _lease, _release_lease as _release_lease,
    _write_exclusive as _write_exclusive,
)
from script_producer_files import (
    _MAX_FAILED_CASES, _MAX_FAILURE_PROJECTION_LENGTH, _MAX_IDENTIFIER_LENGTH,
    _new_directory, _open_raw,
)


def _failed_case_projection(
    data: bytes, expected_files: tuple[str, ...]
) -> str | None:
    """Return bounded testcase identifiers without exposing failure details."""
    try:
        junit.parse_junit(data, expected_files=expected_files)
        root = ET.fromstring(data)
    except (ET.ParseError, junit.RuntimeScriptJUnitError):
        return None
    failed: list[str] = []
    expected = {path.removeprefix("./") for path in expected_files}
    for suite in root.iter("testsuite"):
        suite_file = suite.get("file")
        if not isinstance(suite_file, str):
            continue
        suite_file = suite_file.removeprefix("./")
        if suite_file not in expected:
            continue
        for case in suite.findall("testcase"):
            if not (case.findall("failure") or case.findall("error")):
                continue
            name = case.get("name")
            if not isinstance(name, str):
                continue
            name = name.strip()
            if (
                not name
                or len(name) > _MAX_IDENTIFIER_LENGTH
                or any(not character.isprintable() for character in name)
            ):
                continue
            failed.append(f"{suite_file}::{name}")
            if len(failed) == _MAX_FAILED_CASES:
                break
        if len(failed) == _MAX_FAILED_CASES:
            break
    if not failed:
        return None
    projection = ",".join(failed)
    return projection[:_MAX_FAILURE_PROJECTION_LENGTH]


def run_runtime_script(
    repo: Path,
    producer: str,
    input_sha256: str,
    recipe: recipe_reader.RuntimeScriptRecipe,
) -> RuntimeScriptRun:
    """Execute the recipe's literal Bun argv groups and commit a trusted receipt."""
    if producer not in profiles.accepted_producers():
        raise RuntimeScriptProducerError("unsupported runtime-script producer")
    if not repo.is_absolute() or repo.resolve(strict=True) != repo:
        raise RuntimeScriptProducerError("repository root is not canonical")
    if not recipe.commands:
        raise RuntimeScriptProducerError("runtime-script recipe has no commands")
    if producer != profiles.DEFAULT_PRODUCER and len(recipe.commands) != 1:
        raise RuntimeScriptProducerError("fixed runtime-script profile requires one command")
    try:
        identity_sha256 = result.build_identity(producer, input_sha256)
    except result.RuntimeScriptResultError as error:
        raise RuntimeScriptProducerError(str(error)) from error
    interrupt.raise_if_interrupted()
    lease_path, lease_device, lease_inode = script_producer_files._lease(repo, producer)
    try:
        epoch = anchor.prepare(repo, producer, identity_sha256)
        if epoch is None or not anchor.begin_runtime_script(repo, producer, identity_sha256, epoch):
            raise RuntimeScriptProducerError("runtime-script anchor could not be made pending")
        plan = junit_outputs.plan_reports(
            repo, producer, secrets.token_hex(32), len(recipe.commands)
        )
    except BaseException:
        try:
            script_producer_files._release_lease(lease_path, lease_device, lease_inode)
        except OSError:
            pass
        raise
    try:
        raw_directory = _new_directory(
            repo / "tmp" / "quality" / "runtime-script-results" / "raw"
        )
    except BaseException:
        script_producer_files._release_lease(lease_path, lease_device, lease_inode)
        raise
    process_exit = 0
    reaped = True
    try:
        for index, argv in enumerate(recipe.commands, start=1):
            interrupt.raise_if_interrupted()
            expected = _expected_files(argv, producer)
            actual_argv = (*argv, "--reporter=junit", "--reporter-outfile", plan.paths[index - 1])
            _write_exclusive(
                raw_directory / f"group-{index:03}-command.json",
                (json.dumps({"argv": actual_argv}, separators=(",", ":")) + "\n").encode(),
            )
            stdout = _open_raw(raw_directory / f"group-{index:03}-stdout.log")
            try:
                stderr = _open_raw(raw_directory / f"group-{index:03}-stderr.log")
            except BaseException:
                stdout.close()
                raise
            child: subprocess.Popen[bytes] | None = None
            try:
                child = subprocess.Popen(
                    list(actual_argv), cwd=repo, stdout=stdout, stderr=stderr
                )
            except OSError as error:
                stdout.close()
                stderr.close()
                raise RuntimeScriptProducerError("Bun producer could not start") from error
            try:
                reaped = False
                actual_exit = interrupt.wait_for_child(child)
                reaped = True
            finally:
                stdout.close()
                stderr.close()
            _write_exclusive(
                raw_directory / f"group-{index:03}-exit.txt",
                f"{actual_exit}\n".encode(),
            )
            interrupt.raise_if_interrupted()
            if actual_exit is None:
                raise RuntimeScriptProducerError("Bun producer exit status is unavailable")
            process_exit = actual_exit
            if actual_exit != 0:
                break
            if index <= len(plan.paths):
                staged = junit_outputs.read_output(
                    repo, plan.paths[index - 1], producer, ".xml", plan.epoch
                )
                try:
                    junit.parse_junit(staged, expected_files=expected)
                except junit.RuntimeScriptJUnitError as error:
                    raise RuntimeScriptProducerError(str(error)) from error
        if process_exit != 0:
            failure = f"Bun producer failed with exit {process_exit}"
            try:
                staged = junit_outputs.read_output(
                    repo, plan.paths[index - 1], producer, ".xml", plan.epoch
                )
                projection = _failed_case_projection(staged, expected)
            except (OSError, ValueError):
                projection = None
            if projection is not None:
                failure += f"; failed cases: {projection}"
            raise RuntimeScriptProducerError(failure)
        interrupt.raise_if_interrupted()
        reports = tuple(junit_publish.publish_current_reports(repo, plan, process_exit))
        receipt = result.make_receipt(producer, identity_sha256, epoch, list(reports), process_exit)
        receipt_path = repo / result.RECEIPT_DIRECTORY / f"{producer}.json"
        interrupt.raise_if_interrupted()
        result.commit_receipt(repo, producer, identity_sha256, epoch, receipt_path, receipt)
        return RuntimeScriptRun(
            producer,
            identity_sha256,
            epoch,
            process_exit,
            raw_directory.relative_to(repo).as_posix(),
            receipt_path.relative_to(repo).as_posix(),
            reports,
        )
    finally:
        if reaped:
            script_producer_files._release_lease(lease_path, lease_device, lease_inode)
