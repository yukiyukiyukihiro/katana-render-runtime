from __future__ import annotations
from pathlib import Path
import tempfile
import unittest
import html_performance_observer_artifact as artifact


class ObserverArtifactFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.gn_out = self.root / "gn-out"
        self.gn_out.mkdir()
        (self.gn_out / "gen").mkdir()
        self.binary = self.gn_out / "headless_shell"
        self.binary.write_bytes(b"observer executable fixture")
        self.binary.chmod(0o755)
        (self.gn_out / "gen/resource.pak").write_bytes(b"resource fixture")
        self.license_root = self.root / "license"
        self.license_root.mkdir()
        self.license_file = self.license_root / "LICENSE.headless_shell"
        self.license_file.write_bytes(b"license fixture")
        self.runtime_deps = self.root / "runtime_deps"
        self.runtime_deps.write_text(
            "headless_shell\ngen/resource.pak\nheadless_shell\n",
            encoding="utf-8",
        )
        self.archive = self.root / "out/observer.tar.gz"
        self.manifest = self.root / "out/manifest.json"
        self.archive.parent.mkdir()

    def create(self) -> artifact.ArtifactSummary:
        return artifact.create_artifact(
            self.runtime_deps,
            self.gn_out,
            self.license_file,
            self.archive,
            self.manifest,
        )
