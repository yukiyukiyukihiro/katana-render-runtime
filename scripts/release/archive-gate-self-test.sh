#!/usr/bin/env bash

self_test_fixture=""

cleanup_self_test_fixture() {
  [[ -n "${self_test_fixture}" ]] || return 0
  unlink "${self_test_fixture}/openspec/changes/v0-4-0-cross-repo-runtime/release-ownership.toml" 2>/dev/null || true
  rmdir "${self_test_fixture}/openspec/changes/v0-4-0-cross-repo-runtime" 2>/dev/null || true
  rmdir "${self_test_fixture}/openspec/changes" 2>/dev/null || true
  rmdir "${self_test_fixture}/openspec" 2>/dev/null || true
  rmdir "${self_test_fixture}" 2>/dev/null || true
}

run_archive_gate_self_test() {
  local change_dir

  self_test_fixture="$(mktemp -d "${TMPDIR:-/tmp}/katana-render-runtime-archive-gate.XXXXXX")"
  trap cleanup_self_test_fixture EXIT
  change_dir="${self_test_fixture}/openspec/changes/v0-4-0-cross-repo-runtime"
  mkdir -p "${change_dir}"

  if (cd "${self_test_fixture}" && run_archive_gate "0.4.1") >/dev/null 2>&1; then
    error "archive gate self-test accepted an unmarked active change"
    return 1
  fi

  printf '[krr]\ncompleted_release = "0.3.9"\n' > "${change_dir}/release-ownership.toml"
  if (cd "${self_test_fixture}" && run_archive_gate "0.4.1") >/dev/null 2>&1; then
    error "archive gate self-test accepted a mismatched KRR completion version"
    return 1
  fi

  printf '[krr]\ncompleted_release = "0.4.0"\n' > "${change_dir}/release-ownership.toml"
  if ! (cd "${self_test_fixture}" && run_archive_gate "0.4.1"); then
    error "archive gate self-test rejected the completed KRR release slice"
    return 1
  fi

  success "OpenSpec archive gate self-test passed."
}
