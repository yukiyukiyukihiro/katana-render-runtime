from __future__ import annotations
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from cargo_capacity_guard import (
    runtime_incremental_prefixes,
)
import capacity_guard_cases_metadata_leaf_fixture


class VerifiedAuxiliaryCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    def test_invalid_baseline_values_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target"
            target.mkdir()
            script = str(Path(__file__).resolve().parent / "cargo_capacity_guard.py")
            for value in (True, -1, 0, "bad", float("nan")):
                state = root / f"state-{len(list(root.iterdir()))}.json"
                state.write_text(json.dumps({"baseline_bytes": value, "target": str(target), "allow_nan": True}))
                result = subprocess.run(["python3", script, "--root", str(root), "--target", str(target), "--state", str(state)], cwd=root, capture_output=True, text=True)
                self.assertEqual(result.returncode, 2, value)

    def test_incremental_prefixes_bind_saved_actual_runtime_targets_only(self) -> None:
        root = Path('/fixture-workspace')
        targets = [
            {'name': 'katana_render_runtime', 'kind': ['lib']},
            {'name': 'html_browser_preview', 'kind': ['example']},
            {'name': 'html_css_probe', 'kind': ['example']},
            {'name': 'html_fidelity_probe', 'kind': ['example']},
            {'name': 'html_initial_frame_probe', 'kind': ['example']},
            {'name': 'drawio_katana_transfer', 'kind': ['test']},
            {'name': 'drawio_official_transfer', 'kind': ['test']},
            {'name': 'html_dom_coverage', 'kind': ['test']},
            {'name': 'html_public_layout', 'kind': ['test']},
            {'name': 'html_table_vertical_alignment', 'kind': ['test']},
            {'name': 'mathjax_renderer', 'kind': ['test']},
            {'name': 'mermaid_katana_transfer', 'kind': ['test']},
            {'name': 'plantuml_renderer', 'kind': ['test']},
            {'name': 'release_check', 'kind': ['test']},
            {'name': 'renderer_transfer', 'kind': ['test']},
            {'name': 'build-script-build', 'kind': ['custom-build']},
        ]
        metadata = {'packages': [
            {'manifest_path': str(root / 'crates/katana-render-runtime/Cargo.toml'),
             'targets': targets},
            {'manifest_path': str(root / 'crates/katana-render-runtime-cli/Cargo.toml'),
             'targets': [{'name': 'krr', 'kind': ['bin']}]},
        ]}
        prefixes = runtime_incremental_prefixes(root, metadata)
        self.assertEqual(len(prefixes), 15)
        self.assertIn('katana_render_runtime-', prefixes)
        self.assertNotIn('build_script_build-', prefixes)
        self.assertNotIn('krr-', prefixes)
        self.assertEqual(runtime_incremental_prefixes(root / 'unknown', metadata), [])

    @unittest.skipIf(os.name == "nt", "POSIX rustc session lock fixture")
    def test_verified_auxiliary_mode_dry_run_and_cleanup_preserve_build_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, profile, fp, artifact, old, latest, working = self.retained_incremental_fixture(directory)
            build = profile / "build/fixture/out/product.o"
            example = profile / "examples/fixture-example-1234567890abcdef"
            release = target / "release"
            (release / "deps").mkdir(parents=True)
            (release / ".fingerprint/release-fixture-1111111111111111").mkdir(parents=True)
            release_artifact = release / "deps/librelease-fixture-1111111111111111.rlib"
            release_artifact.write_bytes(b"preserve other build profile")
            inactive = profile / "incremental/other-package-123456/s-unselected-entry"
            inactive.mkdir(parents=True)
            (inactive / "unknown.bin").write_bytes(b"preserve outside runtime prefix")
            available_files = [*old.iterdir(), working / "dep-graph.part.bin"]
            available = sum(path.stat().st_blocks * 512 for path in available_files)
            before = self.file_tree_identity_bytes(target)
            fingerprint_before = self.file_tree_bytes(fp)
            removed_paths = set(available_files)
            removed_paths.update(
                session.parent / ("-".join(session.name.split("-")[:3]) + ".lock")
                for session in (old, working)
            )
            removed_names = {path.relative_to(target).as_posix() for path in removed_paths}
            preserved = {name: value for name, value in before.items() if name not in removed_names}

            code, preview = self.auxiliary_incremental_evict(
                target, available + 1, 1, dry_run=True, profiles=[profile, release],
            )
            expected = {str(path.relative_to(target)) for path in available_files}
            self.assertEqual(code, 0, preview)
            self.assertEqual(set(preview["candidate_paths"]), expected)
            self.assertEqual(preview["invalidated_profiles"], [])
            self.assertTrue(all("/deps/" not in path and "/examples/" not in path
                                and "/.fingerprint/" not in path and not path.startswith("release/")
                                for path in preview["candidate_paths"]))
            self.assertEqual(self.file_tree_identity_bytes(target), before)

            code, report = self.auxiliary_incremental_evict(
                target, available + 1, 1, profiles=[profile, release],
            )
            self.assertEqual(code, 0, report)
            self.assertEqual(report["deleted_files"], len(available_files))
            self.assertEqual(report["invalidated_profiles"], [])
            self.assertEqual(report.get("removed_incremental_sessions"), 2)
            self.assertFalse(old.exists())
            self.assertFalse(working.exists())
            self.assertTrue(latest.exists())
            self.assertTrue((latest.parent / ("-".join(latest.name.split("-")[:3]) + ".lock")).exists())
            self.assertFalse((old.parent / ("-".join(old.name.split("-")[:3]) + ".lock")).exists())
            self.assertFalse((working.parent / ("-".join(working.name.split("-")[:3]) + ".lock")).exists())
            self.assertTrue(release_artifact.exists())
            after = self.file_tree_identity_bytes(target)
            self.assertEqual({name: after[name] for name in preserved}, preserved)
            self.assertEqual(self.file_tree_bytes(fp), fingerprint_before)
            self.assertEqual(artifact.read_bytes(), before["debug/deps/libfixture-2222222222222222.rlib"][3])
            self.assertEqual(build.read_bytes(), before["debug/build/fixture/out/product.o"][3])
            self.assertEqual(example.read_bytes(), before["debug/examples/fixture-example-1234567890abcdef"][3])

    @unittest.skipIf(os.name == "nt", "POSIX rustc session lock fixture")
    def test_verified_auxiliary_mode_shortfall_deletes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target, profile, _fp, _artifact, old, _latest, working = self.retained_incremental_fixture(directory)
            available_files = [*old.iterdir(), working / "dep-graph.part.bin"]
            available = sum(path.stat().st_blocks * 512 for path in available_files)
            before = self.file_tree_identity_bytes(target)
            code, report = self.auxiliary_incremental_evict(
                target, available + 2, 1, profiles=[profile],
            )
            self.assertEqual(code, 1, report)
            self.assertIn("insufficient", report["error"])
            self.assertEqual(report["deleted_files"], 0)
            self.assertEqual(report["staged_paths"], [])
            self.assertEqual(self.file_tree_identity_bytes(target), before)
