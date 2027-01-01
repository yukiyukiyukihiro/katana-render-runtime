from __future__ import annotations
import argparse
import contextlib
import io
import json
import os
import sys
import tempfile
from unittest.mock import patch
from pathlib import Path
from cargo_capacity_guard import (
    run as run_guard,
)
import capacity_guard_cases_metadata_leaf_fixture


class UnverifiedProfileCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    def test_unverified_profile_or_non_build_cannot_authorize_auxiliary_cleanup(self) -> None:
        for label, manual_profile, command, build_profile in (
            ("manual-retention", True, [sys.executable, "-c", "raise SystemExit(0)"], None),
            ("cargo-command-without-verified-retention", False, ["cargo", "build"], None),
        ):
            with self.subTest(case=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                target, profile, _fp, _artifact = self.artifact_fixture(directory)
                state = root / "state.json"
                state.write_text(json.dumps({
                    "baseline_bytes": 1, "metric": "unique-inode-allocated-bytes",
                    "metric_version": 1, "target": str(target),
                }))
                marker = root / "command-ran"
                child = [*command]
                if child[0] == sys.executable:
                    child[-1] = f"open({str(marker)!r}, 'w').close()"
                args = argparse.Namespace(
                    target=str(target), target_dir=None, state=str(state), factor=2.0,
                    dry_run=False, print_json=True, protected_ref=[],
                    retain_profile=[str(profile)] if manual_profile else [],
                    retain_build_profile=build_profile, coverage_domain=None,
                    expected_state_sha256=None, command=child,
                )
                output = io.StringIO()
                environment = os.environ.copy()
                environment.pop("CARGO_CAPACITY_PROTECTED_REFS", None)
                environment.pop("CARGO_CAPACITY_FACTOR", None)
                with patch('capacity_values._root', return_value=root), \
                        patch('cargo_capacity_guard_lock.busy_processes', return_value=[]), \
                        patch.dict(os.environ, environment, clear=True), \
                        contextlib.redirect_stdout(output):
                    result = run_guard(args)
                report = json.loads(output.getvalue())
                self.assertEqual(result, 1)
                self.assertIn("exact protected consumer references", report["finite_cleanup"]["error"])
                self.assertFalse(marker.exists())

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target, _profile, _fp, _artifact = self.artifact_fixture(directory)
            args = argparse.Namespace(
                target=str(target), target_dir=None, state=None, factor=2.0,
                dry_run=False, print_json=True, protected_ref=[], retain_profile=[],
                retain_build_profile="debug", coverage_domain=None,
                expected_state_sha256=None, command=[sys.executable, "-c", "pass"],
            )
            with patch('capacity_values._root', return_value=root):
                with self.assertRaisesRegex(RuntimeError, "direct Cargo build"):
                    run_guard(args)
