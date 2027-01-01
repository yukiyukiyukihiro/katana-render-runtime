"""配布ファイルの所有者が変わっても従来の必須ファイルと禁止条件を維持する。"""
from __future__ import annotations

import hashlib
import io
import tarfile
import tempfile
import unittest
from pathlib import Path

from module_package_contract import (
    BOOTSTRAP, GENERATED, MERMAID_JS, PROBES, RAW_IMAGES, RESOURCES, RUNTIME, join_bootstrap, verify_archive,
    repository_html_bootstrap, verify_bundles, verify_owner, verify_runtime,
)

MERMAID = "katana-render-mermaid"
HTML = "katana-render-html"


class ModulePackageContractTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.files: dict[str, bytes] = {}

    def resource(self, name: str, data: bytes) -> None:
        path = self.root / RUNTIME / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        self.files[name] = data

    def test_probe_fixture_loss(self) -> None:
        verify_runtime(PROBES)
        for name in PROBES:
            with self.assertRaisesRegex(ValueError, "probe"):
                verify_runtime(set(PROBES) - {name})

    def test_no_runtime_duplicates(self) -> None:
        for name in [RAW_IMAGES + "image.png", MERMAID_JS, MERMAID_JS + ".br",
                     "vendor/plantuml/test/plantuml.jar", *RESOURCES.values()]:
            with self.assertRaisesRegex(ValueError, "duplicate"):
                verify_runtime([*PROBES, name])

    def test_drawio_raw_images(self) -> None:
        with self.assertRaisesRegex(ValueError, "raw images"):
            verify_owner(self.root, "katana-render-drawio", [RAW_IMAGES + "image.png"], bytes_from_empty)

    def test_separate_manifest_per_owner(self) -> None:
        data = b"runtime"
        self.files[f"{GENERATED}/mermaid-runtime.min.js"] = data
        self.files[f"{GENERATED}/zenuml-runtime.min.js"] = data
        names = ("zenuml", "mermaid")
        rows = [f"{hashlib.sha256(data).hexdigest()}  {name}-runtime.min.js" for name in names]
        for malformed in [rows[1:], [*rows, rows[0]], [rows[0], rows[0]], [*rows, "unknown"]]:
            self.files[f"{GENERATED}/runtime-bundles.sha256"] = "\n".join(malformed).encode()
            with self.assertRaisesRegex(ValueError, "checksums"):
                verify_bundles(names, self.files.__getitem__)
        self.files[f"{GENERATED}/runtime-bundles.sha256"] = "\n".join(rows).encode()
        self.resource(RESOURCES[MERMAID], b"assets")
        self.resource(MERMAID_JS + ".br", b"compressed")
        verify_owner(self.root, MERMAID, self.files.keys(), self.files.__getitem__)
        self.files[f"{GENERATED}/zenuml-runtime.min.js"] = b"different"
        with self.assertRaisesRegex(ValueError, "checksums"):
            verify_owner(self.root, MERMAID, self.files.keys(), self.files.__getitem__)

    def test_plantuml_must_not_include_jar(self) -> None:
        for files in [[], ["vendor/plantuml/1.0/plantuml.jar.sha256", "vendor/plantuml/1.0/plantuml.jar"]]:
            with self.assertRaisesRegex(ValueError, "no JAR"):
                verify_owner(self.root, "katana-render-plantuml", files, bytes_from_empty)

    def html_archive(self, entries: list[str], version: str = "0.1.0") -> None:
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode="w:gz") as archive:
            for name in entries:
                item = tarfile.TarInfo(f"{HTML}-{version}/{name}")
                data = self.files.get(name, b"unexpected")
                item.size = len(data)
                archive.addfile(item, io.BytesIO(data))
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode="r:gz") as archive:
            verify_archive(self.root, HTML, version, archive)

    def test_html_uses_verified_archive_members(self) -> None:
        path = RESOURCES[HTML]
        repository = Path(__file__).resolve().parents[2]
        directory = repository / RUNTIME / BOOTSTRAP
        for part in directory.iterdir():
            self.resource(BOOTSTRAP + part.name, part.read_bytes())
        self.files[path] = repository_html_bootstrap(repository)
        self.html_archive([path])
        self.files[path] = b"modified"
        with self.assertRaisesRegex(ValueError, "differs"):
            self.html_archive([path])
        for members in [[], [path, path], [path, "../elsewhere"]]:
            with self.assertRaises(ValueError):
                self.html_archive(members)

    def test_split_dom_is_owned_only_by_the_html_package(self) -> None:
        for path in ("sources.list", "01.js"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "duplicate"):
                verify_runtime([*PROBES, BOOTSTRAP + path])

    def test_current_html_package_requires_the_split_sources(self) -> None:
        path = RESOURCES[HTML]
        self.resource(path, b"bootstrap")
        with self.assertRaisesRegex(ValueError, "split DOM"):
            self.html_archive([path], version="0.4.28")

    def test_split_dom_joins_only_the_reviewed_object_boundary(self) -> None:
        fragments = [b"x\n"] * 24
        fragments[6] = b"const __krrElementPrototype = {\nkey: 1,\n};\n"
        fragments[7] = b"const __krrElementPrototype = {\nmethod() {}\n};\n"
        expected = b"const __krrElementPrototype = {\nkey: 1,\nmethod() {}\n};\n"
        self.assertEqual(join_bootstrap(fragments), b"x\n" * 6 + expected + b"x\n" * 16)
        for index in (0, 6, 7, 23):
            changed = fragments.copy()
            changed[index] = b"invalid" if index in (6, 7) else b""
            with self.subTest(index=index), self.assertRaises(ValueError):
                join_bootstrap(changed)
        with self.assertRaises(ValueError):
            join_bootstrap(fragments[:-1])

    def test_split_dom_rejects_two_sources_and_unreviewed_builds(self) -> None:
        path = RESOURCES[HTML]
        self.resource(path, b"bootstrap")
        manifest = BOOTSTRAP + "sources.list"
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            self.html_archive([path, manifest, "build.rs"])
        with self.assertRaisesRegex(ValueError, "unreviewed"):
            self.html_archive([manifest, "build.rs"])


def bytes_from_empty(path: str) -> bytes:
    raise AssertionError(f"unexpected resource: {path}")


if __name__ == "__main__":
    unittest.main()
