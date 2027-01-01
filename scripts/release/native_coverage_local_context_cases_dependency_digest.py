from __future__ import annotations
import coverage_dependency_tree
import errno
import os
import threading
from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import native_coverage_local_context as local_context
import native_coverage_local_context_cases_local_coverage_context_fixture


class DependencyDigestCases(native_coverage_local_context_cases_local_coverage_context_fixture.LocalCoverageContextFixture):
    def test_dependency_tree_digest_closes_scandir_descriptors(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "Cargo.toml").write_text("[package]\nname='fixture'\n")
            scanned_fds: list[int] = []
            original_scandir = os.scandir

            def capture_scandir(path: int) -> Iterator[os.DirEntry[str]]:
                scanned_fds.append(path)
                return original_scandir(path)

            with patch.object(os, "scandir", side_effect=capture_scandir):
                local_context._dependency_tree_digest(root)
            self.assertTrue(scanned_fds)
            for descriptor in scanned_fds:
                with self.subTest(descriptor=descriptor), self.assertRaises(OSError) as error:
                    os.fstat(descriptor)
                self.assertEqual(error.exception.errno, errno.EBADF)

    def test_dependency_roots_are_hashed_once_across_resolved_domains(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo = root / "repo"
            package_root = root / "registry" / "fixture-1.0.0"
            repo.mkdir()
            package_root.mkdir(parents=True)
            manifest = package_root / "Cargo.toml"
            manifest.write_text("[package]\nname='fixture'\nversion='1.0.0'\n")
            package_id = "registry+https://example.invalid#index#fixture@1.0.0"
            metadata: dict[str, object] = {
                "packages": [{"id": package_id, "name": "fixture", "version": "1.0.0",
                              "source": "registry+https://example.invalid#index",
                              "manifest_path": str(manifest)}],
                "resolve": {"nodes": [{"id": package_id, "features": [], "deps": []}]},
            }
            digest_cache: dict[Path, tuple[str, int, int]] = {}
            records: dict[str, dict[str, object]] = {}
            with patch.object(coverage_dependency_tree, "_dependency_tree_digest",
                              return_value=("a" * 64, 1, 0)) as digest:
                for label in ("root", "baseline", "candidate"):
                    local_context._record_cargo_metadata(repo, label, metadata, records, digest_cache)
            digest.assert_called_once_with(package_root.resolve())

    def test_unseen_dependency_digests_match_sorted_sequential_results(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo, package_roots, metadata = self._external_metadata_fixture(root, 3)
            digest_values = {path.resolve(): (chr(97 + index) * 64, index + 1, index)
                             for index, path in enumerate(package_roots)}
            sequential_cache = {path: digest_values[path] for path in digest_values}
            sequential_records: dict[str, dict[str, object]] = {}
            local_context._record_cargo_metadata(repo, "root", metadata, sequential_records, sequential_cache)
            parallel_records: dict[str, dict[str, object]] = {}
            parallel_cache: dict[Path, tuple[str, int, int]] = {}
            with patch.object(coverage_dependency_tree, "_dependency_tree_digest",
                              side_effect=lambda path: digest_values[path]):
                local_context._record_cargo_metadata(repo, "root", metadata,
                                                     parallel_records, parallel_cache)
            self.assertEqual(parallel_cache, sequential_cache)
            self.assertEqual(parallel_records, sequential_records)

    def test_unseen_dependency_digest_concurrency_is_bounded_at_three(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo, _, metadata = self._external_metadata_fixture(root, 5)
            active = 0
            maximum = 0
            entered = 0
            lock = threading.Lock()
            reached = threading.Barrier(3)

            def digest(path: Path) -> tuple[str, int, int]:
                nonlocal active, entered, maximum
                with lock:
                    entered += 1
                    barrier_participant = entered <= 3
                    active += 1
                    maximum = max(maximum, active)
                if barrier_participant:
                    reached.wait(timeout=1)
                with lock:
                    active -= 1
                return ("b" * 64, 1, 0)

            with patch.object(coverage_dependency_tree, "_dependency_tree_digest", side_effect=digest):
                local_context._record_cargo_metadata(repo, "root", metadata, {}, {})
            self.assertEqual(maximum, 3)

    def test_unseen_dependency_digest_failure_does_not_commit_partial_cache_or_records(self) -> None:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo, _, metadata = self._external_metadata_fixture(root, 2)
            cache: dict[Path, tuple[str, int, int]] = {}
            records: dict[str, dict[str, object]] = {}
            calls = 0
            lock = threading.Lock()

            def digest(_: Path) -> tuple[str, int, int]:
                nonlocal calls
                with lock:
                    calls += 1
                    if calls == 1:
                        return ("c" * 64, 1, 0)
                raise local_context.LocalCoverageContextError("digest failed")

            with patch.object(coverage_dependency_tree, "_dependency_tree_digest",
                              side_effect=digest), \
                    self.assertRaisesRegex(local_context.LocalCoverageContextError, "digest failed"):
                local_context._record_cargo_metadata(repo, "root", metadata, records, cache)
            self.assertEqual(cache, {})
            self.assertEqual(records, {})

    def test_font_rows_bind_face_inventory_and_physical_file_bytes(self) -> None:
        with TemporaryDirectory() as temporary:
            font = Path(temporary) / "font.ttc"
            font.write_bytes(b"physical-font-v1")
            rows: list[object] = [{
                "enabled": "yes", "valid": "yes", "type": "TrueType Collection", "path": str(font),
                "typefaces": [{"family": "Fixture", "style": "Regular", "valid": "yes"}],
            }]
            first_records: dict[str, dict[str, object]] = {}
            self.assertEqual(local_context._record_font_rows(rows, first_records), 1)
            font.write_bytes(b"physical-font-v2")
            second_records: dict[str, dict[str, object]] = {}
            local_context._record_font_rows(rows, second_records)
            self.assertNotEqual(first_records, second_records)
            self.assertNotIn(str(font), str(first_records))

    def test_font_inventory_rejects_disabled_invalid_and_missing_faces(self) -> None:
        with TemporaryDirectory() as temporary:
            font = Path(temporary) / "font.ttc"
            font.write_bytes(b"font")
            base = {"enabled": "yes", "valid": "yes", "path": str(font),
                    "typefaces": [{"family": "Fixture", "valid": "yes"}]}
            for row in ({**base, "enabled": "no"}, {**base, "typefaces": []},
                        {**base, "typefaces": [{"valid": "no"}]},
                        {**base, "path": str(font.with_name("missing.ttc"))}):
                with self.subTest(row=row), self.assertRaises(local_context.LocalCoverageContextError):
                    local_context._record_font_rows([row], {})
