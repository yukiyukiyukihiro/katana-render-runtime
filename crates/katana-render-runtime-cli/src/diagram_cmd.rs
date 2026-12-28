use crate::commands::{DiagramAction, DiagramInputFormat, DiagramRenderRequest};
use crate::file_ops::FileOps;
use crate::reference_cmd::ReferenceCommand;
use katana_render_runtime::{DiagramKind, RenderOutput};
use render_input::RenderInputFactory;
use std::path::PathBuf;

#[path = "rasterize.rs"]
mod rasterize;
#[path = "render_attestation.rs"]
mod render_attestation;
mod render_input;
#[path = "diagram_cmd_render_setup.rs"]
mod render_setup;

pub(crate) struct DiagramCommand {
    kind: DiagramKind,
}

impl DiagramCommand {
    pub(crate) fn new(kind: DiagramKind) -> Self {
        Self { kind }
    }

    pub(crate) fn run(self, action: DiagramAction) -> anyhow::Result<()> {
        self.dispatch(action, ReferenceCommand::run)
    }

    fn dispatch(
        self,
        action: DiagramAction,
        execute: impl FnOnce(ReferenceCommand) -> anyhow::Result<()>,
    ) -> anyhow::Result<()> {
        let command = match action {
            DiagramAction::Render(request) => return self.render(request),
            DiagramAction::Rasterize { input, output } => {
                return rasterize::rasterize(&input, &output);
            }
            DiagramAction::ReferenceUpdate { fixtures } => {
                ReferenceCommand::update(self.kind, fixtures)
            }
            DiagramAction::Compare {
                fixtures,
                min_score,
            } => ReferenceCommand::compare(self.kind, fixtures, min_score),
            DiagramAction::Bench { fixtures } => ReferenceCommand::bench(self.kind, fixtures),
        };
        execute(command)
    }

    fn render(self, request: DiagramRenderRequest) -> anyhow::Result<()> {
        self.validate_input_options(&request)?;
        let (runtime_path, renderer) = self.prepare_runtime(&request)?;
        let source = FileOps::read_to_string(&request.input_path)?;
        let mut attestation = Self::attestation(&request, &runtime_path, &source)?;
        let vendor_config = Self::vendor_config(self.kind, &request)?;
        let source = Self::prepare_source(self.kind, source, request.source_options.input_format);
        let input = RenderInputFactory::create(self.kind, source, vendor_config);
        if let Some(attestation) = &attestation {
            attestation.capture_input(&input)?;
        }
        let output = match &mut attestation {
            Some(attestation) => attestation.capture_render(&input.source, &mut || {
                renderer.render(&input).map_err(anyhow::Error::from)
            })?,
            None => renderer.render(&input).map_err(anyhow::Error::from)?,
        };
        match attestation {
            Some(attestation) => attestation.complete(&input, &output),
            None => Self::write_render_output(request.output_path, &output),
        }
    }

    fn write_render_output(
        output_path: Option<PathBuf>,
        output: &RenderOutput,
    ) -> anyhow::Result<()> {
        for warning in &output.diagnostics.warnings {
            eprintln!("{warning}");
        }
        match output_path {
            Some(path) => FileOps::write(&path, output.svg.as_bytes()),
            None => {
                print!("{}", output.svg);
                Ok(())
            }
        }
    }
}

#[cfg(test)]
#[path = "diagram_cmd_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "diagram_cmd_output_tests.rs"]
mod output_tests;

#[cfg(test)]
#[path = "rasterize_tests.rs"]
mod rasterize_tests;
