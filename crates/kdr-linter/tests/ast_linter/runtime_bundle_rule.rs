use kdr_linter::{KdrLinter, ViolationReport};
use std::path::Path;

use crate::support::{TestResult, write_file};

mod fixture;
#[cfg(unix)]
mod io_errors;
use fixture::{temp_root, write_clean_fixture, write_manifests};

#[test]
fn accepts_complete_runtime_bundle_layout() -> TestResult<()> {
    let root = temp_root("complete");
    write_clean_fixture(&root)?;

    let report = runtime_report(&root)?;

    assert!(!report.contains("[runtime-bundle-boundary]"), "{report}");
    Ok(())
}

#[test]
fn reports_runtime_bundle_boundary_violations() -> TestResult<()> {
    let root = temp_root("violations");
    write_clean_fixture(&root)?;
    write_violation_fixture(&root)?;

    let report = runtime_report(&root)?;

    for message in required_messages() {
        assert!(report.contains(message), "{report}");
    }
    Ok(())
}

#[test]
fn allows_unknown_types_at_node_validation_boundaries() -> TestResult<()> {
    let root = temp_root("unknown-validation-boundary");
    write_clean_fixture(&root)?;
    write_unknown_validation_boundary(&root)?;

    let report = runtime_report(&root)?;

    assert!(
        !report.contains("TypeScript runtime gate forbids `unknown`"),
        "{report}"
    );
    assert!(
        !report.contains("TypeScript runtime gate forbids `Record<string, unknown>`"),
        "{report}"
    );
    Ok(())
}

fn write_unknown_validation_boundary(root: &Path) -> TestResult<()> {
    write_file(
        root,
        "scripts/html/input-boundary.ts",
        concat!(
            "function record(value: unknown): Record<string, unknown> {\n",
            "  if (!value || typeof value !== \"object\" || Array.isArray(value)) throw new Error(\"object required\");\n",
            "  return value as Record<string, unknown>;\n",
            "}\n",
            "function strings(value: unknown): string[] {\n",
            "  if (!Array.isArray(value) || !value.every((item) => typeof item === \"string\")) throw new Error(\"strings required\");\n",
            "  return value as string[];\n",
            "}\n"
        ),
    )?;
    Ok(())
}

fn write_violation_fixture(root: &Path) -> TestResult<()> {
    write_file(
        root,
        "crates/katana-render-runtime/src/runtime.rs",
        concat!(
            "const SOURCE: &str = include",
            "_str!(\"js_runtime/runtime.js\");\n"
        ),
    )?;
    write_file(
        root,
        "crates/katana-render-runtime/src/markdown/diagram_runtime/generated/mermaid-runtime.min.js",
        "globalThis.notTheMermaidEntrypoint = () => {};\n",
    )?;
    write_unsafe_type_script(root)?;
    Ok(())
}

fn write_unsafe_type_script(root: &Path) -> TestResult<()> {
    write_file(
        root,
        "crates/katana-render-runtime/src/markdown/diagram_runtime/source/mermaid/bad.ts",
        "import value from \"../shared/value\";\nimport drawio from \"#drawio/runtime\";\nimport legacy from \"@shared/runtime\";\nexport blocked from '#drawio/runtime';\nexport value from package;\nconst unsafeValue: unknown = value as any;\n",
    )?;
    write_file(
        root,
        "scripts/runtime-bundles/unsafe.ts",
        concat!(
            "const unsafe: any = value as any;\n",
            "// @ts-ignore\n",
            "// @ts-expect-error\n",
            "// biome-ignore lint/suspicious/noExplicitAny: fixture\n"
        ),
    )?;
    Ok(())
}

#[test]
fn reports_missing_runtime_bundle_paths() -> TestResult<()> {
    let root = temp_root("missing");
    write_manifests(&root)?;

    let report = runtime_report(&root)?;

    assert!(
        report.contains("required runtime bundle path is missing"),
        "{report}"
    );
    Ok(())
}

fn required_messages() -> [&'static str; 9] {
    [
        "V8 runtime code must be included from generated bundles",
        "generated runtime bundle must publish `katanaRunMermaidRuntime` via globalThis",
        "runtime source imports must use package imports for approved boundaries",
        "TypeScript runtime gate forbids `unknown`",
        "TypeScript runtime gate forbids ` as any`",
        "TypeScript runtime gate forbids `: any`",
        "TypeScript runtime gate forbids `@ts-ignore`",
        "TypeScript runtime gate forbids `@ts-expect-error`",
        "TypeScript runtime gate forbids `biome-ignore`",
    ]
}

fn runtime_report(root: &Path) -> TestResult<String> {
    let violations = KdrLinter::lint_workspace(root)?;
    Ok(ViolationReport::format(&violations))
}
