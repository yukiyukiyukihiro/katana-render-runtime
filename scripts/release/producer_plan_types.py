from __future__ import annotations

from pathlib import Path
from typing import NamedTuple, TypedDict
import verify_html_performance_evidence as gate

from producer_input_types import ArmPin, FilePin, Provenance, SizedFilePin, Viewport


class _ExpectedFields(TypedDict):
    fixture_sha256: str
    operation_plan_sha256: str
    operation: str
    expected_dom_state_sha256: str
    viewport: Viewport
    provenance: Provenance
    arms: dict[str, ArmPin]
    reportPins: list[FilePin]
    operationPlanRef: FilePin
    domStateRef: FilePin


class ExpectedPerformance(_ExpectedFields, total=False):
    sourcePair: gate.JsonObject
    endpointRefs: dict[str, FilePin]
    catalogCondition: gate.JsonObject
    operationEvidenceRef: FilePin
    catalogManifestRef: FilePin
    catalogPlanRef: FilePin
    chromeCaptureRef: SizedFilePin
    chromeReceiptRef: SizedFilePin
    catalogCaptureValidationRef: FilePin
    fontIdentityRequestRef: SizedFilePin
    fontIdentityResponseRef: SizedFilePin
    fontIdentityProbeBinary: FilePin
    catalogBinaryProofRef: FilePin
    catalogBuildReportRef: FilePin
    catalogCaptureBinaryRef: FilePin
    catalogCurrentBuildReportRef: FilePin
    referenceParent: gate.JsonObject
    memoryRetentionRef: FilePin


class ConditionWorkerCollection(NamedTuple):
    order: list[gate.JsonObject]
    reports: list[Path]
    report_pins: list[FilePin]
    failures: list[gate.JsonObject]
    worker_attempt_pins: list[FilePin]
    actual_phase_records: int


class CapacityBinding(NamedTuple):
    document: Path
    document_sha256: str
    state: Path
    state_sha256: str
    registry: Path
    registry_sha256: str
    references: tuple[str, ...]
