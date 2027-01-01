#!/usr/bin/env python3
"""Observe the guard's one admitted CLI build; outer group closure stays external."""
from __future__ import annotations
import native_observation_files
import native_observation_format
import native_observation_request

import os
import signal
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from types import FrameType
from typing import BinaryIO
from cargo_capacity_guard import (
    JsonObject, _object, _text,
)
from native_observation_files import (
    canonical as canonical, decimal as decimal, environment_digest as environment_digest,
    environment_record as environment_record, file_record as file_record,
    identity as identity, policy as policy, protected_identity as protected_identity,
    source_digest as source_digest,
    validate_capacity_limit_report as validate_capacity_limit_report,
    validate_capacity_report as validate_capacity_report, validate_record as validate_record,
)
from native_observation_format import (
    BUILD_FLAGS as BUILD_FLAGS, BUILD_LIMIT_SECONDS as BUILD_LIMIT_SECONDS,
    EMPTY_JUST_ENVIRONMENT_KEYS as EMPTY_JUST_ENVIRONMENT_KEYS,
    ENVIRONMENT_KEYS as ENVIRONMENT_KEYS, JSON_FLAG as JSON_FLAG,
    JUST_DEFAULT_CONCURRENCY as JUST_DEFAULT_CONCURRENCY,
    OBSERVATION_SCHEMA as OBSERVATION_SCHEMA, REAP_LIMIT_SECONDS as REAP_LIMIT_SECONDS,
    REQUEST_ENV as REQUEST_ENV, REQUEST_FIELDS as REQUEST_FIELDS,
    REQUEST_SCHEMA as REQUEST_SCHEMA, REQUEST_SHA_ENV as REQUEST_SHA_ENV,
    REQUEST_TTL_NS as REQUEST_TTL_NS, RUSTUP_QUERY_ATTEMPT as RUSTUP_QUERY_ATTEMPT,
    RUSTUP_QUERY_EVIDENCE as RUSTUP_QUERY_EVIDENCE,
    TERMINATE_LIMIT_SECONDS as TERMINATE_LIMIT_SECONDS, digest as digest, exact as exact,
    parse_json as parse_json, require as require, unique_object as unique_object,
)
from native_observation_launcher import (
    cargo_proxy_command as cargo_proxy_command,
    validate_rust_tool_launcher as validate_rust_tool_launcher,
)
from native_observation_metadata import (
    Admission as Admission, request_shapes as request_shapes,
    validate_metadata as validate_metadata,
)
from native_observation_output import (
    cargo_events as cargo_events, exclusive_json as exclusive_json,
    observation_pins as observation_pins, raw_output as raw_output,
    validate_cli_artifact_configuration as validate_cli_artifact_configuration,
)
from native_observation_request import validate_request as validate_request


