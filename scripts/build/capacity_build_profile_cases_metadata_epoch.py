from __future__ import annotations
import os
from pathlib import Path
import subprocess
import tempfile
from collections.abc import Callable
from unittest.mock import patch
import cargo_capacity_guard as guard
import capacity_build_profile_cases_check_domain_fixture


class MetadataEpochCases(capacity_build_profile_cases_check_domain_fixture.CheckDomainFixture):
    def test_metadata_and_tool_queries_are_constant_across_cleanup_leaf_checks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            environment = self.create_real_workspace(root)
            with patch.dict(os.environ, environment, clear=True):
                original_run = subprocess.run
                with patch("subprocess.run", wraps=original_run) as counted_run:
                    _metadata, verify = guard.check_domain_selection(
                        root, root / "target", "performance-baseline",
                        self.command("performance-baseline"), environment,
                    )
                    admission_queries = counted_run.call_count
                    for _ in range(9):
                        verify()
                self.assertEqual(admission_queries, 9)
                self.assertEqual(counted_run.call_count, admission_queries)

    def test_root_metadata_scope_reuses_one_fresh_selected_input_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            environment = self.create_real_workspace(root)
            source = root / "crates/katana-render-runtime/src/lib.rs"
            snapshot_checks = 0
            original = guard._selected_input_check

            def tracked_check(
                selected_root: Path,
                metadata: guard.JsonObject,
                *,
                include_target_inputs: bool = False,
            ) -> Callable[[], None]:
                check = original(selected_root, metadata, include_target_inputs=include_target_inputs)

                def verify() -> None:
                    nonlocal snapshot_checks
                    snapshot_checks += 1
                    check()

                return verify

            with patch.dict(os.environ, environment, clear=True):
                with patch("subprocess.run", wraps=subprocess.run) as subprocess_calls:
                    with patch(
                        'capacity_input_identity._selected_input_check',
                        side_effect=tracked_check,
                    ) as checks:
                        metadata, verify = guard.check_domain_selection(
                            root, root / "target", "root", self.command("root"), environment,
                        )
                        metadata_calls = [
                            call for call in subprocess_calls.call_args_list
                            if len(call.args[0]) > 1 and call.args[0][1] == "metadata"
                        ]
                        self.assertEqual(len(metadata_calls), 2)
                        self.assertEqual(metadata["workspace_root"], str(root))
                        self.assertEqual(checks.call_count, 1)
                        verify()
                        self.assertEqual(snapshot_checks, 1)
                        source.write_text(source.read_text() + "// changed after admission\n")
                        with self.assertRaisesRegex(RuntimeError, "selected metadata inputs changed"):
                            verify()
                        self.assertEqual(snapshot_checks, 2)

    def test_metadata_epoch_rejects_auto_target_and_tool_binary_identity_drift(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            environment = self.create_real_workspace(root)
            with patch.dict(os.environ, environment, clear=True):
                _metadata, verify = guard.check_domain_selection(
                    root, root / "target", "root", self.command("root"), environment,
                )
                added_target = root / "crates/katana-render-runtime/src/bin/new-target.rs"
                added_target.parent.mkdir(parents=True)
                added_target.write_text("fn main() {}\n")
                with self.assertRaises(RuntimeError):
                    verify()

    def test_metadata_epoch_rejects_absent_build_script_added_after_admission(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            environment = self.create_real_workspace(root)
            build_script = root / "crates/katana-render-runtime/build.rs"
            self.assertFalse(build_script.exists())
            with patch.dict(os.environ, environment, clear=True):
                _metadata, verify = guard.check_domain_selection(
                    root, root / "target", "root", self.command("root"), environment,
                )
                build_script.write_text("fn main() {}\n")
                with self.assertRaises(RuntimeError):
                    verify()

    def test_metadata_epoch_pins_explicit_target_source_outside_conventional_roots(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            environment = self.create_real_workspace(root)
            manifest = root / "crates/katana-render-runtime/Cargo.toml"
            manifest.write_text(
                manifest.read_text() + '\n[[bin]]\nname = "custom_probe"\npath = "custom.rs"\n'
            )
            custom_source = manifest.parent / "custom.rs"
            custom_source.write_text("fn main() {}\n")
            with patch.dict(os.environ, environment, clear=True):
                _metadata, verify = guard.check_domain_selection(
                    root, root / "target", "root", self.command("root"), environment,
                )
                custom_source.write_text("fn main() { println!(\"changed\"); }\n")
                with self.assertRaises(RuntimeError):
                    verify()

    def test_noncanonical_workspace_and_workspace_glob_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory).resolve()
            root = parent / "workspace"
            root.mkdir()
            environment = self.create_real_workspace(root)
            globbed = root / "Cargo.toml"
            globbed.write_text('[workspace]\nmembers = ["crates/*"]\nresolver = "2"\n')
            with patch.dict(os.environ, environment, clear=True):
                with self.assertRaisesRegex(RuntimeError, "workspace globs"):
                    guard.check_domain_selection(
                        root, root / "target", "root", self.command("root"), environment,
                    )

    def test_workspace_symlink_alias_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory).resolve()
            root = parent / "workspace"
            root.mkdir()
            environment = self.create_real_workspace(root)
            alias = parent / "workspace-alias"
            alias.symlink_to(root, target_is_directory=True)
            aliased_environment = dict(environment, CARGO_TARGET_DIR=str(alias / "target"))
            with patch.dict(os.environ, aliased_environment, clear=True):
                with self.assertRaisesRegex(RuntimeError, "symlink|another workspace"):
                    guard.check_domain_selection(
                        alias, alias / "target", "root", self.command("root"), aliased_environment,
                    )
