from __future__ import annotations
import coverage_host_files
import hashlib
import platform
from pathlib import Path
from unittest.mock import patch
import native_coverage_local_context as local_context
import native_coverage_local_context_cases_local_coverage_context_fixture


class InputsContextCases(native_coverage_local_context_cases_local_coverage_context_fixture.LocalCoverageContextFixture):
    def test_context_digest_covers_every_field_except_itself(self) -> None:
        payload: dict[str, object] = {
            "schema": local_context.SCHEMA, "cacheable": True, "missReasons": [],
            "host": {"os": "macOS", "productVersion": "27.0", "buildVersion": "26A1", "architecture": "arm64"},
            "tools": {key: "version" for key in local_context.TOOLS},
            "environmentSha256": "a" * 64, "resourcesSha256": "b" * 64,
        }
        expected = hashlib.sha256(local_context._canonical(payload)).hexdigest()
        with patch.object(local_context, "_collect", return_value=payload):
            result = local_context.collect_local_context(Path("."), {})
        self.assertEqual(result["hostContextSha256"], expected)
        self.assertEqual(set(result), set(payload) | {"hostContextSha256"})

    def test_unavailable_context_fails_closed_without_exposing_error_detail(self) -> None:
        with patch.object(local_context, "_collect", side_effect=local_context.LocalCoverageContextError("private path")):
            result = local_context.collect_local_context(Path("."), {})
        self.assertFalse(result["cacheable"])
        self.assertEqual(result["missReasons"], ["host_context_unavailable"])
        self.assertNotIn("private path", str(result))

    def test_environment_hash_ignores_run_nonce_but_binds_safe_inputs(self) -> None:
        retry_values = {
            "MOON_TASK_RETRY_ATTEMPT": "1",
            "MOON_TASK_RETRY_TOTAL": "1",
        }
        moon_values = {
            name: f"first-{name}" for name in local_context.VOLATILE_ENV
            if name.startswith("MOON_") and name not in retry_values
        }
        first = {
            "PATH": "/tools", "LANG": "en_US.UTF-8", "GITHUB_RUN_ID": "1", "API_TOKEN": "secret-a",
            "TMPDIR": "/tmp/one-run",
            "CODEX_TOOL_CALL_ID": "first-call",
            "RUSTFLAGS": "-D warnings", "CARGO_TARGET_DIR": "/repo/target",
            "CARGO_LLVM_COV_TARGET_DIR": "/repo/target/llvm-cov-target",
            "KRR_LOCAL_COVERAGE_PROFILE_PATH": "/tmp/profile-one.json", **moon_values,
        }
        same = {
            **first, "GITHUB_RUN_ID": "2",
            "CODEX_TOOL_CALL_ID": "retry-call",
            "_": "/different/last/command",
            "KRR_LOCAL_COVERAGE_PROFILE_PATH": "/tmp/profile-two.json",
            **{name: f"second-{name}" for name in moon_values},
            **retry_values,
        }
        retry_changed = {
            **same,
            "MOON_TASK_RETRY_ATTEMPT": "second-MOON_TASK_RETRY_ATTEMPT",
            "MOON_TASK_RETRY_TOTAL": "second-MOON_TASK_RETRY_TOTAL",
        }
        changed = {**same, "LANG": "ja_JP.UTF-8"}
        self.assertEqual(local_context._record_environment(first), local_context._record_environment(same))
        self.assertEqual(local_context._record_environment(same), local_context._record_environment(retry_changed))
        self.assertNotEqual(local_context._record_environment(first), local_context._record_environment(changed))
        secret_digest = local_context._record_environment(first)
        self.assertNotEqual(secret_digest, local_context._record_environment({**first, "API_TOKEN": "secret-b"}))
        self.assertNotIn("secret-a", secret_digest)
        self.assertNotEqual(
            secret_digest,
            local_context._record_environment({**first, "MOON_CACHE": "read"}),
        )
        self.assertNotEqual(secret_digest, local_context._record_environment({**first, "TMPDIR": "/tmp/other"}))
        self.assertNotEqual(
            secret_digest,
            local_context._record_environment({**first, "CARGO_TARGET_DIR": "/other/target"}),
        )
        with self.assertRaisesRegex(local_context.LocalCoverageContextError, "unsupported_tool_override"):
            local_context._record_environment({"RUSTFLAGS": "-C opt-level=3"})
        with self.assertRaisesRegex(local_context.LocalCoverageContextError, "unsupported_tool_override"):
            local_context._record_environment({"LLVM_COV": "/unreviewed/llvm-cov"})

    def test_path_repetition_keeps_search_order_and_unknown_inputs_bound(self) -> None:
        first = {"PATH": "/tools:/system::/local", "MOON_CACHE": "read-write"}
        baseline = local_context._record_environment(first)
        repeated = {**first, "PATH": "/tools:/system:/tools::/local:/system:"}
        self.assertEqual(baseline, local_context._record_environment(repeated))
        for change in ({"PATH": "/system:/tools::/local"},
                       {"PATH": "/tools:/system:/local"},
                       {"PATH": "/tools:/other::/local"},
                       {"PATH": "/tools:/system::/local:/extra"},
                       {"MOON_CACHE": "read"},
                       {"UNKNOWN_RUNNER_INPUT": "value"}):
            with self.subTest(key=next(iter(change))):
                self.assertNotEqual(baseline, local_context._record_environment({**first, **change}))

    def test_cleanup_scope_is_volatile_but_other_inputs_remain_bound(self) -> None:
        first = {"WORKSPACE_RUST_CLEANUP_SCOPE": "run-one", "CARGO": "cargo",
                 "CARGO_TARGET_DIR": "/target", "CARGO_CAPACITY_PROTECTED_REFS": "refs-one"}
        baseline = local_context._record_environment(first)
        self.assertEqual(baseline, local_context._record_environment(
            {**first, "WORKSPACE_RUST_CLEANUP_SCOPE": "run-two"}))
        for change in ({"WORKSPACE_RUST_CLEANUP_SCOPE_OTHER": "run-one"},
                       {"CARGO": "other-cargo"}, {"CARGO_TARGET_DIR": "/other"},
                       {"CARGO_CAPACITY_PROTECTED_REFS": "refs-two"}):
            with self.subTest(key=next(iter(change))):
                self.assertNotEqual(baseline, local_context._record_environment({**first, **change}))

    def test_cleanup_scope_does_not_remove_resource_or_font_binding(self) -> None:
        tool = {"tool:rustc": {"sha256": "a", "size": 1}}
        font = {"font:face": {"sha256": "b", "size": 2}}
        def stage(records: dict[str, dict[str, object]]) -> tuple[dict[str, str], dict[str, dict[str, object]], dict[str, object], dict[str, float]]:
            return {key: "version" for key in local_context.TOOLS}, records, {}, {}
        with (patch.object(platform, "system", return_value="Darwin"),
              patch.object(platform, "machine", return_value="arm64"),
              patch.object(local_context, "_collect_stages", side_effect=[
                  stage({**tool, **font}), stage({**tool, **font}),
                  stage({**tool, "font:face": {"sha256": "c", "size": 2}}),
                  stage({**font, "tool:rustc": {"sha256": "d", "size": 1}}),
              ]), patch.object(coverage_host_files, "_run", return_value="host-version")):
            first = local_context._collect(Path.cwd(), {"WORKSPACE_RUST_CLEANUP_SCOPE": "one"})
            second = local_context._collect(Path.cwd(), {"WORKSPACE_RUST_CLEANUP_SCOPE": "two"})
            changed_font = local_context._collect(Path.cwd(), {"WORKSPACE_RUST_CLEANUP_SCOPE": "two"})
            changed_tool = local_context._collect(Path.cwd(), {"WORKSPACE_RUST_CLEANUP_SCOPE": "two"})
        self.assertEqual(first, second)
        self.assertNotEqual(first["resourcesSha256"], changed_font["resourcesSha256"])
        self.assertNotEqual(first["resourcesSha256"], changed_tool["resourcesSha256"])
