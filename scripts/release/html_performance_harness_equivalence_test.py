"""The historical harness accepts only the proven RSS extraction."""
from __future__ import annotations

import functools
import hashlib
import io
import subprocess
import unittest
from pathlib import Path

import html_performance_harness_equivalence as equivalence


PRE_RETENTION = "a6b21479204f13feb41eeb3e668c97b0781ab7e0"
PUBLISHED_PROBE = "06eb812c91706c62b8b83f58fad2ce2d9aaeee98"
SPLIT_PROBE = "e361800c1d1c7a034bc621ae00937421e1bdac6b"


@functools.cache
def _historical_blobs(revision: str) -> tuple[tuple[str, bytes], ...]:
    root = Path(__file__).resolve().parents[2]
    git = ["git", "--no-replace-objects"]
    tree = subprocess.check_output(
        [*git, "ls-tree", "-rz", revision, "--", equivalence.ROOT], cwd=root,
    )
    entries = [row.split(b"\t", 1) for row in tree.split(b"\0") if row]
    blobs = [(meta.split()[2], path.decode()) for meta, path in entries]
    stream = io.BytesIO(subprocess.check_output(
        [*git, "cat-file", "--batch"], input=b"".join(oid + b"\n" for oid, _ in blobs), cwd=root,
    ))
    result = []
    for oid, path in blobs:
        actual, kind, size = stream.readline().split()
        if actual != oid or kind != b"blob":
            raise ValueError(f"unexpected historical blob: {path}")
        content = stream.read(int(size))
        if len(content) != int(size) or stream.read(1) != b"\n":
            raise ValueError(f"incomplete historical blob: {path}")
        result.append((path, content))
    if not result or stream.read():
        raise ValueError("unexpected historical harness inventory")
    return tuple(result)


def harness_sources(revision: str) -> dict[str, bytes]:
    # 負例で書き換える辞書をテスト間で共有しない。
    return dict(_historical_blobs(revision))


