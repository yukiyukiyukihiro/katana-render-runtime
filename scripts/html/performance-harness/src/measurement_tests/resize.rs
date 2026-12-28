use super::*;

fn assert_real_session_resize(
    width: u32,
    height: u32,
    scale: f32,
    expected_width: u32,
) -> Result<(), Box<dyn std::error::Error>> {
    let viewport = HtmlBrowserViewport::new(width, height, scale)?;
    let mut session = open_fixture_at(
        "<html><body>x</body></html>",
        "https://example.test/resize",
        viewport,
    )?;
    let result = crate::measurement::measure_same_session_resize(&mut session, viewport)?;
    let evidence = &result["resize_evidence"];
    let frame = session.latest_frame().ok_or("missing resized frame")?;
    assert_eq!(evidence["to_viewport"]["width"], expected_width);
    assert_eq!(frame.viewport.width, expected_width);
    assert_eq!(frame.viewport.height, height);
    assert!((frame.viewport.device_scale_factor - scale).abs() < f32::EPSILON);
    let before = evidence["generation_before"]
        .as_u64()
        .ok_or("missing pre-resize generation")?;
    let after = evidence["generation_after"]
        .as_u64()
        .ok_or("missing post-resize generation")?;
    assert!(after > before);
    assert_eq!(evidence["real_raster_frame"], true);
    assert!(!frame.pixels.is_empty());
    session.close()?;
    Ok(())
}

#[test]
fn real_session_resize_handles_minimum_regular_and_scaled_viewports(
) -> Result<(), Box<dyn std::error::Error>> {
    for (width, height, scale, expected_width) in
        [(1, 1, 1.0, 2), (1280, 900, 1.0, 960), (1280, 900, 2.0, 960)]
    {
        assert_real_session_resize(width, height, scale, expected_width)?;
    }
    Ok(())
}

#[test]
fn resize_viewport_rejects_invalid_height_and_scale_in_both_width_paths(
) -> Result<(), Box<dyn std::error::Error>> {
    for (width, height, scale) in [(1, 0, 1.0), (2, 0, 1.0), (1, 1, 0.0), (2, 1, 0.0)] {
        let mut viewport = HtmlBrowserViewport::new(2, 1, 1.0)?;
        viewport.width = width;
        viewport.height = height;
        viewport.device_scale_factor = scale;
        assert!(crate::measurement::narrower_resize_viewport(viewport).is_err());
    }
    Ok(())
}

#[test]
fn resized_frame_validator_rejects_stale_generation_and_wrong_viewport(
) -> Result<(), Box<dyn std::error::Error>> {
    let viewport = HtmlBrowserViewport::new(1, 1, 1.0)?;
    let session = open_fixture_at(
        "<html><body>x</body></html>",
        "https://example.test/resize",
        viewport,
    )?;
    let frame = session.latest_frame().ok_or("missing initial frame")?;
    let stale = crate::measurement::validate_resized_frame(&session, viewport, frame.generation);
    assert_error_message(
        stale,
        "resize did not advance frame generation",
        "stale generation was accepted",
    )?;
    let wrong_viewport = HtmlBrowserViewport::new(2, 1, 1.0)?;
    let mismatch = crate::measurement::validate_resized_frame(&session, wrong_viewport, 0);
    assert_error_message(
        mismatch,
        "resize produced an invalid raster frame",
        "wrong viewport was accepted",
    )?;
    let mut session = session;
    session.close()?;
    Ok(())
}
