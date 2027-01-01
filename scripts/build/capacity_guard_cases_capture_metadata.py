from __future__ import annotations
import json
import os
import subprocess
import tempfile
from unittest.mock import patch
from pathlib import Path
from cargo_capacity_guard import (
    selected_package_cleanup,
    _object,
    _array,
)
from cargo_capacity_guard_build_script_ownership import BuildScriptOwnership
import capacity_guard_cases_metadata_leaf_fixture


class CaptureMetadataCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    def test_canonical_command_only_and_same_input_metadata_epoch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            full = self.selected_metadata(root)
            initial = json.loads(json.dumps(full))
            initial["packages"] = initial["packages"][:2]
            cargo_args = ["build", "--offline", "--locked", "-p", "kdr-linter", "--bin", "mathjax_consumer_facts"]
            commands = (
                ["cargo", *cargo_args],
                ["/toolchain/bin/cargo", *cargo_args],
                ["rtk", "cargo", *cargo_args],
                ["/opt/homebrew/bin/rtk", "cargo", *cargo_args],
                ["rtk", "proxy", "cargo", *cargo_args],
                ["/opt/homebrew/bin/rtk", "proxy", "cargo", *cargo_args],
            )
            for command in commands:
                original_command = list(command)
                result = subprocess.CompletedProcess(command, 0, json.dumps(full), "")
                with self.subTest(command=command), patch('subprocess.run', return_value=result) as query:
                    prefixes, verify = selected_package_cleanup(root, root / "target", command, initial)
                    self.assertEqual(prefixes, ["unselected-"])
                    self.assertIsNotNone(verify)
                    if verify is not None:
                        verify()
                    self.assertEqual(command, original_command)
                    self.assertEqual(query.call_count, 1)
                    metadata_command = query.call_args.args[0]
                    self.assertEqual(metadata_command[1:], [
                        "metadata", "--offline", "--locked", "--all-features", "--format-version", "1",
                        "--manifest-path", str(root / "Cargo.toml"),
                    ])
            command = commands[0]
            result = subprocess.CompletedProcess(command, 0, json.dumps(full), "")
            with patch('subprocess.run', return_value=result) as query:
                for tail in (["--workspace"], ["-p", "runtime"], ["--features", "anything"], ["--release"]):
                    self.assertEqual(selected_package_cleanup(root, root / "target", command + tail, initial), ([], None))
                for unknown in (
                    ["unknown-tool", *cargo_args],
                    ["/toolchain/bin/not-rtk", "cargo", *cargo_args],
                    ["rtk", "unknown-proxy-mode", "cargo", *cargo_args],
                ):
                    self.assertEqual(selected_package_cleanup(root, root / "target", unknown, initial), ([], None))
                for key, value in (("RUSTC_WRAPPER", "/unknown/wrapper"), ("RUSTFLAGS", "--crate-name unselected"),
                                   ("CARGO_TARGET_AARCH64_APPLE_DARWIN_RUSTFLAGS", "--crate-name unselected")):
                    with patch.dict(os.environ, {key: value}):
                        self.assertEqual(selected_package_cleanup(root, root / "target", command, initial), ([], None))
                configuration = root / ".cargo" / "config.toml"
                configuration.parent.mkdir(exist_ok=True)
                for content in ('[build]\nrustc-wrapper = "unknown"\n', '[target.host]\nrustflags = []\n'):
                    configuration.write_text(content)
                    self.assertEqual(selected_package_cleanup(root, root / "target", command, initial), ([], None))
                configuration.write_text("")
                self.assertEqual(query.call_count, 0)
            def drift(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
                (root / "Cargo.lock").write_text('# changed during metadata\n')
                return result
            with patch('subprocess.run', side_effect=drift):
                with self.assertRaisesRegex(RuntimeError, "selected metadata inputs changed"):
                    selected_package_cleanup(root, root / "target", command, initial)

    def test_selected_ownership_capture_preserves_default_tuple_and_exact_verifier(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            full = self.selected_metadata(root)
            initial = _object(json.loads(json.dumps(full)), "initial metadata")
            initial["packages"] = _array(initial["packages"], "packages")[:2]
            command = ["cargo", "build", "--offline", "--locked", "-p", "kdr-linter", "--bin", "mathjax_consumer_facts"]
            result = subprocess.CompletedProcess(command, 0, json.dumps(full), "")
            with patch('subprocess.run', return_value=result), \
                    patch('cargo_capacity_guard_build_script_ownership.build_script_ownership', side_effect=AssertionError("default called ownership factory")) as factory:
                for explicit_none in (False, True):
                    returned = selected_package_cleanup(root, root / "target", command, initial, None) if explicit_none else selected_package_cleanup(root, root / "target", command, initial)
                    self.assertEqual(len(returned), 2)
                    self.assertEqual(returned[0], ["unselected-"])
                    self.assertIsNotNone(returned[1])
                factory.assert_not_called()
            captured: list[BuildScriptOwnership] = []
            with patch('subprocess.run', return_value=result):
                prefixes, verify = selected_package_cleanup(root, root / "target", command, initial, captured.append)
            self.assertEqual(prefixes, ["unselected-"])
            self.assertEqual(len(captured), 1)
            self.assertIs(verify, captured[0].verify)
            captured[0].verify()
            (root / "Cargo.lock").write_text("changed input")
            with self.assertRaisesRegex(RuntimeError, "selected metadata inputs changed"):
                captured[0].verify()

    def test_ownership_capture_rejects_metadata_before_callback_and_propagates_callback_failure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            full = self.selected_metadata(root)
            initial = _object(json.loads(json.dumps(full)), "initial metadata")
            initial["packages"] = _array(initial["packages"], "packages")[:2]
            command = ["cargo", "build", "--locked", "-p", "kdr-linter", "--bin", "mathjax_consumer_facts"]
            captured: list[BuildScriptOwnership] = []
            broken = dict(full)
            broken["workspace_members"] = ["unselected"]
            result = subprocess.CompletedProcess(command, 0, json.dumps(broken), "")
            with patch('subprocess.run', return_value=result), \
                    patch('cargo_capacity_guard_build_script_ownership.build_script_ownership') as factory:
                with self.assertRaisesRegex(RuntimeError, "metadata differs"):
                    selected_package_cleanup(root, root / "target", command, initial, captured.append)
                factory.assert_not_called()
            self.assertEqual(captured, [])
            for invalid_command in (command + ["--release"], ["unknown-tool", *command[1:]]):
                self.assertEqual(selected_package_cleanup(root, root / "target", invalid_command, initial, captured.append), ([], None))
            self.assertEqual(captured, [])
            def fail_capture(proof: BuildScriptOwnership) -> None:
                proof.verify()
                raise RuntimeError("ownership callback failed")
            result = subprocess.CompletedProcess(command, 0, json.dumps(full), "")
            with patch('subprocess.run', return_value=result):
                with self.assertRaisesRegex(RuntimeError, "ownership callback failed"):
                    selected_package_cleanup(root, root / "target", command, initial, fail_capture)

    def test_guard_binds_zero_one_or_ambiguous_capture_to_locked_eviction(self) -> None:
        for protected, captures in ((False, 0), (True, 0), (True, 1), (True, 2)):
            with self.subTest(protected=protected, captures=captures):
                self._guard_ownership_capture_case(protected, captures)
