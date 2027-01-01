from __future__ import annotations
import json
import tempfile
import time
import unittest
from pathlib import Path
from collections.abc import Callable
from unittest.mock import patch
import cargo_capacity_guard_native_cli_observation as native_guard
import produce_html_performance_evidence as owner
import produce_raster_process_evidence as producer


class RasterProcessFixtureBase(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.repo_root = Path(__file__).resolve().parents[2]
        self.executable = Path("/bin/sh").resolve(strict=True)
        self.attempt = self.root / "attempt"
        self.attempt.mkdir()
        self.config = self.root / "config.json"
        self.receipt = self.attempt / "raster-production-receipt.json"
        self.receipt.write_bytes(b"diagnostic receipt\n")
        self.config.write_text(json.dumps({
            "schema": producer.SESSION_SCHEMA, "diagnosticOnly": True, "accepted": False,
            "role": "official", "attempt": str(self.attempt), "nonce": "config-nonce",
            "inventory": ["unit"], "outputDir": str(self.root / "output"),
            "observerPython": str(self.root / "observer.py"), "endpoints": [],
        }))
        self.config_sha = native_guard.file_record(self.config)["sha256"]
        self.started_ns = time.time_ns() - 1_000_000_000
        self.ended_ns = time.time_ns() + 1_000_000_000
        self.browser_pid = 101
        self.browser_start = "1770000000.000000"
        self.collector_reaped = True

    def owner_result(self, *, pid: int = 101, exit_code: int = 0,
                     reaped: bool = True, raw_fds_closed: bool = True) -> owner.NativeCliCommandEvidence:
        lifecycle_path = self.attempt / "lifecycle.json"
        lifecycle_path.write_text(json.dumps({
            "schema": "krr-performance-command-lifecycle-v1", "identity": {"pid": pid},
            "groupClosed": True, "rawFdsClosed": raw_fds_closed, "failure": None,
            "cleanupFailure": None, "exitCode": exit_code,
        }))
        lifecycle = native_guard.file_record(lifecycle_path)
        observation = {
            "argv": [str(self.executable), "run", "scripts/mermaid/diagram-update.ts"],
            "stdout": {"path": str(self.attempt / "stdout.raw"), "sha256": "0" * 64, "size": 0},
            "stderr": {"path": str(self.attempt / "stderr.raw"), "sha256": "0" * 64, "size": 0},
            "label": "mermaid-raster-official", "cwd": str(self.root), "attemptToken": "a" * 64,
            "environment": {}, "environmentSha256": "0" * 64, "pid": pid,
            "actualExit": exit_code, "startedNs": str(self.started_ns), "endedNs": str(self.ended_ns),
            "reaped": reaped, "errors": [],
        }
        return owner.NativeCliCommandEvidence(observation, lifecycle)

    def write_browser(self, *, producer_pid: int = 101, producer_start: str = "1770000000.000000",
                      collector_reaped: bool = True, distinct_collectors: bool = True) -> None:
        browser = {
            "pid": 103, "parentPid": producer_pid, "startIdentity": "1770000001.000000",
            "executablePath": str(self.executable), "argv": [str(self.executable), "--headless"],
        }
        producer_row: dict[str, object] = {"pid": producer_pid, "parentPid": 1, "startIdentity": producer_start}
        endpoint_identity = {"path": str(self.executable), "canonical": str(self.executable), "sha256": "0" * 64,
                             "size": 1, "dev": "1", "ino": "1", "mode": 0o100755}
        for index in range(2):
            collector_pid = 104 + index if distinct_collectors else 104
            measurement: dict[str, object] = {
                "schema": "katana-macos-owned-browser-process-v1", "platform": "darwin",
                "browser": browser, "producer": producer_row,
                "parentChain": [{"pid": producer_pid, "parentPid": 1, "startIdentity": producer_start}],
                "collector": {"pid": collector_pid, "parentPid": producer_pid,
                               "startIdentity": f"1770000001.{100000 + index:06d}"},
                "beforeEndEqual": True,
            }
            value = {
                "schema": producer.IDENTITY_SCHEMA, "role": "official", "attempt": str(self.attempt),
                "nonce": "config-nonce", "cdpBrowserPid": 103, "osMeasurement": measurement,
                "collectorExitCode": 0, "collectorReaped": collector_reaped, "collectorPid": collector_pid,
                "python": {}, "collector": {},
                "endpoint": {"name": "actual-browser", "kind": "browser", "version": "unit",
                             "before": endpoint_identity, "end": endpoint_identity},
            }
            (self.attempt / f"browser-identity-{index}.json").write_text(json.dumps(value))

    def run_binding(self, result: owner.NativeCliCommandEvidence,
                    mutate: Callable[[], None] | None = None) -> None:
        def run_owner(*_args: object, **_kwargs: object) -> owner.NativeCliCommandEvidence:
            self.write_browser(producer_pid=self.browser_pid, producer_start=self.browser_start,
                               collector_reaped=self.collector_reaped)
            if mutate is not None:
                mutate()
            return result
        with patch.object(owner, "observe_native_cli_command", side_effect=run_owner):
            producer.bind_process_evidence(
                self.repo_root, self.config, str(self.config_sha), "official", self.executable,
                self.root, self.root, self.root / "output", "*.md", self.executable, self.executable,
            )
