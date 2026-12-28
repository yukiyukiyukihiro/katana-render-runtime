use super::{
    ProbeOptions, close_after_acknowledgement, combine_results, run_with_io, source_from_input,
    synchronize,
};
use katana_render_runtime::{
    HtmlBrowserSessionState, HtmlBrowserSource, HtmlBrowserViewport, HtmlRuntime,
};
use std::{ffi::OsString, io::Cursor};
use tempfile::TempDir;

const HTML: &str = "<!doctype html><p>open-memory-probe</p>";

#[test]
fn reports_both_acknowledgement_and_close_failures() {
    let result = combine_results(Err("bad ACK".into()), Err("bad close".into()));
    assert_eq!(
        result.unwrap_err().to_string(),
        "ACK failed: bad ACK; close failed: bad close"
    );
    assert_eq!(
        combine_results(Ok(()), Err("bad close".into()))
            .unwrap_err()
            .to_string(),
        "bad close"
    );
}

fn fixture() -> (TempDir, std::path::PathBuf) {
    let directory = TempDir::new().unwrap();
    let path = directory.path().join("fixture.html");
    std::fs::write(&path, HTML).unwrap();
    (directory, path)
}

fn arguments(path: &std::path::Path) -> Vec<OsString> {
    vec![
        path.as_os_str().to_owned(),
        "320".into(),
        "200".into(),
        "1.0".into(),
    ]
}

#[test]
fn synchronization_accepts_acknowledgement_and_emits_ready() {
    let mut output = Vec::new();
    synchronize(&mut Cursor::new("ACK\n"), &mut output).unwrap();
    assert_eq!(output, b"READY\n");
}

#[test]
fn synchronization_rejects_invalid_acknowledgement_after_emitting_ready() {
    let mut output = Vec::new();
    let error = synchronize(&mut Cursor::new("not-ack\n"), &mut output).unwrap_err();
    assert_eq!(error.to_string(), "expected ACK on standard input");
    assert_eq!(output, b"READY\n");
}

#[test]
fn run_opens_the_fixture_between_two_acknowledgements() {
    let (_directory, path) = fixture();
    let mut input = Cursor::new("ACK\nACK\n");
    let mut output = Vec::new();
    run_with_io(arguments(&path), &mut input, &mut output).unwrap();
    assert_eq!(output, b"READY\nREADY\n");
}

#[test]
fn source_and_options_reject_missing_or_invalid_input() {
    let (_directory, path) = fixture();
    assert_eq!(source_from_input(&path).unwrap().raw_html, HTML);
    assert!(ProbeOptions::parse([OsString::from("missing.html")]).is_err());
    assert!(ProbeOptions::parse([path.clone().into_os_string(), "0".into()]).is_err());
    assert!(
        ProbeOptions::parse([path.into_os_string(), "1".into(), "1".into(), "NaN".into(),])
            .is_err()
    );
}

#[test]
fn close_runs_when_the_post_open_acknowledgement_fails() {
    let source = HtmlBrowserSource::new(HTML, "https://example.test/fixture.html").unwrap();
    let viewport = HtmlBrowserViewport::new(320, 200, 1.0).unwrap();
    let mut session = HtmlRuntime.open(source, viewport).unwrap();
    let result = close_after_acknowledgement(&mut session, Err("invalid ACK".into()));
    assert_eq!(result.unwrap_err().to_string(), "invalid ACK");
    assert_eq!(session.state(), HtmlBrowserSessionState::Closed);
}
