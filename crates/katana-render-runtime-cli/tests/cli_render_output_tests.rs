use super::{TempFixture, run_mermaid_render, write_mermaid_input};
use std::process::Command;

#[test]
fn drawio_rasterize_preserves_input_and_maps_svg_names_to_png()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = TempFixture::new()?;
    let input = fixture.path("candidate svg");
    let output = fixture.path("native png");
    std::fs::create_dir(&input)?;
    let source = r#"<svg xmlns="http://www.w3.org/2000/svg" width="3" height="2"><path d="M0 0h3v2H0z"/></svg>"#;
    let svg = input.join("one.drawio.svg");
    std::fs::write(&svg, source)?;
    let result = Command::new(env!("CARGO_BIN_EXE_krr"))
        .args(["drawio", "rasterize", "--input"])
        .arg(&input)
        .arg("--output")
        .arg(&output)
        .output()?;

    assert!(result.status.success(), "{:?}", result);
    assert_eq!(std::fs::read_to_string(svg)?, source);
    let bytes = std::fs::read(output.join("one.drawio.png"))?;
    let png = tiny_skia::Pixmap::decode_png(&bytes)?;
    assert_eq!((png.width(), png.height()), (3, 2));
    Ok(())
}

#[test]
fn bundled_mermaid_runtime_writes_svg_through_public_cli() -> Result<(), Box<dyn std::error::Error>>
{
    let fixture = TempFixture::new()?;
    let input = write_mermaid_input(&fixture)?;
    let output = fixture.path("diagram.svg");
    let result = run_mermaid_render(&input, Some(&output))?;

    assert!(result.status.success(), "{:?}", result);
    assert!(std::fs::read_to_string(output)?.contains("<svg"));
    Ok(())
}

#[test]
fn bundled_zenuml_runtime_writes_svg_through_public_cli() -> Result<(), Box<dyn std::error::Error>>
{
    let fixture = TempFixture::new()?;
    let input = fixture.path("diagram.zenuml");
    let source = format!(
        "zenuml\ntitle CLI Order Service {}\n@Actor Client\nClient.method()",
        std::process::id()
    );
    std::fs::write(&input, source)?;
    let output = fixture.path("diagram.svg");
    let result = run_mermaid_render(&input, Some(&output))?;

    assert!(result.status.success(), "{:?}", result);
    let svg = std::fs::read_to_string(output)?;
    assert!(svg.contains("<svg"));
    assert!(svg.contains("CLI Order Service"));
    Ok(())
}

#[test]
fn empty_mermaid_runtime_override_is_rejected_by_public_cli()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = TempFixture::new()?;
    let input = write_mermaid_input(&fixture)?;
    let result = Command::new(env!("CARGO_BIN_EXE_krr"))
        .env("MERMAID_JS", "")
        .args(["mermaid", "render", "--input"])
        .arg(input)
        .output()?;

    assert!(!result.status.success());
    assert!(String::from_utf8(result.stderr)?.contains("MERMAID_JS is empty"));
    Ok(())
}

#[test]
fn missing_mermaid_input_is_reported_by_public_cli() -> Result<(), Box<dyn std::error::Error>> {
    let fixture = TempFixture::new()?;
    let result = run_mermaid_render(&fixture.path("missing.mmd"), None)?;

    assert!(!result.status.success());
    assert!(String::from_utf8(result.stderr)?.contains("failed to read"));
    Ok(())
}
