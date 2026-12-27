use crate::support::{self, TestResult, write_file};
use std::path::{Path, PathBuf};

pub(super) fn write_clean_fixture(root: &Path) -> TestResult<()> {
    write_manifests(root)?;
    write_rust_files(root)?;
    write_generated_bundles(root)?;
    write_runtime_sources(root)?;
    Ok(())
}

fn write_rust_files(root: &Path) -> TestResult<()> {
    write_file(
        root,
        "crates/katana-render-runtime/src/lib.rs",
        "pub(crate) struct Runtime;\n",
    )?;
    write_file(
        root,
        "crates/katana-render-runtime-cli/src/lib.rs",
        "pub(crate) struct Command;\n",
    )?;
    Ok(())
}

fn write_generated_bundles(root: &Path) -> TestResult<()> {
    write_bundle(root, "mermaid", "katanaRunMermaidRuntime")?;
    write_bundle(root, "drawio", "katanaRunDrawioRuntime")?;
    write_bundle(root, "zenuml", "katanaRunZenumlRuntime")?;
    write_file(
        root,
        "crates/katana-render-runtime/src/markdown/diagram_runtime/generated/mathjax-runtime.min.js",
        "globalThis.katanaRunMathJaxRuntime = () => {};\n",
    )?;
    write_file(
        root,
        "crates/katana-render-runtime/src/markdown/diagram_runtime/generated/runtime-bundles.sha256",
        "fixture\n",
    )?;
    write_file(
        root,
        "scripts/runtime-bundles/bundle-runtime.ts",
        "export {};\n",
    )?;
    Ok(())
}

fn write_runtime_sources(root: &Path) -> TestResult<()> {
    for runtime in ["shared", "mermaid", "drawio", "zenuml", "mathjax"] {
        write_file(
            root,
            &format!(
                "crates/katana-render-runtime/src/markdown/diagram_runtime/source/{runtime}/index.ts"
            ),
            "export {};\n",
        )?;
    }
    Ok(())
}

fn write_bundle(root: &Path, bundle: &str, entrypoint: &str) -> TestResult<()> {
    write_file(
        root,
        &format!(
            "crates/katana-render-runtime/src/markdown/diagram_runtime/generated/{bundle}-runtime.min.js"
        ),
        &format!("globalThis[\"{entrypoint}\"] = () => {{}};\n"),
    )?;
    Ok(())
}

pub(super) fn write_manifests(root: &Path) -> TestResult<()> {
    support::write_manifest_pair(
        root,
        "[package]\nname = \"katana-render-runtime\"\nversion = \"0.1.0\"\nedition = \"2024\"\n",
        "[package]\nname = \"katana-render-runtime-cli\"\nversion = \"0.1.0\"\nedition = \"2024\"\n\n[dependencies]\nkatana-render-runtime = { path = \"../katana-render-runtime\" }\n",
    )
}

pub(super) fn temp_root(name: &str) -> PathBuf {
    support::temp_root("kdr-linter-runtime-bundle", name)
}
