from __future__ import annotations

from pathlib import Path
import cargo_capacity_guard_native_cli_observation as guard
from cargo_capacity_guard import JsonObject, _object, _text


def completed_observation(value: JsonObject, request: JsonObject, build: JsonObject,
                          lifecycle: JsonObject, admission: guard.Admission) -> None:
    guard.exact(value, {"schema", "status", "diagnosticOnly", "accepted", "attemptToken", "request",
        "sourceManifest", "sourceDigest", "metadata", "metadataObservation", "expectedPackage", "expectedTarget",
        "cargo", "rustc", "cargoLauncher", "rustcLauncher", "rustupResolutionQueries",
        "guardCodePins", "pinsBefore", "pinsAfter",
        "capacityBefore", "capacityAfter", "capacityProtection",
        "ownedCargo", "binaryBefore", "binaryAfter", "artifact", "buildFinished", "errors",
        "externalGroupClosureRequired", "scope"}, "guard observation")
    guard.require(value.get("schema") == guard.OBSERVATION_SCHEMA
                  and value.get("status") == "cargo-completed" and value.get("accepted") is False
                  and value.get("diagnosticOnly") is True and value.get("externalGroupClosureRequired") is True
                  and value.get("errors") == [], "guard observation is not completed diagnostic evidence")
    guard.require(value["attemptToken"] == request["attemptToken"]
                  and value["request"] == request["requestPin"], "guard request binding differs")
    for key in ("sourceManifest", "sourceDigest", "metadata", "metadataObservation", "expectedPackage",
                "expectedTarget", "cargo", "rustc", "cargoLauncher", "rustcLauncher", "guardCodePins"):
        guard.require(value[key] == request[key], "guard observation binding differs: " + key)
    cargo = _object(value["ownedCargo"], "owned Cargo")
    identity = _object(lifecycle["identity"], "outer identity")
    guard.require(cargo.get("actualExit") == 0 and cargo.get("reaped") is True
                  and cargo.get("rawFdsClosed") is True and cargo.get("errors") == []
                  and cargo["argv"] == [*guard.cargo_proxy_command(guard.environment_record(request["environment"])),
                                         *guard.BUILD_FLAGS, guard.JSON_FLAG]
                  and cargo["attemptToken"] == request["attemptToken"]
                  and cargo["environment"] == request["environment"]
                  and cargo["environmentSha256"] == request["environmentSha256"]
                  and cargo["cwd"] == request["cwd"], "owned Cargo record differs")
    guard.require(cargo["pid"] != build["pid"] and cargo["parentPid"] != cargo["pid"]
                  and cargo["sessionId"] == cargo["processGroupId"] == identity["pid"]
                  and int(str(build["startedNs"])) <= int(str(cargo["startedNs"]))
                  <= int(str(cargo["endedNs"])) <= int(str(build["endedNs"])), "Cargo outer ownership/time differs")
    guard.require(value["pinsBefore"] == value["pinsAfter"], "guard input endpoints differ")
    for key in ("stdout", "stderr"):
        guard.validate_record(cargo[key])
    raw_pin = _object(cargo["stdout"], "Cargo stdout")
    artifact, finished = guard.cargo_events(Path(_text(raw_pin["path"], "Cargo stdout path")).read_bytes(), admission)
    guard.require(value["artifact"] == artifact and value["buildFinished"] == finished,
                  "guard artifact differs from unique raw Cargo stream")
    for key in ("capacityBefore", "capacityAfter"):
        pin = guard.validate_record(value[key])
        guard.validate_capacity_report(guard.parse_json(Path(_text(pin["path"], "capacity path")).read_bytes()),
                                       Path(_text(request["target"], "target")))
