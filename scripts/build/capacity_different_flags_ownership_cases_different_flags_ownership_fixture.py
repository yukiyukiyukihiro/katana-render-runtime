from __future__ import annotations
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from cargo_capacity_guard_different_flags_ownership import (
    DifferentFlagsOwnership, create_different_flags_ownership, different_flags_groups,
)
from cargo_capacity_guard_lock import _fingerprint_files


class DifferentFlagsOwnershipFixture(unittest.TestCase):
    def fingerprint(self, digest: str, flags: list[str], rustc: int = 7) -> Path:
        parent = self.profile / ".fingerprint" / ("demo-" + digest)
        parent.mkdir(parents=True)
        path = parent / "lib-demo.json"
        path.write_text(json.dumps({"rustflags": flags, "rustc": rustc, "compile_kind": 0}))
        return path

    def setUp(self) -> None:
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.target = self.root / "target"
        self.profile = self.target / "debug"
        self.deps = self.profile / "deps"
        self.deps.mkdir(parents=True)
        self.manifest = self.root / "Cargo.toml"
        self.source = self.root / "lib.rs"
        self.manifest.write_text("[package]\nname='demo'\nversion='0.1.0'\n")
        self.source.write_text("pub fn demo() {}\n")
        self.metadata: dict[str, object] = {"packages": [{"name": "demo", "manifest_path": str(self.manifest),
            "targets": [{"name": "demo", "kind": ["lib"], "src_path": str(self.source)}]}]}
        self.standard = self.fingerprint("1" * 16, ["-D", "warnings"])
        self.empty = self.fingerprint("2" * 16, [])
        self.archive = self.deps / ("libdemo-" + "2" * 16 + ".rlib")
        self.archive.write_bytes(b"reproducible library cache")
        self.protected = self.deps / ("libdemo-" + "1" * 16 + ".rlib")
        self.protected.write_bytes(b"standard required output")
        self.standard_dylib = self.deps / ("libdemo-" + "1" * 16 + ".dylib")
        self.standard_dylib.write_bytes(b"standard dynamic library")
        self.linked_metadata = self.deps / ("libdemo-" + "1" * 16 + ".rmeta")
        self.linked_metadata.write_bytes(b"metadata paired with a link output")
        self.standard_metadata_fingerprint = self.fingerprint("4" * 16, ["-D", "warnings"])
        self.standard_metadata = self.deps / ("libdemo-" + "4" * 16 + ".rmeta")
        self.standard_metadata.write_bytes(b"standard metadata output")
        self.session = self.profile / "incremental/demo-0000000000001" / ("s-0000000001-0000001-" + "a" * 25)
        self.session.mkdir(parents=True)
        (self.session.parent / "s-0000000001-0000001.lock").write_bytes(b"")
        self.metadata_cache = self.session / "metadata.rmeta"
        self.metadata_cache.write_bytes(b"optional metadata")
        self.metadata_alias = self.deps / ("libdemo-" + "2" * 16 + ".rmeta")
        os.link(self.metadata_cache, self.metadata_alias)
        for name in ("dep-graph.bin", "query-cache.bin", "work-products.bin"):
            (self.session / name).write_bytes(b"index")
        self.cargo = frozenset({self.standard, self.empty, self.metadata_cache, self.standard_metadata_fingerprint})
        self.sweep = frozenset({self.archive, self.metadata_alias, self.linked_metadata,
                                self.standard_metadata, self.standard_dylib})
        self.environment = patch.dict(os.environ, {"RUSTFLAGS": "-D warnings"})
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def proof(self, cargo: frozenset[Path] | None = None, sweep: frozenset[Path] | None = None,
              *, include_standard_metadata: bool = False) -> DifferentFlagsOwnership:
        return create_different_flags_ownership(self.root, self.target, self.metadata,
            self.cargo if cargo is None else cargo, self.sweep if sweep is None else sweep,
            lambda: None, include_standard_metadata=include_standard_metadata)

    def groups(self, proof: DifferentFlagsOwnership | None = None,
               protected: set[tuple[int, int]] | None = None, references: tuple[Path, ...] = ()) -> int:
        files = _fingerprint_files(self.target, self.target.stat().st_dev)[0]
        return len(different_flags_groups(self.proof() if proof is None else proof, files,
                                         set() if protected is None else protected, references))
