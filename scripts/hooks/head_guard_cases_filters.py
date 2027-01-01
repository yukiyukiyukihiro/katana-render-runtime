from __future__ import annotations
import pre_push_head_guard as subject
from verify_push_issue import ContractViolation
from head_guard_cases_fixture import HeadGuardFixtureBase


class HeadGuardFiltersTest(HeadGuardFixtureBase):
    def test_rejects_smudged_filter_bytes_that_differ_from_head_blob(self) -> None:
        self.git("config", "filter.replace.clean", "sed s/good/bad/")
        self.git("config", "filter.replace.smudge", "sed s/bad/good/")
        (self.repository / ".gitattributes").write_text(
            "tracked.txt filter=replace\n", encoding="utf-8"
        )
        self.git("add", ".gitattributes")
        self.git(
            "-c",
            "user.name=Hook test",
            "-c",
            "user.email=hook@example.test",
            "commit",
            "-m",
            "filter",
        )
        (self.repository / "tracked.txt").write_text("bad\n", encoding="utf-8")
        self.git("add", "tracked.txt")
        self.git(
            "-c",
            "user.name=Hook test",
            "-c",
            "user.email=hook@example.test",
            "commit",
            "-m",
            "filtered blob",
        )
        current_head = self.git("rev-parse", "HEAD")
        (self.repository / "tracked.txt").unlink()
        self.git("checkout", "--force", "HEAD", "--", "tracked.txt")
        self.assertEqual((self.repository / "tracked.txt").read_text(), "good\n")

        with self.assertRaisesRegex(ContractViolation, "HEADと一致しません"):
            subject.validate_push_head(
                self.update(local_sha=current_head), current_head, self.repository
            )

    def test_accepts_fresh_checkout_materialized_by_core_autocrlf_true(self) -> None:
        self.git("config", "core.autocrlf", "true")
        current_head = self.materialize_fresh_checkout()

        subject.validate_push_head(
            self.update(local_sha=current_head), current_head, self.repository
        )

    def test_accepts_fresh_checkout_materialized_by_bare_core_autocrlf_true(self) -> None:
        with (self.repository / ".git" / "config").open("ab") as config:
            config.write(b"\n[core]\nautocrlf\n")
        current_head = self.materialize_fresh_checkout()

        subject.validate_push_head(
            self.update(local_sha=current_head), current_head, self.repository
        )

    def test_rejects_manual_crlf_for_empty_core_autocrlf(self) -> None:
        self.git("config", "core.autocrlf", "")
        current_head = self.git("rev-parse", "HEAD")
        (self.repository / "tracked.txt").write_bytes(b"first\r\n")

        with self.assertRaisesRegex(ContractViolation, "HEADと一致しません"):
            subject.validate_push_head(
                self.update(local_sha=current_head), current_head, self.repository
            )

    def test_accepts_fresh_checkout_materialized_by_core_autocrlf_yes(self) -> None:
        self.git("config", "core.autocrlf", "yes")
        current_head = self.materialize_fresh_checkout()

        subject.validate_push_head(
            self.update(local_sha=current_head), current_head, self.repository
        )

    def test_accepts_fresh_checkout_with_explicit_text_eol_crlf(self) -> None:
        (self.repository / ".gitattributes").write_bytes(b"tracked.txt text eol=crlf\n")
        self.git("add", ".gitattributes")
        self.commit("declare CRLF checkout")
        self.git("config", "core.autocrlf", "input")
        current_head = self.materialize_fresh_checkout()

        subject.validate_push_head(
            self.update(local_sha=current_head), current_head, self.repository
        )

    def test_accepts_fresh_checkout_with_core_eol_crlf_and_text_attribute(self) -> None:
        (self.repository / ".gitattributes").write_bytes(b"tracked.txt text\n")
        self.git("add", ".gitattributes")
        self.commit("declare text checkout")
        self.git("config", "core.eol", "crlf")
        current_head = self.materialize_fresh_checkout()

        subject.validate_push_head(
            self.update(local_sha=current_head), current_head, self.repository
        )
