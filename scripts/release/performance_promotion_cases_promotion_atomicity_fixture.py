from __future__ import annotations
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


class PromotionAtomicityFixture(unittest.TestCase):
    def reuse_fixture(self) -> tuple[Path, Path, Path]:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        bundle = root / "bundle"
        bundle.mkdir()
        (bundle / "bundle.json").write_bytes(b"original")
        request = root / "request.json"
        request.write_bytes(b"request")
        return root, bundle, request
