from __future__ import annotations
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
import uuid
from pathlib import Path
from typing import cast
import native_nextest_coverage_commands as coverage_commands
import native_nextest_retry_artifacts as retry_artifacts
import native_nextest_root_coverage as root_coverage
from native_nextest_retry_library_contract_cases_support import FIXTURE_LOCK, FIXTURE_MANIFEST, FIXTURE_SOURCE, REPO, RUN_ID_RE


class ProcessFixture(unittest.TestCase):
    def _write_fixture(self) -> None:
        (self.root / "src").mkdir()
        (self.root / "Cargo.toml").write_text(FIXTURE_MANIFEST, encoding="utf-8")
        (self.root / "Cargo.lock").write_text(FIXTURE_LOCK, encoding="utf-8")
        (self.root / "src/lib.rs").write_text(FIXTURE_SOURCE, encoding="utf-8")

    def setUp(self) -> None:
        evidence_parent = REPO / "tmp/quality/native-nextest-library-contract"
        evidence_parent.mkdir(parents=True, exist_ok=True)
        self.evidence = evidence_parent / str(uuid.uuid4())
        self.evidence.mkdir()
        print(f"Nextest library contract evidence: {self.evidence}")
        self.temporary = tempfile.TemporaryDirectory(prefix="krr-nextest-retry-library-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.state = self.root / "fixture-state"
        self.target = self.root / "target"
        self.cov_target = self.target / "llvm-cov-target"
        self.nextest_state = self.target / "nextest-root-state"
        self.fixture_toolchain = subprocess.check_output(
            ["rustup", "show", "active-toolchain"], cwd=REPO, text=True,
        ).split()[0]
        self._write_fixture()

    def _environment(self, attempt: str) -> dict[str, str]:
        environment = dict(os.environ)
        environment.pop("LLVM_PROFILE_FILE", None)
        environment["RUSTUP_TOOLCHAIN"] = self.fixture_toolchain
        environment.pop("CARGO_BUILD_BUILD_DIR", None)
        environment.pop("CARGO_LLVM_COV_BUILD_DIR", None)
        environment["CARGO_TARGET_DIR"] = str(self.target)
        environment["CARGO_LLVM_COV_TARGET_DIR"] = str(self.cov_target)
        environment["NEXTEST_STATE_DIR"] = str(self.nextest_state)
        environment["CARGO_TERM_COLOR"] = "never"
        environment["LLVM_PROFILE_FILE_NAME"] = f"retry-{attempt}-%4m.profraw"
        environment["RETRY_FIXTURE_STATE"] = str(self.state)
        return environment

    def _completed_process(
        self, logs: Path, argv: list[str], code: int,
    ) -> subprocess.CompletedProcess[str]:
        stdout = (logs / "stdout.raw").read_text(encoding="utf-8", errors="replace")
        stderr = (logs / "stderr.raw").read_text(encoding="utf-8", errors="replace")
        return subprocess.CompletedProcess(argv, code, stdout, stderr)

    def _execute(
        self, arguments: list[str], stage: str, cwd: Path, environment: dict[str, str],
    ) -> subprocess.CompletedProcess[str]:
        cargo = shutil.which("cargo")
        if cargo is None:
            self.fail("cargo executable is required")
        argv = [cargo, *arguments]
        code = root_coverage._execute(self.evidence, stage, argv, cwd, environment)
        return self._completed_process(self.evidence / stage, argv, code)

    def _run(self, arguments: list[str], attempt: str) -> subprocess.CompletedProcess[str]:
        return self._execute(arguments, attempt, self.root, self._environment(attempt))

    def _nextest_arguments(self, parent: str | None) -> list[str]:
        return [
            *coverage_commands.nextest_arguments(REPO, "1", parent),
            "--manifest-path",
            str(self.root / "Cargo.toml"),
        ]

    def _run_id(self, result: subprocess.CompletedProcess[str]) -> str:
        matches: set[str] = set(RUN_ID_RE.findall(result.stdout + result.stderr))
        self.assertEqual(len(matches), 1, result.stdout + result.stderr)
        run_id = next(iter(matches))
        self.assertIsInstance(run_id, str)
        return run_id

    def _profile_files(self) -> dict[Path, bytes]:
        return {
            path.relative_to(self.cov_target): path.read_bytes()
            for path in self.cov_target.rglob("*.profraw")
        }

    def _profile_data_hashes(self) -> dict[Path, str]:
        return {
            path.relative_to(self.cov_target): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in self.cov_target.rglob("*.profdata")
        }

    def _compiled_test_hashes(self) -> dict[Path, str]:
        # Cargoの中間成果物の配置はツールchainとtargetで異なる。
        # 使い捨てfixtureのcoverage出力だけから同名の実行ファイルを取得する。
        return {
            path.relative_to(self.cov_target): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(self.cov_target.rglob("native_nextest_retry_fixture-*"))
            if path.is_file() and os.access(path, os.X_OK) and path.suffix in {"", ".exe"}
        }

    def _assert_fixture_counts(self, passed: str, failed: str) -> None:
        self.assertEqual((self.state / "passed-count").read_text(), passed)
        self.assertEqual((self.state / "failed-count").read_text(), failed)

    def _run_initial_failed_attempt(self) -> tuple[str, dict[str, object], dict[Path, bytes]]:
        first = self._run(self._nextest_arguments(None), "first")
        self.assertEqual(first.returncode, 100, first.stdout + first.stderr)
        run_id = self._run_id(first)
        self._assert_fixture_counts("1", "1")
        snapshot = retry_artifacts.snapshot(self.root, run_id)
        self.assertTrue(retry_artifacts.verify_snapshot(self.root, snapshot))
        profiles = self._profile_files()
        self.assertTrue(profiles, "initial test run did not retain LLVM profiles")
        return run_id, snapshot, profiles

    def _require_tools(self) -> None:
        for name, arguments in (
            ("llvm-cov-version", ["llvm-cov", "--version"]),
            ("nextest-version", ["nextest", "--version"]),
        ):
            result = self._execute(arguments, name, REPO, dict(os.environ))
            self.assertEqual(result.returncode, 0, result.stderr)
            if name == "llvm-cov-version":
                self.assertEqual(result.stdout.strip(), "cargo-llvm-cov 0.9.4")

    def _coverage_report(self, stage: str, archive: Path | None = None) -> dict[str, object]:
        report_path = self.evidence / f"{stage}.json"
        arguments = [
            "llvm-cov", "report", "--workspace", "--profile", "krr-coverage", "--locked",
            "--json", "--output-path", str(report_path),
        ]
        if archive is not None:
            arguments.extend(["--nextest-archive-file", str(archive)])
        result = self._run(arguments, f"{stage}-command")
        self.assertEqual(result.returncode, 0, result.stderr)
        value = json.loads(report_path.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            self.fail("llvm-cov report is not a JSON object")
        return cast(dict[str, object], value)
