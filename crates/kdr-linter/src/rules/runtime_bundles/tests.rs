use super::RuntimeBundleRule;
use crate::diagnostics::KdrLintError;
use std::path::PathBuf;

#[test]
fn walk_error_preserves_target_path() {
    let path = PathBuf::from("/tmp/runtime-source");
    let source = ignore::Error::from(std::io::Error::other("walk"));

    assert!(matches!(
        RuntimeBundleRule::walk_error(path.clone(), source),
        KdrLintError::Walk { path: actual, .. } if actual == path
    ));
}
