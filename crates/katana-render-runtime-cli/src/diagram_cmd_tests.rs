use super::{DiagramCommand, RenderInputFactory};
use crate::commands::DiagramAction;
use katana_render_runtime::DiagramKind;
use std::path::PathBuf;
use tempfile::TempDir;

pub(super) struct InputFixture {
    _directory: TempDir,
    pub(super) root: PathBuf,
    pub(super) input: PathBuf,
    pub(super) output: PathBuf,
}

impl InputFixture {
    pub(super) fn new(file_name: &str, source: &str) -> Result<Self, Box<dyn std::error::Error>> {
        let directory = TempDir::new()?;
        let root = directory.path().canonicalize()?;
        let input = root.join(file_name);
        let output = root.join("output.svg");
        std::fs::write(&input, source)?;
        Ok(Self {
            _directory: directory,
            root,
            input,
            output,
        })
    }
}

#[path = "diagram_cmd_attestation_tests.rs"]
mod attestation_tests;
#[path = "diagram_cmd_input_validation_tests.rs"]
mod input_validation;
#[path = "diagram_cmd_rasterize_tests.rs"]
mod rasterize_tests;
#[path = "diagram_cmd_reference_dispatch_tests.rs"]
mod reference_dispatch;
