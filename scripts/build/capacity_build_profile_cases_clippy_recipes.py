from __future__ import annotations
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import cargo_capacity_guard as guard
import capacity_build_profile_cases_check_domain_fixture


class ClippyRecipesCases(capacity_build_profile_cases_check_domain_fixture.CheckDomainFixture):
    def test_only_three_fixed_clippy_recipes_are_admitted(self) -> None:
        for domain in guard.CHECK_DOMAINS:
            with self.subTest(domain=domain):
                self.assertEqual(guard._check_domain_command(Path("/repo"), domain, self.command(domain)), "cargo")
                wrapped = ["rtk", "proxy", *self.command(domain, "/usr/bin/cargo")]
                self.assertEqual(guard._check_domain_command(Path("/repo"), domain, wrapped), "/usr/bin/cargo")

    def test_check_recipes_reject_wrong_arms_overrides_and_other_cargo_verbs(self) -> None:
        valid = self.command("performance-baseline")
        invalid = [
            [*valid[:valid.index("baseline")], "candidate", *valid[valid.index("baseline") + 1:]],
            [*valid, "--features", "baseline"],
            [*valid[:valid.index("scripts/html/performance-harness/Cargo.toml")], "elsewhere/Cargo.toml",
             *valid[valid.index("scripts/html/performance-harness/Cargo.toml") + 1:]],
            ["cargo", "check", *valid[2:]],
            ["cargo", "+nightly", *valid[1:]],
            ["cargo", "clippy", "--release", *valid[3:]],
            ["cargo", "clippy", "--target", "aarch64-apple-darwin", *valid[3:]],
            ["cargo", "clippy", "--config", "build.target='x86_64-unknown-linux-gnu'", *valid[3:]],
            ["cargo", "clippy", "-j", "0", *valid[4:]],
            valid[:-2],
        ]
        for command in invalid:
            with self.subTest(command=command), self.assertRaises(RuntimeError):
                guard._check_domain_command(Path("/repo"), "performance-baseline", command)

    def test_check_domain_retains_only_canonical_root_coverage_profile(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            target = root / "target"
            profile = target / "llvm-cov-target/krr-coverage"
            profile.mkdir(parents=True)

            self.assertEqual(
                guard.check_domain_retained_profiles(root, "root", [str(profile)]),
                (profile,),
            )
            self.assertEqual(guard.check_domain_retained_profiles(root, "root", []), ())

            accepted_domains = ("performance-baseline", "performance-candidate")
            for domain in accepted_domains:
                with self.subTest(domain=domain):
                    self.assertEqual(
                        guard.check_domain_retained_profiles(root, domain, [str(profile)]),
                        (profile,),
                    )

            rejected = (
                ("unsupported-domain", "unsupported-domain", [str(profile)]),
                ("arbitrary-profile", "root", [str(target / "debug")]),
                ("duplicate-profile", "root", [str(profile), str(profile)]),
            )
            for label, domain, values in rejected:
                with self.subTest(case=label), self.assertRaisesRegex(RuntimeError, "canonical root coverage"):
                    guard.check_domain_retained_profiles(root, domain, values)

            shutil.rmtree(profile)
            external = root / "external-profile"
            external.mkdir()
            profile.symlink_to(external, target_is_directory=True)
            with self.assertRaisesRegex(RuntimeError, "directory kind or device boundary"):
                guard.check_domain_retained_profiles(root, "root", [str(profile)])

    @unittest.skipIf(os.name == "nt", "isolated Cargo fixture uses POSIX target accounting")
    def test_real_isolated_metadata_and_clippy_for_all_domains(self) -> None:
        cargo = shutil.which("cargo")
        if cargo is None:
            self.fail("real Cargo is required")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            environment = self.create_real_workspace(root)
            for domain in guard.CHECK_DOMAINS:
                with self.subTest(domain=domain), patch.dict(os.environ, environment, clear=True):
                    metadata, verify = guard.check_domain_selection(
                        root, root / "target", domain, self.command(domain), environment,
                    )
                    self.assertEqual(metadata["target_directory"], str(root / "target"))
                    child = subprocess.run([cargo, *self.command(domain)[1:]], cwd=root, env=environment,
                                           text=True, capture_output=True, timeout=120, check=False)
                    self.assertEqual(child.returncode, 0, child.stderr)
                    verify()

    @unittest.skipIf(os.name == "nt", "isolated Cargo fixture uses POSIX target accounting")
    def test_insufficient_auxiliary_capacity_fails_before_target_mutation_or_child_clippy(self) -> None:
        with self.isolated_workspace(capacity_factor=True) as (root, environment):
            self.require_successful_initial_root_clippy(root, environment)
            target = root / "target"
            current = self.measured_bytes(target)
            baseline = max(1, (current - 1) // 2)
            state_before = self.capacity_state(root, target, baseline)
            target_before = self.target_snapshot(target)
            (root / "crates/katana-render-runtime/src/lib.rs").write_text(
                "pub fn value() -> usize { 8 }\n")
            second = self.run_guard_clippy(root, environment, "root")
            self.assertEqual(second.returncode, 1, second.stderr)
            self.assertIn("insufficient closed inactive artifact capacity", second.stderr)
            after = self.target_snapshot(target)
            self.assertTrue(set(target_before).issubset(after))
            self.assertEqual({name: after[name] for name in target_before}, target_before)
            self.assertEqual((root / "tmp/.cargo-capacity-guard-v2.json").read_bytes(), state_before)
