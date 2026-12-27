#![cfg(test)]

use super::{parse_options, required_number, worker_sample};
use super::{LegacyOperationPlan, OperationPlan};
use serde_json::json;
use std::{ffi::OsString, fs, iter, path::PathBuf};

#[path = "options_tests/argument_validation.rs"]
mod argument_validation;
#[path = "options_tests/worker.rs"]
mod worker;

fn parse_catalog_plan(
    plan: serde_json::Value,
    trailing: bool,
) -> Result<super::Options, Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let plan_path = directory.path().join("plan.json");
    fs::write(&plan_path, serde_json::to_vec(&plan)?)?;
    let mut args = vec![
        OsString::from("input.html"),
        OsString::from("result.json"),
        plan_path.into_os_string(),
        OsString::from("1280"),
        OsString::from("900"),
        OsString::from("1"),
    ];
    if trailing {
        args.push(OsString::from("unexpected"));
    }
    parse_options(args.into_iter())
}

fn legacy_plan() -> OperationPlan {
    OperationPlan::Legacy(LegacyOperationPlan {
        fixture_sha256: "legacy".into(),
        operation: "click".into(),
        x: 1.0,
        y: 2.0,
        expected_dom_state_path: PathBuf::from("state.json"),
        expected_dom_state_sha256: "state".into(),
    })
}

fn catalog_model() -> Result<OperationPlan, Box<dyn std::error::Error>> {
    Ok(OperationPlan::Catalog(serde_json::from_value(
        crate::test_support::TestSupport::catalog_test_plan(),
    )?))
}

#[test]
fn operation_plan_accessors_preserve_legacy_and_catalog_contracts(
) -> Result<(), Box<dyn std::error::Error>> {
    let legacy = legacy_plan();
    let catalog = catalog_model()?;
    assert_eq!(legacy.fixture_sha256(), "legacy");
    assert_eq!(legacy.operation(), "click");
    assert_eq!(legacy.expected_dom_state_sha256(), "state");
    assert_eq!(catalog.fixture_sha256(), "a".repeat(64));
    assert_eq!(catalog.operation(), "script-await-timer-microtask");
    assert_eq!(catalog.expected_dom_state_sha256(), "");
    Ok(())
}

#[test]
fn parse_options_accepts_catalog_and_rejects_bounded_drift(
) -> Result<(), Box<dyn std::error::Error>> {
    let parsed = parse_catalog_plan(crate::test_support::TestSupport::catalog_test_plan(), false)?;
    assert_eq!(
        parsed.operation_plan.operation(),
        "script-await-timer-microtask"
    );
    let trailing = parse_error(crate::test_support::TestSupport::catalog_test_plan(), true)?;
    assert_eq!(trailing, "unexpected trailing argument");
    for (label, field, value) in [
        ("profile", "profile", json!("wrong-profile")),
        ("identity", "conditionId", json!("")),
        (
            "viewport",
            "viewport",
            json!({"width": 640, "height": 900, "scale": 1.0}),
        ),
    ] {
        assert_catalog_drift_rejected(label, field, value)?;
    }
    Ok(())
}

fn assert_catalog_drift_rejected(
    label: &str,
    field: &str,
    value: serde_json::Value,
) -> Result<(), Box<dyn std::error::Error>> {
    let mut plan = crate::test_support::TestSupport::catalog_test_plan();
    plan[field] = value;
    let error = parse_error(plan, false)?;
    assert_eq!(
        error, "catalog operation plan does not match the worker viewport",
        "{label}"
    );
    Ok(())
}

fn parse_error(
    plan: serde_json::Value,
    trailing: bool,
) -> Result<String, Box<dyn std::error::Error>> {
    match parse_catalog_plan(plan, trailing) {
        Ok(_) => Err("invalid catalog plan was accepted".into()),
        Err(error) => Ok(error.to_string()),
    }
}

#[test]
fn parse_options_accepts_catalog_plan_with_matching_viewport(
) -> Result<(), Box<dyn std::error::Error>> {
    let parsed = parse_catalog_plan(crate::test_support::TestSupport::catalog_test_plan(), false)?;
    let OperationPlan::Catalog(plan) = parsed.operation_plan else {
        return Err("catalog operation was decoded as legacy".into());
    };
    assert_eq!(plan.condition_id, "async/expected-state/1280x900@1");
    assert_eq!(plan.operation_kind, "script-await-timer-microtask");
    assert_eq!(
        (plan.viewport.width, plan.viewport.height),
        (parsed.width, parsed.height)
    );
    assert_eq!(plan.viewport.scale, parsed.scale);
    assert_eq!(parsed.input, PathBuf::from("input.html"));
    assert_eq!(parsed.output, PathBuf::from("result.json"));
    Ok(())
}

#[test]
fn parse_options_accepts_legacy_plan_without_catalog_viewport(
) -> Result<(), Box<dyn std::error::Error>> {
    let plan = json!({
        "fixture_sha256": "legacy",
        "operation": "click",
        "x": 1.0,
        "y": 2.0,
        "expected_dom_state_path": "state.json",
        "expected_dom_state_sha256": "state"
    });
    let parsed = parse_catalog_plan(plan, false)?;
    let OperationPlan::Legacy(plan) = parsed.operation_plan else {
        return Err("legacy operation was decoded as catalog".into());
    };
    assert_eq!(plan.operation, "click");
    assert_eq!(plan.expected_dom_state_path, PathBuf::from("state.json"));
    assert_eq!(plan.expected_dom_state_sha256, "state");
    assert_eq!((plan.x, plan.y), (1.0, 2.0));
    Ok(())
}
