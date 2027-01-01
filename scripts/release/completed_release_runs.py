from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Callable
from datetime import datetime


CI_PATH = ".github/workflows/test-and-build.yml"


NATIVE_JOBS = (
    "Test and Build (ubuntu-latest, linux64)",
    "Test and Build (mac-arm64)",
    "Test and Build (windows-latest, win64)",
)


PAIRED_JOB = "Native paired HTML time and RSS nonregression"


SHA = re.compile(r"[0-9a-f]{40}\Z")


RELEASE = re.compile(r"release/(v[0-9]+\.[0-9]+\.[0-9]+)\Z")


JsonObject = dict[str, object]


Fetch = Callable[[str], object]


def json_object(value: object, message: str) -> JsonObject:
    if not isinstance(value, dict) or not all(isinstance(key, str) for key in value):
        raise ValueError(message)
    return {key: item for key, item in value.items()}


def json_object_rows(value: object, message: str) -> list[JsonObject]:
    if not isinstance(value, list):
        raise ValueError(message)
    return [json_object(item, message) for item in value]


def json_string(value: object, message: str) -> str:
    if not isinstance(value, str):
        raise ValueError(message)
    return value


def positive_integer(value: object, message: str) -> int:
    if type(value) is not int or value <= 0:
        raise ValueError(message)
    return value


def object_field(value: JsonObject, key: str, message: str) -> JsonObject:
    return json_object(value.get(key, {}), message)


def string_field(value: JsonObject, key: str, message: str, default: object = "") -> str:
    return json_string(value.get(key, default), message)


def integer_value(value: object, message: str) -> int:
    if type(value) is not int:
        raise ValueError(message)
    return value


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def api(path: str) -> object:
    value: object = json.loads(subprocess.check_output(["gh", "api", path], text=True))
    return value


def pages(fetch: Fetch, path: str, key: str | None = None) -> list[JsonObject]:
    rows: list[JsonObject] = []
    for page in range(1, 101):
        payload = fetch(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        payload_object = json_object(payload, "invalid API page") if key else None
        batch = payload_object[key] if key and payload_object is not None else payload
        batch_rows = json_object_rows(batch, "invalid API page")
        rows.extend(batch_rows)
        if len(batch_rows) < 100:
            if key:
                require(payload_object is not None and payload_object.get("total_count") == len(rows), "incomplete API collection")
            return rows
    raise ValueError("API pagination exceeded bound")


def complete(value: JsonObject, label: str) -> None:
    require(value.get("status") == "completed" and value.get("conclusion") == "success", f"{label} is not completed successfully")


def latest_generation(rows: list[JsonObject], label: str) -> JsonObject:
    require(bool(rows), f"completed {label} is absent")
    start_times: list[str] = []
    for row in rows:
        positive_integer(row.get("id"), f"invalid {label} generation")
        positive_integer(row.get("run_attempt"), f"invalid {label} generation")
        started = json_string(row.get("run_started_at"), f"invalid {label} generation start time")
        require(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", started) is not None, f"invalid {label} generation start time")
        try:
            datetime.strptime(started, "%Y-%m-%dT%H:%M:%SZ")
        except ValueError as error:
            raise ValueError(f"invalid {label} generation start time") from error
        start_times.append(started)
    latest_start = max(start_times)
    latest = [row for row in rows if row.get("run_started_at") == latest_start]
    require(len(latest) == 1, f"ambiguous latest {label} generation")
    complete(latest[0], label)
    return latest[0]


def merge_generation(fetch: Fetch, base: str, repository: str, head: str, workflow: JsonObject) -> JsonObject:
    runs = pages(fetch, f"{base}/actions/workflows/test-and-build.yml/runs?head_sha={head}", "workflow_runs")
    matching = [run for run in runs if run.get("head_sha") == head and object_field(run, "head_repository", "CI repository mismatch").get("full_name") == repository]
    run = latest_generation(matching, "exact-source CI")
    require(run.get("workflow_id") == workflow.get("id") and string_field(run, "path", "CI workflow identity mismatch").split("@")[0] == CI_PATH, "CI workflow identity mismatch")
    require(object_field(run, "repository", "CI repository mismatch").get("full_name") == repository, "CI repository mismatch")
    require(run.get("event") in ("push", "workflow_dispatch") and run.get("head_branch") == "master", "release CI must measure committed master")
    return run


def preflight_generation(fetch: Fetch, base: str, repository: str, pull: JsonObject, workflow: JsonObject) -> JsonObject:
    pull_head = object_field(pull, "head", "invalid release branch")
    branch = json_string(pull_head.get("ref"), "invalid release branch")
    runs = pages(fetch, f"{base}/actions/workflows/test-and-build.yml/runs?event=pull_request&branch={branch}", "workflow_runs")
    pull_number = pull.get("number")
    pull_sha = pull_head.get("sha")
    bound = [item for item in runs if object_field(item, "repository", "PR preflight repository mismatch").get("full_name") == repository and object_field(item, "head_repository", "PR preflight repository mismatch").get("full_name") == repository and any(binding.get("number") == pull_number and object_field(binding, "head", "PR preflight head mismatch").get("sha") == pull_sha for binding in json_object_rows(item.get("pull_requests", []), "invalid PR preflight bindings"))]
    run = latest_generation(bound, "exact-PR preflight")
    require(run.get("workflow_id") == workflow.get("id") and string_field(run, "path", "PR preflight workflow identity mismatch").split("@")[0] == CI_PATH and run.get("event") == "pull_request" and run.get("head_branch") == branch, "PR preflight workflow identity mismatch")
    head_sha = json_string(run.get("head_sha"), "invalid PR preflight synthetic merge SHA")
    require(SHA.fullmatch(head_sha) is not None, "invalid PR preflight synthetic merge SHA")
    return run
