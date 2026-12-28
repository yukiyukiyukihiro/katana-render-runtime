use serde_json::Value;
use sha2::{Digest, Sha256};
use std::{fs, path::Path};

#[path = "cli_execution/provenance_helpers.rs"]
mod provenance_helpers;
use provenance_helpers::{
    assert_artifact_pins, assert_provenance_paths, assert_source_pins, assert_unit_only_provenance,
    sha,
};
#[path = "cli_execution/report_helpers.rs"]
mod report_helpers;
use report_helpers::{assert_frame, assert_generations, assert_interaction, assert_resize};

const BIN: &str = env!("CARGO_BIN_EXE_krr-html-performance-harness");
const WIDTH: u32 = 960;
const HEIGHT: u32 = 720;
#[cfg(feature = "candidate")]
#[path = "cli_execution/native_frame_capture.rs"]
mod native_frame_capture;
#[cfg(feature = "candidate")]
#[path = "cli_execution/retention_contract_tests.rs"]
mod retention_contract_tests;
#[cfg(feature = "baseline")]
const ARM: &str = "baseline-0.4.23";
#[cfg(feature = "candidate")]
const ARM: &str = "candidate";

#[test]
fn cli_measures_five_real_workers_and_records_unit_only_provenance(
) -> Result<(), Box<dyn std::error::Error>> {
    let temp = create_temp_dir()?;
    let inputs = valid_inputs(&temp)?;
    let output = temp.path().join("measurement.json");
    let result = cli(&inputs, &output)?;
    assert!(
        result.status.success(),
        "{}",
        String::from_utf8_lossy(&result.stderr)
    );
    let report: Value = serde_json::from_slice(&fs::read(output)?)?;
    assert_report(&report, &inputs)?;
    Ok(())
}

#[test]
fn cli_rejects_malformed_plan_without_report() -> Result<(), Box<dyn std::error::Error>> {
    let temp = create_temp_dir()?;
    let fixture = fixture_path()?;
    let plan = temp.path().join("invalid-plan.json");
    let snapshot = temp.path().join("unit-only-snapshot.json");
    fs::write(&plan, b"{not-json")?;
    fs::write(&snapshot, b"unit-test-only")?;
    let inputs = Inputs {
        fixture,
        plan,
        evidence: temp.path().join("unused-evidence.json"),
        snapshot,
        fixture_sha: String::new(),
        evidence_bytes: Vec::new(),
    };
    let output = temp.path().join("must-not-exist.json");
    let result = cli(&inputs, &output)?;
    assert!(!result.status.success());
    assert!(!output.exists());
    assert!(!result.stderr.is_empty());
    Ok(())
}

#[test]
fn cli_rejects_missing_plan_without_report() -> Result<(), Box<dyn std::error::Error>> {
    let temp = create_temp_dir()?;
    let inputs = valid_inputs(&temp)?;
    fs::remove_file(&inputs.plan)?;
    let output = temp.path().join("must-not-exist.json");
    let result = cli(&inputs, &output)?;
    assert!(!result.status.success());
    assert!(!output.exists());
    assert!(!result.stderr.is_empty());
    Ok(())
}

fn assert_report(report: &Value, inputs: &Inputs) -> Result<(), Box<dyn std::error::Error>> {
    assert_eq!(report["arm"], ARM);
    assert_eq!(report["measurement_executed"], false);
    assert_eq!(report["pair_index"], 37);
    assert_eq!(report["source_sha256"], inputs.fixture_sha);
    assert_eq!(report["operation"], "action-button-toggle");
    assert_eq!(report["sample_count"], 5);
    let samples = report["samples"]
        .as_array()
        .ok_or("missing worker samples")?;
    assert_eq!(samples.len(), 5);
    for (index, sample) in samples.iter().enumerate() {
        assert_sample(sample, index, &inputs.fixture_sha)?;
    }
    assert_provenance(report, inputs)?;
    Ok(())
}

fn assert_sample(
    sample: &Value,
    index: usize,
    fixture_sha: &str,
) -> Result<(), Box<dyn std::error::Error>> {
    let phases = &sample["phases"];
    let origin = format!("file:///krr-performance/{fixture_sha}.html");
    assert_eq!(sample["sample"], index);
    for phase in ["cold_open", "warm_open", "re_display", "full_y"] {
        assert_frame(&phases[phase]["frame"], &origin)?;
    }
    let bottom = &phases["full_y"];
    assert_eq!(bottom["actual_bottom"], true);
    assert_eq!(bottom["final_scroll_y"], bottom["max_scroll"]);
    assert_eq!(bottom["frame"]["scroll_y"], bottom["max_scroll"]);
    assert!(bottom["max_scroll"].as_f64().ok_or("missing max scroll")? > 0.0);
    assert_interaction(&phases["post_operation"], &origin)?;
    assert_resize(&phases["same_session_resize"], &origin)?;
    assert_generations(phases)?;
    Ok(())
}

fn assert_provenance(report: &Value, inputs: &Inputs) -> Result<(), Box<dyn std::error::Error>> {
    let provenance = &report["provenance"];
    let lock_path = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("Cargo.lock")
        .canonicalize()?;
    assert_artifact_pins(provenance, &lock_path)?;
    assert_source_pins(report, provenance, inputs)?;
    assert_provenance_paths(provenance, inputs, &lock_path);
    assert_unit_only_provenance(provenance);
    assert!(inputs.evidence.exists());
    Ok(())
}

#[path = "cli_execution/legacy_guard_regressions.rs"]
mod legacy_guard_regressions;

#[path = "cli_execution/provenance_regressions.rs"]
mod provenance_regressions;

#[path = "cli_execution/provenance_test_support.rs"]
mod provenance_test_support;

#[path = "cli_execution/catalog_contract_test_support.rs"]
mod catalog_contract_test_support;

#[path = "cli_execution/catalog_contract_tests.rs"]
mod catalog_contract_tests;

use provenance_test_support::{
    cli, cli_with_missing_required_provenance_env, cli_with_provenance_paths, create_temp_dir,
    fixture_path, valid_inputs, Inputs, TempDir,
};
