use crate::options::OperationPlan;

pub(in crate::measurement) fn catalog_condition_report(
    operation_plan: &OperationPlan,
) -> serde_json::Value {
    match operation_plan {
        OperationPlan::Legacy(_) => serde_json::Value::Null,
        OperationPlan::Catalog(plan) => serde_json::json!({
            "profile": plan.profile,
            "condition_id": plan.condition_id,
            "case_id": plan.case_id,
            "state": plan.state,
            "operation_kind": plan.operation_kind,
            "operation_evidence_sha256": plan.operation_evidence_sha256,
        }),
    }
}
