use super::{Cli, Commands, DiagramAction, ThemeModeArg};
use clap::Parser;

#[test]
fn parses_mermaid_render_command() -> Result<(), Box<dyn std::error::Error>> {
    let cli = Cli::try_parse_from(
        "krr mermaid render --input in.md --output out.svg".split_whitespace(),
    )?;
    assert!(matches!(
        cli.command,
        Commands::Mermaid {
            action: DiagramAction::Render(_)
        }
    ));
    Ok(())
}

#[test]
fn parses_drawio_compare_command() -> Result<(), Box<dyn std::error::Error>> {
    let cli = Cli::try_parse_from(
        "krr drawio compare --fixtures tests/fixtures/drawio --min-score 99.5".split_whitespace(),
    )?;
    assert!(matches!(
        cli.command,
        Commands::Drawio {
            action: DiagramAction::Compare { .. }
        }
    ));
    Ok(())
}

#[test]
fn parses_hidden_drawio_rasterize_command() -> Result<(), Box<dyn std::error::Error>> {
    let cli = Cli::try_parse_from([
        "krr",
        "drawio",
        "rasterize",
        "--input",
        "input.svg",
        "--output",
        "output.png",
    ])?;
    assert!(matches!(
        cli.command,
        Commands::Drawio {
            action: DiagramAction::Rasterize { .. }
        }
    ));
    Ok(())
}

#[test]
fn parses_reference_update_command() -> Result<(), Box<dyn std::error::Error>> {
    let cli = Cli::try_parse_from([
        "krr",
        "mermaid",
        "reference-update",
        "--fixtures",
        "tests/fixtures/mermaid",
    ])?;
    assert!(matches!(
        cli.command,
        Commands::Mermaid {
            action: DiagramAction::ReferenceUpdate { .. }
        }
    ));
    Ok(())
}

#[test]
fn parses_bench_command() -> Result<(), Box<dyn std::error::Error>> {
    let cli = Cli::try_parse_from([
        "krr",
        "plantuml",
        "bench",
        "--fixtures",
        "tests/fixtures/plantuml",
    ])?;
    assert!(matches!(
        cli.command,
        Commands::Plantuml {
            action: DiagramAction::Bench { .. }
        }
    ));
    Ok(())
}

#[test]
fn compare_command_uses_default_minimum_score() -> Result<(), Box<dyn std::error::Error>> {
    let cli = Cli::try_parse_from([
        "krr",
        "drawio",
        "compare",
        "--fixtures",
        "tests/fixtures/drawio",
    ])?;
    assert!(
        matches!(cli.command, Commands::Drawio { action: DiagramAction::Compare { min_score, .. } } if (min_score - 99.0).abs() < f32::EPSILON)
    );
    Ok(())
}

#[test]
fn parses_plantuml_render_command() -> Result<(), Box<dyn std::error::Error>> {
    let cli = Cli::try_parse_from(
        "krr plantuml render --input in.puml --theme cyborg --theme-mode light".split_whitespace(),
    )?;
    assert!(
        matches!(cli.command, Commands::Plantuml { action: DiagramAction::Render(crate::commands::DiagramRenderRequest { theme: Some(ref theme), theme_mode: Some(ThemeModeArg::Light), .. }) } if theme == "cyborg")
    );
    Ok(())
}

#[test]
fn parses_plantuml_cache_dir() -> Result<(), Box<dyn std::error::Error>> {
    let cli = Cli::try_parse_from(
        "krr plantuml render --input in.puml --cache-dir /tmp/krr-cache".split_whitespace(),
    )?;
    assert!(
        matches!(cli.command, Commands::Plantuml { action: DiagramAction::Render(crate::commands::DiagramRenderRequest { cache_dir: Some(ref path), .. }) } if path == std::path::Path::new("/tmp/krr-cache"))
    );
    Ok(())
}

#[test]
fn plantuml_render_help_lists_theme_options() -> Result<(), Box<dyn std::error::Error>> {
    let help = Cli::try_parse_from(["krr", "plantuml", "render", "--help"])
        .err()
        .map_or_else(String::new, |error| error.to_string());
    for expected in [
        "--input <INPUT>",
        "--output <OUTPUT>",
        "--theme <THEME>",
        "cyborg",
        "black-knight",
        "--theme-mode <THEME_MODE>",
        "[possible values: dark, light]",
        "--cache-dir <CACHE_DIR>",
    ] {
        assert!(help.contains(expected), "{help}");
    }
    Ok(())
}

#[test]
fn help_uses_canonical_krr_name_when_executable_has_extension()
-> Result<(), Box<dyn std::error::Error>> {
    let help = Cli::try_parse_from(["krr.exe", "--help"])
        .err()
        .map_or_else(String::new, |error| error.to_string());
    assert!(help.contains("Usage: krr <COMMAND>"), "{help}");
    assert!(!help.contains("Usage: krr.exe <COMMAND>"), "{help}");
    Ok(())
}

#[test]
fn theme_mode_values_have_canonical_names() {
    assert_eq!(ThemeModeArg::Dark.as_str(), "dark");
    assert_eq!(ThemeModeArg::Light.as_str(), "light");
}
