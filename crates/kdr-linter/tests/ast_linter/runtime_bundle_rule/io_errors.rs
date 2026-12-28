use super::fixture::{temp_root, write_clean_fixture};
use crate::support::{TestResult, blocked_directory, set_mode};
use kdr_linter::{KdrLintError, KdrLinter};

#[test]
fn reports_runtime_source_read_error() -> TestResult<()> {
    let root = temp_root("source-read");
    write_clean_fixture(&root)?;
    let source = root
        .join("crates/katana-render-runtime/src/markdown/diagram_runtime/source/mermaid/index.ts");
    set_mode(&source, 0o000)?;

    let result = KdrLinter::lint_workspace(&root);

    set_mode(&source, 0o644)?;
    assert!(matches!(result, Err(KdrLintError::Read { .. })));
    Ok(())
}

#[test]
fn reports_runtime_script_read_error() -> TestResult<()> {
    let root = temp_root("script-read");
    write_clean_fixture(&root)?;
    let script = root.join("scripts/runtime-bundles/bundle-runtime.ts");
    set_mode(&script, 0o000)?;

    let result = KdrLinter::lint_workspace(&root);

    set_mode(&script, 0o644)?;
    assert!(matches!(result, Err(KdrLintError::Read { .. })));
    Ok(())
}

#[test]
fn reports_runtime_source_walk_error() -> TestResult<()> {
    let root = temp_root("source-walk");
    write_clean_fixture(&root)?;
    let blocked = blocked_directory(
        &root,
        "crates/katana-render-runtime/src/markdown/diagram_runtime/source/blocked",
    )?;

    let result = KdrLinter::lint_workspace(&root);

    set_mode(&blocked, 0o755)?;
    assert!(matches!(result, Err(KdrLintError::Walk { .. })));
    Ok(())
}

#[test]
fn reports_runtime_script_walk_error() -> TestResult<()> {
    let root = temp_root("script-walk");
    write_clean_fixture(&root)?;
    let blocked = blocked_directory(&root, "scripts/runtime-bundles/blocked")?;

    let result = KdrLinter::lint_workspace(&root);

    set_mode(&blocked, 0o755)?;
    assert!(matches!(result, Err(KdrLintError::Walk { .. })));
    Ok(())
}
