use super::*;

fn arguments_with_plan(plan: &std::path::Path, width: &str) -> impl Iterator<Item = OsString> {
    vec![
        OsString::from("input.html"),
        OsString::from("output.json"),
        plan.as_os_str().to_owned(),
        OsString::from(width),
        OsString::from("900"),
        OsString::from("1"),
    ]
    .into_iter()
}

#[test]
fn parse_options_rejects_missing_required_paths() -> Result<(), Box<dyn std::error::Error>> {
    for (arguments, expected) in [
        (vec![], "input HTML is required"),
        (vec!["input.html"], "output JSON is required"),
        (
            vec!["input.html", "output.json"],
            "operation plan is required",
        ),
    ] {
        let error = parse_options(arguments.into_iter().map(OsString::from))
            .err()
            .ok_or("missing path was accepted")?;
        assert_eq!(error.to_string(), expected);
    }
    Ok(())
}

#[test]
fn parse_options_rejects_invalid_viewport_before_reading_missing_plan(
) -> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let missing_plan = directory.path().join("missing-plan.json");
    let viewport_error = parse_options(arguments_with_plan(&missing_plan, "0"))
        .err()
        .ok_or("zero-width viewport was accepted")?;
    assert_eq!(
        viewport_error.to_string(),
        "browser viewport dimensions must be non-zero"
    );
    let plan_error = parse_options(arguments_with_plan(&missing_plan, "1280"))
        .err()
        .ok_or("missing plan was accepted")?;
    assert_eq!(
        plan_error
            .downcast_ref::<std::io::Error>()
            .map(|error| error.kind()),
        Some(std::io::ErrorKind::NotFound)
    );
    Ok(())
}

#[test]
fn parse_options_rejects_malformed_plan_json() -> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let malformed = directory.path().join("malformed-plan.json");
    fs::write(&malformed, b"{not-json")?;
    let error = parse_options(arguments_with_plan(&malformed, "1280"))
        .err()
        .ok_or("malformed plan was accepted")?;
    assert!(error.downcast_ref::<serde_json::Error>().is_some());
    Ok(())
}
