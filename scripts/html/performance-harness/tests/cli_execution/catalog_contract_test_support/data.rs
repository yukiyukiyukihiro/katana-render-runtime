use super::*;

// WHY: validatorのwire契約を確かめる一時入力であり、実観測・受入証拠として扱わない。
pub(super) fn catalog_report(source_sha256: &str, binary_sha256: &str) -> Value {
    json!({
        "schema": "krr-html84-raw-condition-v1", "status": "observed",
        "conditionId": "unit-only-catalog/expected-state/960x720@1", "caseId": "unit-only-catalog",
        "boundaryState": "expected-state", "operationKind": STATIC_OPERATION_KIND,
        "executionNonce": "unit-only-catalog-contract-input", "htmlSha256": source_sha256,
        "binarySha256": binary_sha256,
        "viewport": {"width": super::super::WIDTH, "height": super::super::HEIGHT, "scale": VIEWPORT_SCALE},
        "operationEvidence": catalog_operation_evidence(source_sha256),
    })
}

fn catalog_operation_evidence(source_sha256: &str) -> Value {
    json!({
        "schema": "krr-html84-operation-evidence-v1", "kind": STATIC_OPERATION_KIND, "status": "observed",
        "sourceSha256Before": source_sha256, "sourceSha256After": source_sha256,
        "target": {"selector": EXPECTED_TARGET_SELECTOR, "nodeId": TEST_NODE_ID, "visible": true},
        "state": {"before": "ready", "after": "ready"},
        "steps": [{"kind": "session-load-settled-observer-state", "stateBefore": "ready", "stateAfter": "ready"}],
        "delivery": "session-load-settled",
    })
}

pub(super) fn catalog_plan(
    requested_selector: &str,
    report_path: &Path,
    source_sha256: &str,
    report_sha256: &str,
    binary_sha256: &str,
) -> Value {
    json!({
        "profile": "catalog-plan84", "conditionId": "unit-only-catalog/expected-state/960x720@1",
        "caseId": "unit-only-catalog", "state": "expected-state", "operationKind": STATIC_OPERATION_KIND,
        "targetSelector": requested_selector, "fixtureSha256": source_sha256,
        "viewport": {"width": super::super::WIDTH, "height": super::super::HEIGHT, "scale": VIEWPORT_SCALE},
        "operationEvidencePath": report_path, "operationEvidenceSha256": report_sha256,
        "evidenceBinarySha256": binary_sha256, "operationStream": [],
    })
}
