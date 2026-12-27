use super::super::files::ContentCheck;
use super::super::{FileRecord, create_artifacts, validate_destination};
use super::{AttestationPaths, Fixture, RenderAttestation, unit_output};
use crate::canonical_path::CanonicalPath;
use crate::commands::DiagramInputFormat;
use std::{fs, path::Path};

const ATTESTATION_INPUT_FILES: &[&str] = &[
    "runtime",
    "request-source.mmd",
    "render-input.json",
    "raw-input.bin",
];

#[path = "render_attestation_artifact_rejection_tests.rs"]
mod render_attestation_artifact_rejection_tests;
#[path = "render_attestation_path_rejection_tests.rs"]
mod render_attestation_path_rejection_tests;
