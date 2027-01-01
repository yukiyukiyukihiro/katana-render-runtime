from __future__ import annotations
from pathlib import Path
import tempfile
import unittest
import cargo_capacity_guard as guard
from cargo_capacity_guard_active_profile_fixtures import (
    cargo_env,
    create_workspace,
)
from capacity_build_profile_cases_support import artifacts, build_call


class BuildProfileCases(unittest.TestCase):
    def test_first_default_unsplit_build_and_warm_cache_need_no_created_profile(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            create_workspace(root)
            env = cargo_env(root / "target")
            env.pop("CARGO_TARGET_DIR")
            env.pop("CARGO_BUILD_BUILD_DIR")
            self.assertFalse((root / "target").exists())
            first, report = build_call(root, env)
            self.assertEqual(first.returncode, 0, first.stderr)
            if report is None:
                self.fail("successful build must produce a capacity report")
            self.assertEqual(report["current_bytes"], 0)
            self.assertEqual(report["actual_removed_bytes"], 0)
            second, report = build_call(root, env)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertTrue(artifacts(second.stdout))
            self.assertTrue(all(row["fresh"] for row in artifacts(second.stdout)))
            meta = {"target_directory": str(root / "target"), "build_directory": str(root / "target")}
            self.assertEqual(guard.current_build_profiles(root / "target", meta, "debug"), (root / "target/debug",))

    def test_environment_split_and_configured_split_resolve_actual_existing_profiles(self) -> None:
        for configure in (False, True):
            with self.subTest(configure=configure), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                create_workspace(root)
                target = root / "target/configured"
                env = cargo_env(target, target / "build")
                if configure:
                    env.pop("CARGO_TARGET_DIR")
                    env.pop("CARGO_BUILD_BUILD_DIR")
                    (root / ".cargo").mkdir()
                    (root / ".cargo/config.toml").write_text(f'[build]\ntarget-dir="{target}"\nbuild-dir="{target / "build"}"\n')
                first, _ = build_call(root, env, True)
                self.assertEqual(first.returncode, 0, first.stderr)
                self.assertTrue((target / "release").is_dir())
                self.assertTrue((target / "build/release").is_dir())
                second, report = build_call(root, env, True)
                self.assertEqual(second.returncode, 0, second.stderr)
                if report is None:
                    self.fail("successful build must produce a capacity report")
                self.assertTrue(artifacts(second.stdout))
                self.assertTrue(all(row["fresh"] for row in artifacts(second.stdout)))
                self.assertEqual(report["actual_removed_bytes"], 0)

    def test_read_child_and_profile_directory_overrides_are_rejected_before_effects(self) -> None:
        bad = [("debug", ["cargo", "metadata"]), ("debug", ["cargo", "build", "--release"]),
               ("release", ["cargo", "build"]), ("debug", ["env", "cargo", "build"]),
               ("debug", ["cargo", "build", "--target-dir=elsewhere"])]
        for profile, command in bad:
            with self.subTest(command=command), self.assertRaises(RuntimeError):
                guard.validate_build_profile(profile, command)
        guard.validate_build_profile("debug", ["rtk", "cargo", "build", "--locked"])
        guard.validate_build_profile("release", ["cargo", "build", "--release"])
