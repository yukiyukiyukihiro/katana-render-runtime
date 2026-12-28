use super::*;

pub(super) fn assert_frame(frame: &Value, origin: &str) -> Result<(), Box<dyn std::error::Error>> {
    assert_eq!(frame["origin"], origin);
    assert!(
        frame["generation"]
            .as_u64()
            .ok_or("missing frame generation")?
            > 0
    );
    assert!(
        frame["pixel_bytes"]
            .as_u64()
            .ok_or("missing frame pixels")?
            > 0
    );
    assert_eq!(frame["viewport"]["width"], WIDTH);
    assert_eq!(frame["viewport"]["height"], HEIGHT);
    Ok(())
}

pub(super) fn assert_interaction(
    operation: &Value,
    origin: &str,
) -> Result<(), Box<dyn std::error::Error>> {
    let frame = &operation["measurement"]["frame"];
    assert_frame(frame, origin)?;
    assert_eq!(frame["scroll_y"], 0.0);
    assert_eq!(operation["visual_change_observed"], true);
    assert!(
        operation["generation_after"]
            .as_u64()
            .ok_or("missing operation generation")?
            > operation["generation_before"]
                .as_u64()
                .ok_or("missing prior generation")?
    );
    assert_ne!(operation["pixel_sha_before"], operation["pixel_sha_after"]);
    assert_eq!(
        operation["semantic_state_evidence"]["lane"],
        "existing-html-interaction-regression"
    );
    Ok(())
}

pub(super) fn assert_resize(
    resize: &Value,
    origin: &str,
) -> Result<(), Box<dyn std::error::Error>> {
    let evidence = &resize["resize_evidence"];
    let frame = &resize["measurement"]["frame"];
    assert_eq!(evidence["real_raster_frame"], true);
    assert_eq!(evidence["from_viewport"]["width"], WIDTH);
    assert!(
        evidence["to_viewport"]["width"]
            .as_u64()
            .ok_or("missing resized width")?
            < u64::from(WIDTH)
    );
    assert_eq!(frame["origin"], origin);
    assert_eq!(frame["viewport"]["width"], evidence["to_viewport"]["width"]);
    assert!(
        frame["pixel_bytes"]
            .as_u64()
            .ok_or("missing resized pixels")?
            > 0
    );
    Ok(())
}

pub(super) fn assert_generations(phases: &Value) -> Result<(), Box<dyn std::error::Error>> {
    let generations = [
        phases["re_display"]["frame"]["generation"]
            .as_u64()
            .ok_or("missing re-display generation")?,
        phases["full_y"]["frame"]["generation"]
            .as_u64()
            .ok_or("missing full-Y generation")?,
        phases["post_operation"]["generation_after"]
            .as_u64()
            .ok_or("missing interaction generation")?,
        phases["same_session_resize"]["resize_evidence"]["generation_after"]
            .as_u64()
            .ok_or("missing resize generation")?,
    ];
    assert!(generations.windows(2).all(|pair| pair[0] < pair[1]));
    Ok(())
}
