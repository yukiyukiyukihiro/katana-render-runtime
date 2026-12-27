use super::*;

#[test]
fn rejects_non_object_catalog_viewport() -> Result<(), Box<dyn std::error::Error>> {
    let source_hash = fixture_source_hash()?;
    let mut report = operation_report(&source_hash, STATIC_OPERATION_KIND);
    report["viewport"] = json!("not-an-object");
    let case = case_with_report(report, &source_hash, STATIC_OPERATION_KIND)?;
    let error = validate_sample_input(&case.plan, &case.source_hash, case.viewport)
        .err()
        .ok_or("non-object viewport must be rejected")?;
    assert_eq!(
        error.to_string(),
        "catalog operation evidence status or identity differs"
    );
    Ok(())
}

#[test]
fn rejects_catalog_report_when_operation_evidence_is_missing(
) -> Result<(), Box<dyn std::error::Error>> {
    let source_hash = fixture_source_hash()?;
    let mut report = operation_report(&source_hash, STATIC_OPERATION_KIND);
    report
        .as_object_mut()
        .ok_or("report must be an object")?
        .remove("operationEvidence");
    let case = case_with_report(report, &source_hash, STATIC_OPERATION_KIND)?;
    let error = validate_sample_input(&case.plan, &case.source_hash, case.viewport)
        .err()
        .ok_or("missing operation evidence must be rejected")?;
    assert_eq!(
        error.to_string(),
        "catalog typed operation evidence is missing"
    );
    Ok(())
}

#[test]
fn rejects_catalog_report_when_viewport_is_missing() -> Result<(), Box<dyn std::error::Error>> {
    let source_hash = fixture_source_hash()?;
    let mut report = operation_report(&source_hash, STATIC_OPERATION_KIND);
    report
        .as_object_mut()
        .ok_or("report must be an object")?
        .remove("viewport");
    let case = case_with_report(report, &source_hash, STATIC_OPERATION_KIND)?;
    let error = validate_sample_input(&case.plan, &case.source_hash, case.viewport)
        .err()
        .ok_or("missing viewport must be rejected")?;
    assert_eq!(
        error.to_string(),
        "catalog operation report viewport is missing"
    );
    Ok(())
}

#[test]
fn rejects_catalog_report_when_target_evidence_is_missing() -> Result<(), Box<dyn std::error::Error>>
{
    let source_hash = fixture_source_hash()?;
    let mut report = operation_report(&source_hash, STATIC_OPERATION_KIND);
    report["operationEvidence"]
        .as_object_mut()
        .ok_or("operation evidence must be an object")?
        .remove("target");
    let case = case_with_report(report, &source_hash, STATIC_OPERATION_KIND)?;
    let error = validate_sample_input(&case.plan, &case.source_hash, case.viewport)
        .err()
        .ok_or("missing target evidence must be rejected")?;
    assert_eq!(
        error.to_string(),
        "catalog operation target evidence is missing"
    );
    Ok(())
}

#[test]
fn accepts_nonsettled_dynamic_operation_with_a_nonempty_stream(
) -> Result<(), Box<dyn std::error::Error>> {
    let source_hash = fixture_source_hash()?;
    let mut case = case_with_report(
        operation_report(&source_hash, DYNAMIC_OPERATION_KIND),
        &source_hash,
        DYNAMIC_OPERATION_KIND,
    )?;
    if let OperationPlan::Catalog(plan) = &mut case.plan {
        plan.operation_stream = stream_for(true);
    }
    assert!(!validate_sample_input(
        &case.plan,
        &case.source_hash,
        case.viewport
    )?);
    Ok(())
}
