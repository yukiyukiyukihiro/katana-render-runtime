from __future__ import annotations
import shutil
import tempfile
import unittest
from pathlib import Path
from update_performance_harness_lock_cases_support import MODULE


class UpdateHtmlPerformanceHarnessLockFixture(unittest.TestCase):
    @staticmethod
    def retained_parent() -> bytes:
        registry = "registry+https://github.com/rust-lang/crates.io-index"
        return (
            'version = 4\n[[package]]\nname = "krr-html-performance-harness"\n'
            'version = "0.1.0"\n'
            'dependencies = ["utf8_iter", "crc32fast", "flate2", "smallvec", "image-webp", "katana-render-runtime"]\n'
            '[[package]]\nname = "katana-render-runtime"\nversion = "0.4.24"\n'
            'dependencies = ["sdk-only", "flate2"]\n'
            f'[[package]]\nname = "sdk-only"\nversion = "1.0.0"\nsource = "{registry}"\n'
            f'checksum = "{"f" * 64}"\n'
            f'[[package]]\nname = "utf8_iter"\nversion = "1.0.4"\nsource = "{registry}"\n'
            f'checksum = "{"a" * 64}"\n'
            f'[[package]]\nname = "crc32fast"\nversion = "1.5.3"\nsource = "{registry}"\n'
            f'checksum = "{"b" * 64}"\n'
            f'[[package]]\nname = "flate2"\nversion = "1.1.10"\nsource = "{registry}"\n'
            f'checksum = "{"d" * 64}"\n'
            f'[[package]]\nname = "smallvec"\nversion = "1.16.4"\nsource = "{registry}"\n'
            f'checksum = "{"e" * 64}"\n'
            f'[[package]]\nname = "image-webp"\nversion = "0.2.4"\nsource = "{registry}"\n'
            f'checksum = "{"7" * 64}"\n'
        ).encode()

    @staticmethod
    def fixture() -> tuple[Path, Path]:
        root = Path(tempfile.mkdtemp())
        harness = root / MODULE.HARNESS_MANIFEST.parent
        harness.mkdir(parents=True)
        (harness / "Cargo.lock").write_bytes(UpdateHtmlPerformanceHarnessLockFixture.retained_parent())
        (root / "Cargo.lock").write_bytes(UpdateHtmlPerformanceHarnessLockFixture.retained_parent())
        gate = root / MODULE.GATE
        gate.parent.mkdir(parents=True)
        gate.write_text('LOCK_SHA = "' + "0" * 64 + '"\n', encoding="utf-8")
        return root, gate

    def keep_fixture(self) -> tuple[Path, Path]:
        root, gate = self.fixture()
        self.addCleanup(shutil.rmtree, root)
        return root, gate
