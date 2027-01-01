use std::path::Path;
use std::process::Command;
#[path = "release/automation.rs"]
mod automation;
#[path = "release/coverage.rs"]
mod coverage;
#[path = "release/dependency_updates.rs"]
mod dependency_updates;
#[path = "release/html_distribution.rs"]
mod html_distribution;
#[path = "release/html_runtime.rs"]
mod html_runtime;
#[path = "release/publication.rs"]
mod publication;
#[path = "release/push_review.rs"]
mod push_review;
#[path = "release/release_history.rs"]
mod release_history;
#[path = "release/renderer_ownership.rs"]
mod renderer_ownership;
#[path = "release/snapshot_checker.rs"]
mod snapshot_checker;

fn workspace_root() -> Result<&'static Path, Box<dyn std::error::Error>> {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .ancestors()
        .nth(2)
        .ok_or_else(|| "workspace root is unavailable".into())
}

fn read_justfile(root: &Path) -> Result<String, Box<dyn std::error::Error>> {
    let output = Command::new("python3")
        .args(["-B", "scripts/release/just_source.py"])
        .current_dir(root)
        .output()?;
    if !output.status.success() {
        return Err(format!("just_source.py failed: {}", output.status).into());
    }
    Ok(String::from_utf8(output.stdout)?)
}

fn recipe_body<'a>(justfile: &'a str, recipe: &str) -> Result<&'a str, Box<dyn std::error::Error>> {
    let mut start = None;
    let mut offset = 0;
    for line in justfile.split_inclusive('\n') {
        let header = line.trim_end_matches(['\r', '\n']);
        let Some((name, _)) = header.split_once(':') else {
            offset += line.len();
            continue;
        };
        let name = name.trim();
        let is_recipe = name == recipe
            || name
                .strip_prefix(recipe)
                .is_some_and(|parameters| parameters.starts_with(char::is_whitespace));
        if is_recipe {
            start = Some((offset, name.len()));
            break;
        }
        offset += line.len();
    }
    let (start, header_len) = start.ok_or_else(|| format!("{recipe} recipe is missing"))?;
    let body = &justfile[start + header_len + 1..];
    Ok(body.split("\n\n").next().unwrap_or(body))
}

fn assert_contains_all(source: &str, required: &[&str]) {
    for fragment in required {
        assert!(
            source.contains(fragment),
            "missing required fragment: {fragment}"
        );
    }
}

fn assert_contains_none(source: &str, forbidden: &[&str]) {
    for fragment in forbidden {
        assert!(
            !source.contains(fragment),
            "unexpected fragment: {fragment}"
        );
    }
}

fn read_moon_tasks(root: &Path) -> Result<serde_json::Value, Box<dyn std::error::Error>> {
    let output = Command::new("bun")
        .args(["-e", "process.stdout.write(JSON.stringify(Bun.YAML.parse(await Bun.file('moon.yml').text()).tasks))"])
        .current_dir(root)
        .output()?;
    if !output.status.success() {
        return Err(format!("moon.yml: {}", String::from_utf8_lossy(&output.stderr)).into());
    }
    Ok(serde_json::from_slice(&output.stdout)?)
}

fn assert_task(moon: &serde_json::Value, name: &str, command: serde_json::Value, deps: &[&str]) {
    assert_eq!(moon[name]["command"], command, "{name} command");
    assert_eq!(
        moon[name]["deps"],
        serde_json::json!(deps),
        "{name} dependencies"
    );
    assert_eq!(
        moon[name]["inputs"], moon["fmt-check"]["inputs"],
        "{name} quality inputs"
    );
}

fn assert_coverage_tasks(moon: &serde_json::Value) {
    use serde_json::json;
    assert_task(
        moon,
        "performance-coverage",
        json!(["just", "performance-harness-coverage"]),
        &["heavy-native", "check"],
    );
    assert_task(
        moon,
        "coverage",
        json!(["just", "coverage-result-check"]),
        &["unit-test"],
    );
    assert_task(
        moon,
        "unit-test",
        json!(["just", "root-test-and-coverage"]),
        &["performance-coverage"],
    );
}

fn assert_automation_tasks(moon: &serde_json::Value) {
    use serde_json::json;
    let tests = [
        "automation-hooks-test",
        "automation-performance-bootstrap-test",
        "automation-quality-test",
        "automation-mermaid-test",
        "automation-validation-timing-test",
    ];
    assert_task(moon, "automation-contract-test", json!("noop"), &tests);
    for task in tests.into_iter().chain(["build-capacity-check"]) {
        let dependencies: &[&str] = if task == "automation-performance-bootstrap-test" {
            &["static", "runtime-asset-script-preflight"]
        } else {
            &["static"]
        };
        assert_task(moon, task, json!(["just", task]), dependencies);
    }
}

fn assert_moon_quality_dag(moon: &serde_json::Value, scheduler: &str, moon_workspace: &str) {
    assert!(scheduler.contains("\"krr:coverage\""));
    assert!(moon_workspace.contains("krr: '.'"));
    assert!(moon["fmt-check"]["inputs"].is_array());
    assert_task(
        moon,
        "check",
        serde_json::json!("noop"),
        &[
            "heavy-native",
            "runtime-asset-script-test",
            "automation-contract-test",
            "build-capacity-check",
        ],
    );
    assert_coverage_tasks(moon);
    assert_automation_tasks(moon);
}
