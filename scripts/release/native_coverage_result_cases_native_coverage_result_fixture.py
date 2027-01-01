from __future__ import annotations
import subprocess
import tempfile
import unittest
from pathlib import Path
import native_coverage_result as coverage_result
from native_coverage_result_cases_support import initialize_fixture_repository, write_fixture_report


class NativeCoverageResultFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.tested_sha, self.profile, self.tools = initialize_fixture_repository(self.root)
        self.report_root = self.root / coverage_result.REPORT_DIRECTORY

    def report_path(self, domain: str) -> Path:
        name = "root.json" if domain == "root" else f"{domain}.json"
        return self.report_root / name

    def git(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", *arguments], cwd=self.root, text=True, capture_output=True, check=True)

    def write_report(self, domain: str, count: int, covered: int, percent: float) -> None:
        write_fixture_report(self.root, domain, count, covered, percent)

    def manifest(self) -> coverage_result.JsonObject:
        return coverage_result.create_coverage_result_manifest(
            self.root, self.tested_sha, "b" * 40, self.profile, self.tools,
        )

    def verify(self, manifest: object) -> None:
        coverage_result.verify_local_coverage_result_manifest(
            manifest, self.root, self.tested_sha, "b" * 40, self.profile, self.tools,
        )

    def verify_without_reports(self, manifest: object) -> None:
        coverage_result.verify_coverage_result_manifest(
            manifest, self.root, self.tested_sha, "b" * 40, self.profile, self.tools,
        )
