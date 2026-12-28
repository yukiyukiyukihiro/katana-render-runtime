use super::{DiagramAction, DiagramCommand, DiagramKind, InputFixture, PathBuf};

#[test]
fn plantuml_render_reaches_config_validation_after_input_loading()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = InputFixture::new("input.puml", "@startuml\nAlice -> Bob\n@enduml")?;
    let result = DiagramCommand::new(DiagramKind::PlantUml).run(DiagramAction::Render(
        crate::commands::DiagramRenderRequest {
            source_options: crate::commands::DiagramSourceOptions::default(),
            input_path: fixture.input.clone(),
            output_path: None,
            runtime: Some(fixture.root.join("missing-plantuml.jar")),
            theme: Some("bad theme".to_string()),
            theme_from: None,
            theme_mode: None,
            cache_dir: None,
        },
    ));

    assert!(result.is_err());
    Ok(())
}

fn assert_missing_runtime_render(
    kind: DiagramKind,
    fixture: InputFixture,
    runtime_name: &str,
) -> Result<(), Box<dyn std::error::Error>> {
    let result = DiagramCommand::new(kind).run(DiagramAction::Render(
        crate::commands::DiagramRenderRequest {
            source_options: crate::commands::DiagramSourceOptions::default(),
            input_path: fixture.input.clone(),
            output_path: Some(fixture.output.clone()),
            runtime: Some(fixture.root.join(runtime_name)),
            theme: None,
            theme_from: None,
            theme_mode: None,
            cache_dir: None,
        },
    ));

    assert!(result.is_err());
    Ok(())
}

#[test]
fn mermaid_render_reports_missing_runtime() -> Result<(), Box<dyn std::error::Error>> {
    let fixture = InputFixture::new("input.md", "```mermaid\ngraph TD; A-->B\n```\n")?;
    assert_missing_runtime_render(
        DiagramKind::Mermaid,
        fixture,
        "missing-krr-mermaid-runtime.js",
    )
}

#[test]
fn drawio_render_reports_missing_runtime() -> Result<(), Box<dyn std::error::Error>> {
    let fixture = InputFixture::new("input.drawio", "<mxGraphModel />")?;
    assert_missing_runtime_render(
        DiagramKind::Drawio,
        fixture,
        "missing-krr-drawio-runtime.js",
    )
}

#[test]
fn drawio_reference_update_dispatches_to_drawio_recipe() -> anyhow::Result<()> {
    let fixtures = PathBuf::from("fixtures with spaces");
    let calls = dispatch_drawio_reference_actions(fixtures.clone())?;
    let path = fixtures.into_os_string();
    assert_eq!(
        calls,
        [
            ("drawio-reference".into(), vec![path.clone()]),
            ("drawio-compare".into(), vec![path.clone(), "99".into()]),
            ("drawio-bench".into(), vec![path]),
        ]
    );
    Ok(())
}

type RecordedCommand = (String, Vec<std::ffi::OsString>);

fn dispatch_drawio_reference_actions(fixtures: PathBuf) -> anyhow::Result<Vec<RecordedCommand>> {
    const COMPARISON_SCORE: f32 = 99.0;
    let mut calls = Vec::new();
    let actions = [
        DiagramAction::ReferenceUpdate {
            fixtures: fixtures.clone(),
        },
        DiagramAction::Compare {
            fixtures: fixtures.clone(),
            min_score: COMPARISON_SCORE,
        },
        DiagramAction::Bench { fixtures },
    ];
    for action in actions {
        DiagramCommand::new(DiagramKind::Drawio).dispatch(action, |call| {
            calls.push((call.recipe, call.args));
            Ok(())
        })?;
    }
    Ok(calls)
}

#[test]
fn bench_propagates_runner_failure() {
    let action = DiagramAction::Bench {
        fixtures: "a".into(),
    };
    let result = DiagramCommand::new(DiagramKind::Drawio)
        .dispatch(action, |_| anyhow::bail!("runner failed"));
    assert!(matches!(result, Err(error) if error.to_string() == "runner failed"));
}
