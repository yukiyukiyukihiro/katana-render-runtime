from __future__ import annotations
import json
import os
import tempfile
from unittest.mock import patch
from pathlib import Path
from cargo_capacity_guard import (
    selected_package_incremental_prefixes,
    _selected_input_check,
    _object,
    _array,
)
import capacity_guard_cases_metadata_leaf_fixture


class BaselineCustomCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    def test_custom_build_incomplete_metadata_fails_closed_from_valid_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            baseline = self.selected_metadata(root)
            selected = _object(_array(baseline["packages"], "fixture packages")[0], "fixture selected package")
            _array(selected["targets"], "fixture selected targets").append({"name": "build-script-build", "kind": ["custom-build"]})
            same_package = _object(json.loads(json.dumps(baseline)), "fixture metadata")
            self.assertEqual(selected_package_incremental_prefixes(root, same_package), ["unselected-"])
            unselected = _object(_array(same_package["packages"], "fixture packages")[1], "fixture unselected package")
            _array(unselected["targets"], "fixture unselected targets").append({"name": "unselected", "kind": ["custom-build"]})
            self.assertEqual(selected_package_incremental_prefixes(root, same_package), [])
            for mutation in ("missing-targets", "empty-targets", "missing-kind", "empty-kind", "unknown-kind", "missing-name"):
                with self.subTest(mutation=mutation):
                    value = _object(json.loads(json.dumps(baseline)), "fixture metadata")
                    self.assertEqual(selected_package_incremental_prefixes(root, value), ["unselected-"])
                    package = _object(_array(value["packages"], "fixture packages")[0], "fixture selected package")
                    custom_target = _object(_array(package["targets"], "fixture selected targets")[1], "fixture custom target")
                    if mutation == "missing-targets":
                        del package["targets"]
                    elif mutation == "empty-targets":
                        package["targets"] = []
                    elif mutation == "missing-kind":
                        del custom_target["kind"]
                    elif mutation == "empty-kind":
                        custom_target["kind"] = []
                    elif mutation == "unknown-kind":
                        custom_target["kind"] = ["unknown-builder"]
                    else:
                        del custom_target["name"]
                    with self.assertRaises(RuntimeError):
                        selected_package_incremental_prefixes(root, value)

    def test_selected_input_baseline_then_manifest_lock_config_environment_drift(self) -> None:
        for mutation in ("manifest", "lock", "config", "environment", "workspace-add",
                         "empty-config-dir", "empty-config-dir-remove"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                value = self.selected_metadata(root)
                config_base = root / ".cargo"
                if mutation == "empty-config-dir-remove":
                    config_base.mkdir()
                verify = _selected_input_check(root, value)
                verify()
                secret = "input-diagnostic-secret-value"
                with patch.dict(os.environ, os.environ.copy(), clear=True):
                    if mutation == "manifest":
                        (root / "crates/runtime/Cargo.toml").write_text('[dependencies]\nkdr = "1"\n')
                    elif mutation == "lock":
                        (root / "Cargo.lock").write_text('# changed\n')
                    elif mutation == "config":
                        (root / ".cargo").mkdir()
                        (root / ".cargo/config.toml").write_text('[build]\n')
                    elif mutation == "workspace-add":
                        (root / "crates/new-package").mkdir()
                    elif mutation == "empty-config-dir":
                        config_base.mkdir()
                    elif mutation == "empty-config-dir-remove":
                        config_base.rmdir()
                    else:
                        os.environ["RUSTFLAGS"] = secret
                    with self.assertRaisesRegex(RuntimeError, "selected metadata inputs changed") as raised:
                        verify()
                    diagnostic = str(raised.exception)
                    self.assertTrue(diagnostic.startswith("selected metadata inputs changed; artifacts retained; diagnostics:"))
                    if mutation == "manifest":
                        self.assertIn("input_files_changed", diagnostic)
                        self.assertIn("crates/runtime/Cargo.toml", diagnostic)
                    elif mutation == "lock":
                        self.assertIn("input_files_changed", diagnostic)
                        self.assertIn("Cargo.lock", diagnostic)
                    elif mutation == "config":
                        self.assertIn("config_paths_added", diagnostic)
                        self.assertIn(".cargo/config.toml", diagnostic)
                        self.assertIn("config_entries_added", diagnostic)
                    elif mutation == "workspace-add":
                        self.assertIn("directory_entries_added", diagnostic)
                        self.assertIn("new-package", diagnostic)
                    elif mutation in ("empty-config-dir", "empty-config-dir-remove"):
                        self.assertIn("config_base_presence_changed", diagnostic)
                        self.assertIn(".cargo", diagnostic)
                    else:
                        self.assertIn("environment_keys_changed=['RUSTFLAGS']", diagnostic)
                        self.assertNotIn(secret, diagnostic)
