from __future__ import annotations
import coverage_local_policy
import coverage_local_sources
import os
import unittest
from unittest.mock import patch
import native_coverage_local_anchor as anchor
import native_coverage_local_result as local_result
import native_coverage_result_cases_support as fixture_helpers
import native_coverage_local_anchor_cases_native_coverage_local_anchor_fixture


class CacheableAnchorCases(native_coverage_local_anchor_cases_native_coverage_local_anchor_fixture.NativeCoverageLocalAnchorFixture):
    def test_runtime_script_begin_revokes_success_without_rotating_key_epoch(self) -> None:
        for producer in (
            "runtime-asset-script-other",
            "runtime-unused-script-regression",
        ):
            with self.subTest(producer=producer):
                identity = "b" * 64
                epoch = anchor.prepare(self.root, producer, identity) or ""
                self.assertTrue(anchor.commit(self.root, producer, identity, epoch, b"old"))
                self.assertFalse(anchor.begin_runtime_script(self.root, producer, "c" * 64, epoch))
                self.assertFalse(anchor.begin_runtime_script(self.root, producer, identity, "d" * 64))
                self.assertTrue(anchor.verify(self.root, producer, identity, epoch, b"old"))
                self.assertTrue(anchor.begin_runtime_script(self.root, producer, identity, epoch))
                self.assertEqual(anchor.prepare(self.root, producer, identity), epoch)
                self.assertFalse(anchor.verify(self.root, producer, identity, epoch, b"old"))
                self.assertTrue(anchor.commit(self.root, producer, identity, epoch, b"new"))
                self.assertTrue(anchor.verify(self.root, producer, identity, epoch, b"new"))
        with self.assertRaisesRegex(ValueError, "invalid runtime-script anchor producer"):
            anchor.begin_runtime_script(self.root, "root", "b" * 64, "d" * 64)

    @unittest.skipUnless(os.name == "posix", "private anchor permissions require POSIX")
    def test_symlink_and_nonprivate_directory_are_never_cacheable(self) -> None:
        git_directory = self.root / ".git"
        anchor_path = git_directory / anchor.DIRECTORY_NAME
        outside = self.root / "outside"
        outside.mkdir(mode=0o700)
        anchor_path.symlink_to(outside, target_is_directory=True)
        self.assertIsNone(anchor.prepare(self.root, "root", "b" * 64))
        anchor_path.unlink()
        anchor_path.mkdir(mode=0o755)
        anchor_path.chmod(0o755)
        self.assertIsNone(anchor.prepare(self.root, "root", "b" * 64))

    @unittest.skipUnless(os.name == "posix", "private anchor permissions require POSIX")
    def test_hardlinked_anchor_file_is_never_cacheable(self) -> None:
        directory = self.root / ".git" / anchor.DIRECTORY_NAME
        directory.mkdir(mode=0o700)
        record = anchor._pending("root", "c" * 64)
        anchor_path = directory / "root.json"
        self.assertTrue(anchor._write(directory, record))
        (self.root / "linked-anchor.json").hardlink_to(anchor_path)
        self.assertIsNone(anchor.prepare(self.root, "root", "c" * 64))
        (self.root / "linked-anchor.json").unlink()
        anchor_path.chmod(0o644)
        self.assertIsNone(anchor.prepare(self.root, "root", "c" * 64))

    @unittest.skipUnless(os.name == "posix", "private anchor permissions require POSIX")
    def test_unsafe_anchor_uses_fresh_only_probe_and_never_reuses_result(self) -> None:
        for domain in ("root", "baseline", "candidate"):
            fixture_helpers.write_fixture_report(self.root, domain)
        outside = self.root / "outside"
        outside.mkdir(mode=0o700)
        (self.root / ".git" / anchor.DIRECTORY_NAME).symlink_to(
            outside, target_is_directory=True
        )
        context = self._make_context()
        with (
            patch.object(
                coverage_local_sources, "_source_state", return_value=self._make_source_state()
            ),
            patch.object(coverage_local_policy, "_local_context", return_value=context),
            patch.dict(os.environ, {"MOON_TASK_ID": "krr:unit-test"}, clear=True),
        ):
            first = local_result.local_key(self.root, "root")
            self.assertFalse(first["cacheable"])
            local_result.local_begin(self.root, "root")
            local_result.local_finish(self.root, "root", 0)
            self.assertTrue(local_result.local_validate(self.root, "root")["valid"])
            local_result.local_key(self.root, "root")
            with self.assertRaises(local_result.LocalCoverageError):
                local_result.local_validate(self.root, "root")

    def test_coordinated_producer_report_and_receipt_rewrite_requires_fresh_run(
        self,
    ) -> None:
        for index, producer in enumerate(("root", "performance")):
            with self.subTest(producer=producer):
                if index > 0:
                    self._reset_fixture_repository()
                self._with_valid_fixture_context(producer, self._run_and_attack)

    def test_report_only_corruption_rotates_both_producer_epochs(self) -> None:
        for index, producer in enumerate(("root", "performance")):
            with self.subTest(producer=producer):
                if index > 0:
                    self._reset_fixture_repository()
                self._with_valid_fixture_context(
                    producer,
                    lambda selected: self._assert_corruption_requires_fresh_run(
                        selected,
                        lambda: self._rewrite_reports_only(selected),
                        "coverage reports changed",
                    ),
                )
