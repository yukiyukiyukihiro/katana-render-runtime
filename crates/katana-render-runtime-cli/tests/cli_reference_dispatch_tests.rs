use super::{TestResult, command};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};

static NEXT_JUST_PROJECT: AtomicU64 = AtomicU64::new(0);

struct JustProject {
    root: PathBuf,
    invocation_log: PathBuf,
}

impl JustProject {
    fn new() -> TestResult<Self> {
        let root = std::env::temp_dir().join(format!(
            "krr-cli-just-{}-{}",
            std::process::id(),
            NEXT_JUST_PROJECT.fetch_add(1, Ordering::Relaxed)
        ));
        std::fs::create_dir(&root)?;
        let project = Self {
            invocation_log: root.join("invocations.log"),
            root,
        };
        std::fs::write(
            project.root.join("Justfile"),
            r#"
mermaid-reference fixtures:
    @printf '%s\t%s\n' mermaid-reference "{{fixtures}}" >> "$KRR_TEST_JUST_LOG"

mermaid-compare fixtures min_score:
    @printf '%s\t%s\t%s\n' mermaid-compare "{{fixtures}}" "{{min_score}}" >> "$KRR_TEST_JUST_LOG"

drawio-bench fixtures:
    @printf '%s\t%s\n' drawio-bench "{{fixtures}}" >> "$KRR_TEST_JUST_LOG"

plantuml-bench fixtures:
    @printf '%s\t%s\n' plantuml-bench "{{fixtures}}" >> "$KRR_TEST_JUST_LOG"

drawio-compare fixtures min_score:
    @printf '%s\t%s\t%s\n' drawio-compare "{{fixtures}}" "{{min_score}}" >> "$KRR_TEST_JUST_LOG"
    @exit 7
"#,
        )?;
        Ok(project)
    }

    fn root(&self) -> &Path {
        &self.root
    }

    fn invocation_log(&self) -> &Path {
        &self.invocation_log
    }
}

impl Drop for JustProject {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.root);
    }
}

fn reference_status(
    kind: &str,
    action: &str,
    project: &JustProject,
) -> TestResult<std::process::ExitStatus> {
    let mut cmd = command();
    cmd.current_dir(project.root())
        .env("KRR_TEST_JUST_LOG", project.invocation_log())
        .arg(kind)
        .arg(action)
        .arg("--fixtures")
        .arg(project.root());
    if action == "compare" {
        cmd.args(["--min-score", "12.5"]);
    }
    Ok(cmd.status()?)
}

#[test]
fn cli_delegates_reference_commands_to_just() -> TestResult<()> {
    let just_project = JustProject::new()?;
    let fixtures = just_project.root();

    assert!(reference_status("mermaid", "reference-update", &just_project)?.success());
    assert!(reference_status("mermaid", "compare", &just_project)?.success());
    assert!(reference_status("drawio", "bench", &just_project)?.success());
    assert!(reference_status("plantuml", "bench", &just_project)?.success());
    assert!(!reference_status("drawio", "compare", &just_project)?.success());

    let invocations = std::fs::read_to_string(just_project.invocation_log())?;
    let expected = [
        format!("mermaid-reference\t{}", fixtures.display()),
        format!("mermaid-compare\t{}\t12.5", fixtures.display()),
        format!("drawio-bench\t{}", fixtures.display()),
        format!("plantuml-bench\t{}", fixtures.display()),
        format!("drawio-compare\t{}\t12.5", fixtures.display()),
    ];
    assert_eq!(invocations.lines().collect::<Vec<_>>(), expected);
    Ok(())
}

#[test]
fn cli_reference_update_reports_missing_just_without_output() -> TestResult<()> {
    const MISSING_EXECUTABLE_ERRNO: i32 = 2;
    let fixture = tempfile::tempdir()?;
    let output = command()
        .args(["mermaid", "reference-update", "--fixtures"])
        .arg(fixture.path())
        .current_dir(fixture.path())
        .env("PATH", fixture.path())
        .output()?;
    assert!(!output.status.success());
    assert!(output.stdout.is_empty());
    assert!(
        String::from_utf8(output.stderr)?
            .contains(&std::io::Error::from_raw_os_error(MISSING_EXECUTABLE_ERRNO).to_string())
    );
    Ok(())
}
