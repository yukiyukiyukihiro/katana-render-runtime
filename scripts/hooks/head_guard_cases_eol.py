from __future__ import annotations
import os
import unittest
import pre_push_head_guard as subject
from verify_push_issue import ContractViolation
from head_guard_cases_fixture import HeadGuardFixtureBase


class HeadGuardEolTest(HeadGuardFixtureBase):
    def test_rejects_modified_crlf_checkout_bytes(self) -> None:
        self.git("config", "core.autocrlf", "true")
        current_head = self.materialize_fresh_checkout()
        (self.repository / "tracked.txt").write_bytes(b"modified\r\n")

        with self.assertRaisesRegex(ContractViolation, "HEADと一致しません"):
            subject.validate_push_head(
                self.update(local_sha=current_head), current_head, self.repository
            )

    def test_rejects_manual_crlf_without_configured_eol_conversion(self) -> None:
        (self.repository / ".gitattributes").write_bytes(b"tracked.txt text\n")
        self.git("add", ".gitattributes")
        self.commit("mark text without CRLF conversion")
        current_head = self.git("rev-parse", "HEAD")
        (self.repository / "tracked.txt").write_bytes(b"first\r\n")

        with self.assertRaisesRegex(ContractViolation, "HEADと一致しません"):
            subject.validate_push_head(
                self.update(local_sha=current_head), current_head, self.repository
            )

    def test_rejects_manual_crlf_for_text_unset(self) -> None:
        (self.repository / ".gitattributes").write_bytes(b"tracked.txt -text\n")
        self.git("add", ".")
        self.commit("mark binary content")
        current_head = self.git("rev-parse", "HEAD")
        (self.repository / "tracked.txt").write_bytes(b"first\r\n")

        with self.assertRaisesRegex(ContractViolation, "HEADと一致しません"):
            subject.validate_push_head(
                self.update(local_sha=current_head), current_head, self.repository
            )

    def test_rejects_manual_crlf_for_core_autocrlf_input_without_eol_attribute(self) -> None:
        self.git("config", "core.autocrlf", "input")
        current_head = self.git("rev-parse", "HEAD")
        (self.repository / "tracked.txt").write_bytes(b"first\r\n")

        with self.assertRaisesRegex(ContractViolation, "HEADと一致しません"):
            subject.validate_push_head(
                self.update(local_sha=current_head), current_head, self.repository
            )

    def test_rejects_crlf_for_control_heavy_text_auto_blob(self) -> None:
        content = bytes(range(1, 32)) + b"\ntext\n"
        (self.repository / "tracked.txt").write_bytes(content)
        self.git("add", "tracked.txt")
        self.commit("store control-heavy content")
        self.git("config", "core.autocrlf", "true")
        current_head = self.git("rev-parse", "HEAD")
        self.assert_binary_crlf_checkout_is_rejected(content, current_head)

    def test_accepts_text_auto_when_git_classifies_blob_as_text(self) -> None:
        (self.repository / ".gitattributes").write_bytes(b"tracked.txt text=auto\n")
        self.git("add", ".gitattributes")
        self.commit("declare text auto checkout")
        self.git("config", "core.eol", "crlf")
        current_head = self.materialize_fresh_checkout()

        subject.validate_push_head(
            self.update(local_sha=current_head), current_head, self.repository
        )

    def test_rejects_text_auto_eol_crlf_when_git_classifies_blob_as_binary(self) -> None:
        content = bytes(range(1, 32)) + b"\ntext\n"
        (self.repository / "tracked.txt").write_bytes(content)
        (self.repository / ".gitattributes").write_bytes(
            b"tracked.txt text=auto eol=crlf\n"
        )
        self.git("add", ".")
        self.commit("declare automatic CRLF checkout for control data")
        current_head = self.git("rev-parse", "HEAD")
        self.assert_binary_crlf_checkout_is_rejected(content, current_head)

    @unittest.skipUnless(os.linesep == "\r\n", "native CRLF requires Windows")
    def test_accepts_fresh_checkout_with_native_core_eol_on_windows(self) -> None:
        (self.repository / ".gitattributes").write_bytes(b"tracked.txt text\n")
        self.git("add", ".gitattributes")
        self.commit("declare native text checkout")
        self.git("config", "core.eol", "native")
        current_head = self.materialize_fresh_checkout()

        subject.validate_push_head(
            self.update(local_sha=current_head), current_head, self.repository
        )

    def test_rejects_manual_crlf_for_binary_blob(self) -> None:
        (self.repository / "tracked.txt").write_bytes(b"first\x00\n")
        self.git("add", "tracked.txt")
        self.commit("store binary content")
        current_head = self.git("rev-parse", "HEAD")
        (self.repository / "tracked.txt").write_bytes(b"first\x00\r\n")

        with self.assertRaisesRegex(ContractViolation, "HEADと一致しません"):
            subject.validate_push_head(
                self.update(local_sha=current_head), current_head, self.repository
            )
