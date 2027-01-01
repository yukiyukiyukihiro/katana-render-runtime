"""Bind a Mermaid raster producer to the existing native CLI lifecycle owner."""
from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
from pathlib import Path
from typing import cast
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "build"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "release"))
import cargo_capacity_guard_native_cli_observation as guard
import produce_html_performance_evidence as owner
import verify_html_performance_evidence as gate
from raster_process_inputs import JsonObject, PROCESS_SCHEMA, _integer, _object, _pin, _start_ns, _text, _timestamp
from raster_process_inputs import (
    IDENTITY_SCHEMA as IDENTITY_SCHEMA,
    SESSION_SCHEMA as SESSION_SCHEMA,
    _known_command as _known_command,
    _load_session as _load_session,
    raster_child_environment as raster_child_environment,
)


def _browser_observation(path: Path, session: JsonObject) -> tuple[JsonObject, JsonObject]:
    value = gate.read_json(path)
    guard.require(set(value) == {
        "schema", "role", "attempt", "nonce", "cdpBrowserPid", "osMeasurement",
        "collectorExitCode", "collectorReaped", "collectorPid", "python", "collector", "endpoint",
    }, "browser observation fields differ")
    guard.require(value["schema"] == IDENTITY_SCHEMA and value["role"] == session["role"]
                  and value["attempt"] == session["attempt"] and value["nonce"] == session["nonce"],
                  "browser observation session differs")
    measurement = _object(value["osMeasurement"], "OS browser measurement")
    browser = _object(measurement.get("browser"), "browser process")
    producer = _object(measurement.get("producer"), "producer process")
    collector = _object(measurement.get("collector"), "collector process")
    endpoint = _object(value["endpoint"], "browser endpoint")
    guard.require(measurement.get("schema") == "katana-macos-owned-browser-process-v1"
                  and measurement.get("platform") == "darwin"
                  and measurement.get("beforeEndEqual") is True
                  and value["collectorExitCode"] == 0 and value["collectorReaped"] is True,
                  "browser OS measurement closure differs")
    browser_pid = _integer(browser.get("pid"), "browser PID")
    producer_pid = _integer(producer.get("pid"), "producer PID")
    collector_pid = _integer(collector.get("pid"), "collector PID")
    guard.require(_integer(value["cdpBrowserPid"], "CDP browser PID") == browser_pid
                  and _integer(value["collectorPid"], "collector PID") == collector_pid
                  and _integer(collector.get("parentPid"), "collector parent PID") == producer_pid,
                  "browser collector ownership differs")
    guard.require(producer_pid != browser_pid and collector_pid != producer_pid,
                  "browser process ownership PIDs overlap")
    guard.require(endpoint.get("kind") == "browser" and endpoint.get("before") == endpoint.get("end"),
                  "browser endpoint changed during observation")
    chain_value = measurement.get("parentChain")
    guard.require(isinstance(chain_value, list) and len(chain_value) > 0, "browser parent chain missing")
    chain = cast(list[object], chain_value)
    browser_parent_pid = _integer(browser.get("parentPid"), "browser parent PID")
    parents = [_object(row, "parent") for row in chain]
    guard.require(len(parents) <= 64 and len({row.get("pid") for row in parents}) == len(parents)
                  and all(row.get("pid") != browser_pid for row in parents)
                  and parents[0].get("pid") == browser_parent_pid
                  and all(parents[index].get("parentPid") == parents[index + 1].get("pid")
                          for index in range(len(parents) - 1))
                  and parents[-1].get("pid") == producer_pid
                  and parents[-1].get("startIdentity") == producer.get("startIdentity"),
                  "browser parent chain does not reach producer")
    return value, {"browser": browser, "producer": producer, "endpoint": endpoint,
                   "parentChain": chain}


