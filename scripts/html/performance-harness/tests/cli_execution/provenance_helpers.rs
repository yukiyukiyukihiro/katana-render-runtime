use super::*;

pub(super) fn assert_artifact_pins(
    provenance: &Value,
    lock_path: &Path,
) -> Result<(), Box<dyn std::error::Error>> {
    assert_eq!(provenance["binary_sha256"], sha(&fs::read(BIN)?));
    assert_eq!(provenance["deps_lock_sha256"], sha(&fs::read(lock_path)?));
    Ok(())
}

pub(super) fn assert_source_pins(
    report: &Value,
    provenance: &Value,
    inputs: &Inputs,
) -> Result<(), Box<dyn std::error::Error>> {
    assert_eq!(
        provenance["source_snapshot_sha256"],
        sha(&fs::read(&inputs.snapshot)?)
    );
    assert_eq!(
        report["expected_dom_state_sha256"],
        sha(&inputs.evidence_bytes)
    );
    Ok(())
}

pub(super) fn assert_provenance_paths(provenance: &Value, inputs: &Inputs, lock_path: &Path) {
    assert_eq!(
        provenance["deps_lock_path"],
        lock_path.to_string_lossy().as_ref()
    );
    assert_eq!(
        provenance["source_snapshot_path"],
        inputs.snapshot.to_string_lossy().as_ref()
    );
}

pub(super) fn assert_unit_only_provenance(provenance: &Value) {
    assert_eq!(provenance["rustc"], "unit-test-only");
    assert_eq!(provenance["cargo"], "unit-test-only");
    assert_eq!(provenance["environment_sha256"], "unit-test-only");
}

pub(super) fn sha(bytes: &[u8]) -> String {
    Sha256::digest(bytes)
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect()
}
