use clap::{Args, Parser, Subcommand, ValueEnum};
use katana_render_runtime::PlantUmlThemeCatalog;
use std::path::PathBuf;

const DEFAULT_MIN_SCORE: f32 = 99.0;

#[derive(Parser)]
#[command(
    name = "krr",
    bin_name = "krr",
    version,
    about = "katana-render-runtime CLI"
)]
pub(crate) struct Cli {
    #[command(subcommand)]
    pub(crate) command: Commands,
}

#[derive(Subcommand)]
pub(crate) enum Commands {
    Mermaid {
        #[command(subcommand)]
        action: DiagramAction,
    },
    Drawio {
        #[command(subcommand)]
        action: DiagramAction,
    },
    Plantuml {
        #[command(subcommand)]
        action: DiagramAction,
    },
}

#[derive(Subcommand)]
pub(crate) enum DiagramAction {
    Render(DiagramRenderRequest),
    #[command(hide = true)]
    Rasterize {
        #[arg(long)]
        input: PathBuf,
        #[arg(long)]
        output: PathBuf,
    },
    ReferenceUpdate {
        #[arg(long)]
        fixtures: PathBuf,
    },
    Compare {
        #[arg(long)]
        fixtures: PathBuf,
        #[arg(long, default_value_t = DEFAULT_MIN_SCORE)]
        min_score: f32,
    },
    Bench {
        #[arg(long)]
        fixtures: PathBuf,
    },
}

#[derive(Args)]
pub(crate) struct DiagramRenderRequest {
    #[arg(id = "input", long = "input", value_name = "INPUT")]
    pub(crate) input_path: PathBuf,
    #[arg(id = "output", long = "output", value_name = "OUTPUT")]
    pub(crate) output_path: Option<PathBuf>,
    #[arg(long)]
    pub(crate) runtime: Option<PathBuf>,
    #[arg(long, long_help = PlantUmlThemeCatalog::HELP_TEXT)]
    pub(crate) theme: Option<String>,
    #[arg(long = "theme-from")]
    pub(crate) theme_from: Option<String>,
    #[arg(long = "theme-mode", value_enum)]
    pub(crate) theme_mode: Option<ThemeModeArg>,
    #[arg(long = "cache-dir")]
    pub(crate) cache_dir: Option<PathBuf>,
    #[command(flatten)]
    pub(crate) source_options: DiagramSourceOptions,
}

#[derive(Debug, Default, Args)]
pub(crate) struct DiagramSourceOptions {
    #[arg(long, value_enum, default_value = "auto")]
    pub(crate) input_format: DiagramInputFormat,
    #[arg(long, requires_all = ["output", "attempt_token"])]
    pub(crate) render_attestation: Option<PathBuf>,
    #[arg(long, requires = "render_attestation")]
    pub(crate) attempt_token: Option<String>,
}

#[derive(Debug, Default, Clone, Copy, PartialEq, Eq, ValueEnum)]
pub(crate) enum DiagramInputFormat {
    #[default]
    Auto,
    DiagramSource,
}

impl DiagramInputFormat {
    pub(crate) fn as_str(self) -> &'static str {
        match self {
            Self::Auto => "auto",
            Self::DiagramSource => "diagram-source",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, ValueEnum)]
pub(crate) enum ThemeModeArg {
    Dark,
    Light,
}

impl ThemeModeArg {
    pub(crate) fn as_str(self) -> &'static str {
        match self {
            Self::Dark => "dark",
            Self::Light => "light",
        }
    }
}

#[cfg(test)]
#[path = "commands_tests.rs"]
mod tests;
