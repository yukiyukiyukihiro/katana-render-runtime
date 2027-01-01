from __future__ import annotations
import json
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import cargo_capacity_guard as guard
from cargo_capacity_guard_lock import _rust_session_lock_name
import capacity_build_profile_cases_check_domain_fixture


class EnvironmentExplicitCases(capacity_build_profile_cases_check_domain_fixture.CheckDomainFixture):
    @unittest.skipIf(os.name == "nt", "isolated Cargo fixture uses POSIX allocated-byte accounting")
    def test_explicit_cli_and_environment_references_remain_protected(self) -> None:
        with self.isolated_workspace(capacity_factor=True) as (root, environment):
            self.require_successful_initial_root_clippy(root, environment)
            harness = root / "scripts/html/performance-harness"
            payload = harness / "src/payload.bin"
            payload.write_bytes(hashlib.shake_256(b"real-cargo-inactive-profile").digest(1_120_000))
            (harness / "src/lib.rs").write_text(
                '#[used]\npub static PAYLOAD: [u8; 1_120_000] = '
                '*include_bytes!("payload.bin");\n'
            )
            cargo = shutil.which("cargo")
            if cargo is None:
                self.fail("real Cargo is required")
            release_build = subprocess.run(
                [cargo, "build", "--offline", "--release", "--lib", "--manifest-path",
                 str(harness / "Cargo.toml"), "--message-format=json"],
                cwd=root, env={**environment, "CARGO_INCREMENTAL": "0"},
                text=True, capture_output=True, timeout=120,
                check=False,
            )
            self.assertEqual(release_build.returncode, 0,
                             f"{release_build.stderr}\n{release_build.stdout}")
            release_outputs = sorted((root / "target/release/deps").glob("libharness_fixture-*.rlib"))
            self.assertEqual(len(release_outputs), 1, "real Cargo must produce the inactive fixture rlib")
            self.assertGreater(release_outputs[0].stat().st_blocks * 512, 900_000)
            release_alias = root / "target/release/libharness_fixture.rlib"
            if release_alias.exists() and release_alias.samefile(release_outputs[0]):
                # 有効な削除候補を確認するため、fixtureが所有する共有名だけを外す。
                release_alias.unlink()
            debug_outputs = sorted(
                (root / "target/debug/deps").glob("libkatana_render_runtime-*.r*")
            )
            self.assertGreaterEqual(
                len(debug_outputs), 2, "real Clippy must produce protected library outputs"
            )
            environment_reference, cli_reference = debug_outputs[:2]
            identities = {
                path: (path.stat().st_dev, path.stat().st_ino, hashlib.sha256(path.read_bytes()).digest())
                for path in (environment_reference, cli_reference)
            }
            current = self.measured_bytes(root / "target")
            debug_bytes = self.measured_bytes(root / "target/debug")
            release_bytes = self.measured_bytes(root / "target/release/deps")
            baseline = current - release_bytes + 1
            self.assertGreaterEqual(baseline, debug_bytes)
            self.assertGreater(current, baseline * guard.DEFAULT_FACTOR)
            self.capacity_state(root, root / "target", baseline)
            environment["CARGO_CAPACITY_PROTECTED_REFS"] = json.dumps([str(environment_reference)])
            result = self.run_guard_clippy(root, environment, "root", cli_reference, dry_run=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stderr.splitlines()[0])
            cleanup = report["finite_cleanup"]
            self.assertGreater(cleanup["retained_protected_inodes"], 0)
            selected = {root / "target" / path for path in cleanup["candidate_paths"]}
            self.assertIn(release_outputs[0], selected,
                          "cleanup must select the real inactive Cargo rlib")
            self.assertTrue({environment_reference, cli_reference}.isdisjoint(selected))
            for path, identity in identities.items():
                self.assertEqual((path.stat().st_dev, path.stat().st_ino,
                                  hashlib.sha256(path.read_bytes()).digest()), identity)

    @unittest.skipIf(os.name == "nt", "isolated Cargo fixture uses POSIX allocated-byte accounting")
    def test_insufficient_closed_auxiliary_capacity_reports_low_water_shortfall_before_real_clippy(self) -> None:
        with self.isolated_workspace(capacity_factor=True) as (root, environment):
            cargo = shutil.which("cargo")
            if cargo is None:
                self.fail("real Cargo is required")
            incremental = root / "target/debug/incremental"
            saved: list[tuple[Path, Path]] = []
            for index, value in enumerate((7, 8, 9)):
                (root / "crates/katana-render-runtime/src/lib.rs").write_text(
                    f"pub fn value() -> usize {{ {value} }}\n")
                built = subprocess.run([cargo, *self.command("root")[1:]], cwd=root, env=environment,
                                       text=True, capture_output=True, timeout=120, check=False)
                self.assertEqual(built.returncode, 0, built.stderr)
                if index < 2:
                    # WHY: Rust 1.100が自動整理する旧セッションを、実際に生成された閉鎖済みの状態で保持する。
                    sessions = sorted(path for path in incremental.glob("*/s-*") if path.is_dir())
                    self.assertTrue(sessions, "real Cargo must produce an incremental session")
                    for session in sessions:
                        lock_name = _rust_session_lock_name(session.name)
                        self.assertIsNotNone(lock_name)
                        if lock_name is None:
                            self.fail("Cargo incremental session name is unsupported")
                        lock = session.parent / lock_name
                        self.assertTrue(lock.is_file(), "incremental session lock must exist")
                        for path in (session, lock):
                            destination = root / "closed-sessions" / str(index) / path.relative_to(incremental)
                            destination.parent.mkdir(parents=True, exist_ok=True)
                            path.rename(destination)
                            saved.append((destination, path))
            for source, destination in saved:
                self.assertFalse(destination.exists())
                source.rename(destination)
            current = self.measured_bytes(root / "target")
            baseline = max(1, (current - 1) // 2)
            state_before = self.capacity_state(root, root / "target", baseline)
            target_before = self.target_snapshot(root / "target")
            result = self.run_guard_clippy(root, environment, "root")
            self.assertEqual(result.returncode, 1, result.stderr)
            report = json.loads(result.stderr.splitlines()[0])
            self.assertEqual(report["cleanup_status"], "failed")
            self.assertFalse(report["cleanup_goal_reached"])
            self.assertTrue(report["remaining_over_capacity"])
            self.assertGreater(report["finite_cleanup"]["estimated_candidate_bytes"], 0)
            candidates = [root / "target" / path for path in report["finite_cleanup"]["candidate_paths"]]
            self.assertTrue(any(path.is_relative_to(destination)
                                for path in candidates for _, destination in saved if destination.is_dir()))
            after = self.target_snapshot(root / "target")
            self.assertTrue(set(target_before).issubset(after))
            self.assertEqual({name: after[name] for name in target_before}, target_before)
            self.assertEqual((root / "tmp/.cargo-capacity-guard-v2.json").read_bytes(), state_before)

    def test_metadata_epoch_rejects_lock_config_and_environment_drift(self) -> None:
        for drift in ("lock", "config", "environment", "toolchain"):
            with self.subTest(drift=drift), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                environment = self.create_real_workspace(root)
                with patch.dict(os.environ, environment, clear=True):
                    _metadata, verify = guard.check_domain_selection(
                        root, root / "target", "performance-baseline",
                        self.command("performance-baseline"), environment,
                    )
                    if drift == "lock":
                        with (root / "scripts/html/performance-harness/Cargo.lock").open("a") as lock:
                            lock.write("\n")
                    elif drift == "config":
                        (root / ".cargo-home/config.toml").parent.mkdir(exist_ok=True)
                        (root / ".cargo-home/config.toml").write_text("[build]\nrustflags = '-C opt-level=3'\n")
                    elif drift == "toolchain":
                        (root / "rust-toolchain.toml").write_text('[toolchain]\nchannel = "stable"\n')
                    else:
                        os.environ["CARGO_TARGET_DIR"] = str(root / "other-target")
                    with self.assertRaises(RuntimeError):
                        verify()