def observe(admission: Admission, command: list[str], root: Path, report: JsonObject,
            inspect_post: Callable[[], JsonObject]) -> int:
    request = admission.request
    attempt = admission.attempt
    binary_path = root / "target/debug/krr"
    errors: list[str] = []
    owned: JsonObject = {"argv": [*command, JSON_FLAG], "cwd": str(root), "attemptToken": request["attemptToken"],
        "environment": admission.environment, "environmentSha256": request["environmentSha256"],
        "pid": None, "parentPid": os.getpid(), "sessionId": None, "processGroupId": None,
        "spawnObservedMonotonicNs": None, "startedNs": None, "endedNs": None,
        "actualExit": None, "signal": None, "reaped": False, "stdout": None, "stderr": None,
        "rawFdsClosed": False, "errors": errors}
    output: JsonObject = {"schema": OBSERVATION_SCHEMA, "status": "failed", "diagnosticOnly": True,
        "accepted": False, "attemptToken": request["attemptToken"], "request": admission.request_pin,
        "sourceManifest": request["sourceManifest"], "sourceDigest": request["sourceDigest"],
        "metadata": request["metadata"], "metadataObservation": request["metadataObservation"],
        "expectedPackage": request["expectedPackage"], "expectedTarget": request["expectedTarget"],
        "cargo": request["cargo"], "rustc": request["rustc"],
        "cargoLauncher": request["cargoLauncher"], "rustcLauncher": request["rustcLauncher"],
        "rustupResolutionQueries": [],
        "guardCodePins": request["guardCodePins"], "pinsBefore": None, "pinsAfter": None,
        "capacityBefore": None, "capacityAfter": None, "capacityProtection": request["capacityAdmission"],
        "ownedCargo": owned, "binaryBefore": None, "binaryAfter": None, "artifact": None, "buildFinished": None,
        "errors": errors, "externalGroupClosureRequired": True,
        "scope": "Rustup-selected toolchain endpoints are pinned; effective compiler reads remain unverified. POSIX leader observation; spawn/PID sampling is non-atomic; pinsAfter precedes external group closure; source endpoints do not prove atomic freeze or registry content attestation."}
    process: subprocess.Popen[bytes] | None = None
    handles: list[BinaryIO] = []
    raw_identities: list[tuple[int, int]] = []
    started_pin: JsonObject | None = None
    previous_handlers: dict[signal.Signals, int | Callable[[int, FrameType | None], object] | None] = {}

    def interrupted(signum: int, frame: FrameType | None) -> None:
        raise RuntimeError("Cargo observation interrupted by signal " + str(signum))

    try:
        started_pin = exclusive_json(attempt / "started.json", {"schema": "krr-native-cli-guard-started-v1",
                       "attemptToken": request["attemptToken"], "request": admission.request_pin})
        current = native_observation_request.validate_request(root, command, os.environ, consumed=True)
        require(current == admission, "admission changed before spawn")
        native_observation_files.validate_capacity_report(report, root / "target")
        output["capacityBefore"] = exclusive_json(attempt / "capacity.before.json", report)
        output["pinsBefore"] = observation_pins(admission, root)
        if binary_path.exists():
            output["binaryBefore"] = identity(binary_path)
        handles.append(raw_output(attempt / "cargo.stdout.raw"))
        handles.append(raw_output(attempt / "cargo.stderr.raw"))
        raw_identities = [(os.fstat(handle.fileno()).st_dev, os.fstat(handle.fileno()).st_ino) for handle in handles]
        require(len(set(raw_identities)) == 2, "raw output FDs alias")
        validate_record(started_pin, expected=attempt / "started.json")
        require(native_observation_request.validate_request(root, command, os.environ, consumed=True) == admission,
                "admission changed at spawn boundary")
        for signum in (signal.SIGINT, signal.SIGTERM):
            previous_handlers[signum] = signal.signal(signum, interrupted)
        started = time.monotonic_ns()
        owned["startedNs"] = str(time.time_ns())
        process = subprocess.Popen([*command, JSON_FLAG], cwd=root, env=admission.environment,
                                   stdout=handles[0], stderr=handles[1])
        owned["pid"] = process.pid
        owned["spawnObservedMonotonicNs"] = str(time.monotonic_ns())
        owned["sessionId"] = os.getsid(process.pid)
        owned["processGroupId"] = os.getpgid(process.pid)
        require(owned["sessionId"] == os.getsid(0) and owned["processGroupId"] == os.getpgrp(),
                "Cargo did not inherit guard session/group")
        process.wait(timeout=max(0.0, native_observation_format.BUILD_LIMIT_SECONDS - (time.monotonic_ns() - started) / 1e9))
        require(process.returncode == 0, "Cargo exited unsuccessfully")
    except BaseException as error:
        errors.append(type(error).__name__ + ": " + str(error))
    finally:
        for signum, previous in previous_handlers.items():
            signal.signal(signum, previous)
        if process is not None:
            if process.poll() is None:
                try:
                    process.terminate()
                    process.wait(timeout=native_observation_format.TERMINATE_LIMIT_SECONDS)
                except BaseException as error:
                    errors.append("leader terminate: " + type(error).__name__ + ": " + str(error))
                    try:
                        process.kill()
                        process.wait(timeout=REAP_LIMIT_SECONDS)
                    except BaseException as cleanup_error:
                        errors.append("leader kill/reap: " + type(cleanup_error).__name__ + ": " + str(cleanup_error))
            owned["actualExit"] = process.returncode
            owned["signal"] = -process.returncode if process.returncode is not None and process.returncode < 0 else None
            owned["reaped"] = process.returncode is not None
        owned["endedNs"] = str(time.time_ns())
        close_errors: list[str] = []
        for handle in handles:
            try:
                handle.flush()
                os.fsync(handle.fileno())
            except BaseException as error:
                close_errors.append("raw flush: " + str(error))
            try:
                handle.close()
            except BaseException as error:
                close_errors.append("raw close: " + str(error))
        errors.extend(close_errors)
        owned["rawFdsClosed"] = len(handles) == 2 and all(handle.closed for handle in handles) and not close_errors
    try:
        if owned["reaped"] is True and owned["rawFdsClosed"] is True:
            for index, (key, filename) in enumerate((("stdout", "cargo.stdout.raw"), ("stderr", "cargo.stderr.raw"))):
                raw_stat = (attempt / filename).lstat()
                require((raw_stat.st_dev, raw_stat.st_ino) == raw_identities[index], "raw FD path identity changed")
                owned[key] = file_record(attempt / filename)
        validate_record(started_pin, expected=attempt / "started.json")
        current = native_observation_request.validate_request(root, command, os.environ, consumed=True, check_deadline=False)
        require(current == admission, "admission changed after Cargo")
        output["pinsAfter"] = observation_pins(admission, root)
        require(output["pinsAfter"] == output["pinsBefore"], "observed tool/config pins changed")
        post = inspect_post()
        output["capacityAfter"] = exclusive_json(attempt / "capacity.after.json", post)
        native_observation_files.validate_capacity_report(post, root / "target")
        if not errors:
            artifact, finished = cargo_events((attempt / "cargo.stdout.raw").read_bytes(), admission)
            output["artifact"], output["buildFinished"] = artifact, finished
            output["binaryAfter"] = identity(binary_path)
            require(file_record(canonical(artifact["executable"], regular=True))
                    == {key: _object(output["binaryAfter"], "binary after")[key] for key in ("path", "sha256", "size")},
                    "artifact differs from observed binary")
            output["status"] = "cargo-completed"
    except BaseException as error:
        errors.append(type(error).__name__ + ": " + str(error))
    try:
        output["rustupResolutionQueries"] = [
            evidence for evidence in RUSTUP_QUERY_EVIDENCE
            if Path(_text(_object(evidence["lifecycle"], "Rustup lifecycle")["path"], "lifecycle path"))
            .is_relative_to(attempt / "lifecycle")
        ]
        exclusive_json(attempt / "observation.json", output)
    except BaseException as error:
        raise RuntimeError("observation save failed; prior errors: " + repr(errors) + "; save: " + str(error)) from error
    return 0 if not errors else 1
