use super::{TestResult, command, temp_file};

#[test]
fn cli_help_uses_krr_root_command() -> TestResult<()> {
    let output = command().arg("--help").output()?;

    assert!(output.status.success());
    let stdout = String::from_utf8(output.stdout)?;
    assert!(stdout.contains("Usage: krr <COMMAND>"), "{stdout}");
    assert!(!stdout.contains("Usage: kdr <COMMAND>"), "{stdout}");
    Ok(())
}

#[test]
fn cli_renders_mermaid() -> TestResult<()> {
    let markdown = temp_file("cli-mermaid.md");
    let svg = temp_file("cli-mermaid.svg");
    std::fs::write(&markdown, "```mermaid\ngraph TD; A-->B\n```\n")?;

    let mermaid = command()
        .args(["mermaid", "render", "--input"])
        .arg(&markdown)
        .arg("--output")
        .arg(&svg)
        .env_remove("MERMAID_JS")
        .status()?;
    assert!(mermaid.success());
    assert!(std::fs::read_to_string(&svg)?.contains("<svg"));
    Ok(())
}

#[test]
fn cli_plantuml_raw_fallback_logs_warning() -> TestResult<()> {
    let input = temp_file("cli-plantuml.puml");
    std::fs::write(&input, "@startuml\nAlice -> Bob: hello\n@enduml\n")?;

    let output = command()
        .args(["plantuml", "render", "--input"])
        .arg(&input)
        .arg("--runtime")
        .arg(temp_file("missing-plantuml.jar"))
        .output()?;

    assert!(output.status.success());
    assert!(String::from_utf8(output.stdout)?.contains("```plantuml"));
    assert!(String::from_utf8(output.stderr)?.contains("plantuml-runtime-unavailable"));
    Ok(())
}

#[test]
fn cli_plantuml_rejects_runtime_and_cache_conflict() -> TestResult<()> {
    let output = command()
        .args(["plantuml", "render", "--input"])
        .arg(temp_file("unread-plantuml.puml"))
        .arg("--runtime")
        .arg(temp_file("runtime.jar"))
        .arg("--cache-dir")
        .arg(temp_file("plantuml-cache"))
        .output()?;

    assert!(!output.status.success());
    let stderr = String::from_utf8(output.stderr)?;
    assert!(stderr.contains("--runtime and --cache-dir"), "{stderr}");
    assert!(!stderr.contains("failed to read"), "{stderr}");
    Ok(())
}

#[test]
fn cli_drawio_default_runtime_reports_error_without_stub_svg() -> TestResult<()> {
    let input = temp_file("cli-drawio.drawio");
    let output = temp_file("cli-drawio.svg");
    std::fs::write(&input, "<mxGraphModel><root /></mxGraphModel>")?;

    let status = command()
        .args(["drawio", "render", "--input"])
        .arg(&input)
        .arg("--output")
        .arg(&output)
        .env("DRAWIO_JS", temp_file("missing-drawio.js"))
        .status()?;

    assert!(!status.success());
    assert!(!output.exists());
    Ok(())
}
