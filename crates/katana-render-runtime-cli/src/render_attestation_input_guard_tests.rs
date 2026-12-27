use super::*;

#[test]
fn attestation_rejects_runtime_changed_during_render() -> anyhow::Result<()> {
    let fixture = Fixture::new("graph TD")?;
    let (attestation, input) = fixture.begin_with_captured_input("graph TD")?;
    fs::write(&fixture.runtime, "changed")?;
    let error = attestation
        .complete(&input, &unit_output())
        .err()
        .ok_or_else(|| anyhow::anyhow!("changed runtime"))?;
    assert!(error.to_string().contains("changed during rendering"));
    assert!(!fixture.output.exists());
    assert!(!fixture.receipt.exists());
    Ok(())
}

#[test]
fn attestation_rejects_duplicate_classic_capture() -> anyhow::Result<()> {
    let source = "graph TD";
    let fixture = Fixture::new(source)?;
    let mut attestation = fixture.begin(source)?;
    attestation.capture_render(source, &mut || capture_classic_events(source))?;
    let mut invocation_count = 0;
    let error = attestation
        .capture_render(source, &mut || {
            invocation_count += 1;
            Ok(unit_output())
        })
        .err()
        .ok_or_else(|| anyhow::anyhow!("duplicate capture must fail"))?;
    assert!(error.to_string().contains("already captured"));
    assert_eq!(invocation_count, 0);
    Ok(())
}

#[test]
fn sha256_matches_standard_known_answer() {
    assert_eq!(
        super::files::sha256(b"abc"),
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    );
}
