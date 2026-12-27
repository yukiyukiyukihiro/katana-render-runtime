use std::path::PathBuf;
use std::process::Command;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

fn command() -> Command {
    Command::new(env!("CARGO_BIN_EXE_krr"))
}

fn temp_file(name: &str) -> PathBuf {
    std::env::temp_dir().join(format!("krr-{name}-{}", std::process::id()))
}

#[path = "cli_command_behavior_tests.rs"]
mod cli_command_behavior_tests;
#[cfg(unix)]
#[path = "cli_reference_dispatch_tests.rs"]
mod cli_reference_dispatch_tests;
