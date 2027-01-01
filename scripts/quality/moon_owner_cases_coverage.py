from __future__ import annotations
import moon_probe_coverage
import tempfile
from unittest.mock import patch
from pathlib import Path
from typing import cast
from moon_owner_cases_fixture import MoonOwnerFixtureBase


class MoonOwnerCoverageTest(MoonOwnerFixtureBase):
    def test_coverage_producers_require_disjoint_reports_and_local_receipts(self) -> None:
        valid = {
            "unit-test": {
                "command": ["just", "root-test-and-coverage"],
                "deps": ["performance-coverage"],
                "outputs": [
                    "tmp/quality/standalone-performance-coverage/root.json",
                    "tmp/quality/standalone-performance-coverage/root-local-result.json",
                ],
                "checks": [{
                    "check": "fingerprint", "script": "just native-coverage-cache-key root",
                    "hash": "stdout",
                }],
            },
            "coverage": {"command": ["just", "coverage-result-check"],
                         "deps": ["unit-test"]},
            "check": {"deps": ["heavy-native", "runtime-asset-script-test",
                               "automation-contract-test", "build-capacity-check"]},
            "performance-coverage": {
                "command": ["just", "performance-harness-coverage"],
                "deps": ["heavy-native", "check"],
                "outputs": [
                    "tmp/quality/standalone-performance-coverage/baseline.json",
                    "tmp/quality/standalone-performance-coverage/candidate.json",
                    "tmp/quality/standalone-performance-coverage/performance-local-result.json",
                ],
                "checks": [{
                    "check": "fingerprint", "script": "just native-coverage-cache-key performance",
                    "hash": "stdout",
                }],
            },
        }
        moon_probe_coverage.validate_root_test_coverage_contract(valid)
        justfile = (Path(__file__).resolve().parents[2] / "Justfile").read_text()
        cache_key_marker = "\nnative-coverage-cache-key producer:\n"
        cache_key_prefix, cache_key_body = justfile.split(cache_key_marker, 1)
        private_marker = "\n[private]\nperformance-harness-coverage-run:\n"
        public_prefix, private_body = justfile.split(private_marker, 1)
        mutations = [
            (
                "coverage producer order reversed",
                justfile.replace(
                    "    just performance-harness-coverage\n    just root-test-and-coverage\n",
                    "    just root-test-and-coverage\n    just performance-harness-coverage\n",
                    1,
                ),
            ),
            (
                "coverage aggregation bypassed",
                justfile.replace(
                    'python3 scripts/release/native_coverage_local_aggregate.py --repo "{{REPO_ROOT}}"',
                    "true",
                    1,
                ),
            ),
            (
                "public recipe bypasses lock wrapper",
                justfile.replace(
                    "CARGO={{quote(CARGO)}} TEST_THREADS={{quote(TEST_THREADS)}} python3 scripts/hooks/run_locked_command.py --performance-coverage",
                    "just performance-harness-coverage-run",
                    1,
                ),
            ),
            (
                "cache key omits producer environment",
                cache_key_prefix
                + cache_key_marker
                + cache_key_body.replace(
                    "CARGO={{quote(CARGO)}} TEST_THREADS={{quote(TEST_THREADS)}} ",
                    "",
                    1,
                ),
            ),
            (
                "cache key changes CARGO override",
                cache_key_prefix
                + cache_key_marker
                + cache_key_body.replace("CARGO={{quote(CARGO)}}", "CARGO=cargo", 1),
            ),
            (
                "cache key changes thread override",
                cache_key_prefix
                + cache_key_marker
                + cache_key_body.replace(
                    "TEST_THREADS={{quote(TEST_THREADS)}}",
                    "TEST_THREADS=1",
                    1,
                ),
            ),
            (
                "performance wrapper omits producer environment",
                justfile.replace(
                    "CARGO={{quote(CARGO)}} TEST_THREADS={{quote(TEST_THREADS)}} python3 scripts/hooks/run_locked_command.py --performance-coverage",
                    "python3 scripts/hooks/run_locked_command.py --performance-coverage",
                    1,
                ),
            ),
            (
                "private producer marker missing",
                justfile.replace(
                    private_marker,
                    "\nperformance-harness-coverage-run:\n",
                    1,
                ),
            ),
            (
                "candidate coverage arm missing",
                public_prefix
                + private_marker
                + private_body.replace("--features candidate", "--features baseline", 1),
            ),
        ]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for label, changed_justfile in mutations:
                with self.subTest(binding=label):
                    (root / "Justfile").write_text(changed_justfile)
                    with patch.object(moon_probe_coverage, "ROOT", root):
                        with self.assertRaises(AssertionError):
                            moon_probe_coverage.validate_root_test_coverage_contract(valid)
        for task, field, replacement in [
            ("unit-test", "deps", ["runtime-asset-script-test"]),
            ("unit-test", "deps", ["coverage"]),
            ("coverage", "deps", ["performance-coverage"]),
            ("coverage", "deps", []),
            ("performance-coverage", "deps", ["unit-test"]),
            ("performance-coverage", "deps", ["heavy-native"]),
            ("check", "deps", ["heavy-native", "automation-contract-test",
                               "build-capacity-check"]),
            ("unit-test", "outputs", ["tmp/quality/standalone-performance-coverage/root.json"]),
            ("performance-coverage", "outputs", ["tmp/quality/standalone-performance-coverage/baseline.json"]),
            ("unit-test", "checks", [{"check": "fingerprint", "script": "true", "hash": "stdout"}]),
            ("performance-coverage", "checks", [{"check": "fingerprint", "script": "true", "hash": "stdout"}]),
        ]:
            changed = {name: dict(value) for name, value in
                       cast(dict[str, dict[str, object]], valid).items()}
            changed[task][field] = replacement
            with self.subTest(task=task, field=field):
                with self.assertRaises(AssertionError):
                    moon_probe_coverage.validate_root_test_coverage_contract(dict(changed))
