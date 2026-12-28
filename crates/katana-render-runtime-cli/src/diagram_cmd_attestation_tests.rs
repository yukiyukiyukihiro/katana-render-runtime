use super::super::{DiagramCommand, DiagramRenderRequest, RenderInputFactory};
use super::InputFixture;
use crate::commands::{DiagramAction, DiagramInputFormat, DiagramSourceOptions};
use katana_render_runtime::{DiagramKind, RenderError, RuntimePathResolver};
use std::{fs, path::PathBuf};

fn attested_mermaid_action(fixture: &InputFixture, receipt_path: PathBuf) -> DiagramAction {
    DiagramAction::Render(crate::commands::DiagramRenderRequest {
        input_path: fixture.input.clone(),
        output_path: Some(fixture.output.clone()),
        runtime: None,
        theme: None,
        theme_from: None,
        theme_mode: None,
        cache_dir: None,
        source_options: DiagramSourceOptions {
            input_format: DiagramInputFormat::DiagramSource,
            render_attestation: Some(receipt_path),
            attempt_token: Some("in-process-success".to_string()),
        },
    })
}

fn attested_request(fixture: &InputFixture, runtime: Option<PathBuf>) -> DiagramRenderRequest {
    DiagramRenderRequest {
        input_path: fixture.input.clone(),
        output_path: Some(fixture.output.clone()),
        runtime,
        theme: None,
        theme_from: None,
        theme_mode: None,
        cache_dir: None,
        source_options: DiagramSourceOptions {
            input_format: DiagramInputFormat::DiagramSource,
            render_attestation: Some(fixture.root.join("attestation.json")),
            attempt_token: Some("same-file".to_string()),
        },
    }
}

fn fake_bundle(label: &str) -> String {
    format!(
        r#"globalThis.mermaid = {{ initialize() {{}}, render: async (id) => ({{svg: `<svg xmlns="http://www.w3.org/2000/svg" id="${{id}}" width="20" height="10" viewBox="0 0 20 10"><text>{label}</text></svg>`}}) }};"#
    )
}

#[cfg(unix)]
#[path = "diagram_cmd_attestation_artifact_tests.rs"]
mod diagram_cmd_attestation_artifact_tests;
#[path = "diagram_cmd_attestation_capture_tests.rs"]
mod diagram_cmd_attestation_capture_tests;
