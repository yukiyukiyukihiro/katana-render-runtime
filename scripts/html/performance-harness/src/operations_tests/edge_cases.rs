use super::*;

#[test]
fn pointer_operation_rejects_a_real_noop_outside_the_viewport(
) -> Result<(), Box<dyn std::error::Error>> {
    let viewport =
        HtmlBrowserViewport::new(TALL_PAGE_VIEWPORT_WIDTH, TALL_PAGE_VIEWPORT_HEIGHT, 1.0)?;
    let source = HtmlBrowserSource::new(
        "<style>body{margin:0}</style><div style='height:400px'></div>".to_owned(),
        "https://example.test/noop-pointer.html",
    )?;
    let mut session = HtmlRuntime.open(source, viewport)?;
    let plan = LegacyOperationPlan {
        fixture_sha256: String::new(),
        operation: "outside-viewport-noop".to_owned(),
        x: NOOP_POINTER_X,
        y: NOOP_POINTER_Y,
        expected_dom_state_path: std::path::PathBuf::new(),
        expected_dom_state_sha256: String::new(),
    };
    assert_eq!(
        crate::operations::perform_operation(&mut session, &plan)
            .err()
            .ok_or("no-op pointer operation unexpectedly succeeded")?
            .to_string(),
        "post-operation did not advance frame generation"
    );
    session.close()?;
    Ok(())
}

#[test]
fn full_y_rejects_a_short_document_measurement_from_a_scrolled_real_session(
) -> Result<(), Box<dyn std::error::Error>> {
    let mut session = open_tall_session()?;
    dispatch_scroll(&mut session, SCROLL_TO_NONZERO_Y)?;
    let viewport = HtmlBrowserViewport::new(
        TALL_PAGE_VIEWPORT_WIDTH,
        SHORT_DOCUMENT_MISMATCH_VIEWPORT_HEIGHT,
        1.0,
    )?;
    assert_eq!(
        measure_full_y(&mut session, viewport)
            .err()
            .ok_or("short-document mismatch unexpectedly succeeded")?
            .to_string(),
        "short-document full-Y capture must begin at the top"
    );
    session.close()?;
    Ok(())
}

#[test]
fn full_y_rejects_a_bottom_clamp_mismatch_with_a_real_session(
) -> Result<(), Box<dyn std::error::Error>> {
    let mut session = open_tall_session()?;
    let viewport = HtmlBrowserViewport::new(
        TALL_PAGE_VIEWPORT_WIDTH,
        BOTTOM_CLAMP_MISMATCH_VIEWPORT_HEIGHT,
        1.0,
    )?;
    assert_eq!(
        measure_full_y(&mut session, viewport)
            .err()
            .ok_or("bottom-clamp mismatch unexpectedly succeeded")?
            .to_string(),
        "full-Y did not reach the actual bottom clamp"
    );
    session.close()?;
    Ok(())
}

#[test]
fn max_frame_time_is_inserted_into_an_object_snapshot() {
    let mut measurement = PhaseSnapshot::new();
    set_max_frame_elapsed_ms(&mut measurement, MAX_FRAME_ELAPSED_MS);
    assert_eq!(
        serde_json::Value::Object(measurement),
        serde_json::json!({"max_frame_elapsed_ms": MAX_FRAME_ELAPSED_MS})
    );
}
