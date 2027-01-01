from __future__ import annotations
import observer_archive_output
import os
from pathlib import Path
import tarfile
import unittest
from unittest.mock import patch
import html_performance_observer_artifact as artifact
from performance_observer_artifact_cases_support import POSIX_FILE_ACCESS
import performance_observer_artifact_cases_observer_artifact_fixture


class RejectedRuntimeCases(performance_observer_artifact_cases_observer_artifact_fixture.ObserverArtifactFixture):
    @unittest.skipUnless(POSIX_FILE_ACCESS, "requires POSIX no-follow dirfd file access")
    def test_symlink_runtime_file_is_rejected(self) -> None:
        (self.gn_out / "link").symlink_to(self.binary)
        self.runtime_deps.write_text("link\n", encoding="utf-8")

        with self.assertRaises(OSError):
            self.create()

        self.assertFalse(self.archive.exists())
        self.assertFalse(self.manifest.exists())

    @unittest.skipUnless(POSIX_FILE_ACCESS, "requires POSIX no-follow dirfd file access")
    def test_changed_input_is_rejected_and_owned_outputs_are_removed(self) -> None:
        original_add = artifact._add_file

        def change_before_archive(
            archive: tarfile.TarFile,
            record: artifact.FileRecord,
        ) -> None:
            if record.archive_path == "headless_shell":
                self.binary.write_bytes(b"changed after inventory")
            original_add(archive, record)

        with patch.object(observer_archive_output, "_add_file", side_effect=change_before_archive):
            with self.assertRaises(ValueError):
                self.create()

        self.assertFalse(self.archive.exists())
        self.assertFalse(self.manifest.exists())

    @unittest.skipUnless(POSIX_FILE_ACCESS, "requires POSIX no-follow dirfd file access")
    def test_late_runtime_list_change_is_rejected_before_completion(self) -> None:
        original_add = artifact._add_file

        def change_after_last_member(
            archive: tarfile.TarFile,
            record: artifact.FileRecord,
        ) -> None:
            original_add(archive, record)
            if record.archive_path == "headless_shell":
                self.runtime_deps.write_text("headless_shell\n", encoding="utf-8")

        with patch.object(observer_archive_output, "_add_file", side_effect=change_after_last_member):
            with self.assertRaises(ValueError):
                self.create()

        self.assertFalse(self.archive.exists())
        self.assertFalse(self.manifest.exists())

    @unittest.skipUnless(POSIX_FILE_ACCESS, "requires POSIX no-follow dirfd file access")
    def test_late_archived_file_change_is_rejected_before_completion(self) -> None:
        original_add = artifact._add_file

        def change_after_license(
            archive: tarfile.TarFile,
            record: artifact.FileRecord,
        ) -> None:
            original_add(archive, record)
            if record.archive_path == "LICENSE.headless_shell":
                self.license_file.write_bytes(b"changed after archive")

        with patch.object(observer_archive_output, "_add_file", side_effect=change_after_license):
            with self.assertRaises(ValueError):
                self.create()

        self.assertFalse(self.archive.exists())
        self.assertFalse(self.manifest.exists())

    @unittest.skipUnless(POSIX_FILE_ACCESS, "requires POSIX no-follow dirfd file access")
    def test_final_verification_failure_keeps_replacement_inode(self) -> None:
        replacement = self.root / "replacement.bin"
        replacement.write_bytes(b"other process output")

        def replace_before_failure(path: Path, *_arguments: object) -> None:
            if path == self.archive:
                os.replace(replacement, path)
            raise ValueError("injected final verification failure")

        with patch.object(observer_archive_output, "_verify_output", side_effect=replace_before_failure):
            with self.assertRaises(ValueError):
                self.create()

        self.assertEqual(self.archive.read_bytes(), b"other process output")
        self.assertFalse(self.manifest.exists())

    @unittest.skipUnless(POSIX_FILE_ACCESS, "requires POSIX no-follow dirfd file access")
    def test_existing_archive_is_not_replaced(self) -> None:
        self.archive.write_bytes(b"existing artifact")

        with self.assertRaises(FileExistsError):
            self.create()

        self.assertEqual(self.archive.read_bytes(), b"existing artifact")
        self.assertFalse(self.manifest.exists())