class HarnessEquivalenceTest(unittest.TestCase):
    def setUp(self) -> None:
        old_main = ("mod provenance;\nuse provenance::{arm_name, hex_digest, provenance};\n"
                    + equivalence._CONSTANTS
                    + "fn phase() { let peak_rss_bytes = peak_rss_bytes()?; }\n"
                    + equivalence._FUNCTION + "\n")
        current_main = ("mod provenance;\nmod rss;\n"
                        "use provenance::{arm_name, hex_digest, provenance};\nuse rss::ProcessRss;\n"
                        "fn phase() { let peak_rss_bytes = ProcessRss::peak_bytes()?; }\n")
        rss = (equivalence._CONSTANTS + "\npub(crate) struct ProcessRss;\n\nimpl ProcessRss {\n"
               "    pub(crate) fn peak_bytes() -> Result<u64, Box<dyn std::error::Error>> {\n"
               "        /* WHY: 同じgetrusageのピークRSSを保ち、ABIとOSエラー処理は既存ライブラリへ委譲する。 */\n"
               "        let usage = nix::sys::resource::getrusage(nix::sys::resource::UsageWho::RUSAGE_SELF)?;\n"
               "        let value = u64::try_from(usage.max_rss())?;\n"
               "        Ok(value.saturating_mul(BYTES_PER_RSS_UNIT))\n    }\n}\n")
        manifest = b'[package]\nname = "krr-html-performance-harness"\nversion = "0.1.0"\n'
        new_manifest = (manifest + b'default-run = "krr-html-performance-harness"\n'
                        b'[[bin]]\nname = "diagram_resource_probe"\npath = "src/bin/diagram_resource_probe.rs"\n')
        other = equivalence.ROOT + "src/measurement.rs"
        self.old = {equivalence.MANIFEST: manifest, equivalence.MAIN: old_main.encode(), other: b"timing"}
        published = harness_sources(PUBLISHED_PROBE)
        self.current = {equivalence.MANIFEST: new_manifest, equivalence.MAIN: current_main.encode(),
                        equivalence.RSS: rss.encode(), equivalence.PROBE: published[equivalence.PROBE],
                        equivalence.PROBE_TEST: published[equivalence.PROBE_TEST],
                        other: b"timing"}

    def verify(self) -> None:
        def records(files: dict[str, bytes]) -> dict[str, tuple[str, int]]:
            return {path: (hashlib.sha256(data).hexdigest(), len(data)) for path, data in files.items()}
        def read(revision: str, path: str) -> bytes:
            return (self.current if revision == "HEAD" else self.old)[path]
        equivalence.verify_harness_sources(records(self.old), records(self.current), "old", read)

    def test_only_rss_extraction_and_independent_diagnostic_are_accepted(self) -> None:
        self.verify()

    def test_split_probe_does_not_qualify_as_the_published_diagnostic(self) -> None:
        self.current[equivalence.PROBE] = harness_sources(SPLIT_PROBE)[equivalence.PROBE]
        with self.assertRaisesRegex(ValueError, "harness diagnostic source differs"):
            self.verify()

    def test_historical_two_file_diagnostic_remains_accepted(self) -> None:
        del self.current[equivalence.PROBE_TEST]
        self.current[equivalence.PROBE] = subprocess.check_output(
            ["git", "--no-replace-objects", "show", "3ac29dd6:" + equivalence.PROBE],
            cwd=Path(__file__).resolve().parents[2],
        )
        self.verify()

    def test_pinned_history_accepts_only_the_reviewed_retention_addition(self) -> None:
        self.old = harness_sources(PRE_RETENTION)
        self.current = harness_sources("fe5b455bdc041a102b4eb9cc0d146380357efb33")
        self.verify()
        for path in ("src/main.rs", "src/retention.rs", "src/retention_tests.rs",
                     "src/measurement.rs", "src/operations.rs", "tests/cli_execution.rs",
                     "tests/cli_execution/retention_contract_tests.rs"):
            full = equivalence.ROOT + path
            with self.subTest(path=path):
                previous = self.current[full]
                self.current[full] += b"\n// unexpected\n"
                with self.assertRaises(ValueError):
                    self.verify()
                self.current[full] = previous
        main = equivalence.ROOT + "src/main.rs"
        previous = self.current[main]
        self.current[main] = previous.replace(b'.arg("--worker")', b'.arg("--workes")', 1)
        self.assertNotEqual(self.current[main], previous)
        with self.assertRaises(ValueError):
            self.verify()
        self.current[main] = previous
        removed = self.current.pop(equivalence.ROOT + "src/retention_tests.rs")
        with self.assertRaises(ValueError):
            self.verify()
        self.current[equivalence.ROOT + "src/retention_tests.rs"] = removed
        self.current[equivalence.ROOT + "src/unknown.rs"] = b"unexpected"
        with self.assertRaises(ValueError):
            self.verify()

    def test_pinned_history_accepts_only_the_reviewed_retention_diagnostic(self) -> None:
        self.old = harness_sources(PRE_RETENTION)
        self.current = harness_sources("e6f040448f2efd3048f59000f8aa90371a467613")
        self.verify()
        old_retention = harness_sources("fe5b455bdc041a102b4eb9cc0d146380357efb33")
        for path, unexpected in (
            (equivalence.MAIN, old_retention[equivalence.MAIN]),
            (equivalence.RETENTION, self.current[equivalence.RETENTION].replace(
                b"DIAGNOSTIC_CYCLES: usize = 100", b"DIAGNOSTIC_CYCLES: usize = 99")),
            (equivalence.RETENTION_TEST, old_retention[equivalence.RETENTION_TEST]),
        ):
            with self.subTest(path=path):
                previous = self.current[path]
                self.assertNotEqual(previous, unexpected)
                self.current[path] = unexpected
                with self.assertRaises(ValueError):
                    self.verify()
                self.current[path] = previous

    def test_reviewed_v026_coverage_delta_preserves_historical_measurement(self) -> None:
        self.old = harness_sources(PRE_RETENTION)
        self.current = harness_sources("e35fff83ca026e6d413fb9176517d048e12f6a9b")
        self.verify()
        for path in (*equivalence._COVERAGE_DELTA, equivalence.MAIN,
                     equivalence.RETENTION, equivalence.ROOT + "src/measurement.rs"):
            with self.subTest(path=path):
                previous = self.current[path]
                self.current[path] += b"\n// unexpected\n"
                with self.assertRaises(ValueError):
                    self.verify()
                self.current[path] = previous
        for path in equivalence._COVERAGE_DELTA:
            with self.subTest(baseline=path):
                previous = self.old[path]
                self.old[path] += b"\n// unexpected\n"
                with self.assertRaises(ValueError):
                    self.verify()
                self.old[path] = previous

    def test_changed_driver_settings_timing_rss_and_unknown_modules_are_rejected(self) -> None:
        mutations = {
            "cargo_feature": (equivalence.MANIFEST, b'\n[features]\nchanged = []\n'),
            "timing": (equivalence.MAIN, b'\nfn timing_changed() {}\n'),
            "rss": (equivalence.RSS, b'\nfn alternate_rss() {}\n'),
            "probe": (equivalence.PROBE, b'\nfn unexpected() {}\n'),
            "probe_test": (equivalence.PROBE_TEST, b'\nfn unexpected() {}\n'),
            "module": (equivalence.ROOT + "src/unknown.rs", b"mod unexpected;"),
        }
        for name, (path, suffix) in mutations.items():
            with self.subTest(name=name):
                previous = self.current.get(path)
                self.current[path] = (previous or b"") + suffix
                with self.assertRaises(ValueError):
                    self.verify()
                if previous is None:
                    del self.current[path]
                else:
                    self.current[path] = previous

    def test_missing_diagnostic_and_modified_default_target_are_rejected(self) -> None:
        probe = self.current.pop(equivalence.PROBE)
        with self.assertRaises(ValueError):
            self.verify()
        self.current[equivalence.PROBE] = probe
        self.current[equivalence.MANIFEST] = self.current[equivalence.MANIFEST].replace(
            b'default-run = "krr-html-performance-harness"', b'default-run = "diagram_resource_probe"')
        with self.assertRaises(ValueError):
            self.verify()
