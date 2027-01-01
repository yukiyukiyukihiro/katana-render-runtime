from __future__ import annotations

import hashlib
import json
import os
import platform
import stat
from collections.abc import Mapping
from pathlib import Path
from typing import TypedDict
import html_performance_inventory as inventory
import local_macos_tool_provenance as provenance
import native_coverage_local_context as native_context
import verify_html_performance_evidence as gate


class SystemOnlyObservation(TypedDict):
    schema: str
    worker: gate.JsonObject
    stamp: list[int]
    platform: str
    environment_sha256: str


def observe_system_only_worker(
    worker: gate.JsonObject, tool_context: gate.JsonObject, environment: Mapping[str, str],
) -> SystemOnlyObservation:
    """Observe a frozen worker at the current epoch boundary; this is not historical proof."""
    pin = _pin(worker, "system-only worker")
    path = Path(gate._text(pin["path"], "system-only worker path"))
    gate.require(path.is_absolute() and str(path) == pin["path"] and path.resolve(strict=True) == path,
                 "system-only worker path differs")
    before = inventory._stamp(path)
    gate.require(len(before) == 6 and all(type(value) is int and value >= 0 for value in before)
                 and stat.S_ISREG(before[2]) and before[3] > 0,
                 "system-only worker is not a regular file")
    host = platform.platform()
    environment_digest = _inventory_digest(dict(environment))
    gate.require(platform.system() == "Darwin"
                 and tool_context.get("platform") == host
                 and tool_context.get("environmentSha256") == environment_digest,
                 "system-only host context differs")
    gate.require(not any(name.startswith("DYLD_") and value
                         for env in (environment, os.environ) for name, value in env.items()),
                 "system-only dynamic loader override")
    data = path.read_bytes()
    gate.require(len(data) == before[3] and hashlib.sha256(data).hexdigest() == pin["sha256"],
                 "system-only worker bytes differ")
    parsed = provenance._native_dependencies(data)
    if parsed is None:
        raise ValueError("system-only worker is not supported Mach-O")
    dependencies, rpaths = parsed
    gate.require(not rpaths, "system-only worker has rpaths")
    for dependency in dependencies:
        gate.require(dependency.startswith(("/usr/lib/", "/System/Library/"))
                     and os.path.normpath(dependency) == dependency,
                     "system-only worker has non-system dependency")
    records: dict[str, dict[str, object]] = {}
    native_context._record_macho_closure(path, records, "worker")
    gate.require(not records and not native_context._macho_rpaths(path),
                 "system-only worker closure differs")
    gate.require(inventory._stamp(path) == before and gate.sha256(path) == pin["sha256"]
                 and platform.platform() == host
                 and _inventory_digest(dict(environment)) == environment_digest,
                 "system-only worker or host changed during observation")
    return {"schema": "krr-html-system-only-worker-observation-v1", "worker": pin,
            "stamp": list(before), "platform": host, "environment_sha256": environment_digest}


class DeclaredEpochInputs(TypedDict):
    workers: Mapping[str, gate.JsonObject]
    programs: Mapping[str, gate.JsonObject]
    inputs: Mapping[str, gate.JsonObject]
    resources: Mapping[str, gate.JsonObject]
    fonts: Mapping[str, gate.JsonObject]
    tool_context: gate.JsonObject


def _verified_pins(reader: gate.FileReader, values: Mapping[str, gate.JsonObject],
                   label: str) -> dict[str, tuple[str, str]]:
    result: dict[str, tuple[str, str]] = {}
    for role, ref in values.items():
        gate.require(isinstance(role, str) and bool(role), label + " role is invalid")
        pin = gate._object(ref, label + " pin")
        gate.require(set(pin) == {"path", "sha256"}, label + " pin fields differ")
        path = gate._text(pin.get("path"), label + " path")
        checksum = gate._text(pin.get("sha256"), label + " SHA")
        gate.digest(checksum)
        gate.require(gate.sha256(reader.file(pin)) == checksum, label + " bytes differ")
        result[role] = (path, checksum)
    return result


def compare_declared_inputs(old_reader: gate.FileReader, old: DeclaredEpochInputs,
                            new_reader: gate.FileReader, new: DeclaredEpochInputs, *,
                            program_changes: frozenset[str] = frozenset()) -> None:
    """宣言済み入力だけを比較する。宣言の完全性や測定適格性は呼出側が検証する。"""
    for epoch in (old, new):
        gate.require(set(epoch["workers"]) == {"baseline", "candidate"},
                     "epoch worker roles differ")
        gate.require(bool(epoch["programs"]) and bool(epoch["inputs"]),
                     "epoch program or input inventory is empty")
        context = epoch["tool_context"]
        gate.require(all(name in context for name in ("environmentSha256", "platform", "cpuCount")),
                     "epoch tool context is incomplete")
        gate.digest(context["environmentSha256"])
        gate.require(bool(gate._text(context["platform"], "epoch platform"))
                     and gate._integer(context["cpuCount"], "epoch CPU count") > 0,
                     "epoch platform or CPU count is invalid")
    groups = (("workers", old["workers"], new["workers"]),
              ("programs", old["programs"], new["programs"]),
              ("inputs", old["inputs"], new["inputs"]),
              ("resources", old["resources"], new["resources"]),
              ("fonts", old["fonts"], new["fonts"]))
    for name, old_group, new_group in groups:
        old_pins = _verified_pins(old_reader, old_group, "old " + name)
        new_pins = _verified_pins(new_reader, new_group, "new " + name)
        if name == "programs":
            from html_performance_source_reuse import VALIDATION_COHORT_ADDITIONS
            additions = set(new_pins) - set(old_pins)
            gate.require(not (set(old_pins) - set(new_pins))
                         and (not additions or additions == set(VALIDATION_COHORT_ADDITIONS))
                         and all((new_pins[key][1] == VALIDATION_COHORT_ADDITIONS[key][0]
                                  or key == "scripts/drawio/candidate-svg-rasterize.ts"
                                  and new_pins[key][1] == "96244e3710fd8b69307ad6da002cc67487bc6f55f43ed87d87eee7211e3ffbad")
                                 and new_pins[key][0].endswith(
                                     "/tmp/html-performance-programs/"
                                     + new_pins[key][1] + "/" + key)
                                 for key in additions)
                         and all(old_pins[key] == new_pins[key] or key in program_changes
                                 for key in old_pins), "epoch programs differs")
        else:
            gate.require(old_pins == new_pins, "epoch " + name + " differs")
    gate.require(old["tool_context"] == new["tool_context"], "epoch tool context differs")


def _inventory_digest(value: object) -> str:
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(data.encode("utf8")).hexdigest()


def _pin(value: object, label: str) -> gate.JsonObject:
    ref = gate._object(value, label)
    path = gate._text(ref.get("path"), label + " path")
    checksum = gate._text(ref.get("sha256"), label + " SHA")
    gate.digest(checksum)
    return {"path": path, "sha256": checksum}
