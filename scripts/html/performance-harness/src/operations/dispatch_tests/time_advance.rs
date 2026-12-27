use super::*;

#[test]
fn rejects_static_and_empty_streams_with_their_existing_errors(
) -> Result<(), Box<dyn std::error::Error>> {
    let cases = [
        (
            "script-await-mutation-delivery",
            Vec::new(),
            "static catalog operation requires a measured close/reopen",
        ),
        (
            "input-state-empty",
            vec![CatalogInput::PointerMove {
                x: INPUT_X,
                y: INPUT_Y,
            }],
            "static catalog operation must not dispatch inputs",
        ),
        (
            "script-real-events",
            Vec::new(),
            "catalog operation has no observed input stream",
        ),
    ];
    for (kind, stream, expected) in cases {
        assert_dispatch_error(kind, stream, expected)?;
    }
    Ok(())
}

#[test]
fn applies_time_advance_bounds_and_arm_support_with_a_real_session(
) -> Result<(), Box<dyn std::error::Error>> {
    let mut session = open_interaction_session()?;
    for elapsed_ms in INVALID_TIME_ADVANCES_MS {
        let operation_plan = plan(
            "script-await-timer-microtask",
            vec![CatalogInput::AdvanceTime { elapsed_ms }],
        );
        assert_eq!(
            dispatch_error(&mut session, &operation_plan)?,
            "catalog time advance must be within the supported finite range"
        );
    }
    session.close()?;
    assert_arm_time_advance()?;
    Ok(())
}

#[cfg(feature = "candidate")]
fn assert_arm_time_advance() -> Result<(), Box<dyn std::error::Error>> {
    let mut session = open_timer_session()?;
    let before_generation = frame_generation(&session)?;
    let before_pixels = frame_pixels(&session)?;
    for elapsed_ms in VALID_TIME_ADVANCES_MS {
        let result = perform(&mut session, &time_advance_plan(elapsed_ms))?;
        assert_time_advance_dispatched(&result)?;
        assert_eq!(frame_generation(&session)?, before_generation);
        assert_eq!(frame_pixels(&session)?, before_pixels);
    }
    session.close()?;
    Ok(())
}

#[cfg(feature = "baseline")]
fn assert_arm_time_advance() -> Result<(), Box<dyn std::error::Error>> {
    let mut session = open_timer_session()?;
    assert_eq!(
        dispatch_error(&mut session, &time_advance_plan(VALID_TIME_ADVANCES_MS[0]))?,
        "baseline does not support catalog time advance"
    );
    session.close()?;
    Ok(())
}

fn time_advance_plan(elapsed_ms: f64) -> CatalogOperationPlan {
    plan(
        "script-await-timer-microtask",
        vec![CatalogInput::AdvanceTime { elapsed_ms }],
    )
}

#[cfg(feature = "candidate")]
fn assert_time_advance_dispatched(
    result: &serde_json::Value,
) -> Result<(), Box<dyn std::error::Error>> {
    assert_eq!(
        result["catalog_operation"]["dispatched_inputs"],
        serde_json::json!(["advance_time"])
    );
    Ok(())
}

#[cfg(feature = "candidate")]
#[test]
fn closed_session_time_advance_returns_session_closed_error(
) -> Result<(), Box<dyn std::error::Error>> {
    let mut session = open_timer_session()?;
    session.close()?;
    let error = dispatch_catalog_input(
        &mut session,
        &CatalogInput::AdvanceTime {
            elapsed_ms: VALID_TIME_ADVANCES_MS[0],
        },
    )
    .err()
    .ok_or("closed session accepted time advance")?;
    assert_eq!(error.to_string(), "browser session is closed");
    Ok(())
}