def bind_process_evidence(root: Path, config: Path, config_sha256: str, role: str, bun: Path,
                          fixtures: Path, input_dir: Path, output_dir: Path, fixture_glob: str,
                          mermaid_js: Path, zenuml_js: Path) -> Path:
    session = _load_session(config, config_sha256)
    attempt = Path(_text(session["attempt"], "raster attempt"))
    before = sorted(attempt.glob("browser-identity-*.json"))
    owner_path = attempt / "raster-process-owner-observation.json"
    output = attempt / "raster-process-evidence.json"
    guard.require(not before and not owner_path.exists() and not output.exists(),
                  "raster attempt already contains process evidence")
    token = secrets.token_hex(32)
    argv = _known_command(root, session, config, config_sha256, role, bun, fixtures, input_dir,
                          output_dir, fixture_glob, mermaid_js, zenuml_js)
    guard.require(argv[0] == str(bun), "raster producer executable differs from requested Bun")
    child_environment = raster_child_environment(os.environ)
    evidence = owner.observe_native_cli_command(argv, role="build", cwd=root, env=child_environment,
        log_directory=attempt / "lifecycle", attempt_token=token, label=f"mermaid-raster-{role}")
    observation = _object(evidence.observation, "native owner observation")
    observed_argv = observation.get("argv")
    guard.require(isinstance(observed_argv, list) and len(observed_argv) > 0
                  and observed_argv[0] == argv[0],
                  "native owner executable differs from controlled Bun")
    lifecycle_path = Path(_text(evidence.lifecycle["path"], "native lifecycle path"))
    lifecycle = gate.read_json(lifecycle_path)
    identity = _object(lifecycle.get("identity"), "native lifecycle identity")
    guard.require(observation.get("pid") == identity.get("pid") and observation.get("actualExit") == 0
                  and observation.get("reaped") is True and observation.get("errors") == [],
                  "native owner observation differs from lifecycle")
    guard.require(lifecycle.get("groupClosed") is True and lifecycle.get("rawFdsClosed") is True
                  and lifecycle.get("failure") is None and lifecycle.get("cleanupFailure") is None
                  and lifecycle.get("exitCode") == 0,
                  "native owner lifecycle closure differs")
    paths = sorted(attempt.glob("browser-identity-*.json"))
    guard.require(len(paths) == 2 and paths != before, "exactly two fresh browser observations required")
    parsed = [_browser_observation(path, session) for path in paths]
    first = parsed[0][1]
    for _, current in parsed[1:]:
        guard.require(current == first, "browser identity changed between observations")
    producer = cast(JsonObject, first["producer"])
    producer_pid = _integer(producer["pid"], "producer PID")
    producer_start = _text(producer["startIdentity"], "producer start identity")
    guard.require(producer_pid == observation["pid"]
                  and producer_start == _text(producer.get("startIdentity"), "producer start identity"),
                  "browser producer is not the owned direct child")
    started_ns = _timestamp(observation["startedNs"], "owner start time")
    ended_ns = _timestamp(observation["endedNs"], "owner end time")
    guard.require(started_ns // 1_000 <= _start_ns(producer_start) // 1_000 <= ended_ns // 1_000,
                  "producer start identity is outside owned spawn interval")
    browser = cast(JsonObject, first["browser"])
    endpoint = cast(JsonObject, first["endpoint"])
    parent_chain = cast(list[object], first["parentChain"])
    process: JsonObject = {
        "pid": _integer(browser["pid"], "browser PID"),
        "startIdentity": _text(browser["startIdentity"], "browser start identity"),
        "producerPid": producer_pid,
        "producerStartIdentity": producer_start,
        "parentChain": [{"pid": _integer(_object(row, "parent")["pid"], "parent PID"),
                          "startIdentity": _text(_object(row, "parent")["startIdentity"], "parent start")}
                         for row in parent_chain],
        "executable": _object(endpoint["end"], "browser executable identity"),
        "argv": cast(list[object], browser["argv"]),
        "version": _text(endpoint["version"], "browser version"),
        "beforeEndEqual": True,
        "producerExitCode": _integer(lifecycle["exitCode"], "producer exit code"),
        "reaped": observation["reaped"],
        "groupGone": lifecycle["groupClosed"],
    }
    with owner_path.open("xb") as handle:
        handle.write(json.dumps(observation, sort_keys=True, separators=(",", ":")).encode() + b"\n")
    document: JsonObject = {
        "schema": PROCESS_SCHEMA, "diagnosticOnly": True, "accepted": False,
        "role": session["role"], "attempt": session["attempt"], "nonce": session["nonce"],
        "config": _pin(config), "receipt": _pin(attempt / "raster-production-receipt.json"),
        "ownerObservation": _pin(owner_path), "lifecycle": _pin(lifecycle_path),
        "browserObservations": [_pin(path) for path in paths], "browserProcess": process,
        "descendantClosureProved": False,
    }
    with output.open("xb") as handle:
        handle.write(json.dumps(document, sort_keys=True, separators=(",", ":")).encode() + b"\n")
    return output


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    for name in ("config", "config-sha256", "role", "bun", "fixtures", "input", "output",
                 "fixture-glob", "mermaid-js", "mermaid-zenuml-js"):
        parser.add_argument(f"--{name}", required=True)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    root = Path(__file__).resolve().parents[2]
    bind_process_evidence(root, Path(args.config).resolve(), args.config_sha256, args.role,
                          Path(args.bun).resolve(), Path(args.fixtures).resolve(),
                          Path(args.input).resolve(), Path(args.output).resolve(), args.fixture_glob,
                          Path(args.mermaid_js).resolve(), Path(args.mermaid_zenuml_js).resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
