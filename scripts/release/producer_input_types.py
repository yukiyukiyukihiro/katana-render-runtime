from __future__ import annotations

from pathlib import Path
from typing import TypedDict
from collections.abc import Mapping
import verify_html_performance_evidence as gate


class FilePin(TypedDict):
    path: str
    sha256: str


class SizedFilePin(FilePin):
    size: int


class SourceFile(FilePin):
    size: int


class Viewport(TypedDict):
    width: int
    height: int
    scale: int


class OperationPlan(TypedDict):
    fixture_sha256: str
    operation: str
    x: float
    y: float
    expected_dom_state_path: str
    expected_dom_state_sha256: str


class CatalogOperationPlan(TypedDict):
    profile: str
    conditionId: str
    caseId: str
    state: str
    operationKind: str
    targetSelector: str | None
    fixtureSha256: str
    viewport: Viewport
    operationEvidencePath: str
    operationEvidenceSha256: str
    evidenceBinarySha256: str
    operationStream: list[gate.JsonObject]


class CatalogCondition(TypedDict):
    condition_id: str
    case_id: str
    state: str
    operation_kind: str
    target_selector: str | None
    fixture: Path
    fixture_sha256: str
    viewport: Viewport
    operation_plan: CatalogOperationPlan
    operation_evidence: FilePin
    capture: FilePin
    chrome_capture: SizedFilePin
    chrome_receipt: SizedFilePin
    font_identity_request: SizedFilePin
    font_identity_response: SizedFilePin
    font_identity_binary_path: str
    font_identity_binary_sha256: str
    link_captures: list[FilePin]


class Provenance(TypedDict):
    rustc: str
    cargo: str
    environment_sha256: str


class ArmPin(TypedDict):
    binary_sha256: str
    source_snapshot_sha256: str
    lock_sha256: str
    build_artifact_ref: FilePin


class ToolContext(TypedDict):
    rustc: str
    cargo: str
    platform: str
    cpuCount: int | None
    environmentSha256: str


class ContextSnapshot(TypedDict):
    source: gate.JsonObject
    inputs: list[gate.JsonObject]
    registry: gate.JsonObject
    cache: gate.JsonObject
    cacheUnion: dict[str, gate.JsonObject]
    scope: dict[str, str]
    config: list[gate.JsonObject]
    preference: gate.JsonObject
    toolContext: ToolContext


class FixedEpochContextInput(TypedDict):
    directory: Path
    manifest_sha256: str
    artifact_path: str
    artifact_sha256: str
    head: str
    workers: Mapping[str, gate.JsonObject]


class EpochContextSnapshot(TypedDict):
    schema: str
    epochOrigin: gate.JsonObject
    liveCheckout: gate.JsonObject
    systemWorkers: gate.JsonObject
    workerEnvironment: gate.JsonObject
    inputs: list[gate.JsonObject]
    registry: gate.JsonObject
    cache: gate.JsonObject
    cacheUnion: dict[str, gate.JsonObject]
    scope: dict[str, str]
    config: list[gate.JsonObject]
    preference: gate.JsonObject
    toolContext: ToolContext


class BatchOptions(TypedDict, total=False):
    max_conditions: int
    condition_ids: list[str]
    resume_batch: Path
    reference_parent_wrapper: Path
    reference_parent_wrapper_sha256: str
