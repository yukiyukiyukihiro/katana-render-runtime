use super::{Fixture, unit_output};
use crate::commands::{Cli, Commands, DiagramAction, DiagramInputFormat, DiagramSourceOptions};
use crate::diagram_cmd::{DiagramCommand, RenderInputFactory};
use clap::Parser;
use katana_render_runtime::DiagramKind;
use std::fs;
use std::path::PathBuf;

#[path = "render_attestation_option_contract_tests.rs"]
mod render_attestation_option_contract_tests;
#[path = "render_attestation_option_input_tests.rs"]
mod render_attestation_option_input_tests;
