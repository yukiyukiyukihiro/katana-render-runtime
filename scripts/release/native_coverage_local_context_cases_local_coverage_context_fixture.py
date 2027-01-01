from __future__ import annotations
import unittest
from pathlib import Path


class LocalCoverageContextFixture(unittest.TestCase):
    def _external_metadata_fixture(self, root: Path, count: int) -> tuple[Path, list[Path], dict[str, object]]:
        repo = root / "repo"
        repo.mkdir()
        package_roots = [root / "registry" / f"fixture-{index}" for index in range(count)]
        packages: list[dict[str, object]] = []
        nodes: list[dict[str, object]] = []
        for index, package_root in enumerate(package_roots):
            package_root.mkdir(parents=True)
            manifest = package_root / "Cargo.toml"
            manifest.write_text(f"[package]\nname='fixture{index}'\nversion='1.0.0'\n")
            package_id = f"registry+https://example.invalid#index#fixture{index}@1.0.0"
            packages.append({"id": package_id, "name": f"fixture{index}", "version": "1.0.0",
                             "source": "registry+https://example.invalid#index",
                             "manifest_path": str(manifest)})
            nodes.append({"id": package_id, "features": [], "deps": []})
        return repo, package_roots, {"packages": packages, "resolve": {"nodes": nodes}}
