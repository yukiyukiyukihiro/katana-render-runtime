#![cfg(test)]

use super::runtime::{RenderDiagnostics, RenderOutput, RendererProfile, RuntimeVersion};
use super::{digest, parse_options, require_clean_svg, verify_runtime_digest};
use std::fs;

#[test]
fn runtime_digest_rejects_changed_contents() -> super::Result<()> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("runtime.js");
    fs::write(&path, b"before")?;
    let expected = digest(b"before");
    assert!(verify_runtime_digest(&path, &expected).is_ok());
    fs::write(&path, b"after")?;
    let error = verify_runtime_digest(&path, &expected)
        .err()
        .map(|error| error.to_string());
    assert_eq!(error.as_deref(), Some("runtime changed during measurement"));
    Ok(())
}

#[test]
fn svg_rejects_each_unclean_result() {
    let mut output = RenderOutput {
        svg: "<svg></svg>".into(),
        width: 1.0,
        height: 1.0,
        view_box: String::new(),
        runtime: RuntimeVersion {
            name: String::new(),
            version: String::new(),
            checksum: None,
        },
        profile: RendererProfile {
            id: String::new(),
            description: None,
        },
        diagnostics: RenderDiagnostics {
            warnings: Vec::new(),
            errors: Vec::new(),
        },
        cache_fingerprint: String::new(),
    };
    assert!(require_clean_svg(&output).is_ok());
    output.diagnostics.errors.push("error".into());
    assert!(require_clean_svg(&output).is_err());
    output.diagnostics.errors.clear();
    output.diagnostics.warnings.push("warning".into());
    assert!(require_clean_svg(&output).is_err());
    output.diagnostics.warnings.clear();
    output.svg.clear();
    assert!(require_clean_svg(&output).is_err());
}

#[test]
fn options_require_supported_kind_and_positive_count() {
    let args = |kind: &str, count: &str| {
        [kind, "input", "runtime", count]
            .iter()
            .map(ToString::to_string)
            .collect()
    };
    assert!(parse_options(args("mermaid", "1")).is_ok());
    assert!(parse_options(args("drawio", "2")).is_ok());
    assert!(parse_options(args("mathjax", "1")).is_err());
    assert!(parse_options(args("mermaid", "0")).is_err());
    assert!(parse_options(args("mermaid", "not-a-number")).is_err());
    assert!(parse_options(Vec::new()).is_err());
    let mut extra = args("mermaid", "1");
    extra.push("unexpected".to_owned());
    assert!(parse_options(extra).is_err());
}
