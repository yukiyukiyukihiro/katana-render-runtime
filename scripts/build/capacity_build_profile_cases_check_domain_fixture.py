from __future__ import annotations
import json
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Iterator
from contextlib import contextmanager
from unittest.mock import patch
import cargo_capacity_guard as guard


class CheckDomainFixture(unittest.TestCase):
    @staticmethod
    def command(domain: str, cargo: str = "cargo") -> list[str]:
        command = [cargo, "clippy", "-j", "2"]
        if domain == "root":
            command += ["--workspace", "--all-targets", "--all-features"]
        else:
            command += ["--manifest-path", "scripts/html/performance-harness/Cargo.toml",
                        "--all-targets", "--no-default-features", "--features",
                        domain.removeprefix("performance-"), "--locked"]
        return [*command, "--", *guard.CLIPPY_DENY_FLAGS]

    @staticmethod
    def create_real_workspace(root: Path) -> dict[str, str]:
        runtime = root / "crates/katana-render-runtime"
        (runtime / "src").mkdir(parents=True)
        (runtime / "src/lib.rs").write_text("pub fn value() -> usize { 7 }\n")
        (root / "Cargo.toml").write_text(
            '[workspace]\nmembers = ["crates/katana-render-runtime"]\nresolver = "2"\n'
        )
        (runtime / "Cargo.toml").write_text(
            '[package]\nname = "katana-render-runtime"\nversion = "0.1.0"\nedition = "2021"\n'
        )
        harness = root / "scripts/html/performance-harness"
        (harness / "src").mkdir(parents=True)
        (harness / "src/main.rs").write_text("fn main() { println!(\"fixture\"); }\n")
        (harness / "Cargo.toml").write_text(
            '[package]\nname = "harness-fixture"\nversion = "0.1.0"\nedition = "2021"\n'
            '\n[workspace]\n\n[features]\nbaseline = []\ncandidate = []\n'
        )
        cargo = shutil.which("cargo")
        if cargo is None:
            raise AssertionError("real Cargo is required")
        env = dict(os.environ)
        env.pop("CARGO_CAPACITY_PROTECTED_REFS", None)
        env["CARGO_HOME"] = str(root / ".cargo-home")
        env["CARGO_TARGET_DIR"] = str(root / "target")
        env["CARGO_INCREMENTAL"] = "1"
        env["RUSTFLAGS"] = "-D warnings"
        for manifest in (root / "Cargo.toml", harness / "Cargo.toml"):
            lock = subprocess.run([cargo, "generate-lockfile", "--offline", "--manifest-path", str(manifest)],
                                  cwd=root, env=env, text=True, capture_output=True, timeout=60, check=False)
            if lock.returncode != 0:
                raise AssertionError(lock.stderr)
        return env

    @contextmanager
    def isolated_workspace(self, *, capacity_factor: bool = False) -> Iterator[tuple[Path, dict[str, str]]]:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            environment = self.create_real_workspace(root)
            if capacity_factor:
                environment["CARGO_CAPACITY_FACTOR"] = str(guard.DEFAULT_FACTOR)
            with patch.dict(os.environ, environment, clear=True):
                yield root, environment

    def run_guard_clippy(self, root: Path, environment: dict[str, str], domain: str,
                         protected_ref: Path | None = None,
                         dry_run: bool = False) -> subprocess.CompletedProcess[str]:
        command = [sys.executable, "-B", guard.__file__, "--check-domain", domain]
        if dry_run:
            command.append("--dry-run")
        if protected_ref is not None:
            command += ["--protected-ref", str(protected_ref)]
        command += ["--", *self.command(domain)]
        env = dict(environment, CARGO_CAPACITY_GUARD_ROOT=str(root))
        return subprocess.run(command, cwd=root, env=env, text=True, capture_output=True,
                              timeout=120, check=False)

    def require_successful_initial_root_clippy(self, root: Path, environment: dict[str, str]) -> None:
        first = self.run_guard_clippy(root, environment, "root")
        self.assertEqual(first.returncode, 0, first.stderr)

    @staticmethod
    def capacity_state(root: Path, target: Path, baseline: int) -> bytes:
        state = root / "tmp/.cargo-capacity-guard-v2.json"
        state.parent.mkdir(parents=True, exist_ok=True)
        content = json.dumps({
            "baseline_bytes": baseline,
            "factor": guard.DEFAULT_FACTOR,
            "target": str(target),
            "metric": guard.CAPACITY_METRIC,
            "metric_version": guard.CAPACITY_METRIC_VERSION,
        }, sort_keys=True).encode()
        state.write_bytes(content)
        return content

    @staticmethod
    def measured_bytes(path: Path) -> int:
        value = guard.size_bytes(path)
        if value is None:
            raise AssertionError(f"allocated bytes are unavailable for {path}")
        return value

    @staticmethod
    def target_snapshot(target: Path) -> dict[str, tuple[int, int, int, int]]:
        result: dict[str, tuple[int, int, int, int]] = {}
        for path in (target, *target.rglob("*")):
            value = path.lstat()
            if path.is_dir():
                continue
            result[str(path.relative_to(target.parent))] = (
                value.st_dev, value.st_ino, value.st_size,
                int(hashlib.sha256(path.read_bytes()).hexdigest()[:16], 16),
            )
        return result
