from __future__ import annotations
import producer_pins

import math
from pathlib import Path
from collections.abc import Mapping
import verify_html_performance_evidence as gate

from producer_capture import _catalog_operation_stream
from producer_input_types import CatalogCondition, CatalogOperationPlan, FilePin, SizedFilePin, Viewport


def _read_condition(
    expected: gate.JsonObject, by_id: Mapping[str, gate.JsonObject], conditions: list[CatalogCondition],
    evidence_paths: set[Path], evidence_shas: set[str], binary_sha: str, font_request: SizedFilePin,
    font_response: SizedFilePin, font_binary_path: Path, font_binary_sha: str,
) -> None:
    condition_id = gate._text(expected.get("conditionId"), "condition id")
    captured = by_id.get(condition_id)
    if captured is None:
        raise ValueError(f"catalog capture is missing {condition_id}")
    fixture = Path(gate._text(expected.get("fixturePath"), "condition fixture path"))
    source_sha = gate._text(expected.get("sourceSha256"), "condition source SHA")
    producer_pins._pinned_file(fixture, source_sha)
    viewport = gate._object(expected.get("viewport"), "catalog viewport")
    viewport_value: Viewport = {
        "width": gate._integer(viewport.get("width"), "viewport width"),
        "height": gate._integer(viewport.get("height"), "viewport height"),
        "scale": gate._integer(viewport.get("scale"), "viewport scale"),
    }
    expected_id = (f"{expected.get('caseId')}/{expected.get('state')}/"
                   f"{viewport_value['width']}x{viewport_value['height']}@{viewport_value['scale']}")
    gate.require(condition_id == expected_id, f"catalog condition id does not bind its tuple: {condition_id}")
    for field in ("caseId", "state", "operationKind", "targetSelector", "sourceSha256"):
        gate.require(captured.get(field) == expected.get(field),
                     f"catalog capture {field} differs for {condition_id}")
    gate.require(captured.get("binarySha256") == binary_sha,
                 f"catalog capture binary differs: {condition_id}")
    gate.require(captured.get("viewport") == viewport_value,
                 f"catalog capture viewport differs for {condition_id}")
    raw_path = Path(gate._text(captured.get("krrReportPath"), "raw KRR report path"))
    raw_sha = gate._text(captured.get("krrReportSha256"), "raw KRR report SHA")
    producer_pins._pinned_file(raw_path, raw_sha)
    gate.require(raw_path not in evidence_paths and raw_sha not in evidence_shas,
                 "catalog conditions reuse a raw KRR evidence file")
    evidence_paths.add(raw_path)
    evidence_shas.add(raw_sha)
    raw_report = gate.read_json(raw_path)
    capture_path = Path(gate._text(raw_report.get("capturePath"), "raw KRR capture path"))
    capture_sha = gate._text(raw_report.get("captureSha256"), "raw KRR capture SHA")
    producer_pins._pinned_file(capture_path, capture_sha)
    gate.require(captured.get("krrCapturePath") == str(capture_path)
                 and captured.get("krrCaptureSha256") == capture_sha
                 and captured.get("krrState") == raw_report.get("state"),
                 f"catalog manifest capture binding differs: {condition_id}")
    gate.require(gate._same_json(captured.get("chromeState"), raw_report.get("state")),
                 f"independent Chrome/KRR semantic state differs: {condition_id}")
    gate.require(captured.get("status") == "captured",
                 f"catalog raw capture is not finalized: {condition_id}")
    chrome_path = Path(gate._text(captured.get("chromeCapturePath"), "Chrome capture path"))
    chrome_sha = gate._text(captured.get("chromeCaptureSha256"), "Chrome capture SHA")
    chrome_receipt_path = Path(gate._text(captured.get("chromeReceiptPath"), "Chrome receipt path"))
    chrome_receipt_sha = gate._text(captured.get("chromeReceiptSha256"), "Chrome receipt SHA")
    producer_pins._pinned_file(chrome_path, chrome_sha)
    producer_pins._pinned_file(chrome_receipt_path, chrome_receipt_sha)
    chrome_capture_pin: SizedFilePin = {
        "path": str(chrome_path), "sha256": chrome_sha, "size": chrome_path.stat().st_size,
    }
    chrome_receipt_pin: SizedFilePin = {
        "path": str(chrome_receipt_path), "sha256": chrome_receipt_sha,
        "size": chrome_receipt_path.stat().st_size,
    }
    operation_kind = gate._text(expected.get("operationKind"), "operation kind")
    gate.require(raw_report.get("status") == "observed",
                 f"catalog raw report is not observed: {condition_id}")
    gate.require("unknownReason" not in raw_report,
                 f"observed catalog report carries an unknown reason: {condition_id}")
    raw_viewport = gate._object(raw_report.get("viewport"), "raw report viewport")
    gate.require(raw_report.get("conditionId") == condition_id
                 and raw_report.get("caseId") == expected.get("caseId")
                 and raw_report.get("boundaryState") == expected.get("state")
                 and raw_report.get("operationKind") == operation_kind
                 and raw_report.get("htmlSha256") == source_sha
                 and raw_report.get("binarySha256") == binary_sha
                 and raw_viewport == viewport_value,
                 f"catalog raw report identity differs: {condition_id}")
    evidence = gate._object(raw_report.get("operationEvidence"), "typed operation evidence")
    gate.require(captured.get("operationEvidence") == evidence,
                 f"catalog manifest operation evidence differs: {condition_id}")
    gate.require(evidence.get("schema") == "krr-html84-operation-evidence-v1"
                 and evidence.get("kind") == operation_kind
                 and evidence.get("sourceSha256Before") == source_sha
                 and evidence.get("sourceSha256After") == source_sha,
                 f"catalog operation evidence identity differs: {condition_id}")
    for frame_name in ("preFrame", "postFrame"):
        frame = gate._object(evidence.get(frame_name), "catalog operation frame")
        gate.require(gate._integer(frame.get("generation"), "catalog frame generation") > 0,
                     f"catalog frame generation is missing: {condition_id}")
        scroll = gate._numeric(frame.get("scrollY"), "catalog frame scroll")
        gate.require(math.isfinite(scroll) and scroll >= 0,
                     f"catalog frame scroll is invalid: {condition_id}")
    state = gate._object(evidence.get("state"), "catalog semantic state evidence")
    gate.require("before" in state and "after" in state,
                 f"catalog state transition evidence is missing: {condition_id}")
    frame = gate._object(raw_report.get("frame"), "catalog captured frame")
    gate.require(gate._integer(frame.get("generation"), "captured frame generation") > 0,
                 f"catalog captured frame generation is missing: {condition_id}")
    content_height = gate._numeric(frame.get("contentHeight"), "captured content height")
    scroll_y = gate._numeric(frame.get("scrollY"), "captured scroll")
    gate.require(math.isfinite(content_height) and content_height > 0
                 and math.isfinite(scroll_y) and scroll_y >= 0
                 and raw_report.get("targetVisible") is True,
                 f"catalog frame or target visibility is unverified: {condition_id}")
    target = gate._object(evidence.get("target"), "catalog operation target")
    selector_value = expected.get("targetSelector")
    selector = None if selector_value is None else gate._text(selector_value, "target selector")
    gate.require(target.get("visible") is True and gate._integer(target.get("nodeId"), "target node id") > 0
                 and (selector is None or target.get("selector") == selector),
                 f"catalog target evidence differs: {condition_id}")
    link_captures: list[FilePin] = []
    if operation_kind == "navigation-all-pointer-clicks":
        for link in gate._objects(evidence.get("links"), "catalog TOC link"):
            link_capture_path = Path(gate._text(link.get("capturePath"), "TOC link capture path"))
            link_capture_sha = gate._text(link.get("captureSha256"), "TOC link capture SHA")
            producer_pins._pinned_file(link_capture_path, link_capture_sha)
            link_captures.append({"path": str(link_capture_path), "sha256": link_capture_sha})
    expected_operation_state = (
        gate._fixture_expected_state(fixture)
        if operation_kind in {
            "script-await-timer-microtask",
            "script-await-mutation-delivery",
            "script-real-events",
            "script-await-resource-font",
        }
        else None
    )
    stream = _catalog_operation_stream(
        operation_kind, evidence, expected_operation_state, raw_report.get("state")
    )
    operation_plan: CatalogOperationPlan = {
        "profile": "catalog-plan84", "conditionId": condition_id,
        "caseId": gate._text(expected.get("caseId"), "case id"),
        "state": gate._text(expected.get("state"), "boundary state"),
        "operationKind": operation_kind, "targetSelector": selector,
        "fixtureSha256": source_sha, "viewport": viewport_value,
        "operationEvidencePath": str(raw_path), "operationEvidenceSha256": raw_sha,
        "evidenceBinarySha256": binary_sha, "operationStream": stream,
    }
    conditions.append({
        "condition_id": condition_id,
        "case_id": operation_plan["caseId"],
        "state": operation_plan["state"],
        "operation_kind": operation_kind,
        "target_selector": selector,
        "fixture": fixture,
        "fixture_sha256": source_sha,
        "viewport": viewport_value,
        "operation_plan": operation_plan,
        "operation_evidence": {"path": str(raw_path), "sha256": raw_sha},
        "capture": {"path": str(capture_path), "sha256": capture_sha},
        "chrome_capture": chrome_capture_pin,
        "chrome_receipt": chrome_receipt_pin,
        "font_identity_request": font_request,
        "font_identity_response": font_response,
        "font_identity_binary_path": str(font_binary_path),
        "font_identity_binary_sha256": font_binary_sha,
        "link_captures": link_captures,
    })
