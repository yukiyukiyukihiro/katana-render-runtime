from __future__ import annotations
import json
import os
import tempfile
import unittest
from pathlib import Path
from cargo_capacity_guard import (
    selected_package_incremental_prefixes,
    _selected_input_check,
    _object,
    _array,
)
from cargo_capacity_guard_lock import (
    ProfileLocks,
    evict_artifacts,
)
import capacity_guard_cases_metadata_leaf_fixture


class SelectedCollisionCases(capacity_guard_cases_metadata_leaf_fixture.MetadataLeafFixture):
    def test_selected_graph_baseline_and_transitive_collision_invalid_shapes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            baseline = self.selected_metadata(root)
            self.assertEqual(selected_package_incremental_prefixes(root, baseline), ["unselected-"])
            for mutation in ("transitive", "collision", "numeric-external", "custom-build", "missing",
                             "duplicate", "dangling", "foreign", "missing-bin", "duplicate-bin"):
                with self.subTest(mutation=mutation):
                    value = json.loads(json.dumps(baseline))
                    self.assertEqual(selected_package_incremental_prefixes(root, value), ["unselected-"])
                    if mutation == "transitive":
                        value["resolve"]["nodes"][2]["deps"] = [{"pkg": "unselected"}]
                        self.assertEqual(selected_package_incremental_prefixes(root, value), [])
                    elif mutation == "collision":
                        value["packages"][2]["targets"][0]["name"] = "unselected"
                        self.assertEqual(selected_package_incremental_prefixes(root, value), [])
                    elif mutation == "numeric-external":
                        value["packages"][2]["targets"][0]["name"] = "01_quick"
                        self.assertEqual(selected_package_incremental_prefixes(root, value), ["unselected-"])
                    elif mutation == "custom-build":
                        value["packages"][1]["targets"][0]["kind"] = ["custom-build"]
                        self.assertEqual(selected_package_incremental_prefixes(root, value), [])
                    else:
                        if mutation == "missing":
                            value["resolve"]["nodes"].pop()
                        elif mutation == "duplicate":
                            value["resolve"]["nodes"].append(value["resolve"]["nodes"][0])
                        elif mutation == "dangling":
                            value["resolve"]["nodes"][0]["deps"] = [{"pkg": "unknown"}]
                        elif mutation == "missing-bin":
                            value["packages"][0]["targets"][0]["kind"] = ["lib"]
                        elif mutation == "duplicate-bin":
                            value["packages"][0]["targets"].append(value["packages"][0]["targets"][0])
                        else:
                            value["packages"][1]["manifest_path"] = str(root.parent / "Cargo.toml")
                        with self.assertRaises(RuntimeError):
                            selected_package_incremental_prefixes(root, value)

    @unittest.skipIf(os.name == "nt", "POSIX rustc session lock fixture")
    def test_custom_build_namespace_collision_retains_whole_selected_owner(self) -> None:
        for custom_name, ordinary_name in (("build-script-build", "unselected"),
                                           ("build-script-build", "build-script-build"),
                                           ("build_script_build", "build_script_build"),
                                           ("build-script-build", "build-script_build"),
                                           ("host-custom", "host-custom"),
                                           (None, "build-script-build")):
            with self.subTest(custom_name=custom_name, ordinary_name=ordinary_name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                target, profile, _fp, artifact, old, latest, working = self.retained_incremental_fixture(directory)
                unselected = old.parent.with_name("unselected-0000000000001")
                old.parent.rename(unselected)
                old, latest, working = (unselected / path.name for path in (old, latest, working))
                custom = unselected.with_name("build_script_build-0000000000002")
                custom.mkdir()
                for path in unselected.iterdir():
                    destination = custom / path.name
                    if path.is_dir():
                        destination.mkdir()
                        for member in path.iterdir():
                            (destination / member.name).write_bytes(member.read_bytes())
                    else:
                        destination.write_bytes(path.read_bytes())
                metadata = self.selected_metadata(root)
                packages = _array(metadata["packages"], "fixture packages")
                if custom_name is not None:
                    selected = _object(packages[0], "fixture selected package")
                    _array(selected["targets"], "fixture selected targets").append({"name": custom_name, "kind": ["custom-build"]})
                protected = [target / "debug/app", artifact, profile / "examples/fixture-example-1234567890abcdef"]
                for index in range(34):
                    reference = root / "frozen" / str(index)
                    reference.parent.mkdir(exist_ok=True)
                    reference.write_bytes(f"custom-build protected {index}".encode())
                    protected.append(reference)
                identities = [(path, path.stat().st_ino, path.read_bytes()) for path in protected]
                custom_before = self.file_tree_bytes(custom)
                verify = _selected_input_check(root, metadata)
                verify()
                baseline = selected_package_incremental_prefixes(root, metadata)
                self.assertEqual(baseline, ["unselected-"])
                needed = sum(path.stat().st_blocks * 512 for session in (old, latest) for path in session.iterdir())
                current = self.measured_size(target)
                with ProfileLocks(target, verify) as epoch:
                    baseline_code, preview = evict_artifacts(
                        target, current - needed, current, True, protected, epoch,
                        retained_profiles=[profile], unselected_incremental_prefixes=baseline,
                        selected_package_profiles=[profile],
                    )
                self.assertEqual(baseline_code, 0, preview)
                self.assertEqual(len(preview["candidate_paths"]), 7)
                self.assertTrue(all(path.startswith("debug/incremental/unselected-") for path in preview["candidate_paths"]))
                unselected_package = _object(packages[1], "fixture unselected package")
                ordinary = _object(_array(unselected_package["targets"], "fixture unselected targets")[0], "fixture ordinary target")
                ordinary["name"] = ordinary_name
                prefixes = selected_package_incremental_prefixes(root, metadata)
                self.assertEqual(prefixes, baseline if ordinary_name == "unselected" else [])
                with ProfileLocks(target, verify) as epoch:
                    code, report = evict_artifacts(
                        target, current - needed, current, False, protected, epoch,
                        retained_profiles=[profile], unselected_incremental_prefixes=prefixes,
                        selected_package_profiles=[profile],
                    )
                self.assertEqual(self.file_tree_bytes(custom), custom_before)
                self.assertEqual(report["invalidated_profiles"], [])
                self.assertTrue(working.exists())
                for path, inode, data in identities:
                    self.assertEqual(path.stat().st_ino, inode)
                    self.assertEqual(path.read_bytes(), data)
                if ordinary_name == "unselected":
                    self.assertEqual(code, 0, report)
                    self.assertEqual(report["deleted_files"], 7)
                    self.assertFalse(latest.exists())
                else:
                    self.assertEqual(code, 1, report)
                    self.assertEqual(report["deleted_files"], 0)
                    self.assertTrue(latest.exists())
                with ProfileLocks(target, verify) as epoch:
                    code, report = evict_artifacts(
                        target, current - needed, current, False, protected, epoch,
                        retained_profiles=[profile], unselected_incremental_prefixes=["build_script_build-"],
                        selected_package_profiles=[profile],
                    )
                self.assertEqual(code, 1, report)
                self.assertIn("custom-build incremental namespace", report["error"])
                self.assertEqual(report["deleted_files"], 0)
                self.assertEqual(self.file_tree_bytes(custom), custom_before)
