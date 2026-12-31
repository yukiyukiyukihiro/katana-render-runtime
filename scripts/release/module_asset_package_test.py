from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from module_asset_package import verify_assets
from published_arista import verify_arista_files


class AssetPackageTest(TestCase):
    def setUp(self) -> None:
        self.runtime = {"vendor/drawio/32.8.0/LICENSE", "vendor/drawio/32.8.0/drawio.min.js.sha256"}
        self.assets = {
            "assets/drawio.min.js.br", "assets/drawio-arista-resources.bin.br", "assets/licenses/drawio/LICENSE",
        }

    def test_published_layout(self) -> None:
        verify_assets(self.runtime, self.assets)

    def test_each_file_is_required_in_its_package(self) -> None:
        for path in self.runtime | self.assets:
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "missing"):
                verify_assets(self.runtime ^ {path}, self.assets ^ {path})

    def test_rejects_uncompressed_assets_and_duplicate_resources(self) -> None:
        with self.assertRaisesRegex(ValueError, "uncompressed"):
            verify_assets(self.runtime, self.assets | {"assets/drawio.min.js"})
        with self.assertRaisesRegex(ValueError, "duplicate"):
            verify_assets(self.runtime | {"assets/drawio-arista-resources.bin.br"}, self.assets)

    def test_modified_arista_archive_is_rejected(self) -> None:
        with TemporaryDirectory() as temp:
            directory = Path(temp).resolve()
            archive = directory / "assets/drawio-arista-resources.bin.br"
            archive.parent.mkdir()
            archive.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "unexpected published Draw.io asset"):
                verify_arista_files(directory)
