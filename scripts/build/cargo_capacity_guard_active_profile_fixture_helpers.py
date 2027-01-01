from __future__ import annotations

import itertools
import json
from typing import TYPE_CHECKING, TypedDict
import cargo_capacity_guard as guard


if TYPE_CHECKING:
    from typing import TypeGuard


CALLS = itertools.count()


FileIdentity = tuple[str, int, int, int, str]


class WorkspaceMetadata(TypedDict):
    packages: list[guard.JsonObject]
    workspace_members: list[str]


class CompilerMessage(TypedDict, total=False):
    reason: str
    fresh: bool


class _CleanupFields(TypedDict):
    deleted_files: int


class CleanupReport(_CleanupFields, total=False):
    error: str


class _GuardFields(TypedDict):
    threshold_bytes: int | float | None
    current_bytes: int
    post_clean_bytes: int | None
    actual_removed_bytes: int
    cleanup_status: str


class GuardReport(_GuardFields, total=False):
    finite_cleanup: CleanupReport


class FixtureState(TypedDict):
    baseline_bytes: int


def _metadata_shape(value: object) -> TypeGuard[WorkspaceMetadata]:
    metadata = guard._object(value, "fixture Cargo metadata")
    for package in guard._array(metadata["packages"], "fixture Cargo packages"):
        guard._object(package, "fixture Cargo package")
    for member in guard._array(metadata["workspace_members"], "fixture workspace members"):
        guard._text(member, "fixture workspace member")
    return True


def workspace_metadata(value: object) -> WorkspaceMetadata:
    if not _metadata_shape(value):
        raise AssertionError("actual Cargo metadata shape is required")
    return value


def _message_shape(value: object) -> TypeGuard[CompilerMessage]:
    message = guard._object(value, "fixture Cargo message")
    reason = guard._text(message["reason"], "fixture Cargo message reason")
    if "fresh" in message or reason == "compiler-artifact":
        if not isinstance(message.get("fresh"), bool):
            raise RuntimeError("fixture Cargo artifact freshness must be a boolean")
    return True


def cargo_messages(stdout: str) -> list[CompilerMessage]:
    rows = []
    for line in stdout.splitlines():
        value: object = json.loads(line)
        if not _message_shape(value):
            raise AssertionError("actual Cargo message shape is required")
        rows.append(value)
    return rows


def _report_shape(value: object) -> TypeGuard[GuardReport]:
    report = guard._object(value, "fixture capacity report")
    threshold = report["threshold_bytes"]
    if threshold is not None:
        guard._number(threshold, "fixture threshold bytes")
    for field in ("current_bytes", "actual_removed_bytes"):
        guard._integer(report[field], "fixture " + field)
    post_clean = report["post_clean_bytes"]
    if post_clean is not None:
        guard._integer(post_clean, "fixture post_clean_bytes")
    guard._text(report["cleanup_status"], "fixture cleanup status")
    if "finite_cleanup" in report:
        cleanup = guard._object(report["finite_cleanup"], "fixture finite cleanup")
        guard._integer(cleanup["deleted_files"], "fixture deleted files")
        if "error" in cleanup:
            guard._text(cleanup["error"], "fixture cleanup error")
    return True


def capacity_report(value: object) -> GuardReport:
    if not _report_shape(value):
        raise AssertionError("actual capacity report shape is required")
    return value


def _state_shape(value: object) -> TypeGuard[FixtureState]:
    state = guard._object(value, "fixture capacity state")
    guard._integer(state["baseline_bytes"], "fixture baseline bytes")
    return True


def fixture_state(value: object) -> FixtureState:
    if not _state_shape(value):
        raise AssertionError("actual capacity state shape is required")
    return value
