use super::bundle_execution_script_tests::BUNDLE_EXECUTION_MUTATIONS;
use super::{
    BUNDLE_STRUCTURE_MUTATIONS, Fixture, MATHJAX_JS_SCRIPTS_INDEX, Path, RUST_INPUTS, inspect_root,
    mathjax_fixture, repository_root,
};

#[test]
fn mathjax_consumer_facts_ast_linter_rejects_bundle_order_and_invocation_drift()
-> Result<(), Box<dyn std::error::Error>> {
    let repository = repository_root()?;
    let fixture = mathjax_fixture()?;
    assert_eq!(inspect_root(fixture.root())?["status"], "verified");
    reject_bundle_execution_contract_changes(&fixture, &repository)?;
    assert_eq!(inspect_root(fixture.root())?["status"], "verified");
    Ok(())
}

fn reject_bundle_execution_contract_changes(
    fixture: &Fixture,
    repository: &Path,
) -> Result<(), Box<dyn std::error::Error>> {
    let scripts = RUST_INPUTS[MATHJAX_JS_SCRIPTS_INDEX];
    let original = repository.join(scripts);
    for &(before, after, expected) in BUNDLE_EXECUTION_MUTATIONS
        .iter()
        .chain(BUNDLE_STRUCTURE_MUTATIONS.iter())
    {
        fixture.replace(scripts, before, after)?;
        fixture.reject(expected)?;
        fixture.restore_from(scripts, &original)?;
    }
    Ok(())
}
